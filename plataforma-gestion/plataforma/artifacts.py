"""Artifacts: código HTML/JS asignado por el admin a un módulo.

El código se sirve en una ruta propia y el módulo lo embebe en un
``<iframe sandbox="allow-scripts allow-forms">``: el artifact puede ejecutar
su propio JavaScript pero queda aislado de la sesión y de los datos de la
plataforma. El acceso respeta los mismos permisos que el módulo.
"""

from flask import Blueprint, abort, g, redirect, request, url_for

from .db import get_db

bp = Blueprint("artifacts", __name__)


@bp.route("/artifact/<modulo_id>")
def ver(modulo_id):
    if g.usuario is None:
        return redirect(url_for("auth.login", siguiente=request.path))
    if modulo_id not in g.modulos_permitidos:
        abort(403)
    fila = get_db().execute(
        "SELECT codigo FROM modulo_artifacts WHERE modulo_id=?", (modulo_id,)).fetchone()
    if fila is None:
        abort(404)
    return fila["codigo"], 200, {
        "Content-Type": "text/html; charset=utf-8",
        # Refuerzo del aislamiento del iframe: sin peticiones externas.
        "Content-Security-Policy": "default-src 'none'; script-src 'unsafe-inline';"
                                   " style-src 'unsafe-inline'; img-src data:;",
    }


def artifact_de(modulo_id):
    """Título del artifact asignado a un módulo, o None si no tiene."""
    return get_db().execute(
        "SELECT modulo_id, titulo FROM modulo_artifacts WHERE modulo_id=?",
        (modulo_id,)).fetchone()
