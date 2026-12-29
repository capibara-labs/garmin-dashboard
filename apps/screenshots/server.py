"""Serve a disposable demo for the iOS simulator and Android emulator."""

from dataclasses import replace
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

import uvicorn
from alembic import command
from alembic.config import Config
from sqlalchemy import text

from web.app import crear_app  # isort: skip  (first: importing demo_mundo on its own hits a circular import)
from web import demo_mundo, hora, viaje_estado
from web.config import Settings
from web.modelos import AvisoOculto, ConexionFuente, Usuario, ahora

ROOT = Path(__file__).resolve().parents[2]
PORT = 8001
# The normal account UI, with a reserved domain that cannot receive mail.
SCREENSHOT_EMAIL = "alex@example.invalid"


def _old_way_routes(app, user_id: int) -> None:
    """Only here, for the UI tests: put the demo account on the old GitHub connection, and say that its watch was seen on the phone."""
    def old_way():
        with app.state.sesiones() as db:
            u = db.get(Usuario, user_id)
            u.repo, u.repo_id, u.gh_instalacion, u.tube_watch_seen_at = "alex/garmin-demo", 777, 55, None
            db.query(ConexionFuente).filter_by(usuario_id=user_id).delete()
            db.commit()
        return {"ok": True}

    def watch_seen():
        with app.state.sesiones() as db:
            db.get(Usuario, user_id).tube_watch_seen_at = ahora()
            db.add(ConexionFuente(usuario_id=user_id, key_hash="demo"))
            db.commit()
        return {"ok": True}

    before = len(app.router.routes)
    app.add_api_route("/_demo/old-way", old_way)
    app.add_api_route("/_demo/watch-seen", watch_seen)
    app.router.routes[:] = app.router.routes[before:] + app.router.routes[:before]   # ahead of the site's catch-all


def main() -> None:
    with TemporaryDirectory(prefix="ahi-screenshots-") as workspace:
        directory = Path(workspace)
        settings = Settings(
            database_url=f"sqlite:///{directory / 'screenshots.db'}",
            base_url=f"http://localhost:{PORT}",
            fotos_dir=str(directory / "photos"),
        )
        app = crear_app(settings)
        engine = app.state.motor
        try:
            migrations = Config(str(ROOT / "web" / "alembic.ini"))
            migrations.set_main_option("script_location", str(ROOT / "web" / "alembic"))
            migrations.attributes["connection"] = engine
            command.upgrade(migrations, "head")
            with app.state.sesiones() as db:
                # Reuse the demo data without enabling the reviewer's sign-in flow.
                now = ahora()
                ids = demo_mundo.construir(db, replace(settings, revisor_correo=SCREENSHOT_EMAIL), now)
                runner = db.get(Usuario, ids["revisor"])
                runner.idioma = None  # The app's locale chooses the web language.
                _old_way_routes(app, runner.id)
                viaje_estado.empezar(db, runner, "yucatan", "izamal", hora.hoy_de(now, None) - timedelta(days=7))
                # The demo trips start on an old route that moves to the long one on first read: drop the one-day notice of that move.
                table = AvisoOculto.__tablename__
                db.execute(text(f"CREATE TRIGGER no_move_notice AFTER INSERT ON {table} WHEN NEW.aviso_id LIKE 'mv:%' "
                                f"BEGIN DELETE FROM {table} WHERE usuario_id = NEW.usuario_id AND aviso_id = NEW.aviso_id; END"))
                db.commit()
            uvicorn.run(app, host="127.0.0.1", port=PORT)
        finally:
            engine.dispose()


if __name__ == "__main__":
    main()
