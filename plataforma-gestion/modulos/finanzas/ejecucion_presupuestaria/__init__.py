"""Ejecución presupuestaria: presupuestado vs. ejecutado por rubro."""

from flask import Blueprint, flash, g, redirect, render_template, request, url_for

from plataforma.auth import modulo_requerido
from plataforma.db import auditar, get_db

MODULO = {
    "nombre": "Ejecución presupuestaria",
    "descripcion": "Seguimiento del presupuesto anual por rubro.",
    "icono": "📋",
    "orden": 4,
}

bp = Blueprint("finanzas_presupuesto", __name__, template_folder="templates")


@bp.route("/", methods=["GET", "POST"])
@modulo_requerido("finanzas.ejecucion_presupuestaria")
def index():
    db = get_db()
    uid = g.usuario["organizacion_id"]

    if request.method == "POST":
        rubro = request.form.get("rubro", "").strip()
        anio = request.form.get("anio", type=int)
        pres = request.form.get("presupuestado", type=int) or 0
        ejec = request.form.get("ejecutado", type=int) or 0
        if rubro and anio:
            db.execute(
                "INSERT INTO presupuesto_rubros (organizacion_id, anio, rubro, presupuestado, ejecutado)"
                " VALUES (?,?,?,?,?)", (uid, anio, rubro, pres, ejec))
            auditar("Rubro agregado", f"{rubro} ({anio})")
            db.commit()
            flash("Rubro agregado.")
        else:
            flash("Rubro y año son obligatorios.")
        return redirect(url_for("finanzas_presupuesto.index"))

    rubros = db.execute(
        "SELECT * FROM presupuesto_rubros WHERE organizacion_id=? ORDER BY anio DESC, rubro",
        (uid,)).fetchall()
    return render_template("ejecucion_presupuestaria.html", rubros=rubros)


@bp.route("/actualizar/<int:rubro_id>", methods=["POST"])
@modulo_requerido("finanzas.ejecucion_presupuestaria")
def actualizar(rubro_id):
    db = get_db()
    ejec = request.form.get("ejecutado", type=int)
    if ejec is not None and ejec >= 0:
        db.execute(
            "UPDATE presupuesto_rubros SET ejecutado=? WHERE id=? AND organizacion_id=?",
            (ejec, rubro_id, g.usuario["organizacion_id"]))
        auditar("Ejecución actualizada", f"rubro id {rubro_id}")
        db.commit()
        flash("Ejecución actualizada.")
    return redirect(url_for("finanzas_presupuesto.index"))
