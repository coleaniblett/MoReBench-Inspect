"""T17: run one of the audit's scripts at the port's defaults, on all 500 public scenarios.

    uv run python audit/t17/run.py <script> [--scope all | subset] [the script's arguments]

T17 reuses T14's code in `audit/t14/` unchanged in what it computes: this sets
`AUDIT_RUN=t17` (and `AUDIT_SCOPE`, `all` unless `--scope subset` keeps T14's 100
scenarios) and then runs `audit/t14/<script>.py`, or `audit/t17/<script>.py` for T17's own
scripts, as if it were called directly. `inspect eval`, started by `run_arms`, inherits
both variables, so the arms' tasks read T17's inputs and run on T17's scenarios.

    uv run python audit/t17/run.py run_arms smoke --arms baseline
    uv run python audit/t17/run.py build_inputs --stage smoke
    uv run python audit/t17/run.py run_arms full answers --max-connections 60
    uv run python audit/t17/run.py review_runs --stage full --batch answers
    uv run --with matplotlib==3.11.2 python audit/t17/run.py report --scope subset
"""

import os
import runpy
import sys
from pathlib import Path

T17 = Path(__file__).resolve().parent
T14 = T17.parent / "t14"


def main() -> None:
    args = sys.argv[1:]
    if not args or args[0].startswith("-"):
        sys.exit(__doc__)
    script = args.pop(0)
    scope = "all"
    if "--scope" in args:
        i = args.index("--scope")
        scope = args[i + 1]
        del args[i : i + 2]
    path = next((d / f"{script}.py" for d in (T17, T14) if (d / f"{script}.py").exists()), None)
    if path is None:
        sys.exit(f"no script {script!r} in audit/t17/ or audit/t14/")
    os.environ["AUDIT_RUN"] = "t17"
    os.environ["AUDIT_SCOPE"] = scope
    sys.path[:0] = [str(T14), str(T17)]
    sys.argv = [str(path), *args]
    runpy.run_path(str(path), run_name="__main__")


if __name__ == "__main__":
    main()
