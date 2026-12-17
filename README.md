# Encaja

Aplicación web para ayudar a buscar empleo a partir de un CV en PDF. Proyecto docente para enseñar **Flask** (API REST) con un frontend en **React + Vite**. La guía completa está en [agente.md](agente.md).

## Estado

| Parte | Estado |
| --- | --- |
| 1 · Flask, datos y acceso | Factoría, configuración, CORS, JWT, modelos, migración inicial, registro/login y aislamiento entre usuarios. Navegación de React, cliente HTTP común y pantalla de acceso. |
| 2 · CV, búsqueda y clasificación | Extracción de PDF con `pdfplumber` y rutas `/api/cv` (subida, listado y detalle). Clientes Adzuna e InfoJobs, modo demostración con fallo simulable de portales, ranking TF-IDF con tokenización técnica y `POST /api/offers/search`. Pantalla `SubirCV` conectada. |
| 3 · Ofertas, adaptación y descarga | Ofertas reales de Himalayas, descartes por usuario, adaptación local por TF-IDF o mediante Gemini, comparación de versiones y descarga del PDF aprobado con Jinja2 y WeasyPrint. |

## Arranque

Se recomienda Python 3.13 y Node.js 22.12 o posterior de la rama 22 o 24. La versión fijada de scikit-learn requiere como mínimo Python 3.12.

### Arranque rápido en Windows

Doble clic en `arrancar.cmd`, o desde una terminal en la raíz del repositorio:

```powershell
.\arrancar.cmd                 # instala lo necesario, migra y abre Flask + React
.\arrancar.cmd -SoloInstalar   # solo instala y migra
.\arrancar.cmd -Pruebas        # instala y ejecuta las pruebas del backend y del frontend
```

El [script de arranque](scripts/arrancar.ps1) crea `backend/.venv`, instala `requirements.txt`, genera `backend/.env` con claves aleatorias si no existe, aplica las migraciones y ejecuta `npm install` si hace falta. Para detener la aplicación, cierra las ventanas de ambos servidores.

En Windows x64, si falta Pango, el script descarga el [paquete oficial de WeasyPrint 70.0](https://github.com/Kozea/WeasyPrint/releases/tag/v70.0), comprueba su SHA-256 y extrae las bibliotecas y la configuración de fuentes en `backend/.venv/pango`. Necesitas conexión durante la primera instalación. El script también reconoce Pango en MSYS2 UCRT64 o en la ruta indicada por `WEASYPRINT_DLL_DIRECTORIES`.

### Instalación manual

#### Backend (Flask)

Para la instalación manual prepara primero [las dependencias de WeasyPrint](https://doc.courtbouillon.org/weasyprint/stable/first_steps.html). En Windows puedes usar el arranque rápido o instalar [MSYS2](https://www.msys2.org/) y ejecutar `pacman -S mingw-w64-ucrt-x86_64-pango` en la consola UCRT64. En Debian o Ubuntu usa `sudo apt install libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz-subset0`. En macOS usa `brew install weasyprint`.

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
npm run build
```

## Buscar ofertas reales

Deja `ENCAJA_CONFIG=development` y `DEMO_MODE=false`. Arranca la aplicación, crea una cuenta, sube un CV y busca `Python`. Con la configuración inicial, Flask consulta la [API pública de Himalayas](https://himalayas.app/api) sin claves. Busca puestos remotos abiertos a residentes en España y envía únicamente las palabras clave y el país. El número de vacantes cambia. En caso de error se muestra el aviso del portal.

Al pulsar «Adaptar mi CV», el análisis local calcula la similitud TF-IDF entre la oferta y cada sección, conserva el perfil inicial y destaca las tecnologías coincidentes de las listas reconocidas. El texto se queda en el servidor. Si no hay cambios justificados, el borrador conserva el original. Tras revisarlo puedes descargar el PDF y abrir la oferta en el portal.

### Añadir proveedores opcionales

Rellena las variables que necesites en `backend/.env`. Con `arrancar.cmd` Flask se recarga al guardar el archivo. Si lo has arrancado manualmente, reinícialo. Actualiza la página para ver los nuevos proveedores. No introduzcas credenciales en React. El archivo `.env` está excluido de Git.

| Servicio | Variables | Dónde conseguirlas |
| --- | --- | --- |
| Gemini para adaptar el CV con IA | `GEMINI_API_KEY` | [Google AI Studio](https://aistudio.google.com/apikey). Crea una clave para tu proyecto. |
| Adzuna para buscar también por ciudad | `ADZUNA_APP_ID` y `ADZUNA_APP_KEY` | [Registro de Adzuna](https://developer.adzuna.com/signup). Copia el identificador y la clave de la aplicación. |
| InfoJobs para buscar también por provincia | `INFOJOBS_CLIENT_ID` y `INFOJOBS_CLIENT_SECRET` | [InfoJobs Developers](https://developer.infojobs.net/). Inicia sesión y registra una aplicación para obtener las credenciales de desarrollador. |

`GET /api/health` indica el modo de ejecución, los portales configurados y si existe una clave de Gemini. Para comprobar el acceso a un portal, selecciónalo y haz una búsqueda. Para probar Gemini usa el [CV sintético](backend/tests/fixtures/cv_ejemplo_sintetico.pdf), abre una oferta real, selecciona «Google Gemini» y confirma el tratamiento externo. Una clave configurada puede carecer de acceso o de cuota. Si Gemini falla, el usuario decide si quiere volver a intentarlo o usar el análisis local.

## Demostración de clase sin red

Este modo se activa exclusivamente en el servidor. Pon `DEMO_MODE=true` en `backend/.env` y reinicia Flask. Para volver a las ofertas reales, restaura `DEMO_MODE=false` y reinicia.

1. Crea una cuenta en [Encaja](http://localhost:5173) y sube el [CV sintético](backend/tests/fixtures/cv_ejemplo_sintetico.pdf).
2. Busca `Python` y deja ambos portales de ejemplo activos.
3. En una cuenta nueva aparecen tres ofertas ficticias. Descarta una y abre la de Python y Flask. El descarte persiste para tu cuenta.
4. Pulsa «Adaptar mi CV». Compara los fragmentos resaltados y sus líneas de origen. Docker figura entre los términos ausentes y queda fuera del borrador.
5. Marca «He revisado el CV» y descarga el PDF. La oferta ficticia se abre en un diálogo local. Con un anuncio real se abre el portal y se facilita un enlace manual. Encaja nunca envía la candidatura.

## Cómo se prepara una candidatura

Las rutas exigen el JWT de la sesión. El frontend conserva los filtros y resultados de la última búsqueda en la pestaña y recupera el original mediante `GET /api/cv/<cv_id>`.

| Ruta | Ejemplo de entrada | Resultado |
| --- | --- | --- |
| `POST /api/offers/<offer_id>/dismiss` | `{}` | 204 incluso si ya estaba descartada. |
| `POST /api/apply/<offer_id>` | `{"cv_id": 1, "method": "local"}` o `{"cv_id": 1, "method": "gemini", "external_consent": true}` | La respuesta indica el método utilizado. `application` contiene el borrador, su identificador, `draft_version` y `changes`. Una nueva preparación de la misma oferta y CV invalida la aprobación anterior. |
| `POST /api/applications/<id>/review` | `{"draft_version": 1, "confirmed": true}` | Aprueba la versión guardada en Flask. Una versión antigua devuelve 409. |
| `GET /api/applications/<id>/pdf?version=1` | El parámetro opcional evita descargar otra versión desde una pestaña antigua. | PDF adjunto generado desde `approved_text`. Sin aprobación responde 409. |

El modelo predeterminado de `GEMINI_MODEL` es `gemini-3.5-flash-lite`, según la [guía de modelos de Google](https://ai.google.dev/gemini-api/docs/deprecations). El envío a Gemini exige consentimiento previo. Las ofertas ficticias siempre usan la adaptación local.

En [adaptation.py](backend/app/services/adaptation.py) Flask reserva la cabecera y los datos de contacto detectados. [Gemini](backend/app/services/gemini.py) recibe la oferta y secciones numeradas del CV. Redacta el perfil a partir de las secciones que cita, reformula las tareas de cada puesto o proyecto y agrupa las habilidades por área. Conserva los bloques identificados como formación, idiomas y certificaciones. La pantalla de revisión muestra el motivo de los cambios y las líneas de origen.

Flask comprueba las referencias, las cifras y las tecnologías reconocidas. Cuando hay texto nuevo, una segunda consulta a Gemini contrasta cada fragmento con sus fuentes originales sin incluir la oferta. Ambas peticiones consumen cuota. Si el modelo predeterminado devuelve un error 503, se reintenta una vez con Gemini 3.1 Flash Lite y se indica en pantalla.

Si la comprobación rechaza una reformulación, se conserva esa sección del original y se avisa al usuario. Una respuesta mal formada, referencias inválidas o el rechazo de todas las reformulaciones bloquean el borrador. El filtrado de contactos y la verificación pueden fallar, así que revisa el original antes de compartirlo y el borrador antes de aprobarlo. El porcentaje de similitud de la búsqueda siempre corresponde al CV original.

La [prueba del recorrido](backend/tests/test_apply.py) usa respuestas simuladas de Gemini. Genera un PDF real y vuelve a leerlo con pdfplumber para comprobar que conserva el texto aprobado, las fechas y las tildes.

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
