"""Módulos personalizados: creados por el admin desde el panel.

Su contenido es el artifact asignado; no requieren programar nada en el
repositorio. Comparten el mismo modelo de permisos que los módulos de código.
"""

from flask import Blueprint, current_app, g, redirect, render_template, request, url_for

from .artifacts import artifact_de
from .registry import catalogo_completo

bp = Blueprint("modulos_custom", __name__)


@bp.route("/mp/<modulo_id>")
def ver(modulo_id):
    if g.usuario is None:
        return redirect(url_for("auth.login", siguiente=request.path))
    modulo = catalogo_completo(current_app)["indice"].get(modulo_id)
    if modulo is None or not modulo.personalizado:
        return render_template("sin_acceso.html"), 404
    if modulo_id not in g.modulos_permitidos:
        return render_template("sin_acceso.html"), 403
    return render_template("modulo_personalizado.html", modulo=modulo,
                           artifact=artifact_de(modulo_id))
