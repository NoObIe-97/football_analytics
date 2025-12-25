from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional

import duckdb
import pandas as pd

from src.sb.adapter import RepoAdapter


@dataclass(frozen=True)
class IndexConfig:
    raw_repo_root: Path
    duckdb_path: Path
    out_parquet_path: Path
    competition_id: int
    season_id: int


def _safe_get(d: dict[str, Any], *keys: str) -> Any:
    cur: Any = d
    for k in keys:
        if not isinstance(cur, dict) or k not in cur:
            return None
        cur = cur[k]
    return cur


def build_index(cfg: IndexConfig) -> pd.DataFrame:
    repo = RepoAdapter(cfg.raw_repo_root)

    matches = repo.list_matches(cfg.competition_id, cfg.season_id)

    rows: list[dict[str, Any]] = []
    for m in matches:
        match_id = m.get("match_id")
        if match_id is None:
            continue

        events_p = repo.events_path(match_id)
        lineups_p = repo.lineups_path(match_id)
        ts_p = repo.three_sixty_path(match_id)

        # Strict requirements for Phase-1:
        # events + lineups must exist; three-sixty is optional
        if not events_p.exists():
            # keep a row but mark missing; up to you. For now, we skip.
            continue
        if not lineups_p.exists():
            continue

        row = {
            "competition_id": cfg.competition_id,
            "season_id": cfg.season_id,
            "match_id": match_id,
            "match_date": m.get("match_date"),
            "kick_off": m.get("kick_off"),
            "home_team_id": _safe_get(m, "home_team", "home_team_id"),
            "home_team_name": _safe_get(m, "home_team", "home_team_name"),
            "away_team_id": _safe_get(m, "away_team", "away_team_id"),
            "away_team_name": _safe_get(m, "away_team", "away_team_name"),
            "home_score": m.get("home_score"),
            "away_score": m.get("away_score"),
            "events_path": str(events_p),
            "lineups_path": str(lineups_p),
            "three_sixty_path": str(ts_p) if ts_p else None,
            "has_three_sixty": bool(ts_p),
        }
        rows.append(row)

    df = pd.DataFrame(rows)
    return df


def persist_to_duckdb(df: pd.DataFrame, duckdb_path: Path) -> None:
    duckdb_path.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(duckdb_path))

    con.execute(
        """
        CREATE TABLE IF NOT EXISTS match_index (
            competition_id INTEGER,
            season_id INTEGER,
            match_id BIGINT,
            match_date VARCHAR,
            kick_off VARCHAR,
            home_team_id BIGINT,
            home_team_name VARCHAR,
            away_team_id BIGINT,
            away_team_name VARCHAR,
            home_score INTEGER,
            away_score INTEGER,
            events_path VARCHAR,
            lineups_path VARCHAR,
            three_sixty_path VARCHAR,
            has_three_sixty BOOLEAN
        );
        """
    )

    # Replace only this competition-season slice to keep iteration clean
    con.execute(
        "DELETE FROM match_index WHERE competition_id = ? AND season_id = ?",
        [int(df["competition_id"].iloc[0]), int(df["season_id"].iloc[0])] if len(df) else [None, None],
    )

    if len(df):
        con.register("df_match_index", df)
        con.execute("INSERT INTO match_index SELECT * FROM df_match_index")
        con.unregister("df_match_index")

    # Helpful indexes for later phases (DuckDB supports indexes; optional)
    con.execute("CREATE INDEX IF NOT EXISTS idx_match_index_match_id ON match_index(match_id)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_match_index_season ON match_index(competition_id, season_id)")

    con.close()


def persist_to_parquet(df: pd.DataFrame, parquet_path: Path) -> None:
    parquet_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(parquet_path, index=False)


def main() -> None:
    cfg = IndexConfig(
        raw_repo_root=Path(r"D:\Leisure_Projects\Football_Project\StatsBomb_Data_Raw\open-data"),
        duckdb_path=Path(r"D:\Leisure_Projects\Football_Project\football_analytics\data\duckdb\football.duckdb"),
        out_parquet_path=Path(r"D:\Leisure_Projects\Football_Project\football_analytics\data\bronze\match_index_9_281.parquet"),
        competition_id=9,
        season_id=281,
    )

    df = build_index(cfg)
    if df.empty:
        raise RuntimeError(
            f"No index rows produced. Check that matches exist for competition={cfg.competition_id}, season={cfg.season_id}."
        )

    persist_to_duckdb(df, cfg.duckdb_path)
    persist_to_parquet(df, cfg.out_parquet_path)

    print(f"Built match index rows: {len(df)}")
    print(f"DuckDB updated: {cfg.duckdb_path}")
    print(f"Parquet written: {cfg.out_parquet_path}")

    # Quick verification query
    import duckdb as _duckdb

    con = _duckdb.connect(str(cfg.duckdb_path))
    n = con.execute(
        "SELECT COUNT(*) FROM match_index WHERE competition_id=? AND season_id=?",
        [cfg.competition_id, cfg.season_id],
    ).fetchone()[0]
    con.close()
    print(f"Verified rows in DuckDB for 9/281: {n}")


if __name__ == "__main__":
    main()
