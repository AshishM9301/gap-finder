#!/usr/bin/env python3
"""Run the golden gate without pytest: `python scripts/eval_runner.py [--json]`.

The gate lives in `apps/ai/tests/golden/golden_gate.py` because it is part of the ai service's
suite. This runner is the convenience around it: one command, one exit code, the same numbers
pytest prints. It is **offline** and needs **no API key** — it replays committed fixtures through
the deterministic code and reads the committed catalogue.

Where it runs:
  * from the repo root, with the project's virtualenv: `python scripts/eval_runner.py`;
  * inside the ai image, if you pass `--in-image`: it resolves `/app/tests/golden` instead.

Exit code 0 means every metric is at or above the baseline in `baseline.json`;
1 means a metric dropped (or the dataset shrank) — the same rule the CI gate applies.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
AI_ROOT = REPO_ROOT / "apps" / "ai"
GATE_RELATIVE = Path("tests") / "golden" / "golden_gate.py"


def _gate_path(in_image: bool) -> Path:
    if in_image:
        return Path("/app") / GATE_RELATIVE
    return AI_ROOT / GATE_RELATIVE


def _load_gate(path: Path):
    if not path.exists():
        raise SystemExit(f"the golden gate is not at {path}")
    # The gate is a test module, not an installed package: load it by path, under its own name, so
    # pytest and this runner see the same module. `parents[2]` is the ai root (`apps/ai`, or `/app`).
    sys.path.insert(0, str(path.parents[2]))
    spec = importlib.util.spec_from_file_location("golden_gate", path)
    if spec is None or spec.loader is None:
        raise SystemExit(f"cannot load the golden gate from {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules["golden_gate"] = module
    spec.loader.exec_module(module)
    return module


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the gap-finder golden gate offline.")
    parser.add_argument(
        "--json",
        action="store_true",
        help="print the metrics as JSON instead of the human report",
    )
    parser.add_argument(
        "--in-image",
        action="store_true",
        help="resolve the gate at /app/tests/golden (inside the ai container)",
    )
    args = parser.parse_args(argv)

    gate = _load_gate(_gate_path(args.in_image))
    run = gate.run_gate()

    if args.json:
        print(
            json.dumps(
                {
                    "pairs": len(run.pairs),
                    "metrics": run.metrics,
                    "baseline": run.baseline.get("metrics"),
                    "regressions": run.regressions,
                },
                indent=2,
            )
        )
    else:
        print("\n".join(run.lines()))

    return 0 if run.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
