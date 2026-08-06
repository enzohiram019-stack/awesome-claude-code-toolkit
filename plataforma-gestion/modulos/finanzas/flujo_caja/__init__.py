"""Flujo de caja: registro de ingresos/egresos y comparativo mensual."""

from flask import Blueprint, flash, g, redirect, render_template, request, url_for

from plataforma.auth import modulo_requerido
from plataforma.db import auditar, get_db

MODULO = {
    "nombre": "Flujo de caja",
    "descripcion": "Registrá ingresos y egresos y mirá la evolución mensual.",
    "icono": "💵",
    "orden": 2,
}

bp = Blueprint("finanzas_flujo_caja", __name__, template_folder="templates")


@bp.route("/", methods=["GET", "POST"])
@modulo_requerido("finanzas.flujo_caja")
def index():
    db = get_db()
    uid = g.usuario["organizacion_id"]

    if request.method == "POST":
        fecha = request.form.get("fecha", "")
        tipo = request.form.get("tipo", "")
        monto = request.form.get("monto", type=int)
        if tipo in ("ingreso", "egreso") and fecha and monto and monto > 0:
            db.execute(
                "INSERT INTO flujo_movimientos (organizacion_id, fecha, tipo, categoria, descripcion, monto)"
                " VALUES (?,?,?,?,?,?)",
                (uid, fecha, tipo, request.form.get("categoria") or "General",
                 request.form.get("descripcion", "").strip(), monto))
            auditar("Movimiento registrado",
                    f"{tipo} de Gs. {monto:,} el {fecha}".replace(",", "."))
            db.commit()
            flash("Movimiento registrado.")
        else:
            flash("Revisá los datos: fecha, tipo y un monto mayor a cero son obligatorios.")
        return redirect(url_for("finanzas_flujo_caja.index"))

    meses = db.execute(
        "SELECT strftime('%Y-%m', fecha) mes,"
        "       COALESCE(SUM(CASE WHEN tipo='ingreso' THEN monto END),0) ingresos,"
        "       COALESCE(SUM(CASE WHEN tipo='egreso'  THEN monto END),0) egresos"
        " FROM flujo_movimientos WHERE organizacion_id=?"
        " GROUP BY mes ORDER BY mes DESC LIMIT 6", (uid,)).fetchall()
    meses = list(reversed(meses))
    maximo = max([1] + [max(m["ingresos"], m["egresos"]) for m in meses])

    movimientos = db.execute(
        "SELECT * FROM flujo_movimientos WHERE organizacion_id=?"
        " ORDER BY fecha DESC, id DESC LIMIT 30", (uid,)).fetchall()
    return render_template("flujo_caja.html", meses=meses, maximo=maximo,
                           movimientos=movimientos)


@bp.route("/borrar/<int:mov_id>", methods=["POST"])
@modulo_requerido("finanzas.flujo_caja")
def borrar(mov_id):
    db = get_db()
    db.execute("DELETE FROM flujo_movimientos WHERE id=? AND organizacion_id=?",
               (mov_id, g.usuario["organizacion_id"]))
    auditar("Movimiento eliminado", f"id {mov_id}")
    db.commit()
    flash("Movimiento eliminado.")
    return redirect(url_for("finanzas_flujo_caja.index"))
