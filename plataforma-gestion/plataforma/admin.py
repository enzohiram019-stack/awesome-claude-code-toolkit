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
        "SELECT u.*, p.nombre AS plan_nombre, o.nombre AS organizacion_nombre"
        " FROM usuarios u"
        " LEFT JOIN planes p ON p.id = u.plan_id"
        " LEFT JOIN organizaciones o ON o.id = u.organizacion_id"
        " ORDER BY u.rol, o.nombre, u.nombre").fetchall()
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

        # Organización: elegir una existente o crear una nueva en el momento.
        org_nueva = request.form.get("organizacion_nueva", "").strip()
        org_id = request.form.get("organizacion_id") or None
        if org_nueva:
            org_id = db.execute("INSERT INTO organizaciones (nombre) VALUES (?)",
                                (org_nueva,)).lastrowid
        elif org_id is None and usuario is not None:
            org_id = usuario["organizacion_id"]

        if not nombre or not email or (usuario is None and not clave):
            flash("Nombre, correo y contraseña (para usuarios nuevos) son obligatorios.")
        else:
            try:
                if org_id is None:
                    # Sin organización elegida: se crea una propia para el usuario.
                    org_id = db.execute("INSERT INTO organizaciones (nombre) VALUES (?)",
                                        (nombre,)).lastrowid
                if usuario is None:
                    cur = db.execute(
                        "INSERT INTO usuarios (email, nombre, password_hash, rol, plan_id,"
                        " organizacion_id, activo) VALUES (?,?,?,?,?,?,?)",
                        (email, nombre, generate_password_hash(clave), rol, plan_id,
                         org_id, activo))
                    usuario_id = cur.lastrowid
                else:
                    db.execute(
                        "UPDATE usuarios SET email=?, nombre=?, rol=?, plan_id=?,"
                        " organizacion_id=?, activo=? WHERE id=?",
                        (email, nombre, rol, plan_id, org_id, activo, usuario_id))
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
    organizaciones = db.execute("SELECT * FROM organizaciones ORDER BY nombre").fetchall()
    excepciones = {}
    if usuario is not None:
        excepciones = {r["modulo_id"]: r["habilitado"] for r in db.execute(
            "SELECT modulo_id, habilitado FROM usuario_modulos WHERE usuario_id=?",
            (usuario_id,))}
    return render_template("admin/usuario_form.html", usuario=usuario, planes=planes,
                           organizaciones=organizaciones,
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


@bp.route("/artifacts")
@admin_requerido
def artifacts():
    cat = catalogo(current_app)
    asignados = {r["modulo_id"]: r for r in get_db().execute(
        "SELECT modulo_id, titulo, actualizado FROM modulo_artifacts")}
    return render_template("admin/artifacts.html", arbol=cat["arbol"],
                           asignados=asignados)


@bp.route("/artifacts/<modulo_id>", methods=["GET", "POST"])
@admin_requerido
def artifact_editor(modulo_id):
    cat = catalogo(current_app)
    modulo = cat["indice"].get(modulo_id)
    if modulo is None:
        flash("Módulo desconocido.")
        return redirect(url_for("admin.artifacts"))

    db = get_db()
    if request.method == "POST":
        if request.form.get("accion") == "borrar":
            db.execute("DELETE FROM modulo_artifacts WHERE modulo_id=?", (modulo_id,))
            db.commit()
            flash("Artifact eliminado del módulo.")
            return redirect(url_for("admin.artifacts"))
        titulo = request.form.get("titulo", "").strip() or "Artifact"
        codigo = request.form.get("codigo", "")
        if codigo.strip():
            db.execute(
                "INSERT INTO modulo_artifacts (modulo_id, titulo, codigo, actualizado)"
                " VALUES (?,?,?,datetime('now'))"
                " ON CONFLICT(modulo_id) DO UPDATE SET"
                "   titulo=excluded.titulo, codigo=excluded.codigo,"
                "   actualizado=excluded.actualizado",
                (modulo_id, titulo, codigo))
            db.commit()
            flash("Artifact guardado. Ya se ejecuta dentro del módulo.")
            return redirect(url_for("admin.artifacts"))
        flash("El código no puede estar vacío.")

    fila = db.execute("SELECT * FROM modulo_artifacts WHERE modulo_id=?",
                      (modulo_id,)).fetchone()
    return render_template("admin/artifact_editor.html", modulo=modulo, artifact=fila)
