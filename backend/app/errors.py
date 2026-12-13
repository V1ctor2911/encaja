"""Errores JSON con un código estable y un mensaje útil.

Formato común de todas las respuestas de error:

    {"error": {"code": "credenciales_invalidas", "message": "..."}}

Las rutas lanzan `ApiError` y este módulo lo convierte en JSON. El frontend
decide qué mostrar a partir de `code`, nunca del texto.
"""

from flask import jsonify
from werkzeug.exceptions import HTTPException


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message


def error_response(status: int, code: str, message: str):
    return jsonify({"error": {"code": code, "message": message}}), status


# Códigos genéricos para errores HTTP que no lanzamos nosotros.
_HTTP_CODES = {
    400: ("peticion_invalida", "La petición no es válida."),
    404: ("recurso_no_encontrado", "El recurso solicitado no existe."),
    405: ("metodo_no_permitido", "Método HTTP no permitido en esta ruta."),
    413: ("archivo_demasiado_grande", "El archivo supera el tamaño máximo permitido."),
}


def register_error_handlers(app):
    @app.errorhandler(ApiError)
    def _api_error(err: ApiError):
        return error_response(err.status, err.code, err.message)

    @app.errorhandler(HTTPException)
    def _http_error(err: HTTPException):
        code, message = _HTTP_CODES.get(
            err.code, ("error_http", err.description or "Error HTTP.")
        )
        if err.code == 413:
            message = (
                f"El archivo supera el máximo de {app.config['MAX_CV_MB']} MB."
            )
        return error_response(err.code, code, message)

    @app.errorhandler(Exception)
    def _unexpected(err: Exception):
        app.logger.exception("Error no controlado")
        return error_response(500, "error_interno", "Se produjo un error inesperado.")


def register_jwt_handlers(jwt):
    """Respuestas JSON para los fallos de autenticación con JWT."""

    @jwt.unauthorized_loader
    def _sin_token(motivo):
        return error_response(401, "no_autenticado", "Inicia sesión para continuar.")

    @jwt.invalid_token_loader
    def _token_invalido(motivo):
        return error_response(401, "token_invalido", "La sesión no es válida. Vuelve a iniciar sesión.")

    @jwt.expired_token_loader
    def _token_caducado(cabecera, payload):
        return error_response(401, "sesion_caducada", "La sesión ha caducado. Vuelve a iniciar sesión.")

    @jwt.user_lookup_error_loader
    def _usuario_inexistente(cabecera, payload):
        return error_response(401, "token_invalido", "El usuario de la sesión ya no existe.")
