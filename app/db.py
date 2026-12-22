"""Подключение к SQLite и инициализация базы данных."""

import os
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

DEFAULT_DB_PATH = Path(__file__).resolve().parent.parent / "notes.db"
DATABASE_PATH = os.environ.get("DATABASE_PATH", str(DEFAULT_DB_PATH))

SCHEMA = """
CREATE TABLE IF NOT EXISTS notebooks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS notes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    text TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    notebook_id INTEGER NOT NULL
        REFERENCES notebooks (id) ON DELETE CASCADE
);
"""

DEMO_NOTEBOOKS = ["Личное", "Учёба", "Работа"]

# (заголовок, текст, индекс демо-блокнота)
DEMO_NOTES = [
    ("Список покупок", "Молоко, хлеб, сыр и кофе.", 0),
    ("Идеи для подарков", "Книга, настольная игра, кружка.", 0),
    ("Конспект лекции", "SQLite: связи и каскадное удаление.", 1),
    ("Планы по курсовой", "Прочитать про SQLite, написать README.", 1),
    ("Созвон с командой", "Обсудить сроки релиза в пятницу.", 2),
]


def get_connection() -> sqlite3.Connection:
    """Возвращает соединение с базой данных."""
    conn = sqlite3.connect(DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def _table_columns(conn: sqlite3.Connection, table: str) -> set[str]:
    rows = conn.execute(f"PRAGMA table_info({table})").fetchall()
    return {row["name"] for row in rows}


def init_db() -> None:
    """Создаёт таблицы и заполняет пустую базу демо-записями.

    Если файл базы остался от старой версии (без блокнотов),
    она пересоздаётся заново с демо-данными.
    """
    conn = get_connection()
    with conn:
        columns = _table_columns(conn, "notes")
        if columns and "notebook_id" not in columns:
            conn.execute("DROP TABLE notes")
            conn.execute("DROP TABLE IF EXISTS notebooks")
        conn.executescript(SCHEMA)
        count = conn.execute("SELECT COUNT(*) FROM notebooks").fetchone()[0]
        if count == 0:
            _seed_demo_data(conn)
    conn.close()


def _seed_demo_data(conn: sqlite3.Connection) -> None:
    now = datetime.now()
    for name in DEMO_NOTEBOOKS:
        conn.execute("INSERT INTO notebooks (name) VALUES (?)", (name,))
    notebook_ids = [
        row["id"]
        for row in conn.execute(
            "SELECT id FROM notebooks ORDER BY id"
        ).fetchall()
    ]
    rows = [
        (
            title,
            text,
            (now - timedelta(days=day)).strftime("%Y-%m-%d %H:%M:%S"),
            notebook_ids[notebook_index],
        )
        for day, (title, text, notebook_index) in enumerate(DEMO_NOTES)
    ]
    conn.executemany(
        "INSERT INTO notes (title, text, created_at, notebook_id) "
        "VALUES (?, ?, ?, ?)",
        rows,
    )
