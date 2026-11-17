"""Generate the ASCII diagrams in README.md.

Every box is drawn by this script, so the edges line up by construction.
Run:  python scripts/_build_readme_diagrams.py README.md
"""

import sys
from pathlib import Path

IND = 2  # the standard left indent for a box
MAIN_W = 78  # the content width of the main boxes
MAIN_RIGHT = IND + MAIN_W + 1  # the column of the main boxes' right edge


def box(
    lines: list[str],
    width: int,
    indent: int = IND,
    top_junctions: tuple = (),
    bottom_junctions: tuple = (),
    top_left: str = "\u250c",
    top_right: str = "\u2510",
) -> list[str]:
    """Render one box. The content area is `width` characters wide."""
    rows: list[str] = []
    top = ["\u2500"] * (width + 2)
    top[0] = top_left
    top[-1] = top_right
    for col, ch in top_junctions:
        top[col - indent] = ch
    rows.append(" " * indent + "".join(top))
    for line in lines:
        if len(line) > width - 1:
            raise ValueError(f"content too long ({len(line)} > {width - 1}): {line!r}")
        rows.append(" " * indent + "\u2502 " + line.ljust(width - 1) + "\u2502")
    bottom = ["\u2500"] * (width + 2)
    bottom[0] = "\u2514"
    bottom[-1] = "\u2518"
    for col, ch in bottom_junctions:
        bottom[col - indent] = ch
    rows.append(" " * indent + "".join(bottom))
    return rows


def gap(n: int = 1) -> list[str]:
    return [""] * n


def side_by_side(left: list[str], right: list[str], gap_cols: int) -> list[str]:
    """Two boxes on the same rows; `left` and `right` are already rendered."""
    if len(left) != len(right):
        raise ValueError(f"side-by-side boxes differ in height: {len(left)} vs {len(right)}")
    out: list[str] = []
    for a, b in zip(left, right):
        out.append(a + " " * gap_cols + b)
    return out


# ---------------------------------------------------------------- diagrams


def diagram_data() -> list[str]:
    rows: list[str] = []
    rows.append("   WHILE YOU ARE HERE                       AFTER YOU LEAVE")
    rows.append("   " + "\u2500" * 18 + "                       " + "\u2500" * 16)
    for a, b in [
        ("your file         data/uploads/{session}/", "\u2717  gone"),
        ("your text         data/artifacts/{job}/", "\u2717  gone"),
        ("the report        analyses.payload", "\u2717  gone"),
        ("the progress      job_events rows", "\u2717  gone"),
        ("the model calls   llm_calls rows", "\u2717  gone"),
    ]:
        rows.append("   " + a.ljust(46) + b)
    rows.append("   " + "\u2500" * 46 + "    " + "\u2500" * 46)
    for a, b in [
        ("the catalogue     skill_catalog", "\u2713  stays (it is ours)"),
        ("the audit row     session_audit", "\u2713  stays (a hash + counts)"),
    ]:
        rows.append("   " + a.ljust(46) + b)
    return rows


def diagram_chain() -> list[str]:
    w = MAIN_W
    rows: list[str] = []
    rows += box(
        ["your resume.pdf   \u00b7   the job description"],
        w,
    )
    rows += gap()
    rows += box(
        [
            "\u2460 PARSE                                    CODE \u00b7 no model",
            "",
            "   PyMuPDF \u00b7 python-docx \u00b7 text \u00b7 local OCR fallback (Tesseract)",
            "   \u2192 pages[] { text, char_start, char_end, page }",
            "   \u2192 quality flags: has_text_layer \u00b7 ocr_used \u00b7 is_empty \u00b7 warnings",
        ],
        w,
    )
    rows += gap()
    rows += box(
        [
            "\u2461 THE MODEL              one call  \u2192  exactly one llm_calls row",
            "",
            "   system prompt (versioned \"p2\")  +  your text",
            "   PII redaction  \u2190 happens HERE, before the provider sees anything",
            "",
            "   returns STRUCTURED OUTPUT, and every item carries a quote:",
            "     skills[]         { name,  quote }",
            "     roles[]          { title, quote }",
            "     years            { value, quote }",
            "     education[]      { name,  quote }",
            "     certifications[] { name,  quote }",
        ],
        w,
    )
    rows += gap()
    rows += box(
        [
            "\u2462 LOCATE                          CODE \u00b7 the quote locator",
            "",
            "   find the quote in the real text, in four passes:",
            "     1 exact           \"Node.js\"                     \u2192 hit",
            "     2 case-insensitive \"NODE.JS\"                     \u2192 hit",
            "     3 folded          a wrapped PDF line, an em dash \u2192 hit",
            "     4 squeezed        bare line breaks, letter-spaced \u2192 hit",
            "",
            "   every pass maps back through a per-character index, so the",
            "   offsets it returns point at the ORIGINAL text \u2014 never at the",
            "   folded form",
        ],
        w,
    )
    rows += gap()
    rows += box(
        [
            "\u2463 VERIFY                            CODE \u00b7 no model",
            "",
            "   \u2022 the claim must be inside its own quote",
            "   \u2022 the number must be inside its own quote",
            "   \u2022 the years claim: when the quote will not locate, the CODE",
            "     finds the document's own line that states the number",
        ],
        w,
    )
    rows += gap()
    rows.append("   each claim lands in exactly one of two places:")
    rows += gap()
    left = box(
        [
            "CLAIM ACCEPTED",
            "",
            "\u2192 carried to the matcher",
            "",
            "\u2192 nothing is dropped",
            "",
            "\u2192 the report is built from",
            "  the accepted claims only",
        ],
        30,
        indent=4,
    )
    right = box(
        [
            "CLAIM EXCLUDED \u2014 never fatal",
            "",
            "\"Excluded 'Application Developer'",
            " from skills: its claim is not",
            " supported by its quote.\"",
            "",
            "\u2192 NAMED in the report",
            "\u2192 does NOT spend the retry",
        ],
        38,
        indent=39,
    )
    rows += side_by_side(left, right, 4)
    rows += gap()
    rows += box(
        [
            "\u2464 ONE REPAIR PASS \u2014 only for a bad TURN, never a bad claim",
            "",
            "   trigger: provider error \u00b7 parse error \u00b7 schema error \u00b7 years failed",
            "   the retry names the KIND of claim that failed \u2014 never the text",
            "   the retry never echoes the model's previous output",
            "   the strictness does not move on the retry",
        ],
        w,
    )
    return rows


def diagram_pipeline() -> list[str]:
    w = MAIN_W
    rows: list[str] = []
    rows += box(
        [
            "browser",
            "",
            "POST /api/v1/documents        POST /api/v1/jobs",
            "(multipart)                    { document_id, jd_text | jd_doc_id }",
        ],
        w,
    )
    rows += gap()
    rows += box(
        [
            "apps/api                                            THE PUBLIC FACE",
            "",
            "  documents   sniff the real type from the BYTES \u00b7 cap 10 MB while",
            "              streaming \u00b7 sha256 \u00b7 write atomically (.part \u2192 fsync",
            "              \u2192 os.replace) \u00b7 a rejected upload leaves NOTHING on disk",
            "",
            "  sessions    a 256-bit token in an httpOnly cookie; the row stores only",
            "              its SHA-256 \u00b7 TWO clocks (idle 30 min \u00b7 ceiling 2 h)",
            "",
            "  jobs        relay to the AI service \u00b7 the SSE relay \u00b7 the janitor",
        ],
        w,
    )
    rows += gap()
    rows += box(
        [
            "apps/ai                                              THE BRAIN",
            "",
            "  /internal/jobs       create the row + push the job id to redis",
            "  /internal/sessions   purge \u00b7 usage \u00b7 is-a-job-running \u00b7 the jobs",
            "  /admin/*             spend \u00b7 latency \u00b7 failures \u00b7 the full run",
        ],
        w,
    )
    rows += gap()
    rows += box(
        [
            "worker  (arq \u00b7 its own container \u00b7 a lease it renews in the back)",
            "",
            "  \u2460 parsed-text            CODE    Reading the document",
            "  \u2461 extract_profile        MODEL   Extracting your experience",
            "  \u2462 extract_requirements   MODEL   Reading the job description",
            "  \u2463 match                  CODE    Matching the skills",
            "  \u2464 score                  CODE    Scoring the match",
            "  \u2465 report                 CODE    Writing the report",
        ],
        w,
    )
    rows += gap()
    rows += box(
        [
            "every step \u2192 a job_events row (gap-free seq)  +  a redis pub/sub",
            "",
            "browser \u2190 SSE /events \u2190 api relay (pub/sub, or a 2 s poll)",
            "browser \u2190 GET /result \u2190 analyses.payload \u2190 postgres",
            "browser \u2190 GET /download \u2190 report.md / report.json",
        ],
        w,
    )
    return rows


def diagram_matcher() -> list[str]:
    w = MAIN_W
    rows: list[str] = []
    rows += box(
        [
            "CANONICALISE                       CODE \u00b7 no model \u00b7 no guessing",
            "",
            "  exact  \u2192  alias  \u2192  normalised",
            "  \"k8s\" \u00b7 \"kube\" \u00b7 \"kubernetes\"       all \u2192 `kubernetes`",
            "  \"postgresql\" \u00b7 \"postgres\" \u00b7 \"psql\"  all \u2192 `postgresql`",
            "  \"python 3.11\"  \u2192 `python`   but  s3 \u00b7 ec2 \u00b7 k8s \u00b7 oauth2 \u00b7 c++",
            "                          never fold (the fold stays narrow)",
        ],
        w,
    )
    rows += gap()
    rows += box(
        ["MATCH                    a match needs BOTH sides on the same skill"],
        w,
    )
    rows += gap()
    for name, meaning, mark in [
        ("matched", "the JD asks, you have it", "\u2714 both sides"),
        ("missing", "the JD asks, you do not", "\u2716 only the JD"),
        ("excess", "you have it, the JD never did", "\u2716 only you"),
    ]:
        content = [f"{name:<9}{meaning:<32}{mark}"]
        if name == "missing":
            content += [
                "",
                "   \u2192 a REAL GAP: a course, a certification, a plan step, a tip",
            ]
        rows += box(content, w)
        rows += gap()
    rows += box(
        [
            "unmapped \u2014 the FOURTH bucket",
            "",
            "free text that NEITHER side could place in the catalogue",
            "  \u2192 a question about OUR catalogue, not about you",
            "  \u2192 never a gap \u00b7 never excess \u00b7 never in the score's denominator",
            "  \u2192 shown to you as \"outside our catalogue\"",
        ],
        w,
    )
    return rows


def diagram_score() -> list[str]:
    w = 66
    rows: list[str] = []
    rows += box(
        [
            "required_coverage \u2192 55% of the score",
            "nice_to_have      \u2192 15% of the score",
            "experience_fit    \u2192 20% of the score   \u2190 the only place the two",
            "cert_gate         \u2192 10% of the score       deltas ever enter",
        ],
        w,
    )
    rows += gap()
    rows += box(
        ["score = 100 \u00d7 (the weighted sum)              CODE, every time"],
        w,
    )
    rows += gap()
    for name, rule in [
        ("strong", "\u2265 75 AND no required gap AND the cert gate met"),
        ("moderate", "\u2265 45"),
        ("weak", "everything else"),
    ]:
        rows += box([f"{name:<10}{rule}"], w)
        rows += gap()
    rows.pop()
    return rows


def diagram_gate() -> list[str]:
    w = 66
    rows: list[str] = []
    rows += box(["the report payload"], w)
    rows += gap()
    rows += box(
        [
            "six deterministic checks                    CODE",
            "",
            "schema \u00b7 evidence \u00b7 coverage \u00b7 arithmetic",
            "\u00b7 catalogue \u00b7 freshness",
        ],
        w,
    )
    rows += gap()
    rows += box(
        [
            "ONE repair pass",
            "",
            "(the catalogue repair only \u2014 it never invents evidence,",
            " never changes a number)",
        ],
        w,
    )
    rows += gap()
    rows += box(
        ["the critic \u2014 a DIFFERENT model, never judging its own work"],
        w,
    )
    rows += gap()
    rows += box(
        [
            "the report SHIPS",
            "",
            "low_confidence: true",
            "failed_checks: [ ... ]",
            "the doubt is VISIBLE",
        ],
        w,
    )
    return rows


def diagram_backend() -> list[str]:
    w = MAIN_W
    rows: list[str] = []
    rows += box(
        [
            "browser",
            "",
            "the web app is a pure REST client \u2014 it never talks to the AI service",
        ],
        w,
    )
    rows += gap()
    rows += box(
        [
            "apps/api                                            THE PUBLIC FACE",
            "",
            "  documents   sniff the real type from the BYTES \u00b7 cap 10 MB while",
            "              streaming \u00b7 sha256 \u00b7 write atomically (.part \u2192 fsync",
            "              \u2192 os.replace) \u00b7 a rejected upload leaves NOTHING on disk",
            "",
            "  sessions    a 256-bit token in an httpOnly cookie; the row stores only",
            "              its SHA-256 \u00b7 TWO clocks (idle 30 min \u00b7 ceiling 2 h)",
            "",
            "  jobs        relay to the AI service \u00b7 the SSE relay \u00b7 the janitor",
        ],
        w,
    )
    rows += gap()
    rows += box(
        [
            "apps/ai                                              THE BRAIN",
            "",
            "  /internal/jobs       create the row + push the job id to redis",
            "  /internal/sessions   purge \u00b7 usage \u00b7 is-a-job-running \u00b7 the jobs",
            "  /admin/*             spend \u00b7 latency \u00b7 failures \u00b7 the full run",
        ],
        w,
    )
    rows += gap()
    rows += box(
        [
            "worker  (arq \u00b7 its own container \u00b7 a lease it renews in the back)",
            "",
            "  parse \u2192 chains \u2192 match \u2192 score \u2192 report \u2192 gate",
        ],
        w,
    )
    rows += gap()
    rows += box(
        [
            "postgres   api-owned: sessions \u00b7 documents \u00b7 session_audit",
            "           ai-owned:  jobs \u00b7 job_events \u00b7 tasks \u00b7 task_reports",
            "                     \u00b7 verifications \u00b7 decisions \u00b7 chunks",
            "                     \u00b7 analyses \u00b7 llm_calls \u00b7 skill_catalog",
            "redis      the queue + the progress bus",
            "disk       data/uploads/{session_id}/  \u00b7  data/artifacts/{job_id}/",
        ],
        w,
    )
    return rows


def diagram_clocks() -> list[str]:
    w = 70
    rows: list[str] = []
    rows += box(
        [
            "created_at \u2192 hard_expires_at   (2 h \u2014 the hard ceiling)",
            "",
            "                \u2191 NOTHING moves this",
            "",
            "created_at \u2192 delete_after        (the idle deadline \u2014 30 min)",
            "",
            "                \u2191 your activity slides it (the heartbeat, \u22641/3 min)",
        ],
        w,
    )
    rows += gap()
    rows += box(
        [
            "DELETE  \u00b7  the rows  \u00b7  the files  \u00b7  the whole session folder",
            "",
            "on BOTH sides \u2014 and then exactly ONE PII-free audit row survives:",
            "  sha256(session id) \u00b7 counts \u00b7 tokens \u00b7 cost \u00b7 duration",
            "  no filename \u00b7 no text \u00b7 no session id in the clear",
        ],
        w,
    )
    return rows


def diagram_queue() -> list[str]:
    w = 68
    rows: list[str] = []
    rows += box(
        [
            "queued  \u2192  running  \u2192  done",
            "",
            "pop + claim        the handler returns",
        ],
        w,
    )
    rows += gap()
    rows += box(
        [
            "the worker DIES (the lease expires)",
            "",
            "the sweeper requeues it ONCE, on a fresh arq id",
            "",
            "no budget left \u2192 failed: \"The analysis was interrupted twice.\"",
        ],
        w,
    )
    rows += gap()
    rows += box(
        [
            "the queue message is LOST",
            "",
            "the sweeper requeues it ONCE, on a fresh arq id",
            "",
            "no budget left \u2192 failed:",
            "\"The analysis could not start because the",
            " queue lost the job.\"",
        ],
        w,
    )
    return rows


DIAGRAMS = {
    "data": diagram_data,
    "chain": diagram_chain,
    "pipeline": diagram_pipeline,
    "matcher": diagram_matcher,
    "score": diagram_score,
    "gate": diagram_gate,
    "backend": diagram_backend,
    "clocks": diagram_clocks,
    "queue": diagram_queue,
}


def main() -> int:
    path = Path(sys.argv[1])
    lines = path.read_text(encoding="utf-8").split("\n")
    out: list[str] = []
    pending: str | None = None
    i = 0
    rebuilt = 0
    while i < len(lines):
        line = lines[i]
        marker = line.strip()
        if marker.startswith("<!-- diagram:") and marker.endswith("-->"):
            pending = marker[len("<!-- diagram:") : -3].strip()
            out.append(line)
            i += 1
            continue
        if pending and line.startswith("```"):
            i += 1
            while i < len(lines) and not lines[i].startswith("```"):
                i += 1
            i += 1
            out.append("```")
            out.extend(DIAGRAMS[pending]())
            out.append("```")
            pending = None
            rebuilt += 1
            continue
        out.append(line)
        i += 1
    path.write_text("\n".join(out), encoding="utf-8")
    print(f"rebuilt {rebuilt} diagrams")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
