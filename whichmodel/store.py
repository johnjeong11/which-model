"""이용 기록을 SQLite에 저장하고 통계를 낸다.

이 모듈은 Streamlit을 import하지 않는다. 기록 파일은 저장소에 올리지 않는다(.gitignore).
"""
from __future__ import annotations

import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional

DEFAULT_PATH = Path(__file__).resolve().parent.parent / "var" / "whichmodel.db"
NICKNAME_MAX = 20

SCHEMA = """
CREATE TABLE IF NOT EXISTS visits (
    session_id TEXT PRIMARY KEY,          -- 브라우저 세션마다 하나. 같은 세션은 한 번만 센다
    visited_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS users (
    nickname TEXT PRIMARY KEY,
    first_seen TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS rounds (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nickname TEXT NOT NULL,
    domain TEXT NOT NULL,
    started_at TEXT NOT NULL,
    finished_at TEXT,                     -- 끝내지 않은 회차는 비어 있다
    score INTEGER,
    max_score INTEGER
);
CREATE TABLE IF NOT EXISTS answers (
    round_id INTEGER NOT NULL REFERENCES rounds(id),
    position INTEGER NOT NULL,
    scenario_id TEXT NOT NULL,
    type TEXT NOT NULL,
    picks TEXT NOT NULL,                  -- 고른 길(JSON)
    points INTEGER NOT NULL,
    max_points INTEGER NOT NULL,
    habits TEXT NOT NULL,                 -- 버릇 표시(JSON)
    answered_at TEXT NOT NULL,
    PRIMARY KEY (round_id, position)
);
CREATE INDEX IF NOT EXISTS answers_by_scenario ON answers(scenario_id);
CREATE INDEX IF NOT EXISTS rounds_by_nickname ON rounds(nickname);
"""


def clean_nickname(text: str) -> str:
    """별명의 앞뒤 공백을 떼고 길이를 줄인다. 빈 문자열이면 쓸 수 없는 별명이다."""
    return " ".join(text.split())[:NICKNAME_MAX]


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


class Store:
    def __init__(self, path: Optional[Path] = None):
        self.path = Path(path or os.environ.get("WHICHMODEL_DB") or DEFAULT_PATH)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as db:
            db.executescript(SCHEMA)

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        db = sqlite3.connect(str(self.path), timeout=10)
        db.row_factory = sqlite3.Row
        try:
            with db:
                yield db
        finally:
            db.close()

    # ── 적기 ────────────────────────────────────────────────

    def record_visit(self, session_id: str) -> bool:
        """방문을 한 번 적는다. 같은 세션을 다시 적으면 세지 않고 False를 돌려준다."""
        with self._connect() as db:
            cursor = db.execute(
                "INSERT OR IGNORE INTO visits (session_id, visited_at) VALUES (?, ?)", (session_id, _now())
            )
            return cursor.rowcount == 1

    def remember_user(self, nickname: str) -> None:
        with self._connect() as db:
            db.execute("INSERT OR IGNORE INTO users (nickname, first_seen) VALUES (?, ?)", (nickname, _now()))

    def start_round(self, nickname: str, domain: str) -> int:
        self.remember_user(nickname)
        with self._connect() as db:
            cursor = db.execute(
                "INSERT INTO rounds (nickname, domain, started_at) VALUES (?, ?, ?)", (nickname, domain, _now())
            )
            return int(cursor.lastrowid)

    def save_answer(
        self,
        round_id: int,
        position: int,
        scenario_id: str,
        type: str,
        picks: List[Dict[str, str]],
        points: int,
        max_points: int,
        habits: List[str],
    ) -> None:
        """한 문제의 답을 적는다. 같은 자리를 다시 적으면 덮어쓴다."""
        with self._connect() as db:
            db.execute(
                "INSERT OR REPLACE INTO answers VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    round_id,
                    position,
                    scenario_id,
                    type,
                    json.dumps(picks, ensure_ascii=False),
                    points,
                    max_points,
                    json.dumps(habits),
                    _now(),
                ),
            )

    def finish_round(self, round_id: int) -> Dict[str, int]:
        """회차를 끝내고 총점을 적는다."""
        with self._connect() as db:
            row = db.execute(
                "SELECT COALESCE(SUM(points), 0) AS score, COALESCE(SUM(max_points), 0) AS max_score "
                "FROM answers WHERE round_id = ?",
                (round_id,),
            ).fetchone()
            db.execute(
                "UPDATE rounds SET finished_at = ?, score = ?, max_score = ? WHERE id = ?",
                (_now(), row["score"], row["max_score"], round_id),
            )
            return {"score": row["score"], "max_score": row["max_score"]}

    # ── 한 사람의 기록 ──────────────────────────────────────

    def finished_rounds(self, nickname: str) -> List[Dict[str, Any]]:
        """끝낸 회차를 끝낸 순서대로."""
        with self._connect() as db:
            rows = db.execute(
                "SELECT id, domain, finished_at, score, max_score FROM rounds "
                "WHERE nickname = ? AND finished_at IS NOT NULL ORDER BY finished_at, id",
                (nickname,),
            ).fetchall()
            return [dict(row) for row in rows]

    def play_counts(self, nickname: str) -> Dict[str, int]:
        """이 별명으로 문제마다 몇 번 풀었는지. 덜 푼 문제를 먼저 내는 데 쓴다."""
        with self._connect() as db:
            rows = db.execute(
                "SELECT a.scenario_id, COUNT(*) AS n FROM answers a JOIN rounds r ON r.id = a.round_id "
                "WHERE r.nickname = ? GROUP BY a.scenario_id",
                (nickname,),
            ).fetchall()
            return {row["scenario_id"]: row["n"] for row in rows}

    # ── 통계 ────────────────────────────────────────────────

    def totals(self) -> Dict[str, int]:
        with self._connect() as db:
            return {
                "visits": db.execute("SELECT COUNT(*) FROM visits").fetchone()[0],
                "users": db.execute("SELECT COUNT(*) FROM users").fetchone()[0],
                "rounds_started": db.execute("SELECT COUNT(*) FROM rounds").fetchone()[0],
                "rounds_finished": db.execute(
                    "SELECT COUNT(*) FROM rounds WHERE finished_at IS NOT NULL"
                ).fetchone()[0],
            }

    def daily(self) -> List[Dict[str, Any]]:
        """날짜별 방문 수, 그날 연습한 이용자 수, 끝낸 회차 수. 날짜는 이 컴퓨터의 시간대 기준이다."""
        days: Dict[str, Dict[str, Any]] = {}

        def day(date: str) -> Dict[str, Any]:
            return days.setdefault(date, {"date": date, "visits": 0, "users": 0, "rounds_finished": 0})

        with self._connect() as db:
            for row in db.execute(
                "SELECT date(visited_at, 'localtime') AS d, COUNT(*) AS n FROM visits GROUP BY d"
            ):
                day(row["d"])["visits"] = row["n"]
            for row in db.execute(
                "SELECT date(started_at, 'localtime') AS d, COUNT(DISTINCT nickname) AS n FROM rounds GROUP BY d"
            ):
                day(row["d"])["users"] = row["n"]
            for row in db.execute(
                "SELECT date(finished_at, 'localtime') AS d, COUNT(*) AS n FROM rounds "
                "WHERE finished_at IS NOT NULL GROUP BY d"
            ):
                day(row["d"])["rounds_finished"] = row["n"]
        return [days[date] for date in sorted(days)]

    def scenario_stats(self) -> List[Dict[str, Any]]:
        """문제별로 푼 횟수, 평균 점수, 만점을 못 받은 비율. 평균이 낮은 문제부터."""
        with self._connect() as db:
            rows = db.execute(
                "SELECT scenario_id, COUNT(*) AS plays, AVG(points) AS average, "
                "AVG(max_points) AS max_points, "
                "AVG(CASE WHEN points < max_points THEN 1.0 ELSE 0.0 END) AS missed "
                "FROM answers GROUP BY scenario_id ORDER BY AVG(1.0 * points / max_points), scenario_id"
            ).fetchall()
            return [dict(row) for row in rows]
