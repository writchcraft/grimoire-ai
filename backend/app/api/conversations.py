"""Local, opt-in snapshots of completed document and general chat turns."""

import json
import sqlite3
from contextlib import closing, contextmanager
from datetime import UTC, datetime
from typing import Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, HTTPException, Request
from pydantic import Field, field_validator

from app.models import Citation, InputModel

router = APIRouter(prefix="/api/conversations")


class Title(InputModel):
    title: str = Field(min_length=1, max_length=100)


class Turn(InputModel):
    thread: UUID | None = None
    question: str = Field(min_length=1, max_length=8000)
    answer: str = Field(min_length=1, max_length=100000)
    mode: Literal["knowledge", "general"]
    model: str = Field(max_length=256)
    sources: list[Citation] = Field(default_factory=list, max_length=50)

    @field_validator("sources")
    @classmethod
    def documents_only(cls, sources):
        if any(s.evidence_type != "indexed_documentation" or s.observation for s in sources):
            raise ValueError("Live observations cannot be archived")
        return sources


@contextmanager
def database(request):
    path = request.app.state.settings.data_dir / "conversations.sqlite3"
    with closing(sqlite3.connect(path)) as db, db:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("""CREATE TABLE IF NOT EXISTS threads(
            id TEXT PRIMARY KEY, title TEXT NOT NULL, updated TEXT NOT NULL)""")
        db.execute("""CREATE TABLE IF NOT EXISTS turns(
            id INTEGER PRIMARY KEY, thread TEXT REFERENCES threads(id) ON DELETE CASCADE,
            stamp TEXT NOT NULL, payload TEXT NOT NULL)""")
        db.execute("CREATE INDEX IF NOT EXISTS by_thread ON turns(thread)")
        yield db


def require(cursor):
    if not cursor.rowcount:
        raise HTTPException(404, "Conversation no longer exists")


@router.get("")
def recent(request: Request):
    with database(request) as db:
        return [dict(r) for r in db.execute("SELECT * FROM threads ORDER BY updated DESC")]


@router.post("")
def append_turn(turn: Turn, request: Request):
    key = str(turn.thread or uuid4())
    stamp = datetime.now(UTC).isoformat()
    with database(request) as db:
        if turn.thread:
            require(db.execute("UPDATE threads SET updated=? WHERE id=?", (stamp, key)))
        else:
            db.execute("INSERT INTO threads VALUES(?,?,?)", (key, turn.question[:80], stamp))
        db.execute(
            "INSERT INTO turns(thread,stamp,payload) VALUES(?,?,?)",
            (key, stamp, turn.model_dump_json()),
        )
    return {"id": key}


@router.get("/{key}")
def reopen(key: UUID, request: Request):
    with database(request) as db:
        rows = db.execute("SELECT * FROM turns WHERE thread=? ORDER BY id", (str(key),))
        result = [dict(json.loads(row["payload"]), stamp=row["stamp"]) for row in rows]
        if not result:
            raise HTTPException(404, "Conversation not found")
        return result


@router.post("/{key}")
def rename(key: UUID, value: Title, request: Request):
    with database(request) as db:
        require(db.execute("UPDATE threads SET title=? WHERE id=?", (value.title, str(key))))
    return {"id": str(key)}


@router.delete("/{key}", status_code=204)
def remove(key: UUID, request: Request):
    with database(request) as db:
        require(db.execute("DELETE FROM threads WHERE id=?", (str(key),)))
