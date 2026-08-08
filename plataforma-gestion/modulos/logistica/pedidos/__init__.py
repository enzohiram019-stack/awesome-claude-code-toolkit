"""Gestión de pedidos: alta de pedidos y avance por estados."""

from flask import Blueprint, flash, g, redirect, render_template, request, url_for

from plataforma.auth import modulo_requerido
from plataforma.db import auditar, get_db

MODULO = {
    "nombre": "Gestión de pedidos",
    "descripcion": "Cargá pedidos y seguí su estado hasta la entrega.",
    "icono": "📦",
    "orden": 2,
}

ESTADOS = ["nuevo", "preparacion", "enviado", "entregado"]
ETIQUETAS = {"nuevo": "Nuevo", "preparacion": "En preparación",
             "enviado": "Enviado", "entregado": "Entregado"}

bp = Blueprint("logistica_pedidos", __name__, template_folder="templates")


@bp.route("/", methods=["GET", "POST"])
@modulo_requerido("logistica.pedidos")
def index():
    db = get_db()
    uid = g.usuario["organizacion_id"]

    if request.method == "POST":
        cliente = request.form.get("cliente", "").strip()
        fecha = request.form.get("fecha", "")
        total = request.form.get("total", type=int) or 0
        if cliente and fecha:
            db.execute(
                "INSERT INTO pedidos (organizacion_id, cliente, fecha, total, notas)"
                " VALUES (?,?,?,?,?)",
                (uid, cliente, fecha, total, request.form.get("notas", "").strip()))
            auditar("Pedido creado", f"{cliente} por Gs. {total:,}".replace(",", "."))
            db.commit()
            flash("Pedido creado.")
        else:
            flash("Cliente y fecha son obligatorios.")
        return redirect(url_for("logistica_pedidos.index"))

    pedidos = db.execute(
        "SELECT * FROM pedidos WHERE organizacion_id=?"
        " ORDER BY CASE estado WHEN 'nuevo' THEN 0 WHEN 'preparacion' THEN 1"
        "          WHEN 'enviado' THEN 2 ELSE 3 END, fecha DESC", (uid,)).fetchall()
    return render_template("pedidos.html", pedidos=pedidos, etiquetas=ETIQUETAS,
                           estados=ESTADOS)


@bp.route("/avanzar/<int:pedido_id>", methods=["POST"])
@modulo_requerido("logistica.pedidos")
def avanzar(pedido_id):
    db = get_db()
    fila = db.execute("SELECT estado FROM pedidos WHERE id=? AND organizacion_id=?",
                      (pedido_id, g.usuario["organizacion_id"])).fetchone()
    if fila and fila["estado"] != "entregado":
        siguiente = ESTADOS[ESTADOS.index(fila["estado"]) + 1]
        db.execute("UPDATE pedidos SET estado=? WHERE id=? AND organizacion_id=?",
                   (siguiente, pedido_id, g.usuario["organizacion_id"]))
        auditar("Pedido avanzado", f"pedido {pedido_id} → {siguiente}")
        db.commit()
    return redirect(url_for("logistica_pedidos.index"))
