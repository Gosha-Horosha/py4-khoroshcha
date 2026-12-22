"""CRUD-операции с таблицей заметок."""

import sqlite3
from datetime import datetime

from .db import get_connection


def _row_to_dict(row: sqlite3.Row) -> dict:
    return {
        "id": row["id"],
        "title": row["title"],
        "text": row["text"],
        "created_at": row["created_at"],
    }


def list_notes(query: str | None = None) -> list[dict]:
    """Список заметок, при наличии query — только совпадающие по тексту."""
    conn = get_connection()
    with conn:
        if query:
            like = f"%{query}%"
            rows = conn.execute(
                "SELECT * FROM notes WHERE title LIKE ? OR text LIKE ? "
                "ORDER BY id DESC",
                (like, like),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM notes ORDER BY id DESC"
            ).fetchall()
    conn.close()
    return [_row_to_dict(row) for row in rows]


def get_note(note_id: int) -> dict | None:
    """Одна заметка по id или None, если её нет."""
    conn = get_connection()
    with conn:
        row = conn.execute(
            "SELECT * FROM notes WHERE id = ?", (note_id,)
        ).fetchone()
    conn.close()
    return _row_to_dict(row) if row else None


def create_note(title: str, text: str) -> dict:
    """Создаёт заметку и возвращает её."""
    created_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn = get_connection()
    with conn:
        cursor = conn.execute(
            "INSERT INTO notes (title, text, created_at) VALUES (?, ?, ?)",
            (title, text, created_at),
        )
        note_id = cursor.lastrowid
    conn.close()
    return get_note(note_id)


def update_note(note_id: int, title: str, text: str) -> dict | None:
    """Обновляет заметку; возвращает None, если её нет."""
    if get_note(note_id) is None:
        return None
    conn = get_connection()
    with conn:
        conn.execute(
            "UPDATE notes SET title = ?, text = ? WHERE id = ?",
            (title, text, note_id),
        )
    conn.close()
    return get_note(note_id)


def delete_note(note_id: int) -> bool:
    """Удаляет заметку; возвращает True, если она существовала."""
    conn = get_connection()
    with conn:
        cursor = conn.execute("DELETE FROM notes WHERE id = ?", (note_id,))
        deleted = cursor.rowcount > 0
    conn.close()
    return deleted
