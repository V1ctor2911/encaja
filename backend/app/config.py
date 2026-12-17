"""Configuración de Encaja.

Cada clase representa un entorno. La factoría `create_app()` elige una a partir
de la variable `ENCAJA_CONFIG` (development, testing o demo). Los secretos se
leen siempre de variables de entorno: consulta `backend/.env.example`.
"""

import os
from datetime import timedelta
from pathlib import Path

from dotenv import dotenv_values

BASE_DIR = Path(__file__).resolve().parent.parent
# Lee el archivo en cada arranque sin copiar las claves al proceso padre del
# recargador. Una variable vacía heredada no debe ocultar una clave nueva.
_FILE_VALUES = dotenv_values(BASE_DIR / ".env")


def _env(nombre: str, por_defecto: str = "") -> str:
    """Lee una variable de entorno. Vacía (p. ej. `DATABASE_URL=`) equivale a no definida."""
    return os.getenv(nombre, "").strip() or (_FILE_VALUES.get(nombre) or "").strip() or por_defecto


def _bool(nombre: str, por_defecto: bool = False) -> bool:
    valor = _env(nombre)
    if not valor:
        return por_defecto
    return valor.lower() in {"1", "true", "si", "sí", "yes"}


DEFAULT_CONFIG = _env("ENCAJA_CONFIG", "development")


class Config:
    SECRET_KEY = _env("SECRET_KEY", "dev-solo-local")
    JWT_SECRET_KEY = _env("JWT_SECRET_KEY", "dev-jwt-solo-local-cambiar-en-env-32b")
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(
        minutes=int(_env("JWT_EXPIRES_MINUTES", "120"))
    )

    SQLALCHEMY_DATABASE_URI = _env(
        "DATABASE_URL", f"sqlite:///{BASE_DIR / 'instance' / 'encaja.db'}"
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # Solo este origen puede llamar a la API desde el navegador.
    FRONTEND_ORIGIN = _env("FRONTEND_ORIGIN", "http://localhost:5173")

    # Límite de subida (lo aplica Flask y devuelve 413).
    MAX_CV_MB = int(_env("MAX_CV_MB", "5"))
    MAX_CONTENT_LENGTH = MAX_CV_MB * 1024 * 1024

    # Proveedores externos (los usan los integrantes 2 y 3).
    ADZUNA_APP_ID = _env("ADZUNA_APP_ID", "")
    ADZUNA_APP_KEY = _env("ADZUNA_APP_KEY", "")
    ADZUNA_COUNTRY = _env("ADZUNA_COUNTRY", "es")
    INFOJOBS_CLIENT_ID = _env("INFOJOBS_CLIENT_ID", "")
    INFOJOBS_CLIENT_SECRET = _env("INFOJOBS_CLIENT_SECRET", "")
    GEMINI_API_KEY = _env("GEMINI_API_KEY", "")
    GEMINI_MODEL = _env("GEMINI_MODEL", "gemini-3.5-flash-lite")
    GEMINI_TIMEOUT_SECONDS = float(_env("GEMINI_TIMEOUT_SECONDS", "45"))
    PROVIDER_TIMEOUT_SECONDS = float(_env("PROVIDER_TIMEOUT_SECONDS", "8"))

    # Modo demostración: respuestas preparadas en lugar de proveedores reales.
    DEMO_MODE = _bool("DEMO_MODE", False)


class DevelopmentConfig(Config):
    DEBUG = True


class TestingConfig(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    JWT_SECRET_KEY = "clave-de-pruebas-con-longitud-suficiente"
    DEMO_MODE = True
    # Las pruebas nunca deben usar claves reales.
    ADZUNA_APP_ID = ADZUNA_APP_KEY = ""
    INFOJOBS_CLIENT_ID = INFOJOBS_CLIENT_SECRET = ""
    GEMINI_API_KEY = ""


class DemoConfig(Config):
    DEMO_MODE = True


CONFIGS = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "demo": DemoConfig,
}
