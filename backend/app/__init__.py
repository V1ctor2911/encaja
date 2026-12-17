"""Factoría de la aplicación Flask.

`create_app()` construye una aplicación nueva cada vez que se llama. Así las
pruebas pueden crear una con SQLite en memoria y el servidor de desarrollo otra
con el archivo `instance/encaja.db`, sin variables globales compartidas.
"""

from pathlib import Path

from flask import Flask

from .config import CONFIGS, DEFAULT_CONFIG
from .errors import register_error_handlers, register_jwt_handlers
from .extensions import cors, db, jwt, migrate


def create_app(config_name: str | None = None, overrides: dict | None = None) -> Flask:
    app = Flask(__name__)

    config_name = config_name or DEFAULT_CONFIG
    app.config.from_object(CONFIGS[config_name])
    if overrides:
        app.config.update(overrides)

    Path(app.instance_path).mkdir(parents=True, exist_ok=True)

    # 1. Extensiones
    db.init_app(app)
    migrate.init_app(app, db, directory=str(Path(__file__).parent.parent / "migrations"))
    jwt.init_app(app)
    cors.init_app(
        app,
        resources={r"/api/*": {"origins": [app.config["FRONTEND_ORIGIN"]]}},
        expose_headers=["Content-Disposition"],
    )

    # 2. Errores en JSON
    register_error_handlers(app)
    register_jwt_handlers(jwt)

    # 3. Blueprints: un módulo por área del contrato de la API
    from .apply.routes import bp as apply_bp
    from .apply.routes import applications_bp
    from .auth.routes import bp as auth_bp
    from .cv.routes import bp as cv_bp
    from .offers.routes import available_sources, bp as offers_bp

    app.register_blueprint(auth_bp, url_prefix="/api/auth")
    app.register_blueprint(cv_bp, url_prefix="/api/cv")
    app.register_blueprint(offers_bp, url_prefix="/api/offers")
    app.register_blueprint(apply_bp, url_prefix="/api/apply")
    app.register_blueprint(applications_bp, url_prefix="/api/applications")

    @app.get("/api/health")
    def health():
        return {
            "status": "ok",
            "demo_mode": app.config["DEMO_MODE"],
            "sources": available_sources(app.config),
            "gemini_configured": bool(app.config["GEMINI_API_KEY"]) and not app.config["DEMO_MODE"],
        }

    # Importa los modelos para que Flask-Migrate los detecte.
    from . import models  # noqa: F401

    return app
