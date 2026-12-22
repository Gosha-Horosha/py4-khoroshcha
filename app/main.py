"""Веб-приложение «Заметки»: страницы HTML и JSON API."""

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
    """Тело запроса для JSON API."""

    title: str = Field(max_length=200)
    text: str = ""

    @field_validator("title")
    @classmethod
    def title_must_not_be_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Заголовок не может быть пустым")
        return value


# ---------- Страницы (HTML) ----------


@app.get("/")
def index(request: Request, q: str = ""):
    """Список заметок с поиском по тексту (?q=...)."""
    notes = models.list_notes(q.strip() or None)
    return templates.TemplateResponse(
        "index.html", {"request": request, "notes": notes, "q": q}
    )


@app.get("/notes/new")
def new_note_form(request: Request):
    return templates.TemplateResponse(
        "note_form.html",
        {
            "request": request,
            "note": None,
            "error": None,
            "action": "/notes",
        },
    )


@app.post("/notes")
def create_note(
    request: Request, title: str = Form(""), text: str = Form("")
):
    title = title.strip()
    if not title:
        return templates.TemplateResponse(
            "note_form.html",
            {
                "request": request,
                "note": None,
                "error": "Введите заголовок заметки",
                "action": "/notes",
            },
            status_code=400,
        )
    note = models.create_note(title, text.strip())
    return RedirectResponse(f"/notes/{note['id']}", status_code=303)


@app.get("/notes/{note_id}")
def note_page(request: Request, note_id: int):
    """Страница одной заметки."""
    note = models.get_note(note_id)
    if note is None:
        raise HTTPException(status_code=404, detail="Заметка не найдена")
    return templates.TemplateResponse(
        "note.html", {"request": request, "note": note}
    )


@app.get("/notes/{note_id}/edit")
def edit_note_form(request: Request, note_id: int):
    note = models.get_note(note_id)
    if note is None:
        raise HTTPException(status_code=404, detail="Заметка не найдена")
    return templates.TemplateResponse(
        "note_form.html",
        {
            "request": request,
            "note": note,
            "error": None,
            "action": f"/notes/{note_id}/edit",
        },
    )


@app.post("/notes/{note_id}/edit")
def update_note(
    request: Request,
    note_id: int,
    title: str = Form(""),
    text: str = Form(""),
):
    note = models.get_note(note_id)
    if note is None:
        raise HTTPException(status_code=404, detail="Заметка не найдена")
    title = title.strip()
    if not title:
        return templates.TemplateResponse(
            "note_form.html",
            {
                "request": request,
                "note": note,
                "error": "Введите заголовок заметки",
                "action": f"/notes/{note_id}/edit",
            },
            status_code=400,
        )
    models.update_note(note_id, title, text.strip())
    return RedirectResponse(f"/notes/{note_id}", status_code=303)


@app.post("/notes/{note_id}/delete")
def delete_note(note_id: int):
    if not models.delete_note(note_id):
        raise HTTPException(status_code=404, detail="Заметка не найдена")
    return RedirectResponse("/", status_code=303)


# ---------- JSON API ----------


@app.get("/api/notes")
def api_list(q: str = ""):
    """Список заметок, при наличии q — только совпадающие по тексту."""
    return models.list_notes(q.strip() or None)


@app.get("/api/notes/{note_id}")
def api_get(note_id: int):
    note = models.get_note(note_id)
    if note is None:
        raise HTTPException(status_code=404, detail="Заметка не найдена")
    return note


@app.post("/api/notes", status_code=201)
def api_create(data: NoteInput):
    return models.create_note(data.title, data.text.strip())


@app.put("/api/notes/{note_id}")
def api_update(note_id: int, data: NoteInput):
    note = models.update_note(note_id, data.title, data.text.strip())
    if note is None:
        raise HTTPException(status_code=404, detail="Заметка не найдена")
    return note


@app.delete("/api/notes/{note_id}", status_code=204)
def api_delete(note_id: int):
    if not models.delete_note(note_id):
        raise HTTPException(status_code=404, detail="Заметка не найдена")
