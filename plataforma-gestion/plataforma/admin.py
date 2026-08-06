"""Panel de administración: usuarios, planes y permisos por módulo."""

from flask import (Blueprint, current_app, flash, redirect, render_template,
                   request, url_for)
from werkzeug.security import generate_password_hash

from .auth import admin_requerido
from .db import get_db
from .registry import catalogo

bp = Blueprint("admin", __name__, url_prefix="/admin")


@bp.route("/")
@admin_requerido
def index():
    return redirect(url_for("admin.usuarios"))


@bp.route("/usuarios")
@admin_requerido
def usuarios():
    filas = get_db().execute(
        "SELECT u.*, p.nombre AS plan_nombre FROM usuarios u"
        " LEFT JOIN planes p ON p.id = u.plan_id ORDER BY u.rol, u.nombre").fetchall()
    return render_template("admin/usuarios.html", usuarios=filas)


@bp.route("/usuarios/nuevo", methods=["GET", "POST"])
@bp.route("/usuarios/<int:usuario_id>", methods=["GET", "POST"])
@admin_requerido
def usuario_form(usuario_id=None):
    db = get_db()
    cat = catalogo(current_app)
    usuario = None
    if usuario_id is not None:
        usuario = db.execute("SELECT * FROM usuarios WHERE id=?", (usuario_id,)).fetchone()
        if usuario is None:
            flash("Usuario no encontrado.")
            return redirect(url_for("admin.usuarios"))

    if request.method == "POST":
        nombre = request.form.get("nombre", "").strip()
        email = request.form.get("email", "").strip().lower()
        clave = request.form.get("password", "")
        rol = "admin" if request.form.get("rol") == "admin" else "cliente"
        plan_id = request.form.get("plan_id") or None
        activo = 1 if request.form.get("activo") else 0
        if not nombre or not email or (usuario is None and not clave):
            flash("Nombre, correo y contraseña (para usuarios nuevos) son obligatorios.")
        else:
            try:
                if usuario is None:
                    cur = db.execute(
                        "INSERT INTO usuarios (email, nombre, password_hash, rol, plan_id, activo)"
                        " VALUES (?,?,?,?,?,?)",
                        (email, nombre, generate_password_hash(clave), rol, plan_id, activo))
                    usuario_id = cur.lastrowid
                else:
                    db.execute(
                        "UPDATE usuarios SET email=?, nombre=?, rol=?, plan_id=?, activo=?"
                        " WHERE id=?", (email, nombre, rol, plan_id, activo, usuario_id))
                    if clave:
                        db.execute("UPDATE usuarios SET password_hash=? WHERE id=?",
                                   (generate_password_hash(clave), usuario_id))

                # Excepciones por módulo: heredar (según plan), conceder o revocar.
                db.execute("DELETE FROM usuario_modulos WHERE usuario_id=?", (usuario_id,))
                for modulo_id in cat["indice"]:
                    eleccion = request.form.get(f"mod__{modulo_id}", "heredar")
                    if eleccion in ("conceder", "revocar"):
                        db.execute(
                            "INSERT INTO usuario_modulos (usuario_id, modulo_id, habilitado)"
                            " VALUES (?,?,?)",
                            (usuario_id, modulo_id, 1 if eleccion == "conceder" else 0))
                db.commit()
                flash("Usuario guardado.")
                return redirect(url_for("admin.usuarios"))
            except db.IntegrityError:
                flash("Ya existe un usuario con ese correo.")

    planes = db.execute("SELECT * FROM planes ORDER BY precio_mensual").fetchall()
    excepciones = {}
    if usuario is not None:
        excepciones = {r["modulo_id"]: r["habilitado"] for r in db.execute(
            "SELECT modulo_id, habilitado FROM usuario_modulos WHERE usuario_id=?",
            (usuario_id,))}
    return render_template("admin/usuario_form.html", usuario=usuario, planes=planes,
                           arbol=cat["arbol"], excepciones=excepciones)


@bp.route("/planes", methods=["GET", "POST"])
@admin_requerido
def planes():
    db = get_db()
    cat = catalogo(current_app)
    filas_planes = db.execute("SELECT * FROM planes ORDER BY precio_mensual").fetchall()

    if request.method == "POST":
        for plan in filas_planes:
            precio = request.form.get(f"precio__{plan['id']}", type=int)
            if precio is not None and precio >= 0:
                db.execute("UPDATE planes SET precio_mensual=? WHERE id=?",
                           (precio, plan["id"]))
            db.execute("DELETE FROM plan_modulos WHERE plan_id=?", (plan["id"],))
            for modulo_id in cat["indice"]:
                if request.form.get(f"plan__{plan['id']}__{modulo_id}"):
                    db.execute("INSERT INTO plan_modulos (plan_id, modulo_id) VALUES (?,?)",
                               (plan["id"], modulo_id))
        db.commit()
        flash("Planes actualizados.")
        return redirect(url_for("admin.planes"))

    incluidos = {(r["plan_id"], r["modulo_id"]) for r in db.execute(
        "SELECT plan_id, modulo_id FROM plan_modulos")}
    return render_template("admin/planes.html", planes=filas_planes,
                           arbol=cat["arbol"], incluidos=incluidos)
