# Encaja

Aplicación web para ayudar a buscar empleo a partir de un CV en PDF. Proyecto docente para enseñar **Flask** (API REST) con un frontend en **React + Vite**. La guía completa está en [agente.md](agente.md).

## Estado

| Parte | Estado |
| --- | --- |
| 1 · Flask, datos y acceso | Factoría, configuración, CORS, JWT, modelos, migración inicial, registro/login y aislamiento entre usuarios. Navegación de React, cliente HTTP común y pantalla de acceso. |
| 2 · CV, búsqueda y clasificación | Extracción de PDF con `pdfplumber` y rutas `/api/cv` (subida, listado y detalle). Clientes Adzuna e InfoJobs, modo demostración con fallo simulable de portales, ranking TF-IDF con tokenización técnica y `POST /api/offers/search`. Pantalla `SubirCV` conectada. |
| 3 · Ofertas, adaptación y descarga | Pendiente. Pantalla `Ofertas` (descarte con `POST /api/offers/<offer_id>/dismiss`), `DetalleOferta`, Gemini y WeasyPrint (`apply` y `applications`). |

## Arranque

Requisitos: Python 3.11 o superior y Node.js 20 o superior.

### Arranque rápido en Windows

Doble clic en `arrancar.cmd`, o desde una terminal en la raíz del repositorio:

```powershell
.\arrancar.cmd                 # instala lo necesario, migra y abre Flask + React
.\arrancar.cmd -SoloInstalar   # solo instala y migra
.\arrancar.cmd -Pruebas        # instala y ejecuta las pruebas del backend y del frontend
```

El script ([scripts/arrancar.ps1](scripts/arrancar.ps1)) crea `.venv`, instala `requirements.txt`, genera `backend/.env` con claves aleatorias si no existe, aplica las migraciones, ejecuta `npm install` si hace falta y abre cada servidor en su propia ventana. Para detener la aplicación, cierra esas dos ventanas.

### Instalación manual

#### Backend (Flask)

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate    ·    Linux/macOS: source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env                        # rellena SECRET_KEY y JWT_SECRET_KEY
python -m flask --app wsgi db upgrade       # crea instance/encaja.db
python -m flask --app wsgi run              # http://localhost:5000
python -m pytest                            # pruebas, sin claves externas
```

> Usamos `python -m pip` y `python -m flask` en lugar de `pip` y `flask`: en Windows, Smart App Control puede bloquear los ejecutables `pip.exe`/`flask.exe` del entorno virtual («An Application Control policy has blocked this file»). No hace falta desactivar la seguridad de Windows. Si `activate` falla, usa directamente `.venv\Scripts\python.exe -m ...`.

#### Frontend (React)

```bash
cd frontend
npm install
npm run dev                       # http://localhost:5173
npm test
```

## Estructura del backend

```
backend/
  wsgi.py                 punto de entrada (create_app)
  app/__init__.py         factoría: extensiones, CORS, errores y blueprints
  app/config.py           entornos development | testing | demo
  app/extensions.py       db, migrate, jwt, cors
  app/models.py           User, CV, Offer, Dismissal, Application
  app/errors.py           errores JSON {"error": {"code", "message"}}
  app/security.py         current_user_id() y get_owned_or_404()
  app/auth/routes.py      /api/auth/register, /login, /me
  app/{cv,offers,apply}/  blueprints de los integrantes 2 y 3
  app/services/           lógica sin Flask (pdf_parser, ranking, gemini…)
  migrations/             Flask-Migrate (Alembic)
  tests/
```

## Convenciones para el equipo

- **Identidad**: se obtiene del JWT con `current_user_id()`, nunca del cuerpo de la petición.
- **Propiedad**: para leer un recurso privado usa `get_owned_or_404(Modelo, id)`. Un recurso ajeno responde igual que uno inexistente (404 `recurso_no_encontrado`), para no revelar qué identificadores existen.
- **Errores**: lanza `ApiError(status, "codigo_estable", "Mensaje para el usuario")`. Códigos ya usados: `correo_invalido`, `contrasena_corta`, `correo_ya_registrado`, `credenciales_invalidas`, `no_autenticado`, `token_invalido`, `sesion_caducada`, `recurso_no_encontrado`, `archivo_demasiado_grande`, `error_interno`.
- **Frontend**: importa `api` de `src/api/client.js` (`get`, `post`, `postForm` para el PDF, `download` para el PDF final). Los errores llegan como `ApiError` con `code` y `message`; muéstralos con `<ErrorMessage>`.
- **Esquema**: tras cambiar `models.py`, ejecuta `python -m flask --app wsgi db migrate -m "descripción"` y sube la migración generada.
- **Aprobación**: `Application.update_draft()` invalida la aprobación; exporta solo si `is_approved` y usa `approved_text`.
