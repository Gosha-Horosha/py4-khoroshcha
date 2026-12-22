"""Веб-приложение «Заметки»: страницы HTML и JSON API."""

import sqlite3
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Form, HTTPException, Request
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field, field_validator

from . import models
from .db import init_db

BASE_DIR = Path(__file__).resolve().parent


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(title="Заметки", lifespan=lifespan)
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))
app.mount(
    "/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static"
)


class NoteInput(BaseModel):
    """Тело запроса для JSON API заметок."""

    title: str = Field(max_length=200)
    text: str = ""
    notebook_id: int | None = None

    @field_validator("title")
    @classmethod
    def title_must_not_be_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Заголовок не может быть пустым")
        return value


class NotebookInput(BaseModel):
    """Тело запроса для JSON API блокнотов."""

    name: str = Field(max_length=100)

    @field_validator("name")
    @classmethod
    def name_must_not_be_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Название не может быть пустым")
        return value


def _check_notebook(notebook_id: int | None) -> None:
    """Отвечает 422, если указан несуществующий блокнот."""
    if notebook_id is not None and models.get_notebook(notebook_id) is None:
        raise HTTPException(status_code=422, detail="Блокнот не найден")


def _notebook_names() -> dict[int, str]:
    return {nb["id"]: nb["name"] for nb in models.list_notebooks()}


def _note_form_response(
    request: Request,
    note: dict | None,
    error: str | None,
    action: str,
    status_code: int = 200,
):
    return templates.TemplateResponse(
        request,
        "note_form.html",
        {
            "note": note,
            "error": error,
            "action": action,
            "notebooks": models.list_notebooks(),
        },
        status_code=status_code,
    )


# ---------- Страницы (HTML) ----------


@app.get("/")
def index(request: Request, q: str = "", notebook: str = ""):
    """Список заметок с поиском (?q=) и фильтром по блокноту."""
    notebook_id = int(notebook) if notebook.isdigit() else None
    notes = models.list_notes(q.strip() or None, notebook_id)
    return templates.TemplateResponse(
        request,
        "index.html",
        {
            "notes": notes,
            "q": q,
            "notebook": notebook_id,
            "notebooks": models.list_notebooks(),
            "notebook_names": _notebook_names(),
        },
    )


@app.get("/notebooks")
def notebooks_page(request: Request):
    """Страница управления блокнотами."""
    return templates.TemplateResponse(
        request,
        "notebooks.html",
        {"notebooks": models.list_notebooks(), "error": None},
    )


@app.post("/notebooks")
def create_notebook(request: Request, name: str = Form("")):
    name = name.strip()
    error = None
    if not name:
        error = "Введите название блокнота"
    else:
        try:
            models.create_notebook(name)
            return RedirectResponse("/notebooks", status_code=303)
        except sqlite3.IntegrityError:
            error = "Блокнот с таким названием уже есть"
    return templates.TemplateResponse(
        request,
        "notebooks.html",
        {"notebooks": models.list_notebooks(), "error": error},
        status_code=400,
    )


@app.post("/notebooks/{notebook_id}/delete")
def delete_notebook(notebook_id: int):
    """Удаляет блокнот вместе с его заметками."""
    if not models.delete_notebook(notebook_id):
        raise HTTPException(status_code=404, detail="Блокнот не найден")
    return RedirectResponse("/notebooks", status_code=303)


@app.get("/notes/new")
def new_note_form(request: Request):
    return _note_form_response(request, None, None, "/notes")


@app.post("/notes")
def create_note(
    request: Request,
    title: str = Form(""),
    text: str = Form(""),
    notebook_id: int | None = Form(None),
):
    title = title.strip()
    if not title:
        return _note_form_response(
            request, None, "Введите заголовок заметки", "/notes", 400
        )
    if notebook_id is not None and models.get_notebook(notebook_id) is None:
        return _note_form_response(
            request, None, "Блокнот не найден", "/notes", 400
        )
    note = models.create_note(title, text.strip(), notebook_id)
    return RedirectResponse(f"/notes/{note['id']}", status_code=303)


@app.get("/notes/{note_id}")
def note_page(request: Request, note_id: int):
    """Страница одной заметки."""
    note = models.get_note(note_id)
    if note is None:
        raise HTTPException(status_code=404, detail="Заметка не найдена")
    notebook = models.get_notebook(note["notebook_id"])
    return templates.TemplateResponse(
        request, "note.html", {"note": note, "notebook": notebook}
    )


@app.get("/notes/{note_id}/edit")
def edit_note_form(request: Request, note_id: int):
    note = models.get_note(note_id)
    if note is None:
        raise HTTPException(status_code=404, detail="Заметка не найдена")
    return _note_form_response(
        request, note, None, f"/notes/{note_id}/edit"
    )


@app.post("/notes/{note_id}/edit")
def update_note(
    request: Request,
    note_id: int,
    title: str = Form(""),
    text: str = Form(""),
    notebook_id: int | None = Form(None),
):
    note = models.get_note(note_id)
    if note is None:
        raise HTTPException(status_code=404, detail="Заметка не найдена")
    title = title.strip()
    action = f"/notes/{note_id}/edit"
    if not title:
        return _note_form_response(
            request, note, "Введите заголовок заметки", action, 400
        )
    if notebook_id is not None and models.get_notebook(notebook_id) is None:
        return _note_form_response(
            request, note, "Блокнот не найден", action, 400
        )
    models.update_note(note_id, title, text.strip(), notebook_id)
    return RedirectResponse(f"/notes/{note_id}", status_code=303)


@app.post("/notes/{note_id}/delete")
def delete_note(note_id: int):
    if not models.delete_note(note_id):
        raise HTTPException(status_code=404, detail="Заметка не найдена")
    return RedirectResponse("/", status_code=303)


# ---------- JSON API: блокноты ----------


@app.get("/api/notebooks")
def api_list_notebooks():
    return models.list_notebooks()


@app.post("/api/notebooks", status_code=201)
def api_create_notebook(data: NotebookInput):
    try:
        return models.create_notebook(data.name)
    except sqlite3.IntegrityError:
        raise HTTPException(
            status_code=422,
            detail="Блокнот с таким названием уже есть",
        ) from None


@app.get("/api/notebooks/{notebook_id}")
def api_get_notebook(notebook_id: int):
    notebook = models.get_notebook(notebook_id)
    if notebook is None:
        raise HTTPException(status_code=404, detail="Блокнот не найден")
    return notebook


@app.put("/api/notebooks/{notebook_id}")
def api_update_notebook(notebook_id: int, data: NotebookInput):
    try:
        notebook = models.update_notebook(notebook_id, data.name)
    except sqlite3.IntegrityError:
        raise HTTPException(
            status_code=422,
            detail="Блокнот с таким названием уже есть",
        ) from None
    if notebook is None:
        raise HTTPException(status_code=404, detail="Блокнот не найден")
    return notebook


@app.delete("/api/notebooks/{notebook_id}", status_code=204)
def api_delete_notebook(notebook_id: int):
    """Удаляет блокнот каскадно вместе с его заметками."""
    if not models.delete_notebook(notebook_id):
        raise HTTPException(status_code=404, detail="Блокнот не найден")


# ---------- JSON API: заметки ----------


@app.get("/api/notes")
def api_list(q: str = "", notebook_id: int | None = None):
    """Список заметок с фильтрами по тексту (?q=) и блокноту."""
    return models.list_notes(q.strip() or None, notebook_id)


@app.get("/api/notes/{note_id}")
def api_get(note_id: int):
    note = models.get_note(note_id)
    if note is None:
        raise HTTPException(status_code=404, detail="Заметка не найдена")
    return note


@app.post("/api/notes", status_code=201)
def api_create(data: NoteInput):
    _check_notebook(data.notebook_id)
    return models.create_note(data.title, data.text.strip(), data.notebook_id)


@app.put("/api/notes/{note_id}")
def api_update(note_id: int, data: NoteInput):
    _check_notebook(data.notebook_id)
    note = models.update_note(
        note_id, data.title, data.text.strip(), data.notebook_id
    )
    if note is None:
        raise HTTPException(status_code=404, detail="Заметка не найдена")
    return note


@app.delete("/api/notes/{note_id}", status_code=204)
def api_delete(note_id: int):
    if not models.delete_note(note_id):
        raise HTTPException(status_code=404, detail="Заметка не найдена")
