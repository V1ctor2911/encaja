from app.models import User

from .conftest import registrar_y_entrar


def test_health(client):
    resp = client.get("/api/health")
    assert resp.status_code == 200
    assert resp.get_json()["status"] == "ok"


def test_registro_no_expone_el_hash(client):
    resp = client.post(
        "/api/auth/register",
        json={"email": "  Ana@Ejemplo.com ", "password": "contrasena-segura"},
    )
    assert resp.status_code == 201
    user = resp.get_json()["user"]
    assert user["email"] == "ana@ejemplo.com"
    assert "password" not in str(resp.get_json())
    assert "hash" not in str(resp.get_json())


def test_contrasena_guardada_como_hash(app, client):
    client.post("/api/auth/register", json={"email": "a@e.com", "password": "contrasena-segura"})
    user = User.query.filter_by(email="a@e.com").one()
    assert user.password_hash != "contrasena-segura"
    assert user.check_password("contrasena-segura")


def test_registro_duplicado(client):
    datos = {"email": "a@e.com", "password": "contrasena-segura"}
    client.post("/api/auth/register", json=datos)
    resp = client.post("/api/auth/register", json=datos)
    assert resp.status_code == 409
    assert resp.get_json()["error"]["code"] == "correo_ya_registrado"


def test_registro_valida_entrada(client):
    resp = client.post("/api/auth/register", json={"email": "no-es-correo", "password": "contrasena-segura"})
    assert resp.get_json()["error"]["code"] == "correo_invalido"
    resp = client.post("/api/auth/register", json={"email": "a@e.com", "password": "corta"})
    assert resp.get_json()["error"]["code"] == "contrasena_corta"
    resp = client.post("/api/auth/register", data="no es json")
    assert resp.status_code == 400


def test_login_correcto_y_me(client):
    cabeceras = registrar_y_entrar(client, "a@e.com")
    resp = client.get("/api/auth/me", headers=cabeceras)
    assert resp.status_code == 200
    assert resp.get_json()["user"]["email"] == "a@e.com"


def test_login_credenciales_invalidas(client):
    client.post("/api/auth/register", json={"email": "a@e.com", "password": "contrasena-segura"})
    for email, password in [("a@e.com", "otra-contrasena"), ("nadie@e.com", "contrasena-segura")]:
        resp = client.post("/api/auth/login", json={"email": email, "password": password})
        assert resp.status_code == 401
        assert resp.get_json()["error"]["code"] == "credenciales_invalidas"


def test_rutas_protegidas_sin_token_o_con_token_falso(client):
    resp = client.get("/api/auth/me")
    assert resp.status_code == 401
    assert resp.get_json()["error"]["code"] == "no_autenticado"

    resp = client.get("/api/auth/me", headers={"Authorization": "Bearer falso"})
    assert resp.status_code == 401
    assert resp.get_json()["error"]["code"] == "token_invalido"


def test_volver_a_iniciar_sesion_conserva_el_usuario(client):
    primero = registrar_y_entrar(client, "a@e.com")
    id1 = client.get("/api/auth/me", headers=primero).get_json()["user"]["id"]
    resp = client.post("/api/auth/login", json={"email": "a@e.com", "password": "contrasena-segura"})
    segundo = {"Authorization": f"Bearer {resp.get_json()['access_token']}"}
    id2 = client.get("/api/auth/me", headers=segundo).get_json()["user"]["id"]
    assert id1 == id2


def test_error_404_en_json(client):
    resp = client.get("/api/no-existe")
    assert resp.status_code == 404
    assert resp.get_json()["error"]["code"] == "recurso_no_encontrado"


def test_cors_solo_para_el_frontend_configurado(client, app):
    permitido = app.config["FRONTEND_ORIGIN"]
    resp = client.get("/api/health", headers={"Origin": permitido})
    assert resp.headers.get("Access-Control-Allow-Origin") == permitido

    resp = client.get("/api/health", headers={"Origin": "https://malicioso.example"})
    assert "Access-Control-Allow-Origin" not in resp.headers
