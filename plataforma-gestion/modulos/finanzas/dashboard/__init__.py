"""Dashboard financiero: indicadores principales del usuario."""

from flask import Blueprint, g, render_template

from plataforma.auth import modulo_requerido
from plataforma.db import get_db

MODULO = {
    "nombre": "Dashboard financiero",
    "descripcion": "Resumen de ingresos, egresos y saldo de tu empresa.",
    "icono": "📊",
    "orden": 1,
}

bp = Blueprint("finanzas_dashboard", __name__, template_folder="templates")


@bp.route("/")
@modulo_requerido("finanzas.dashboard")
def index():
    db = get_db()
    uid = g.usuario["organizacion_id"]
    tot = db.execute(
        "SELECT COALESCE(SUM(CASE WHEN tipo='ingreso' THEN monto END),0) ingresos,"
        "       COALESCE(SUM(CASE WHEN tipo='egreso'  THEN monto END),0) egresos"
        " FROM flujo_movimientos WHERE organizacion_id=?", (uid,)).fetchone()
    mes = db.execute(
        "SELECT COALESCE(SUM(CASE WHEN tipo='ingreso' THEN monto END),0) ingresos,"
        "       COALESCE(SUM(CASE WHEN tipo='egreso'  THEN monto END),0) egresos"
        " FROM flujo_movimientos WHERE organizacion_id=?"
        "   AND strftime('%Y-%m', fecha) = strftime('%Y-%m', 'now')", (uid,)).fetchone()
    ultimos = db.execute(
        "SELECT * FROM flujo_movimientos WHERE organizacion_id=? ORDER BY fecha DESC, id DESC LIMIT 6",
        (uid,)).fetchall()
    presupuesto = db.execute(
        "SELECT COALESCE(SUM(presupuestado),0) p, COALESCE(SUM(ejecutado),0) e"
        " FROM presupuesto_rubros WHERE organizacion_id=?", (uid,)).fetchone()
    return render_template("finanzas_dashboard.html", tot=tot, mes=mes,
                           ultimos=ultimos, presupuesto=presupuesto)
