from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles

from engram.config import database_path
from engram.controllers.errors import register_exception_handlers
from engram.module.expenses import register as register_expenses
from engram.module.finance import register as register_finance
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
    register_expenses(app, database)
    register_finance(app, database)
    frontend = Path(__file__).resolve().parents[3] / "frontend" / "dist"
    app.mount(
        "/static", StaticFiles(directory=frontend, check_dir=False), name="static"
    )

    @app.get("/", include_in_schema=False)
    def index():
        index_path = frontend / "index.html"
        if not index_path.is_file():
            return PlainTextResponse(
                "Frontend build missing; run bun install and bun run build in frontend.",
                status_code=503,
            )
        return FileResponse(index_path)

    return app


app = create_app()
