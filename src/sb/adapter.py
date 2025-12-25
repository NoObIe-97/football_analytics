from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional


@dataclass(frozen=True)
class RepoPaths:
    raw_root: Path  # ...\open-data
    data_root: Path  # ...\open-data\data

    @staticmethod
    def from_raw_root(raw_root: Path) -> "RepoPaths":
        raw_root = raw_root.resolve()
        data_root = (raw_root / "data").resolve()
        return RepoPaths(raw_root=raw_root, data_root=data_root)


class RepoAdapter:
    """
    Phase-1 adapter:
    - Resolve canonical file paths in the StatsBomb open-data repo
    - Load JSON deterministically
    - No metric logic, no transformations
    """

    def __init__(self, raw_root: Path):
        self.paths = RepoPaths.from_raw_root(raw_root)
        self._validate_layout()

    def _validate_layout(self) -> None:
        # Fail fast if expected structure isn't present.
        required = [
            self.paths.data_root / "competitions.json",
            self.paths.data_root / "matches",
            self.paths.data_root / "events",
            self.paths.data_root / "lineups",
            self.paths.data_root / "three-sixty",
        ]
        missing = [p for p in required if not p.exists()]
        if missing:
            msg = "StatsBomb open-data layout validation failed. Missing:\n" + "\n".join(
                f" - {p}" for p in missing
            )
            raise FileNotFoundError(msg)

    # ---------- Path resolvers ----------

    def competitions_path(self) -> Path:
        return self.paths.data_root / "competitions.json"

    def matches_path(self, competition_id: int, season_id: int) -> Path:
        return self.paths.data_root / "matches" / str(competition_id) / f"{season_id}.json"

    def events_path(self, match_id: int) -> Path:
        return self.paths.data_root / "events" / f"{match_id}.json"

    def lineups_path(self, match_id: int) -> Path:
        return self.paths.data_root / "lineups" / f"{match_id}.json"

    def three_sixty_path(self, match_id: int) -> Optional[Path]:
        p = self.paths.data_root / "three-sixty" / f"{match_id}.json"
        return p if p.exists() else None

    # ---------- JSON loaders ----------

    def load_json(self, path: Path) -> Any:
        if not path.exists():
            raise FileNotFoundError(f"JSON file not found: {path}")
        return json.loads(path.read_text(encoding="utf-8"))

    def list_competitions(self) -> list[dict[str, Any]]:
        data = self.load_json(self.competitions_path())
        if not isinstance(data, list):
            raise TypeError("competitions.json: expected a list at root.")
        return data

    def list_matches(self, competition_id: int, season_id: int) -> list[dict[str, Any]]:
        path = self.matches_path(competition_id, season_id)
        data = self.load_json(path)
        if not isinstance(data, list):
            raise TypeError(f"matches file: expected a list at root: {path}")
        return data
