# Encaja

**Encaja ayuda a buscar empleo a partir de tu CV.** Subes tu currículum en PDF y la aplicación busca ofertas en varios portales y las ordena según lo que se parecen a tu perfil. Al elegir una oferta, te propone una versión del CV adaptada a ese puesto. La revisas, la descargas en PDF y completas tú la candidatura en el portal.

Es un proyecto docente hecho por tres estudiantes para aprender **Flask**: una API REST en Python con un frontend en **React + Vite**. Este README explica qué hace la aplicación, cómo arrancarla y cómo funciona por dentro, para quien llegue al repositorio sin haber visto la presentación.

> Encaja **nunca envía candidaturas** ni inicia sesión en los portales. Solo prepara el CV y abre la oferta original. Tampoco sabe si al final te has presentado.

## Índice

1. [Qué hace la aplicación](#qué-hace-la-aplicación)
2. [Arranque](#arranque)
3. [Demostración sin red](#demostración-sin-red)
4. [Cómo funciona por dentro](#cómo-funciona-por-dentro)
   - [Arquitectura y recorrido de una petición](#arquitectura-y-recorrido-de-una-petición)
   - [Flask en este proyecto](#flask-en-este-proyecto)
   - [Lectura del CV](#lectura-del-cv)
   - [Búsqueda de ofertas](#búsqueda-de-ofertas)
   - [Cálculo del encaje con TF-IDF](#cálculo-del-encaje-con-tf-idf)
   - [Adaptación del CV](#adaptación-del-cv)
   - [Sugerencias para mejorar el CV](#sugerencias-para-mejorar-el-cv)
   - [Revisión y descarga](#revisión-y-descarga)
5. [Referencia de la API](#referencia-de-la-api)
6. [Configuración](#configuración)
7. [Pruebas](#pruebas)
8. [Estructura del repositorio](#estructura-del-repositorio)
9. [Limitaciones conocidas e ideas de mejora](#limitaciones-conocidas-e-ideas-de-mejora)
10. [Convenciones para seguir desarrollando](#convenciones-para-seguir-desarrollando)

## Qué hace la aplicación

| Pantalla | Qué ocurre |
| --- | --- |
| **Acceso** | Registro e inicio de sesión con correo y contraseña. |
| **Subir CV** | Arrastras un PDF. Encaja extrae el texto y muestra las habilidades, la experiencia y la formación que detecta, y puedes comprobar el texto extraído completo. Después eliges el puesto, la ubicación, la modalidad y los portales de búsqueda. |
| **Ofertas** | Las ofertas encontradas, ordenadas de mayor a menor encaje. Cada una muestra el porcentaje de similitud, las competencias que coinciden con tu CV y las que no aparecen en él. Un resumen indica lo más pedido en la búsqueda que no está en tu CV («AWS · 7 de 10»). Puedes descartar una oferta para que no vuelva a salir en tus búsquedas. |
| **Revisar y descargar** | Encaja propone un CV adaptado a la oferta y lo compara con el original, resaltando y explicando cada cambio. Además, te da sugerencias en lenguaje natural: qué competencias de la oferta faltan en tu CV, cuáles conviene demostrar con experiencia y qué reforzar en el perfil. Tras marcar «He revisado el CV» se descarga el PDF y se abre la oferta en el portal. |

## Arranque

Se recomienda Python 3.13 y Node.js 22.12 o posterior, de la rama 22 o 24. La versión fijada de scikit-learn necesita como mínimo Python 3.12.

### Arranque rápido en Windows

Doble clic en `arrancar.cmd`, o desde una terminal en la raíz del repositorio:

```powershell
.\arrancar.cmd                 # instala lo necesario, migra y abre Flask + React
.\arrancar.cmd -SoloInstalar   # solo instala y migra
.\arrancar.cmd -Pruebas        # instala y ejecuta las pruebas del backend y del frontend
```

El [script de arranque](scripts/arrancar.ps1) hace lo siguiente:

- crea `backend/.venv` e instala `requirements.txt`;
- genera `backend/.env` con claves aleatorias si no existe;
- aplica las migraciones;
- ejecuta `npm install` si hace falta.

Flask se recarga solo al guardar un archivo, también el `.env`. Para detener la aplicación, cierra las ventanas de los dos servidores.

La descarga en PDF usa WeasyPrint, que necesita la biblioteca Pango. En Windows x64, si falta, el script descarga el [paquete oficial de WeasyPrint 70.0](https://github.com/Kozea/WeasyPrint/releases/tag/v70.0), comprueba su SHA-256 y lo extrae en `backend/.venv/pango`. La primera instalación necesita conexión. El script también reconoce Pango instalado con MSYS2 UCRT64 o en la ruta de `WEASYPRINT_DLL_DIRECTORIES`.

### Instalación manual

#### Backend (Flask)

Prepara primero [las dependencias de WeasyPrint](https://doc.courtbouillon.org/weasyprint/stable/first_steps.html):

- **Windows:** usa el arranque rápido, o instala [MSYS2](https://www.msys2.org/) y ejecuta `pacman -S mingw-w64-ucrt-x86_64-pango` en la consola UCRT64.
- **Debian o Ubuntu:** `sudo apt install libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz-subset0`.
- **macOS:** `brew install weasyprint`.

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

> Usamos `python -m pip` y `python -m flask` en lugar de `pip` y `flask` porque en Windows, Smart App Control puede bloquear los ejecutables `pip.exe` y `flask.exe` del entorno virtual («An Application Control policy has blocked this file»). No hace falta desactivar la seguridad de Windows. Si `activate` falla, usa directamente `.venv\Scripts\python.exe -m ...`.

#### Frontend (React)

```bash
cd frontend
npm install
npm run dev                       # http://localhost:5173
npm test
npm run build
```

### Primera prueba con ofertas reales

Deja `ENCAJA_CONFIG=development` y `DEMO_MODE=false`. Arranca la aplicación, crea una cuenta, sube un CV y busca `Python`. Sin configurar ninguna clave, Flask consulta la [API pública de Himalayas](https://himalayas.app/api). Busca empleo remoto abierto a residentes en España y solo envía las palabras clave y el país. El número de vacantes cambia con el tiempo. Si el portal falla, se muestra su aviso.

Si Flask da el error de que ya hay otro servidor de Vite en marcha («Found another Vite dev process»), ya tienes el frontend abierto en otra terminal. Usa http://localhost:5173 o cierra ese proceso antes de volver a arrancarlo.

## Demostración sin red

El modo demostración usa ofertas ficticias preparadas y no necesita conexión ni claves. Es el más seguro para enseñar la aplicación en clase. Se activa solo en el servidor: pon `DEMO_MODE=true` en `backend/.env` y reinicia Flask. Para volver a las ofertas reales, pon `DEMO_MODE=false` y reinicia.

1. Crea una cuenta en http://localhost:5173 y sube el [CV sintético](backend/tests/fixtures/cv_ejemplo_sintetico.pdf).
2. Busca `Python` y deja activos los dos portales de ejemplo. Si marcas «Simular fallo» en uno de ellos, verás que los resultados del otro siguen apareciendo.
3. En una cuenta nueva aparecen tres ofertas ficticias. Descarta una y abre la de Python y Flask. El descarte se guarda para tu cuenta.
4. Pulsa «Adaptar mi CV». Compara los fragmentos resaltados con sus líneas de origen. Docker no se añade al borrador: aparece en las sugerencias, para que decidas si lo añades tú o si te conviene aprenderlo.
5. Marca «He revisado el CV» y descarga el PDF. La oferta ficticia se abre en un diálogo dentro de la aplicación. Con una oferta real se abriría el portal, con un enlace manual por si el navegador bloquea la pestaña.

## Cómo funciona por dentro

### Arquitectura y recorrido de una petición

React se encarga de la interfaz. Flask valida, aplica las reglas y habla con los servicios externos. Las claves de los proveedores solo existen en el servidor.

```mermaid
flowchart LR
    U[Navegador<br/>React + Vite] -- "JSON + token JWT" --> F[Flask<br/>blueprints]
    F --> S[services/<br/>lógica sin Flask]
    S --> DB[(SQLite<br/>SQLAlchemy)]
    S --> P[Portales de empleo<br/>Himalayas · Adzuna · InfoJobs]
    S --> G[Google Gemini<br/>opcional]
    F -- "JSON o PDF" --> U
```

Así viaja una búsqueda de ofertas:

```mermaid
sequenceDiagram
    participant R as React (SubirCV)
    participant B as Blueprint offers
    participant P as Portales
    participant T as ranking.py
    participant D as SQLite
    R->>B: POST /api/offers/search {cv_id, puesto, ...} + JWT
    B->>B: identidad desde el token, comprueba que el CV es suyo
    B->>P: consulta cada portal por separado
    P-->>B: ofertas, o un aviso si un portal falla
    B->>D: guarda las ofertas sin duplicados y lee los descartes
    B->>T: CV + ofertas
    T-->>B: puntuación y competencias de cada oferta
    B-->>R: ofertas ordenadas, avisos y nota explicativa
```

### Flask en este proyecto

Estas son las ideas de Flask que usa el proyecto y dónde verlas:

| Concepto | Qué hace aquí | Dónde |
| --- | --- | --- |
| **Factoría `create_app()`** | Construye una aplicación nueva en cada llamada con la configuración elegida: desarrollo, pruebas o demostración. Las pruebas crean la suya con SQLite en memoria, sin tocar la base de datos real. | [app/\_\_init\_\_.py](backend/app/__init__.py), [config.py](backend/app/config.py) |
| **Extensiones** | `db`, `migrate`, `jwt` y `cors` se crean sin aplicación y se conectan después con `init_app`. Así los modelos y las rutas pueden importarlas sin importaciones circulares. | [extensions.py](backend/app/extensions.py) |
| **Blueprints** | Un módulo de rutas por área: `auth`, `cv`, `offers`, `apply` y `applications`. Cada uno se registra con su prefijo, por ejemplo `/api/cv`. | `backend/app/*/routes.py` |
| **Rutas finas, lógica en `services/`** | Las rutas validan la petición y construyen la respuesta. La lógica (leer PDF, buscar, puntuar, generar PDF) está en `services/` y no depende de Flask, así que se prueba por separado. | [services/](backend/app/services/) |
| **Autenticación con JWT** | Al iniciar sesión, Flask devuelve un token firmado. El frontend lo envía en cada petición y la identidad del usuario sale siempre del token, nunca del cuerpo de la petición. | [auth/routes.py](backend/app/auth/routes.py), [security.py](backend/app/security.py) |
| **Errores en JSON** | Todos los errores tienen la forma `{"error": {"code", "message"}}`. El frontend decide qué hacer a partir del `code`, no del texto. | [errors.py](backend/app/errors.py) |
| **ORM y migraciones** | Los modelos se definen en Python con SQLAlchemy y Flask-Migrate (Alembic) versiona el esquema. Por defecto se usa SQLite, un único archivo en `backend/instance/encaja.db`. | [models.py](backend/app/models.py), [migrations/](backend/migrations/) |
| **CORS** | Solo el origen del frontend configurado puede llamar a la API desde el navegador. | `FRONTEND_ORIGIN` en `.env` |

Los datos se guardan en cinco modelos:

| Modelo | Qué guarda |
| --- | --- |
| `User` | El correo y el hash de la contraseña. La contraseña nunca se guarda en claro. |
| `CV` | El texto extraído del PDF y las secciones detectadas. Cada subida crea una versión nueva. El original no se modifica nunca. |
| `Offer` | Las ofertas normalizadas. La pareja portal + identificador externo evita duplicados. No guarda ninguna puntuación, porque el encaje depende de cada búsqueda. |
| `Dismissal` | Las ofertas que cada usuario ha descartado. |
| `Application` | La preparación de una candidatura: borrador, cambios, versión y texto aprobado. |

### Lectura del CV

[pdf_parser.py](backend/app/services/pdf_parser.py) usa **pdfplumber** para extraer el texto. Valida el tamaño, el formato y si el PDF está cifrado, dañado o es solo una imagen escaneada. En esos casos explica cómo conseguir una copia con texto seleccionable.

Hay tres detalles que conviene conocer:

- **Texto justificado.** pdfplumber separa las palabras según la distancia entre letras. Su margen por defecto, 3 puntos, pega las palabras de los CV justificados (por ejemplo, los hechos con LaTeX), donde los espacios pueden medir menos. Por eso usamos `X_TOLERANCE = 1.5`. Sin ese ajuste salían textos como «materiasanalíticascomomatemáticas», que además estropeaban el cálculo del encaje.
- **Secciones detectadas.** Se reconocen los encabezados habituales (Habilidades, Experiencia, Formación y sus variantes en inglés) y se agrupa el contenido:
  - En **habilidades** se quita la categoría («Herramientas y CI/CD: …»), el punto final, las frases largas y los duplicados.
  - En **experiencia y formación** se agrupan las líneas en entradas con título, fechas, empresa o centro, y detalles. Una entrada nueva empieza cuando aparece otro rango de fechas, o después de una línea que solo contiene fechas. Las frases que el PDF cortó por el margen se vuelven a unir.

  Son reglas sobre el formato habitual de un CV y alguna plantilla poco común puede no encajar.
- **El texto completo se guarda línea a línea.** Las secciones agrupadas solo sirven para mostrarlas. La adaptación trabaja con el texto original y sus números de línea, para poder señalar de dónde sale cada cambio.

### Búsqueda de ofertas

Cada portal tiene su propio cliente en `services/` y todos devuelven el mismo formato de oferta. Si la oferta no indica la modalidad, queda como «desconocida». Los portales se consultan por separado, cada uno con su tiempo de espera. Si uno falla, los demás siguen mostrando resultados con un aviso, y la aplicación distingue entre «ningún portal respondió» y «la búsqueda no tiene resultados».

| Portal | Necesita | Situación en diciembre de 2026 |
| --- | --- | --- |
| **Himalayas** | Nada | Funciona sin claves. Solo publica empleo remoto. |
| **Adzuna** | `ADZUNA_APP_ID` y `ADZUNA_APP_KEY` | Hay que registrarse en [developer.adzuna.com](https://developer.adzuna.com/signup) y activar la cuenta desde el correo. El panel muestra el Application ID y la Application Key. **Sin pagar solo hay 25 llamadas de prueba en total**, y cada búsqueda con Adzuna marcado gasta una. No hace falta añadir tarjeta para la práctica. |
| **InfoJobs** | `INFOJOBS_CLIENT_ID` e `INFOJOBS_CLIENT_SECRET` | El cliente está hecho y probado con respuestas simuladas, pero **InfoJobs tiene cerrado el registro de aplicaciones nuevas** en [developer.infojobs.net](https://developer.infojobs.net/). Si lo reabren, basta con poner las dos claves en el `.env`. |
| **Demostración** | `DEMO_MODE=true` | Ofertas ficticias que imitan a Adzuna e InfoJobs, con la opción de simular el fallo de un portal. |

`GET /api/health` indica el modo de ejecución, los portales configurados y si hay una clave de Gemini. Que un portal aparezca ahí solo significa que hay claves en el `.env`. Para saber si funcionan, haz una búsqueda.

### Cálculo del encaje con TF-IDF

El porcentaje de encaje mide **lo parecido que es el texto de tu CV al texto de cada oferta**. Lo calcula [ranking.py](backend/app/services/ranking.py) con **TF-IDF** y la **similitud del coseno**, usando scikit-learn.

**La idea, paso a paso:**

1. **Convertir cada documento en números.** El CV y cada oferta pasan a ser un vector: una lista con un peso para cada palabra o pareja de palabras.
2. **TF (frecuencia del término).** Cuantas más veces aparece una palabra en un documento, más peso tiene en ese documento.
3. **IDF (frecuencia inversa de documento).** Las palabras que aparecen en muchos documentos de la búsqueda pesan poco. Si buscas «desarrollador», esa palabra sale en todas las ofertas y no sirve para distinguirlas. «Flask», que solo sale en una, pesa mucho.
4. **Similitud del coseno.** Se compara la *dirección* de los vectores del CV y de cada oferta, no su longitud. Así un CV largo no sale ganando solo por tener más palabras. El resultado, entre 0 y 1, se multiplica por 100.

**Un ejemplo real** calculado con el código del proyecto. El CV es «Desarrolladora backend con Python, Flask y SQL. APIs REST con Flask.»:

| Oferta | Encaje | Coincidencias | No detectados en el CV |
| --- | --- | --- | --- |
| Backend Python: «Python, Flask y Docker.» | 40,6 % | Python, Flask, Backend | Docker |
| Backend Java: «Java, Spring Boot y SQL.» | 8,1 % | SQL, Backend | Java, Spring Boot |
| Camarero: «Atención en sala.» | 0 % | — | — |

**Qué tiene de particular nuestra implementación:**

- **Un único vectorizador por búsqueda.** Se ajusta con el CV y todas las ofertas de esa búsqueda, para que todos los documentos se midan con el mismo vocabulario.
- **Tokenizador adaptado a tecnologías.** Uno estándar convertiría «C++» en «c» y «.NET» en «net». El nuestro conserva C++, C#, .NET, Node.js, CI/CD y TCP/IP.
- **Palabras y parejas de palabras.** Se usan palabras sueltas y parejas («Spring Boot», «machine learning»).
- **Palabras vacías.** Se descartan las del español y del inglés, y también el relleno típico de las ofertas («buscamos», «ofrecemos», «incorporación»…).
- **Orden estable.** Se ordena por la puntuación sin redondear y, en caso de empate, siempre con el mismo criterio.

**Las competencias que se muestran (los chips) solo son competencias reconocidas.** La puntuación usa todas las palabras, pero en «Coincidencias» y «No detectados en el CV» solo aparecen las tecnologías y competencias de una lista conocida: `KNOWN_SKILLS` en [offers_common.py](backend/app/services/offers_common.py) más unos términos generales en `ranking.py`, como IA, Cloud o DevOps. El motivo es que **el IDF mide lo *distintiva* que es una palabra, no lo *importante* que es**. Antes, los chips se completaban con las palabras de mayor peso, y salían «flexible», «grandes» o «sólidos» solo porque aparecían en una única oferta. Mostrarlas como «No detectados en el CV» sugería una carencia que no existe. Para que se reconozca una competencia nueva, añádela a una de esas dos listas.

**Cómo interpretar el porcentaje:**

- **Mide parecido de texto, no la probabilidad de que te contraten.** Un 70 % no significa un 70 % de opciones. La aplicación lo advierte en «¿Qué mide el encaje?».
- **Las puntuaciones suelen ser bajas** (10–40 %), porque un CV habla de muchas más cosas que una oferta y cada uno usa su propio vocabulario. Lo que importa es el **orden** entre ofertas, no el número.
- **Depende de la búsqueda.** El IDF se calcula con las ofertas de esa búsqueda, así que la misma oferta puede tener otra puntuación en una búsqueda diferente: cambia qué palabras son raras.
- **Que una palabra no aparezca no demuestra que no tengas esa habilidad.** Puede que la tengas y la hayas descrito con otras palabras.
- Si el CV o las ofertas no tienen vocabulario útil, se muestra «Sin datos suficientes».

### Adaptación del CV

Al abrir una oferta, el usuario elige cómo adaptar su CV ([adaptation.py](backend/app/services/adaptation.py)):

| Método | Qué hace | Datos que salen del servidor |
| --- | --- | --- |
| **Análisis local** | Separa en «Habilidades destacadas» las que pide la oferta y acorta algunas expresiones («con el fin de» → «para»). **Respeta el orden del CV** y no reescribe frases: lo que no puede reformular lo propone como [sugerencia](#sugerencias-para-mejorar-el-cv). | Ninguno |
| **Google Gemini** | Redacta un perfil para el puesto, reformula las tareas de cada puesto o proyecto y agrupa las habilidades por área. | La oferta y las secciones del CV, **sin los datos de contacto detectados**. Exige consentimiento expreso. |

Las ofertas ficticias usan siempre el análisis local. El modelo de Gemini se configura con `GEMINI_MODEL` (por defecto `gemini-3.5-flash-lite`). Si devuelve un error 503, se reintenta una vez con Gemini 3.1 Flash Lite y se avisa en pantalla.

**La adaptación no puede inventar.** La respuesta de Gemini se comprueba antes de enseñarla:

- Cada fragmento adaptado debe citar las líneas del CV original de las que sale.
- Flask rechaza las cifras, fechas, niveles («senior», «experto»), certificaciones y tecnologías que no estén en el original. Si la oferta pide Docker y el CV no lo menciona, Docker no se añade.
- Una segunda consulta a Gemini contrasta cada reformulación con sus fuentes, sin incluir la oferta. Las dos consultas consumen cuota.
- Si una reformulación no se puede justificar, se conserva esa sección del original y se avisa. Si la respuesta está mal formada o se rechaza todo, el borrador se bloquea y se puede reintentar o usar el análisis local.

El filtrado de contactos y estas comprobaciones pueden fallar. Por eso la aplicación no promete veracidad automática y siempre exige revisión humana. El porcentaje de encaje que se muestra corresponde al CV original.

### Sugerencias para mejorar el CV

Al preparar una candidatura, [suggestions.py](backend/app/services/suggestions.py) genera consejos en lenguaje natural dirigidos a la persona. **Nunca se añaden al CV por su cuenta**: solo tú sabes si dominas una competencia. Así se respeta la regla de no inventar y, a la vez, se te ayuda a decidir qué destacar o qué aprender. Funcionan sin Gemini, también en el modo demostración.

| Tipo | Cuándo aparece | Ejemplo |
| --- | --- | --- |
| **Lo que pide la oferta y no está en tu CV** | La oferta menciona una competencia que no aparece en ninguna parte del CV. | «La oferta menciona AWS y Kubernetes, que no aparecen en tu CV. Si tienes experiencia con alguna, añádela indicando en qué proyecto o trabajo. Las que no domines son buenas candidatas para aprender…» |
| **Demuestra dónde lo has usado** | Coincide con la oferta, pero solo figura en la lista de habilidades, no en la experiencia ni en los proyectos. | «Python y SQL coinciden con la oferta, pero solo figuran en tu lista de habilidades. Si las has usado en algún proyecto o empleo, cuéntalo en esa sección…» |
| **Refuerza tu perfil** | Está en tu experiencia, pero el perfil, que es lo primero que se lee, no la menciona. | «Tu perfil no menciona Flask ni Docker, que pide la oferta y aparecen en tu experiencia…» |

Junto a cada competencia que falta se indica **en cuántas ofertas de tu búsqueda aparece** («AWS · 7 de 10 ofertas»), y se ordenan de más a menos pedida. Ese recuento sale de `POST /api/offers/search` (`missing_summary`) y da fundamento al consejo de aprender algo: no es lo mismo una competencia que pide una oferta que una que piden siete de cada diez. La pantalla de ofertas muestra el mismo resumen para toda la búsqueda.

Las sugerencias usan el mismo vocabulario de competencias reconocidas que los chips del encaje, así que nunca proponen palabras como «flexible». Algunos sinónimos cuentan como una sola competencia: «inteligencia artificial» equivale a «IA».

### Revisión y descarga

- La pantalla de revisión muestra el original y el borrador uno al lado del otro, resalta las líneas cambiadas y explica cada cambio con sus líneas de origen.
- La descarga solo se habilita tras marcar «He revisado el CV». El servidor aprueba esa versión concreta del borrador. Si el borrador cambia después, la aprobación anterior deja de valer. Si llega una aprobación de una versión antigua, por ejemplo desde otra pestaña, se rechaza.
- El PDF se genera con una plantilla **Jinja2** ([cv.html](backend/app/templates/cv.html)) y **WeasyPrint**, a partir del texto aprobado y sin volver a llamar a Gemini. La plantilla escapa el contenido y no carga recursos externos.
- Tras la descarga se abre la oferta original. Encaja no marca la candidatura como enviada.

## Referencia de la API

Todas las rutas, salvo el registro, el inicio de sesión y `health`, exigen el token JWT en la cabecera `Authorization: Bearer <token>`. Un recurso de otro usuario responde igual que uno inexistente (404), para no revelar qué identificadores existen.

| Método y ruta | Entrada | Resultado |
| --- | --- | --- |
| `GET /api/health` | — | Modo, portales configurados y si hay clave de Gemini. |
| `POST /api/auth/register` | `{"email", "password"}` (mínimo 8 caracteres) | Usuario creado, sin el hash. |
| `POST /api/auth/login` | `{"email", "password"}` | `access_token` y datos del usuario. |
| `GET /api/auth/me` | — | Usuario de la sesión. |
| `POST /api/cv` | PDF en `multipart/form-data` (campo `file`) | CV nuevo con su texto, secciones y versión. |
| `GET /api/cv` | — | CV del usuario, del más reciente al más antiguo. |
| `GET /api/cv/<cv_id>` | — | Un CV del usuario. |
| `POST /api/offers/search` | `{"cv_id", "puesto", "ubicacion", "modalidad", "sources"}` | Ofertas ordenadas con `score`, `matched_terms` y `missing_terms`, avisos por portal, nota explicativa y `missing_summary` (competencias que faltan en el CV y en cuántas ofertas aparecen). |
| `POST /api/offers/<offer_id>/dismiss` | `{}` | 204, también si ya estaba descartada. |
| `POST /api/apply/<offer_id>` | `{"cv_id": 1, "method": "local"}` o `{"cv_id": 1, "method": "gemini", "external_consent": true}` | Borrador con `draft_version` y `changes`, método usado, avisos y `suggestions` (`tipo`, `terminos`, `mensaje`). Repetirlo para la misma oferta y CV invalida la aprobación anterior. |
| `POST /api/applications/<id>/review` | `{"draft_version": 1, "confirmed": true}` | Aprueba esa versión. Una versión antigua devuelve 409. |
| `GET /api/applications/<id>/pdf?version=1` | `version` es opcional y evita descargar otra versión desde una pestaña antigua. | PDF generado a partir del texto aprobado. Sin aprobación devuelve 409. |

## Configuración

La configuración está en `backend/.env`, que no se sube a Git. Tienes una plantilla en [.env.example](backend/.env.example). Las claves nunca van en React.

| Variable | Para qué sirve |
| --- | --- |
| `ENCAJA_CONFIG` | `development`, `testing` o `demo`. |
| `SECRET_KEY`, `JWT_SECRET_KEY` | Claves para firmar la sesión y los tokens. Usa cadenas largas y aleatorias. `arrancar.cmd` las genera. |
| `JWT_EXPIRES_MINUTES` | Duración de la sesión (120 por defecto). |
| `DATABASE_URL` | Base de datos. Vacía equivale a `backend/instance/encaja.db`. |
| `FRONTEND_ORIGIN` | Origen permitido por CORS (`http://localhost:5173`). |
| `MAX_CV_MB` | Tamaño máximo del PDF (5 MB). |
| `DEMO_MODE` | `true` para usar las ofertas ficticias sin red. |
| `ADZUNA_APP_ID`, `ADZUNA_APP_KEY`, `ADZUNA_COUNTRY` | Adzuna (opcional). |
| `INFOJOBS_CLIENT_ID`, `INFOJOBS_CLIENT_SECRET` | InfoJobs (opcional). |
| `GEMINI_API_KEY`, `GEMINI_MODEL`, `GEMINI_TIMEOUT_SECONDS` | Gemini (opcional). Crea la clave en [Google AI Studio](https://aistudio.google.com/apikey). |
| `PROVIDER_TIMEOUT_SECONDS` | Tiempo máximo de espera por portal (8 segundos). |

En el frontend, `VITE_API_URL` en `frontend/.env` indica la dirección de la API (`http://localhost:5000/api` por defecto).

## Pruebas

```bash
cd backend && python -m pytest     # backend
cd frontend && npm test            # frontend
```

Las pruebas no necesitan claves ni conexión: los portales y Gemini se sustituyen por respuestas simuladas. Cubren, entre otras cosas:

- **Aislamiento:** un usuario no puede ver ni descargar los datos de otro.
- **PDF:** los archivos dañados, cifrados o sin texto se rechazan, el texto justificado no pega palabras y las secciones se agrupan bien.
- **Encaje:** el orden de las ofertas, la conservación de C++, C# o .NET y que los chips solo muestren competencias reconocidas.
- **Portales:** que un fallo de un portal no tumba la búsqueda.
- **Adaptación:** que se rechace una adaptación que inventa una certificación y que el análisis local respete el orden del CV.
- **Sugerencias:** los tres tipos, el recuento por búsqueda, los sinónimos y que lo que falta nunca acabe en el borrador.
- **Aprobación:** que no se descargue un borrador sin aprobar ni una versión antigua.
- **PDF final:** el recorrido completo genera un PDF real y vuelve a leerlo para comprobar que conserva el texto aprobado, las fechas y las tildes.

Los datos de las pruebas son ficticios. No subas CV reales: el `.gitignore` excluye los PDF salvo los de `backend/tests/fixtures/`.

## Estructura del repositorio

```
backend/
  wsgi.py                   punto de entrada (create_app)
  app/__init__.py           factoría: extensiones, CORS, errores y blueprints
  app/config.py             entornos development | testing | demo
  app/extensions.py         db, migrate, jwt, cors
  app/models.py             User, CV, Offer, Dismissal, Application
  app/errors.py             errores JSON {"error": {"code", "message"}}
  app/security.py           current_user_id() y get_owned_or_404()
  app/auth/routes.py        registro, inicio de sesión y usuario actual
  app/cv/routes.py          subida y consulta de CV
  app/offers/routes.py      búsqueda multiportal y descartes
  app/apply/routes.py       preparación, aprobación y descarga
  app/services/
    pdf_parser.py           extracción del texto y secciones del CV
    himalayas.py, adzuna.py, infojobs.py, demo_offers.py
    offers_common.py        formato común de oferta y competencias conocidas
    ranking.py              TF-IDF y similitud del coseno
    suggestions.py          sugerencias en lenguaje natural para mejorar el CV
    adaptation.py, gemini.py  adaptación local o con Gemini y sus comprobaciones
    pdf_export.py           PDF con Jinja2 y WeasyPrint
  app/templates/cv.html     plantilla del PDF
  migrations/               esquema versionado (Flask-Migrate / Alembic)
  tests/                    pruebas con datos ficticios
frontend/
  src/api/                  cliente HTTP común y llamadas por área
  src/context/AuthContext.jsx  sesión del usuario
  src/pages/                Login, SubirCV, Ofertas, DetalleOferta
  src/components/           tarjetas de oferta, comparación de versiones…
scripts/arrancar.ps1        instalación y arranque en Windows
agente.md                   guía original del proyecto y criterios de aceptación
```

## Limitaciones conocidas e ideas de mejora

Son decisiones o pendientes conocidos, útiles si alguien continúa el proyecto:

- **El borrador no se puede editar a mano.** Solo se aprueba o se genera otro. El modelo ya lo admite con `Application.update_draft()`, que invalida la aprobación. Faltan una ruta y un campo de texto en la revisión.
- **Filtrar por modalidad descarta las ofertas de modalidad desconocida.** Al buscar «Remoto» o «Híbrido» pueden desaparecer ofertas que no lo indican. Para ver todo, busca con «Cualquiera».
- **El detalle de una oferta depende de la última búsqueda**, que se guarda en la pestaña del navegador. No existe `GET /api/offers/<id>`, así que no se puede abrir una oferta con un enlace directo.
- **La agrupación de secciones del CV usa reglas sobre el formato.** Un puesto sin fechas se juntaría con el anterior.
- **El análisis local no reformula frases.** Destaca habilidades y da sugerencias. Para reescribir el CV hace falta Gemini.
- **Las sugerencias se basan en una lista fija de competencias** y en detectar en qué sección del CV aparece cada una. Si la plantilla del CV no tiene encabezados reconocibles, solo se muestran las competencias que faltan.
- **La lista de competencias para los chips es fija.** Las de dominios poco técnicos se reconocen peor.
- **La ruta de descartes usa una función exclusiva de SQLite** (`sqlalchemy.dialects.sqlite.insert`). Para usar PostgreSQL bastaría con cambiar `DATABASE_URL` y esa línea.
- **El token de sesión se guarda en `localStorage`.** Es habitual en proyectos así, pero un fallo XSS lo expondría. No hay límite de intentos en el inicio de sesión.
- **Los portales cambian.** Adzuna limita mucho la cuenta gratuita y InfoJobs tiene cerrado el registro. Comprueba su situación antes de depender de ellos.

## Convenciones para seguir desarrollando

- **Identidad:** se obtiene del JWT con `current_user_id()`, nunca del cuerpo de la petición.
- **Propiedad:** para leer un recurso privado usa `get_owned_or_404(Modelo, id)`.
- **Errores:** lanza `ApiError(status, "codigo_estable", "Mensaje para el usuario")`. Algunos códigos en uso: `correo_invalido`, `contrasena_corta`, `correo_ya_registrado`, `credenciales_invalidas`, `no_autenticado`, `token_invalido`, `sesion_caducada`, `recurso_no_encontrado`, `archivo_demasiado_grande`, `error_interno`.
- **Lógica nueva:** va en `services/`, sin depender de Flask, con sus pruebas.
- **Frontend:** importa `api` de `src/api/client.js` (`get`, `post`, `postForm` para el PDF del CV y `download` para el PDF final). Los errores llegan como `ApiError` con `code` y `message`. Muéstralos con `<ErrorMessage>`.
- **Esquema:** tras cambiar `models.py`, ejecuta `python -m flask --app wsgi db migrate -m "descripción"` y sube la migración generada.
- **Aprobación:** exporta solo si `is_approved` y usa `approved_text`.

## Licencia

[MIT](LICENSE).
