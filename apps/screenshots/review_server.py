"""Disposable server for the App Review rehearsal (`ios/ReviewWalk.swift`): the real reviewer sign-in on a fresh demo world."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory

import uvicorn
from alembic import command
from alembic.config import Config
from sqlalchemy import select

from web.app import crear_app  # isort: skip  (first: importing demo_mundo on its own hits a circular import)
from web import auth, demo_mundo
from web.config import Settings
from web.modelos import Reporte, ahora

ROOT = Path(__file__).resolve().parents[2]
PORT = 8001
REVIEWER_EMAIL = "revisor@revisor.test"
REVIEWER_CODE = "246810"   # throwaway: it only opens this local, temporary database


def main() -> None:
    with TemporaryDirectory(prefix="ahi-review-") as workspace:
        directory = Path(workspace)
        settings = Settings(
            database_url=f"sqlite:///{directory / 'review.db'}", secret_key="local-review-only",
            base_url=f"http://localhost:{PORT}", fotos_dir=str(directory / "photos"),
            revisor_correo=REVIEWER_EMAIL, revisor_codigo_hash=auth.hash_token(REVIEWER_CODE),
        )
        app = crear_app(settings)
        engine = app.state.motor
        try:
            migrations = Config(str(ROOT / "web" / "alembic.ini"))
            migrations.set_main_option("script_location", str(ROOT / "web" / "alembic"))
            migrations.attributes["connection"] = engine
            command.upgrade(migrations, "head")
            with app.state.sesiones() as db:
                demo_mundo.construir(db, settings, ahora())   # what `web.cli demo-reiniciar` does

            def reports():
                with app.state.sesiones() as db:
                    rows = db.scalars(select(Reporte).order_by(Reporte.id))
                    return [{"kind": r.tipo, "target": r.objetivo_id, "reported": r.reportado_id, "message": r.mensaje_id} for r in rows]

            before = len(app.router.routes)
            app.add_api_route("/_demo/reports", reports)
            app.router.routes[:] = app.router.routes[before:] + app.router.routes[:before]   # ahead of the site's catch-all
            print(json.dumps({"reviewer": REVIEWER_EMAIL}), flush=True)
            uvicorn.run(app, host="127.0.0.1", port=PORT)
        finally:
            engine.dispose()


if __name__ == "__main__":
    main()
