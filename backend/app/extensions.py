"""Extensiones de Flask creadas sin aplicación.

Se inicializan dentro de `create_app()` con `init_app(app)`. Así los modelos y
los blueprints pueden importarlas sin crear importaciones circulares.
"""

from flask_cors import CORS
from flask_jwt_extended import JWTManager
from flask_migrate import Migrate
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()
migrate = Migrate()
jwt = JWTManager()
cors = CORS()
