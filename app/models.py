"""CRUD-операции с таблицами блокнотов и заметок."""

import sqlite3
from datetime import datetime

from .db import get_connection


def _note_to_dict(row: sqlite3.Row) -> dict:
    return {
        "id": row["id"],
        "title": row["title"],
        "text": row["text"],
        "created_at": row["created_at"],
        "notebook_id": row["notebook_id"],
    }


def _notebook_to_dict(row: sqlite3.Row) -> dict:
    return {"id": row["id"], "name": row["name"]}


# ---------- Блокноты ----------


def list_notebooks() -> list[dict]:
    """Список блокнотов с количеством заметок в каждом."""
    conn = get_connection()
    with conn:
        rows = conn.execute(
            "SELECT n.id, n.name, "
            "(SELECT COUNT(*) FROM notes WHERE notebook_id = n.id) "
            "AS notes_count FROM notebooks n ORDER BY n.id"
        ).fetchall()
    conn.close()
    return [
        {
            "id": row["id"],
            "name": row["name"],
            "notes_count": row["notes_count"],
        }
        for row in rows
    ]


def get_notebook(notebook_id: int) -> dict | None:
    """Один блокнот по id или None, если его нет."""
    conn = get_connection()
    with conn:
        row = conn.execute(
            "SELECT * FROM notebooks WHERE id = ?", (notebook_id,)
        ).fetchone()
    conn.close()
    return _notebook_to_dict(row) if row else None


def create_notebook(name: str) -> dict:
    """Создаёт блокнот; при занятом имени бросает IntegrityError."""
    conn = get_connection()
    with conn:
        cursor = conn.execute(
            "INSERT INTO notebooks (name) VALUES (?)", (name,)
        )
        notebook_id = cursor.lastrowid
    conn.close()
    return get_notebook(notebook_id)


def update_notebook(notebook_id: int, name: str) -> dict | None:
    """Переименовывает блокнот; None, если его нет."""
    if get_notebook(notebook_id) is None:
        return None
    conn = get_connection()
    with conn:
        conn.execute(
            "UPDATE notebooks SET name = ? WHERE id = ?",
            (name, notebook_id),
        )
    conn.close()
    return get_notebook(notebook_id)


def delete_notebook(notebook_id: int) -> bool:
    """Удаляет блокнот вместе с его заметками (каскадно)."""
    conn = get_connection()
    with conn:
        conn.execute(
            "DELETE FROM notes WHERE notebook_id = ?", (notebook_id,)
        )
        cursor = conn.execute(
            "DELETE FROM notebooks WHERE id = ?", (notebook_id,)
        )
        deleted = cursor.rowcount > 0
    conn.close()
    return deleted


def default_notebook_id() -> int:
    """Id первого блокнота; если блокнотов нет, создаёт «Общие»."""
    conn = get_connection()
    with conn:
        row = conn.execute(
            "SELECT id FROM notebooks ORDER BY id LIMIT 1"
        ).fetchone()
        if row is None:
            cursor = conn.execute(
                "INSERT INTO notebooks (name) VALUES ('Общие')"
            )
            notebook_id = cursor.lastrowid
        else:
            notebook_id = row["id"]
    conn.close()
    return notebook_id


# ---------- Заметки ----------


def list_notes(
    query: str | None = None, notebook_id: int | None = None
) -> list[dict]:
    """Список заметок с фильтрами по тексту и по блокноту."""
    sql = "SELECT * FROM notes"
    conditions = []
    params: list = []
    if query:
        conditions.append("(title LIKE ? OR text LIKE ?)")
        like = f"%{query}%"
        params.extend([like, like])
    if notebook_id is not None:
        conditions.append("notebook_id = ?")
        params.append(notebook_id)
    if conditions:
        sql += " WHERE " + " AND ".join(conditions)
    sql += " ORDER BY id DESC"
    conn = get_connection()
    with conn:
        rows = conn.execute(sql, params).fetchall()
    conn.close()
    return [_note_to_dict(row) for row in rows]


def get_note(note_id: int) -> dict | None:
    """Одна заметка по id или None, если её нет."""
    conn = get_connection()
    with conn:
        row = conn.execute(
            "SELECT * FROM notes WHERE id = ?", (note_id,)
        ).fetchone()
    conn.close()
    return _note_to_dict(row) if row else None


def create_note(
    title: str, text: str, notebook_id: int | None = None
) -> dict:
    """Создаёт заметку; без notebook_id — в первый блокнот."""
    if notebook_id is None:
        notebook_id = default_notebook_id()
    created_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn = get_connection()
    with conn:
        cursor = conn.execute(
            "INSERT INTO notes (title, text, created_at, notebook_id) "
            "VALUES (?, ?, ?, ?)",
            (title, text, created_at, notebook_id),
        )
        note_id = cursor.lastrowid
    conn.close()
    return get_note(note_id)


def update_note(
    note_id: int,
    title: str,
    text: str,
    notebook_id: int | None = None,
) -> dict | None:
    """Обновляет заметку; None, если её нет."""
    note = get_note(note_id)
    if note is None:
        return None
    if notebook_id is None:
        notebook_id = note["notebook_id"]
    conn = get_connection()
    with conn:
        conn.execute(
            "UPDATE notes SET title = ?, text = ?, notebook_id = ? "
            "WHERE id = ?",
            (title, text, notebook_id, note_id),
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
