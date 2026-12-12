import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlmodel import Session

from .api import router
from .db import create_tables, engine
from .errors import Conflict, Invalid, NotFound
from .seed import seed_if_empty

logging.basicConfig(level=logging.INFO)


@asynccontextmanager
async def lifespan(app: FastAPI):
    create_tables()
    with Session(engine) as session:
        seed_if_empty(session)
    yield


app = FastAPI(title="Housekeeping board", lifespan=lifespan)
app.include_router(router)


def _error_handler(status_code: int):
    async def handle(request: Request, exc: Exception) -> JSONResponse:
        return JSONResponse(status_code=status_code, content={"detail": str(exc)})

    return handle


app.add_exception_handler(NotFound, _error_handler(404))
app.add_exception_handler(Conflict, _error_handler(409))
app.add_exception_handler(Invalid, _error_handler(422))

# In production the built Vue app is served from the same address as the API.
static_dir = Path(os.getenv("STATIC_DIR", Path(__file__).resolve().parent.parent / "static"))
if static_dir.is_dir():
    app.mount("/", StaticFiles(directory=static_dir, html=True), name="frontend")
