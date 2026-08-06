"""Punto de entrada: `python run.py` levanta la plataforma en http://localhost:5000"""

from plataforma import crear_app

app = crear_app()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
