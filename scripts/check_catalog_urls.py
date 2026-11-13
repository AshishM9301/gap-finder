"""Check that every course and certification link in the catalogue is still alive.

The learning plan hands these links to a user, so a dead link is a broken promise. The test suite
stays offline, so this check is a **script**, not a test — run it when the catalogue's data changes
or when you suspect a link has rotted.

    # in the ai container (the image ships `app`, not the repo's `scripts/`)
    docker compose exec -T ai python - < scripts/check_catalog_urls.py

    # or from a host shell with the ai requirements installed and `apps/ai` on PYTHONPATH
    python scripts/check_catalog_urls.py

Exit code 1 means **at least one link is dead** (404) or unreachable. A **403** is not a dead link:
several certification sites (Udemy, Oracle, Cisco, PMI, Snowflake, Postman, Scrum.org) block
headless requests, and a browser reaches them fine. Those are reported, not failed.
"""

import sys
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from app.catalog.data import CERTS, COURSES

TIMEOUT = 25
WORKERS = 12
AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"
)


def _urls() -> dict[str, list[str]]:
    """Every link in the catalogue, keyed by the URL so a shared link is fetched once."""
    found: dict[str, list[str]] = {}
    for skill, courses in COURSES.items():
        for course in courses:
            found.setdefault(course["url"], []).append(f"{skill} (course: {course['name']})")
    for skill, certs in CERTS.items():
        for cert in certs:
            found.setdefault(cert["url"], []).append(f"{skill} (cert: {cert['name']})")
    return found


def _status(url: str) -> int | None:
    request = urllib.request.Request(url, headers={"User-Agent": AGENT})
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
            return int(response.status)
    except urllib.error.HTTPError as error:
        return int(error.code)
    except Exception:
        return None


def main() -> int:
    urls = _urls()
    print(f"{len(urls)} distinct course and certification URLs")

    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        statuses = dict(zip(urls, pool.map(_status, urls), strict=True))

    dead = {url: status for url, status in statuses.items() if status in (404, 410)}
    blocked = {url: status for url, status in statuses.items() if status == 403}
    throttled = {url: status for url, status in statuses.items() if status == 429}
    unreachable = {url: status for url, status in statuses.items() if status is None}
    ok = [url for url, status in statuses.items() if status == 200]

    for url, status in dead.items():
        print(f"  DEAD ({status}) {url}")
        for owner in urls[url]:
            print(f"      {owner}")
    for url in sorted(blocked):
        print(f"  blocked (403, a browser may still reach it) {url}")
    for url in sorted(throttled):
        print(f"  throttled (429, rate limited) {url}")
    for url, status in unreachable.items():
        print(f"  UNREACHABLE {url} (error: {status})")

    print()
    print(f"alive 200: {len(ok)} · blocked 403: {len(blocked)} · throttled 429: {len(throttled)}")
    print(f"dead: {len(dead)} · unreachable: {len(unreachable)}")

    if dead or unreachable:
        print("FAIL: a link in the catalogue is dead.")
        return 1
    print("OK: every link is alive (or blocked by a bot wall).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
