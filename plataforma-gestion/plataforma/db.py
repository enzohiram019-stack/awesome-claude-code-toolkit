"""Capa de acceso a datos: SQLite con el módulo estándar de Python.

En producción se reemplaza por PostgreSQL/MySQL cambiando solo este archivo
(o migrando a SQLAlchemy); el resto de la aplicación consume ``get_db()``.
"""

import sqlite3
from pathlib import Path

from flask import current_app, g
from werkzeug.security import generate_password_hash

ESQUEMA = """
-- Organización madre: varios usuarios comparten los mismos datos de módulos.
CREATE TABLE IF NOT EXISTS organizaciones (
    id     INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS usuarios (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    email           TEXT NOT NULL UNIQUE,
    nombre          TEXT NOT NULL,
    password_hash   TEXT NOT NULL,
    rol             TEXT NOT NULL DEFAULT 'cliente', -- 'admin' | 'cliente'
    plan_id         INTEGER REFERENCES planes(id),
    organizacion_id INTEGER REFERENCES organizaciones(id),
    activo          INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS planes (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    clave          TEXT NOT NULL UNIQUE,
    nombre         TEXT NOT NULL,
    descripcion    TEXT NOT NULL DEFAULT '',
    precio_mensual INTEGER NOT NULL DEFAULT 0        -- en guaraníes (ejemplo)
);

-- Módulos incluidos en cada plan.
CREATE TABLE IF NOT EXISTS plan_modulos (
    plan_id   INTEGER NOT NULL REFERENCES planes(id) ON DELETE CASCADE,
    modulo_id TEXT NOT NULL,
    PRIMARY KEY (plan_id, modulo_id)
);

-- Excepciones por usuario: habilitado=1 concede un módulo fuera del plan,
-- habilitado=0 lo revoca aunque el plan lo incluya.
CREATE TABLE IF NOT EXISTS usuario_modulos (
    usuario_id INTEGER NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
    modulo_id  TEXT NOT NULL,
    habilitado INTEGER NOT NULL,
    PRIMARY KEY (usuario_id, modulo_id)
);

-- Artifacts: código HTML/JS que el admin asigna a un módulo y se ejecuta ahí.
CREATE TABLE IF NOT EXISTS modulo_artifacts (
    modulo_id   TEXT PRIMARY KEY,
    titulo      TEXT NOT NULL DEFAULT 'Artifact',
    codigo      TEXT NOT NULL,
    actualizado TEXT NOT NULL DEFAULT (datetime('now'))
);

-- Módulos personalizados: creados por el admin desde el panel, sin programar.
-- Su contenido es el artifact asignado en modulo_artifacts.
CREATE TABLE IF NOT EXISTS modulos_personalizados (
    id               TEXT PRIMARY KEY,               -- ej. 'herramientas.calculadora'
    nombre           TEXT NOT NULL,
    descripcion      TEXT NOT NULL DEFAULT '',
    icono            TEXT NOT NULL DEFAULT '🧩',
    categoria_clave  TEXT NOT NULL,
    categoria_nombre TEXT NOT NULL,
    categoria_icono  TEXT NOT NULL DEFAULT '📁',
    orden            INTEGER NOT NULL DEFAULT 50
);

-- Registro de auditoría: quién hizo qué, dentro de cada organización.
CREATE TABLE IF NOT EXISTS auditoria (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    organizacion_id INTEGER REFERENCES organizaciones(id) ON DELETE CASCADE,
    usuario_id      INTEGER,
    usuario_nombre  TEXT NOT NULL,
    fecha           TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    accion          TEXT NOT NULL,
    detalle         TEXT NOT NULL DEFAULT ''
);

-- ---- Datos de los módulos de ejemplo ----
-- Cada fila pertenece a una ORGANIZACIÓN: todos sus usuarios ven lo mismo.

CREATE TABLE IF NOT EXISTS flujo_movimientos (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    organizacion_id INTEGER NOT NULL REFERENCES organizaciones(id) ON DELETE CASCADE,
    fecha      TEXT NOT NULL,                        -- YYYY-MM-DD
    tipo       TEXT NOT NULL,                        -- 'ingreso' | 'egreso'
    categoria  TEXT NOT NULL DEFAULT 'General',
    descripcion TEXT NOT NULL DEFAULT '',
    monto      INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS presupuesto_rubros (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    organizacion_id INTEGER NOT NULL REFERENCES organizaciones(id) ON DELETE CASCADE,
    anio          INTEGER NOT NULL,
    rubro         TEXT NOT NULL,
    presupuestado INTEGER NOT NULL DEFAULT 0,
    ejecutado     INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS pedidos (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    organizacion_id INTEGER NOT NULL REFERENCES organizaciones(id) ON DELETE CASCADE,
    cliente    TEXT NOT NULL,
    fecha      TEXT NOT NULL,
    estado     TEXT NOT NULL DEFAULT 'nuevo',        -- nuevo|preparacion|enviado|entregado
    total      INTEGER NOT NULL DEFAULT 0,
    notas      TEXT NOT NULL DEFAULT ''
);
"""


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(current_app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def auditar(accion, detalle=""):
    """Registra una acción del usuario actual en el historial de su organización."""
    if g.get("usuario") is None:
        return
    db = get_db()
    db.execute(
        "INSERT INTO auditoria (organizacion_id, usuario_id, usuario_nombre, accion, detalle)"
        " VALUES (?,?,?,?,?)",
        (g.usuario["organizacion_id"], g.usuario["id"], g.usuario["nombre"],
         accion, detalle))


def close_db(_exc=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_app(app):
    Path(app.config["DATABASE"]).parent.mkdir(parents=True, exist_ok=True)
    app.teardown_appcontext(close_db)
    with app.app_context():
        db = get_db()
        db.executescript(ESQUEMA)
        _migrar(db)
        if db.execute("SELECT COUNT(*) c FROM usuarios").fetchone()["c"] == 0:
            _sembrar(db)
        db.commit()


def _migrar(db):
    """Actualiza bases creadas por versiones anteriores (datos por usuario).

    Crea una organización por cada usuario existente y mueve los datos de los
    módulos de usuario_id a organizacion_id.
    """
    columnas = {r["name"] for r in db.execute("PRAGMA table_info(usuarios)")}
    if "organizacion_id" in columnas:
        return
    db.execute("ALTER TABLE usuarios ADD COLUMN organizacion_id INTEGER"
               " REFERENCES organizaciones(id)")
    for u in db.execute("SELECT id, nombre FROM usuarios").fetchall():
        cur = db.execute("INSERT INTO organizaciones (nombre) VALUES (?)", (u["nombre"],))
        db.execute("UPDATE usuarios SET organizacion_id=? WHERE id=?",
                   (cur.lastrowid, u["id"]))
    for tabla in ("flujo_movimientos", "presupuesto_rubros", "pedidos"):
        cols_tabla = {r["name"] for r in db.execute(f"PRAGMA table_info({tabla})")}
        if "usuario_id" not in cols_tabla:
            continue
        db.execute(f"ALTER TABLE {tabla} RENAME COLUMN usuario_id TO organizacion_id")
        db.execute(
            f"UPDATE {tabla} SET organizacion_id ="
            f" (SELECT organizacion_id FROM usuarios WHERE usuarios.id = {tabla}.organizacion_id)")


def _sembrar(db):
    """Datos iniciales: planes, un administrador y un cliente de demostración."""
    planes = [
        ("basico", "Básico", "Solo dashboards de resumen", 150_000,
         ["finanzas.dashboard", "logistica.dashboard"]),
        ("finanzas", "Finanzas", "Todos los módulos financieros", 450_000,
         ["finanzas.dashboard", "finanzas.flujo_caja",
          "finanzas.simulador_creditos", "finanzas.ejecucion_presupuestaria"]),
        ("logistica", "Logística", "Todos los módulos logísticos", 400_000,
         ["logistica.dashboard", "logistica.pedidos"]),
        ("total", "Total", "Acceso a todos los módulos de la plataforma", 700_000,
         ["finanzas.dashboard", "finanzas.flujo_caja",
          "finanzas.simulador_creditos", "finanzas.ejecucion_presupuestaria",
          "logistica.dashboard", "logistica.pedidos"]),
    ]
    for clave, nombre, desc, precio, modulos in planes:
        cur = db.execute(
            "INSERT INTO planes (clave, nombre, descripcion, precio_mensual) VALUES (?,?,?,?)",
            (clave, nombre, desc, precio))
        for mid in modulos:
            db.execute("INSERT INTO plan_modulos (plan_id, modulo_id) VALUES (?,?)",
                       (cur.lastrowid, mid))

    plan_finanzas = db.execute("SELECT id FROM planes WHERE clave='finanzas'").fetchone()["id"]

    org_admin = db.execute(
        "INSERT INTO organizaciones (nombre) VALUES ('Administración')").lastrowid
    org_demo = db.execute(
        "INSERT INTO organizaciones (nombre) VALUES ('Empresa Demo S.A.')").lastrowid

    db.execute(
        "INSERT INTO usuarios (email, nombre, password_hash, rol, organizacion_id)"
        " VALUES (?,?,?,?,?)",
        ("admin@plataforma.com", "Administrador",
         generate_password_hash("admin123"), "admin", org_admin))
    # Dos usuarios en la misma organización: comparten todos los datos.
    db.execute(
        "INSERT INTO usuarios (email, nombre, password_hash, rol, plan_id, organizacion_id)"
        " VALUES (?,?,?,?,?,?)",
        ("demo@plataforma.com", "María Dueña",
         generate_password_hash("demo123"), "cliente", plan_finanzas, org_demo))
    db.execute(
        "INSERT INTO usuarios (email, nombre, password_hash, rol, plan_id, organizacion_id)"
        " VALUES (?,?,?,?,?,?)",
        ("gerente@plataforma.com", "Juan Gerente",
         generate_password_hash("gerente123"), "cliente", plan_finanzas, org_demo))
    demo_id = org_demo

    movimientos = [
        ("2026-06-05", "ingreso", "Ventas", "Ventas mostrador junio", 48_500_000),
        ("2026-06-12", "egreso", "Salarios", "Pago de salarios", 21_000_000),
        ("2026-06-20", "egreso", "Proveedores", "Compra de mercadería", 12_300_000),
        ("2026-07-03", "ingreso", "Ventas", "Ventas mostrador julio", 52_800_000),
        ("2026-07-10", "ingreso", "Servicios", "Consultoría", 8_000_000),
        ("2026-07-12", "egreso", "Salarios", "Pago de salarios", 21_000_000),
        ("2026-07-25", "egreso", "Impuestos", "IVA mensual", 5_400_000),
        ("2026-08-01", "ingreso", "Ventas", "Ventas mostrador agosto", 17_200_000),
        ("2026-08-04", "egreso", "Proveedores", "Compra de insumos", 6_900_000),
    ]
    for fecha, tipo, cat, desc, monto in movimientos:
        db.execute(
            "INSERT INTO flujo_movimientos (organizacion_id, fecha, tipo, categoria, descripcion, monto)"
            " VALUES (?,?,?,?,?,?)", (demo_id, fecha, tipo, cat, desc, monto))

    rubros = [
        (2026, "Marketing", 60_000_000, 31_500_000),
        (2026, "Tecnología", 45_000_000, 44_200_000),
        (2026, "Capacitación", 20_000_000, 7_800_000),
        (2026, "Infraestructura", 80_000_000, 52_000_000),
    ]
    for anio, rubro, pres, ejec in rubros:
        db.execute(
            "INSERT INTO presupuesto_rubros (organizacion_id, anio, rubro, presupuestado, ejecutado)"
            " VALUES (?,?,?,?,?)", (demo_id, anio, rubro, pres, ejec))

    pedidos = [
        ("Distribuidora Ñemby", "2026-08-01", "entregado", 4_350_000, ""),
        ("Comercial San Lorenzo", "2026-08-03", "enviado", 2_780_000, "Entrega en depósito"),
        ("Supermercado Aurora", "2026-08-04", "preparacion", 6_120_000, ""),
        ("Farmacia Central", "2026-08-05", "nuevo", 980_000, "Urgente"),
    ]
    for cliente, fecha, estado, total, notas in pedidos:
        db.execute(
            "INSERT INTO pedidos (organizacion_id, cliente, fecha, estado, total, notas)"
            " VALUES (?,?,?,?,?,?)", (demo_id, cliente, fecha, estado, total, notas))
