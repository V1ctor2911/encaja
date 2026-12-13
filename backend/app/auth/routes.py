"""Blueprint de autenticación: registro, inicio de sesión y usuario actual.

Recorrido de una petición (para la presentación):
  React `api.post('/auth/login')` -> esta ruta valida el JSON -> consulta User
  -> compara el hash con Werkzeug -> crea un JWT -> responde JSON.
"""

import re

from flask import Blueprint, request
from flask_jwt_extended import create_access_token, jwt_required

from ..errors import ApiError
from ..extensions import db
from ..models import User
from ..security import current_user_id

bp = Blueprint("auth", __name__)

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MIN_PASSWORD = 8


def _leer_credenciales():
    datos = request.get_json(silent=True) or {}
    email = str(datos.get("email", "")).strip().lower()
    password = str(datos.get("password", ""))
    return email, password


@bp.post("/register")
def register():
    email, password = _leer_credenciales()

    if not EMAIL_RE.match(email):
        raise ApiError(400, "correo_invalido", "Introduce un correo electrónico válido.")
    if len(password) < MIN_PASSWORD:
        raise ApiError(
            400,
            "contrasena_corta",
            f"La contraseña debe tener al menos {MIN_PASSWORD} caracteres.",
        )
    if User.query.filter_by(email=email).first():
        raise ApiError(409, "correo_ya_registrado", "Ya existe una cuenta con ese correo.")

    user = User(email=email)
    user.set_password(password)
    db.session.add(user)
    db.session.commit()
    return {"user": user.to_dict()}, 201


@bp.post("/login")
def login():
    email, password = _leer_credenciales()
    user = User.query.filter_by(email=email).first()

    # Mismo mensaje si falla el correo o la contraseña: no revela qué cuentas existen.
    if user is None or not user.check_password(password):
        raise ApiError(401, "credenciales_invalidas", "Correo o contraseña incorrectos.")

    token = create_access_token(identity=str(user.id))
    return {"access_token": token, "user": user.to_dict()}


@bp.get("/me")
@jwt_required()
def me():
    user = db.session.get(User, current_user_id())
    if user is None:
        raise ApiError(401, "token_invalido", "El usuario de la sesión ya no existe.")
    return {"user": user.to_dict()}
