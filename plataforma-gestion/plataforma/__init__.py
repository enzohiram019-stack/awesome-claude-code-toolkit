"""Fábrica de la aplicación: núcleo de la plataforma multi-módulo."""

import secrets
import sys
from pathlib import Path

from flask import Flask, g, redirect, render_template, url_for

RAIZ = Path(__file__).resolve().parent.parent


def crear_app():
    # El directorio raíz del proyecto debe estar en sys.path para importar `modulos`.
    if str(RAIZ) not in sys.path:
        sys.path.insert(0, str(RAIZ))

    app = Flask(__name__, instance_path=str(RAIZ / "instance"))
    app.config["DATABASE"] = str(RAIZ / "instance" / "plataforma.db")
    app.config["SECRET_KEY"] = _clave_secreta()

    from . import admin, auth, db, registry
    registry.descubrir_modulos(app)   # antes de db: la siembra referencia módulos
    db.init_app(app)
    app.register_blueprint(auth.bp)
    app.register_blueprint(admin.bp)
    app.before_request(auth.cargar_usuario)

    @app.context_processor
    def _contexto_global():
        cat = registry.catalogo(app)
        return {
            "arbol_modulos": cat["arbol"],
            "usuario": g.get("usuario"),
            "modulos_permitidos": g.get("modulos_permitidos", set()),
            "fmt_gs": lambda n: f"Gs. {n:,.0f}".replace(",", "."),
        }

    @app.route("/")
    def inicio():
        if g.usuario is None:
            return redirect(url_for("auth.login"))
        return render_template("inicio.html")

    return app


def _clave_secreta():
    """Clave de sesión persistente, generada una sola vez por instalación."""
    archivo = RAIZ / "instance" / ".secret_key"
    archivo.parent.mkdir(parents=True, exist_ok=True)
    if not archivo.exists():
        archivo.write_text(secrets.token_hex(32))
    return archivo.read_text().strip()
