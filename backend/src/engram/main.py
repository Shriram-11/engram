from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from engram.config import database_path
from engram.controllers.errors import register_exception_handlers
from engram.module.expenses import register
from engram.storage.database import Database
from engram.storage.sqlite import migrate


def create_app(path=None):
    path = path or database_path()

    database = Database(path)

    @asynccontextmanager
    async def lifespan(app):
        migrate(path)
        try:
            yield
        finally:
            await database.close()

    app = FastAPI(title="Engram", lifespan=lifespan)

    @app.get("/health")
    def health():
        return {"status": "ok"}

    register_exception_handlers(app)
    register(app, database)
    frontend = Path(__file__).resolve().parents[3] / "frontend"
    app.mount("/static", StaticFiles(directory=frontend), name="static")

    @app.get("/", include_in_schema=False)
    def index():
        return FileResponse(frontend / "index.html")

    return app


app = create_app()
