"""Punto de entrada: `flask --app wsgi run` o `python wsgi.py`."""

from app import create_app

app = create_app()

if __name__ == "__main__":
    app.run(port=5000)
