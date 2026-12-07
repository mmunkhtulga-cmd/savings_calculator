"""Where saved goals live.

SqliteStore  - one SQLite file on the server, keyed by a hash of the user's Google email.
GuestStore   - same interface, kept in the browser session only (used when Google login
               is not set up on the server).

Swap SqliteStore for a hosted database (e.g. Supabase) later without touching the app:
the app only calls list / add / set_balance / delete / delete_all.
"""
from __future__ import annotations

import hashlib
import os
import sqlite3
from datetime import date
from pathlib import Path

import streamlit as st

DB_PATH = Path(os.environ.get("STEADY_DB", Path(__file__).parent / "user_data" / "steady.db"))
MAX_GOALS = 20

COLUMNS = ("id", "name", "goal_type", "target", "goal_input", "adj", "start", "monthly", "years",
           "money", "product_key", "product_name", "created_at", "balance", "updated_at")


def user_key(email: str) -> str:
    """Store a hash, not the email address itself."""
    return hashlib.sha256(email.strip().lower().encode()).hexdigest()


class SqliteStore:
    persistent = True

    def __init__(self, user: str):
        self.user = user
        DB_PATH.parent.mkdir(parents=True, exist_ok=True)
        with self._conn() as c:
            c.execute(
                """CREATE TABLE IF NOT EXISTS goals (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, user TEXT NOT NULL, name TEXT, goal_type TEXT,
                    target REAL, goal_input REAL, adj INTEGER, start REAL, monthly REAL, years REAL, money TEXT,
                    product_key TEXT, product_name TEXT, created_at TEXT, balance REAL, updated_at TEXT)"""
            )
            c.execute("CREATE INDEX IF NOT EXISTS goals_user ON goals(user)")

    def _conn(self):
        return sqlite3.connect(DB_PATH)

    def list(self) -> list[dict]:
        with self._conn() as c:
            rows = c.execute(f"SELECT {','.join(COLUMNS)} FROM goals WHERE user=? ORDER BY id DESC", (self.user,)).fetchall()
        return [dict(zip(COLUMNS, r)) for r in rows]

    def add(self, g: dict) -> int:
        if len(self.list()) >= MAX_GOALS:
            raise ValueError(f"You can keep up to {MAX_GOALS} goals. Delete one to add another.")
        today = date.today().isoformat()
        cols = [c for c in COLUMNS if c not in ("id", "created_at", "updated_at")]
        vals = [g[c] for c in cols] + [today, today]
        with self._conn() as c:
            cur = c.execute(
                f"INSERT INTO goals (user,{','.join(cols)},created_at,updated_at) VALUES (?,{','.join('?' * (len(cols) + 2))})",
                [self.user] + vals,
            )
            return cur.lastrowid

    def set_balance(self, goal_id: int, balance: float):
        with self._conn() as c:
            c.execute("UPDATE goals SET balance=?, updated_at=? WHERE id=? AND user=?",
                      (float(balance), date.today().isoformat(), goal_id, self.user))

    def delete(self, goal_id: int):
        with self._conn() as c:
            c.execute("DELETE FROM goals WHERE id=? AND user=?", (goal_id, self.user))

    def delete_all(self):
        with self._conn() as c:
            c.execute("DELETE FROM goals WHERE user=?", (self.user,))


class GuestStore:
    persistent = False

    def __init__(self):
        st.session_state.setdefault("guest_goals", [])
        st.session_state.setdefault("guest_next_id", 1)

    def list(self) -> list[dict]:
        return sorted(st.session_state.guest_goals, key=lambda g: -g["id"])

    def add(self, g: dict) -> int:
        if len(st.session_state.guest_goals) >= MAX_GOALS:
            raise ValueError(f"You can keep up to {MAX_GOALS} goals. Delete one to add another.")
        today = date.today().isoformat()
        row = dict(g, id=st.session_state.guest_next_id, created_at=today, updated_at=today)
        st.session_state.guest_next_id += 1
        st.session_state.guest_goals.append(row)
        return row["id"]

    def set_balance(self, goal_id: int, balance: float):
        for g in st.session_state.guest_goals:
            if g["id"] == goal_id:
                g["balance"], g["updated_at"] = float(balance), date.today().isoformat()

    def delete(self, goal_id: int):
        st.session_state.guest_goals = [g for g in st.session_state.guest_goals if g["id"] != goal_id]

    def delete_all(self):
        st.session_state.guest_goals = []
