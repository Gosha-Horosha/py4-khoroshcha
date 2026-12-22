"""Подключение к SQLite и инициализация базы данных."""

import os
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

DEFAULT_DB_PATH = Path(__file__).resolve().parent.parent / "notes.db"
DATABASE_PATH = os.environ.get("DATABASE_PATH", str(DEFAULT_DB_PATH))

SCHEMA = """
CREATE TABLE IF NOT EXISTS notes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    text TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);
"""

DEMO_NOTES = [
    ("Список покупок", "Молоко, хлеб, сыр и кофе."),
    ("Идеи для проекта", "Сервис заметок на FastAPI, Jinja2 и SQLite."),
    ("Планы на неделю", "Прочитать про SQLite, написать README, сдать работу."),
]


def get_connection() -> sqlite3.Connection:
    """Возвращает соединение с базой данных."""
    conn = sqlite3.connect(DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    """Создаёт таблицу и заполняет пустую базу демо-записями."""
    conn = get_connection()
    with conn:
        conn.executescript(SCHEMA)
        count = conn.execute("SELECT COUNT(*) FROM notes").fetchone()[0]
        if count == 0:
            now = datetime.now()
            rows = [
                (
                    title,
                    text,
                    (now - timedelta(days=day)).strftime("%Y-%m-%d %H:%M:%S"),
                )
                for day, (title, text) in enumerate(DEMO_NOTES)
            ]
            conn.executemany(
                "INSERT INTO notes (title, text, created_at) VALUES (?, ?, ?)",
                rows,
            )
    conn.close()
