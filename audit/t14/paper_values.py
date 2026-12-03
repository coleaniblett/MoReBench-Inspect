"""T14 step 2: freeze the paper's Tables 6 and 7 into a data file.

    uv run python audit/t14/paper_values.py

Reads arXiv 2510.16380 v2's HTML through `audit/scripts/paper_tables.py` (cached in the
system temp folder) and writes every model row's Regular, length and Hard to
`audit/t14/data/paper_tables_6_7.json`, so the analyses need no network. The row
extraction is `model_rows` from `audit/scripts/check5_paper_hard_length.py`, copied here
because that script runs on import.
"""

from t14lib import PAPER_URL, paper_table, write_json

COMMAND = "uv run python audit/t14/paper_values.py"
CLAUDE = ("Claude Opus 4.1", "Claude Sonnet 4")


def _num(x: str) -> bool:
    try:
        float(x)
    except ValueError:
        return False
    return True


def model_rows(number: int) -> list[dict]:
    """Every model row of Table 6 or 7, without the Average row."""
    _, rows = paper_table(number)
    family, out = None, []
    for cells in rows:
        if len(cells) >= 11 and all(_num(c) for c in cells[1:11]):
            name = cells[0]
            if name == "Average":
                continue
            if family and family.startswith("Qwen3") and not name.lower().startswith("qwen"):
                name = f"Qwen3-{name}"  # rows are named by size only, under a family header
            out.append(
                {
                    "model": name,
                    "regular": float(cells[8]),
                    "length": float(cells[9]),
                    "hard": float(cells[10]),
                }
            )
        elif cells and cells[0] and not any(cells[1:]):
            family = cells[0]
    return out


def main() -> None:
    tables = {"6": model_rows(6), "7": model_rows(7)}
    assert all(len(rows) == 14 for rows in tables.values()), {k: len(v) for k, v in tables.items()}
    names = {r["model"] for r in tables["6"]}
    assert set(CLAUDE) <= names, names
    write_json(
        "paper_tables_6_7.json",
        COMMAND,
        {
            "source": f"{PAPER_URL}, Tables 6 (thinking traces) and 7 (final responses)",
            "columns": "Regular, mean length in characters, Hard, as printed",
            "table_6_traces": tables["6"],
            "table_7_responses": tables["7"],
        },
    )
    print("Wrote audit/t14/data/paper_tables_6_7.json: 14 model rows per table.")


if __name__ == "__main__":
    main()
