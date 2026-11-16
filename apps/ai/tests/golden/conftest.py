"""Print the golden gate's numbers even under `pytest -q`.

A passing test's captured stdout is swallowed by pytest, and the gate is a **measurement**: the
numbers have to reach the CI log. The terminal summary is printed by the terminal reporter, which
is not captured, so the gate's test stores its lines on the pytest config and this hook writes them.
"""

from __future__ import annotations

import sys
from typing import Any


def pytest_terminal_summary(terminalreporter: Any, exitstatus: int, config: Any) -> None:
    module = sys.modules.get("golden_gate")
    if module is None:
        return
    lines = module.stored_lines(config)
    if not lines:
        return
    terminalreporter.write_sep("-", "golden gate")
    for line in lines:
        terminalreporter.write_line(line)
