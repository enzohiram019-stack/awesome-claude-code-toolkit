"""Autenticación, sesión y control de acceso a módulos."""

from functools import wraps

from flask import (Blueprint, current_app, flash, g, redirect, render_template,
                   request, session, url_for)
from werkzeug.security import check_password_hash

from .db import get_db
from .registry import catalogo_completo

bp = Blueprint("auth", __name__)


@bp.app_errorhandler(403)
def sin_acceso(_e):
    return render_template("sin_acceso.html"), 403


def cargar_usuario():
    """Se ejecuta antes de cada request: deja el usuario y sus permisos en ``g``."""
    g.usuario = None
    g.modulos_permitidos = set()
    usuario_id = session.get("usuario_id")
    if usuario_id is None:
        return
    fila = get_db().execute(
        "SELECT u.*, p.nombre AS plan_nombre, o.nombre AS organizacion_nombre"
        " FROM usuarios u"
        " LEFT JOIN planes p ON p.id = u.plan_id"
        " LEFT JOIN organizaciones o ON o.id = u.organizacion_id"
        " WHERE u.id = ? AND u.activo = 1",
        (usuario_id,)).fetchone()
    if fila is None:
        session.clear()
        return
    g.usuario = fila
    g.modulos_permitidos = _modulos_permitidos(fila)


def _modulos_permitidos(usuario):
    """Módulos del plan, más excepciones concedidas, menos excepciones revocadas."""
    indice = catalogo_completo(current_app)["indice"]
    if usuario["rol"] == "admin":
        return set(indice)
    db = get_db()
    permitidos = set()
    if usuario["plan_id"]:
        permitidos = {r["modulo_id"] for r in db.execute(
            "SELECT modulo_id FROM plan_modulos WHERE plan_id = ?",
            (usuario["plan_id"],))}
    for fila in db.execute(
            "SELECT modulo_id, habilitado FROM usuario_modulos WHERE usuario_id = ?",
            (usuario["id"],)):
        if fila["habilitado"]:
            permitidos.add(fila["modulo_id"])
        else:
            permitidos.discard(fila["modulo_id"])
    return {m for m in permitidos if m in indice}


def login_requerido(vista):
    @wraps(vista)
    def envoltura(**kwargs):
        if g.usuario is None:
            return redirect(url_for("auth.login", siguiente=request.path))
        return vista(**kwargs)
    return envoltura


def admin_requerido(vista):
    @wraps(vista)
    def envoltura(**kwargs):
        if g.usuario is None:
            return redirect(url_for("auth.login", siguiente=request.path))
        if g.usuario["rol"] != "admin":
            return render_template("sin_acceso.html"), 403
        return vista(**kwargs)
    return envoltura


def modulo_requerido(modulo_id):
    """Protege todas las vistas de un módulo según el plan/permisos del usuario."""
    def decorador(vista):
        @wraps(vista)
        def envoltura(**kwargs):
            if g.usuario is None:
                return redirect(url_for("auth.login", siguiente=request.path))
            if modulo_id not in g.modulos_permitidos:
                return render_template("sin_acceso.html"), 403
            return vista(**kwargs)
        return envoltura
    return decorador


@bp.route("/login", methods=["GET", "POST"])
def login():
    if g.usuario is not None:
        return redirect(url_for("inicio"))
    email_previo = ""
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        clave = request.form.get("password", "")
        fila = get_db().execute(
            "SELECT * FROM usuarios WHERE email = ? AND activo = 1", (email,)).fetchone()
        if fila and check_password_hash(fila["password_hash"], clave):
            session.clear()
            session["usuario_id"] = fila["id"]
            destino = request.args.get("siguiente") or url_for("inicio")
            return redirect(destino)
        # Login fallido: se conserva el correo cargado y solo se pide de nuevo
        # la contraseña.
        email_previo = email
        flash("Contraseña incorrecta. Volvé a intentarlo.")
    return render_template("login.html", email_previo=email_previo)


@bp.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("auth.login"))
