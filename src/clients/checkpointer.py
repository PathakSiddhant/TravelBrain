"""
Local SQLite checkpointer used by LangGraph to persist conversation threads.

The database is a single file next to the app (see DATABASE_PATH in
settings), so a trip can be reopened and extended with follow-up questions
without any database server or cloud service.
"""

import sqlite3
from functools import lru_cache

from langgraph.checkpoint.sqlite import SqliteSaver

from src.config.settings import DATABASE_PATH


@lru_cache(maxsize=1)
def get_connection() -> sqlite3.Connection:
    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)

    # FastAPI serves requests from worker threads; SqliteSaver guards the
    # connection with its own lock, so sharing one connection is safe.
    connection = sqlite3.connect(DATABASE_PATH, check_same_thread=False)

    # WAL lets a reader (the app) and a writer (a checkpoint save) overlap.
    connection.execute("PRAGMA journal_mode=WAL")

    return connection


@lru_cache(maxsize=1)
def get_checkpointer() -> SqliteSaver:
    checkpointer = SqliteSaver(get_connection())
    checkpointer.setup()

    return checkpointer
