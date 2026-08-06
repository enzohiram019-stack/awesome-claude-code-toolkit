"""Registro de módulos: descubre automáticamente los paquetes bajo ``modulos/``.

Contrato de un módulo (ver README, sección "Cómo crear un módulo nuevo"):

* Vive en ``modulos/<categoria>/<nombre>/__init__.py``.
* El paquete de categoría define ``CATEGORIA = {"nombre", "icono", "orden"}``.
* El paquete del módulo define:
    - ``MODULO``: dict con ``nombre``, ``descripcion``, ``icono`` y ``orden``.
    - ``bp``: un ``flask.Blueprint`` con las vistas del módulo.

El identificador del módulo (usado en planes y permisos) se deriva de la ruta:
``<categoria>.<nombre>``, p. ej. ``finanzas.flujo_caja``.
"""

import importlib
import pkgutil
from dataclasses import dataclass, field


@dataclass
class Modulo:
    id: str
    categoria: str
    nombre: str
    descripcion: str
    icono: str
    orden: int
    endpoint: str      # endpoint de Flask (vacío en módulos personalizados)
    url: str = ""      # ruta absoluta a la página principal del módulo
    personalizado: bool = False


@dataclass
class Categoria:
    clave: str
    nombre: str
    icono: str
    orden: int
    modulos: list = field(default_factory=list)


def descubrir_modulos(app):
    """Importa cada módulo, registra su blueprint y arma el árbol de navegación."""
    import modulos as paquete_raiz

    categorias = {}
    for cat_info in pkgutil.iter_modules(paquete_raiz.__path__):
        if not cat_info.ispkg:
            continue
        cat_pkg = importlib.import_module(f"modulos.{cat_info.name}")
        meta_cat = getattr(cat_pkg, "CATEGORIA", {})
        categoria = Categoria(
            clave=cat_info.name,
            nombre=meta_cat.get("nombre", cat_info.name.title()),
            icono=meta_cat.get("icono", "📁"),
            orden=meta_cat.get("orden", 99),
        )

        for mod_info in pkgutil.iter_modules(cat_pkg.__path__):
            if not mod_info.ispkg:
                continue
            mod_pkg = importlib.import_module(f"modulos.{cat_info.name}.{mod_info.name}")
            meta = getattr(mod_pkg, "MODULO", None)
            bp = getattr(mod_pkg, "bp", None)
            if meta is None or bp is None:
                app.logger.warning(
                    "Módulo %s.%s ignorado: falta MODULO o bp", cat_info.name, mod_info.name)
                continue

            modulo_id = f"{cat_info.name}.{mod_info.name}"
            app.register_blueprint(bp, url_prefix=f"/m/{cat_info.name}/{mod_info.name}")
            categoria.modulos.append(Modulo(
                id=modulo_id,
                categoria=cat_info.name,
                nombre=meta["nombre"],
                descripcion=meta.get("descripcion", ""),
                icono=meta.get("icono", "🔹"),
                orden=meta.get("orden", 99),
                endpoint=f"{bp.name}.index",
                url=f"/m/{cat_info.name}/{mod_info.name}/",
            ))

        if categoria.modulos:
            categoria.modulos.sort(key=lambda m: m.orden)
            categorias[cat_info.name] = categoria

    arbol = sorted(categorias.values(), key=lambda c: c.orden)
    indice = {m.id: m for c in arbol for m in c.modulos}
    por_blueprint = {m.endpoint.rsplit(".", 1)[0]: m for m in indice.values()}
    app.extensions["catalogo_modulos"] = {
        "arbol": arbol, "indice": indice, "por_blueprint": por_blueprint}
    return arbol


def catalogo(app):
    return app.extensions["catalogo_modulos"]


def catalogo_completo(app):
    """Catálogo estático + módulos personalizados creados por el admin (en BD).

    Se calcula una vez por request (cache en ``g``) porque el admin puede
    crear o borrar módulos en caliente.
    """
    from flask import g as g_

    if "catalogo_completo" in g_:
        return g_.catalogo_completo

    from .db import get_db

    base = app.extensions["catalogo_modulos"]
    categorias = {c.clave: Categoria(c.clave, c.nombre, c.icono, c.orden,
                                     list(c.modulos))
                  for c in base["arbol"]}

    for fila in get_db().execute(
            "SELECT * FROM modulos_personalizados ORDER BY orden, nombre"):
        cat = categorias.get(fila["categoria_clave"])
        if cat is None:
            cat = Categoria(fila["categoria_clave"], fila["categoria_nombre"],
                            fila["categoria_icono"], 50)
            categorias[fila["categoria_clave"]] = cat
        cat.modulos.append(Modulo(
            id=fila["id"],
            categoria=fila["categoria_clave"],
            nombre=fila["nombre"],
            descripcion=fila["descripcion"],
            icono=fila["icono"],
            orden=fila["orden"],
            endpoint="",
            url=f"/mp/{fila['id']}",
            personalizado=True,
        ))

    arbol = sorted(categorias.values(), key=lambda c: c.orden)
    indice = {m.id: m for c in arbol for m in c.modulos}
    g_.catalogo_completo = {"arbol": arbol, "indice": indice}
    return g_.catalogo_completo
