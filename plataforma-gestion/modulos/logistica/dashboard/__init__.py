"""Dashboard logístico: pedidos por estado y últimos movimientos."""

from flask import Blueprint, g, render_template

from plataforma.auth import modulo_requerido
from plataforma.db import get_db

MODULO = {
    "nombre": "Dashboard logístico",
    "descripcion": "Resumen del estado de tus pedidos y entregas.",
    "icono": "🗺️",
    "orden": 1,
}

bp = Blueprint("logistica_dashboard", __name__, template_folder="templates")


@bp.route("/")
@modulo_requerido("logistica.dashboard")
def index():
    db = get_db()
    uid = g.usuario["id"]
    conteos = {r["estado"]: r["c"] for r in db.execute(
        "SELECT estado, COUNT(*) c FROM pedidos WHERE usuario_id=? GROUP BY estado", (uid,))}
    total_facturado = db.execute(
        "SELECT COALESCE(SUM(total),0) t FROM pedidos WHERE usuario_id=? AND estado='entregado'",
        (uid,)).fetchone()["t"]
    recientes = db.execute(
        "SELECT * FROM pedidos WHERE usuario_id=? ORDER BY fecha DESC, id DESC LIMIT 6",
        (uid,)).fetchall()
    return render_template("logistica_dashboard.html", conteos=conteos,
                           total_facturado=total_facturado, recientes=recientes)
