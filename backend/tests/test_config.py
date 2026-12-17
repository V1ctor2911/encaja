"""Comprobaciones con valores ficticios para el arranque en desarrollo."""

from app import config, create_app


def test_variable_vacia_heredada_no_oculta_clave_del_archivo(monkeypatch):
    monkeypatch.setattr(config, "_FILE_VALUES", {"GEMINI_API_KEY": "clave-de-archivo"})
    monkeypatch.setenv("GEMINI_API_KEY", "")
    assert config._env("GEMINI_API_KEY") == "clave-de-archivo"
    monkeypatch.setenv("GEMINI_API_KEY", "clave-del-entorno")
    assert config._env("GEMINI_API_KEY") == "clave-del-entorno"


def test_health_indica_gemini_sin_exponer_la_clave():
    app = create_app("testing", {"GEMINI_API_KEY": "solo-de-prueba", "DEMO_MODE": False})
    client = app.test_client()
    response = client.get("/api/health")
    assert response.get_json()["gemini_configured"] is True
    assert "solo-de-prueba" not in response.get_data(as_text=True)
    app.config["DEMO_MODE"] = True
    assert client.get("/api/health").get_json()["gemini_configured"] is False
