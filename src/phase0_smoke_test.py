from __future__ import annotations

from pathlib import Path
import json
import duckdb

# --- USER PATHS (edit only if you relocate folders) ---
RAW_REPO = Path(r"D:\Leisure_Projects\Football_Project\StatsBomb_Data_Raw\open-data")
DB_PATH = Path(r"D:\Leisure_Projects\Football_Project\football_analytics\data\duckdb\football.duckdb")


def main() -> None:
    # 1) Verify raw repo exists
    if not RAW_REPO.exists():
        raise FileNotFoundError(f"Raw repo path not found: {RAW_REPO}")

    # 2) Locate competitions.json (exists in StatsBomb open-data)
    competitions_path = RAW_REPO / "data" / "competitions.json"
    if not competitions_path.exists():
        raise FileNotFoundError(f"competitions.json not found at: {competitions_path}")

    # 3) Load a small sample to prove JSON read works
    competitions = json.loads(competitions_path.read_text(encoding="utf-8"))
    if not isinstance(competitions, list) or len(competitions) == 0:
        raise RuntimeError("competitions.json parsed but looks empty or unexpected format.")

    print(f"Loaded competitions: {len(competitions)}")
    print("First row keys:", sorted(list(competitions[0].keys())))

    # 4) Create DuckDB database file and do a trivial query
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(DB_PATH))

    # DuckDB smoke test
    result = con.execute("SELECT 42 AS answer").fetchall()
    print("DuckDB query result:", result)

    # 5) Register competitions as an in-memory table (quick proof)
    # For phase 0, we’ll just create a very small table from Python values.
    con.execute("DROP TABLE IF EXISTS competitions_sample")
    con.execute("""
        CREATE TABLE competitions_sample AS
        SELECT * FROM (
            VALUES (?, ?, ?)
        ) AS t(competition_id, season_id, competition_name)
    """, [competitions[0].get("competition_id"),
          competitions[0].get("season_id"),
          competitions[0].get("competition_name")])

    row = con.execute("SELECT * FROM competitions_sample").fetchall()
    print("Inserted sample row:", row)

    con.close()
    print(f"OK: Created/updated DuckDB at: {DB_PATH}")


if __name__ == "__main__":
    main()
