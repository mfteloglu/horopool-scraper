from __future__ import annotations

import sqlite3
from dataclasses import dataclass

from .models import Watch


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS seen_watches (
    watch_key TEXT PRIMARY KEY,
    listing_no INTEGER,
    url TEXT NOT NULL,
    title TEXT,
    price_usd REAL,
    first_seen_at TEXT NOT NULL,
    last_seen_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS snapshots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_at TEXT NOT NULL,
    total_count INTEGER NOT NULL,
    new_count INTEGER NOT NULL
);
"""


@dataclass(slots=True)
class WatchStore:
    db_path: str

    def __post_init__(self) -> None:
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.executescript(SCHEMA_SQL)
            conn.commit()

    def mark_seen(self, watches: list[Watch], seen_at: str) -> list[Watch]:
        if not watches:
            self._insert_snapshot(seen_at, total_count=0, new_count=0)
            return []

        keys = [watch.watch_key for watch in watches]

        with self._connect() as conn:
            existing = self._load_existing_keys(conn, keys)

            new_watches: list[Watch] = []
            for watch in watches:
                if watch.watch_key not in existing:
                    new_watches.append(watch)
                    conn.execute(
                        """
                        INSERT INTO seen_watches (
                            watch_key,
                            listing_no,
                            url,
                            title,
                            price_usd,
                            first_seen_at,
                            last_seen_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            watch.watch_key,
                            watch.listing_no,
                            watch.url,
                            watch.title,
                            watch.price_usd,
                            seen_at,
                            seen_at,
                        ),
                    )
                else:
                    conn.execute(
                        """
                        UPDATE seen_watches
                        SET url = ?,
                            title = ?,
                            price_usd = ?,
                            listing_no = ?,
                            last_seen_at = ?
                        WHERE watch_key = ?
                        """,
                        (
                            watch.url,
                            watch.title,
                            watch.price_usd,
                            watch.listing_no,
                            seen_at,
                            watch.watch_key,
                        ),
                    )

            conn.commit()

        self._insert_snapshot(seen_at, total_count=len(watches), new_count=len(new_watches))
        return new_watches

    def _load_existing_keys(self, conn: sqlite3.Connection, keys: list[str]) -> set[str]:
        existing: set[str] = set()
        chunk_size = 800
        for i in range(0, len(keys), chunk_size):
            chunk = keys[i : i + chunk_size]
            placeholders = ",".join("?" for _ in chunk)
            rows = conn.execute(
                f"SELECT watch_key FROM seen_watches WHERE watch_key IN ({placeholders})",
                chunk,
            ).fetchall()
            existing.update(row["watch_key"] for row in rows)
        return existing

    def _insert_snapshot(self, run_at: str, total_count: int, new_count: int) -> None:
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO snapshots (run_at, total_count, new_count) VALUES (?, ?, ?)",
                (run_at, total_count, new_count),
            )
            conn.commit()
