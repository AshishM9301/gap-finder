"""Compare the source in the repository with the source inside an image.

**Why this exists.** On 2026-11-17 a user's analysis died on a PDF the chain could not cite, and
the cause was not the document: the **worker container was running an image built before the
T-047/T-050 fixes**. The `ai` container had the new code and the `worker` container had the old
one — same compose project, same `apps/ai` context — and `docker compose up -d` did not replace
it. Compose keys a `build:` service on the image **name**, not on its content, so a rebuild under
the same name leaves the old container (and the old code) running.

This script answers the question that would have caught it: **is the code in this image the code
in the repository?**

It runs **inside a container** that has both trees:

* the repository, mounted at `--repo` (the caller mounts it),
* the image's own source, at `--image` (usually `/app`).

Both trees are hashed the same way: every `*.py` file, keyed by its path **relative to the tree
root**, so `app/chains/profile.py` is the same key on both sides. The image's `/app` holds
`app/`, `alembic/` and `tests/`; the repository's `apps/ai` holds the same three — that is why
the roots are the *service* directories and not the package directories.

Exit code: ``0`` when the trees match, ``1`` when they differ (the image is stale).
"""

from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path

#: Caches and virtualenvs are not source and never reach an image.
IGNORED_PARTS = frozenset({"__pycache__", ".pytest_cache", ".ruff_cache", ".venv", ".git"})


def tree_hash(root: Path) -> tuple[str, int]:
    """The hash of every Python file under `root`, keyed by its path relative to `root`.

    The path is part of the hash: the same bytes under a different name are a different tree.
    """
    if not root.is_dir():
        raise SystemExit(f"not a directory: {root}")

    files = sorted(
        path
        for path in root.rglob("*.py")
        if not IGNORED_PARTS.intersection(path.relative_to(root).parts)
    )
    digest = hashlib.sha256()
    for path in files:
        digest.update(path.relative_to(root).as_posix().encode("utf-8"))
        digest.update(b"\0")
        digest.update(path.read_bytes())
        digest.update(b"\0")
    return digest.hexdigest(), len(files)


def main() -> int:
    parser = argparse.ArgumentParser(description="Hash or compare two source trees.")
    parser.add_argument("--root", type=Path, help="print the hash of this tree and exit")
    parser.add_argument("--repo", type=Path, help="the repository's service root")
    parser.add_argument("--image", type=Path, help="the image's source root")
    args = parser.parse_args()

    if args.root is not None:
        digest, files = tree_hash(args.root)
        print(f"HASH {digest} {files}")
        return 0

    if args.repo is None or args.image is None:
        parser.error("--root, or both --repo and --image")

    repo_hash, repo_files = tree_hash(args.repo)
    image_hash, image_files = tree_hash(args.image)

    print(f"repo  {args.repo}  {repo_files} files  {repo_hash}")
    print(f"image {args.image}  {image_files} files  {image_hash}")

    if repo_hash == image_hash:
        print("MATCH")
        return 0
    print("DRIFT")
    return 1


if __name__ == "__main__":
    sys.exit(main())
