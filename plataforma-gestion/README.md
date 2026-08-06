# Plataforma de Gestión Multi-Módulo

Prototipo funcional de una plataforma web que alberga distintas herramientas
("módulos") agrupadas por área de negocio, con **acceso controlado por planes de
pago** y un **panel de administración** para gestionar usuarios y permisos.

## Qué incluye

- **Login con usuario y contraseña** (contraseñas hasheadas, sesiones seguras).
  Si la contraseña es incorrecta, el correo queda cargado y solo se vuelve a
  pedir la contraseña.
- **Roles**: administrador (acceso total + panel de gestión) y cliente.
- **Organizaciones madre**: varios usuarios pueden pertenecer a la misma
  organización y comparten todos los datos de los módulos. Lo que carga uno,
  lo ven los demás al instante (los dashboards además se refrescan solos cada
  30 segundos).
- **Ventana "Mejorá tu plan"**: al intentar entrar a un módulo no incluido en
  el plan aparece un modal con opciones de planes (mockup de demostración).
- **Artifacts por módulo**: el admin puede pegar código HTML/JS (por ejemplo,
  un artifact generado con Claude) y asignarlo a un módulo; se ejecuta dentro
  del módulo en un iframe aislado, visible solo para quien tiene acceso.
- **Módulos personalizados sin programar**: desde Administración → Módulos el
  admin crea módulos nuevos (con categoría/submenú nuevo si quiere) cuyo
  contenido es directamente un artifact. Aparecen en el menú, en los planes y
  en los permisos igual que los módulos de código.
- **Registro de auditoría**: cada acción (movimientos, pedidos, cambios de
  admin) queda registrada. Los miembros de una organización ven la actividad
  de su organización en "Actividad"; el admin ve la auditoría global de todas.
- **Planes de pago** (Básico, Finanzas, Logística, Total) que definen qué
  módulos ve cada cliente. El admin puede editar qué módulo incluye cada plan
  y su precio.
- **Excepciones por usuario**: además del plan, el admin puede habilitar un
  módulo extra o revocar uno incluido, para un cliente puntual.
- **Arquitectura modular**: cada módulo es una carpeta autocontenida que la
  plataforma descubre automáticamente. Agregar un módulo nuevo **no requiere
  tocar el núcleo**.
- **Módulos de ejemplo ya funcionales**:

| Submenú | Módulo | Qué hace |
|---|---|---|
| 💰 Finanzas | Dashboard financiero | Saldo, ingresos/egresos del mes, avance presupuestario |
| 💰 Finanzas | Flujo de caja | Alta de ingresos/egresos + gráfico mensual comparativo |
| 💰 Finanzas | Simulador de créditos | Cuadro de amortización, sistema francés y alemán |
| 💰 Finanzas | Ejecución presupuestaria | Presupuestado vs. ejecutado por rubro, con avance |
| 🚚 Logística | Dashboard logístico | Pedidos por estado y total facturado |
| 🚚 Logística | Gestión de pedidos | Alta de pedidos y avance de estado hasta la entrega |

Cada cliente ve **solo sus propios datos**: todas las tablas de los módulos
están vinculadas al usuario que inició sesión.

## Cómo ejecutarla

Requisitos: Python 3.10 o superior.

```bash
cd plataforma-gestion
pip install -r requirements.txt
python run.py
```

Abrí <http://localhost:5000> e ingresá con alguna de las cuentas de ejemplo:

| Cuenta | Contraseña | Rol |
|---|---|---|
| `admin@plataforma.com` | `admin123` | Administrador |
| `demo@plataforma.com` | `demo123` | Cliente (org. Empresa Demo S.A., plan Finanzas) |
| `gerente@plataforma.com` | `gerente123` | Cliente de la **misma organización**: ve los mismos datos |

> ⚠️ Cambiá esas contraseñas antes de usar la plataforma con datos reales
> (Administración → Usuarios → Editar).

La base de datos (SQLite) se crea sola en `instance/plataforma.db` la primera
vez que arranca, con los planes y cuentas de ejemplo.

## Cómo funciona el control de acceso

```
¿Qué módulos ve un usuario?

  admin  →  todos
  cliente → (módulos de su plan)
            + (excepciones "habilitar siempre")
            − (excepciones "deshabilitar siempre")
```

- Los planes y sus módulos se editan en **Administración → Planes**.
- Las excepciones por usuario se editan en **Administración → Usuarios →
  Editar → Excepciones por módulo**.
- En el servidor, cada vista de módulo está protegida por el decorador
  `@modulo_requerido("categoria.modulo")`: si el usuario no tiene el módulo,
  recibe una página 403. El menú lateral muestra con 🔒 los módulos no
  incluidos — pero la seguridad real está en el servidor, no en el menú.

## Organizaciones: datos compartidos

Cada usuario pertenece a una **organización madre** (Administración → Usuarios →
Editar). Todos los datos de los módulos (movimientos, pedidos, presupuesto)
pertenecen a la organización, no al usuario individual: dos usuarios de la
misma organización trabajan sobre los mismos datos en tiempo real. Al crear un
usuario se puede elegir una organización existente, crear una nueva en el
momento, o dejar que se cree una propia con su nombre.

Las bases creadas con la versión anterior (datos por usuario) se migran solas
al arrancar: se crea una organización por usuario y los datos se mueven ahí.

## Artifacts por módulo

En **Administración → Artifacts** el admin puede asignar a cualquier módulo un
documento HTML completo (HTML + CSS + JS). Ese código:

- se muestra al final de la página del módulo, embebido en un
  `<iframe sandbox="allow-scripts allow-forms">` — puede ejecutar su propio
  JavaScript, pero no puede leer la sesión ni los datos de la plataforma, ni
  llamar a servicios externos (CSP restrictiva);
- respeta los permisos del módulo: solo lo ve quien tiene el módulo en su plan;
- se edita con vista previa en vivo desde el propio panel.

Es la vía rápida para colgar herramientas nuevas (calculadoras, simuladores,
visualizaciones) sin programar un módulo completo: pegás el código del
artifact, guardás, y ya está corriendo dentro del módulo elegido.

### Módulos 100% artifact (sin programar)

En **Administración → Módulos** podés crear un módulo nuevo desde el panel:
nombre, ícono, descripción y categoría (una existente o un submenú nuevo).
El módulo queda registrado al instante — sin reiniciar, sin tocar código — y
su contenido es el artifact que le asignes a continuación. Después solo falta
incluirlo en los planes que corresponda (o concederlo por excepción a un
usuario). Eliminarlo limpia también su artifact y sus permisos.

## Registro de auditoría

Todas las acciones que modifican datos quedan registradas con usuario, fecha,
acción y detalle:

- **Actividad** (menú Organización): cada usuario ve el historial de su
  propia organización — quién cargó un movimiento, avanzó un pedido, etc.
- **Administración → Auditoría**: el admin ve el historial global de todas
  las organizaciones, incluidas las acciones administrativas (usuarios
  guardados, planes cambiados, artifacts y módulos creados o eliminados).

## Cómo crear un módulo nuevo

Un módulo es una carpeta dentro de `modulos/<categoria>/`. Ejemplo: crear
`modulos/crm/clientes/`:

1. Si la categoría es nueva, creá `modulos/crm/__init__.py`:

   ```python
   CATEGORIA = {"nombre": "CRM", "icono": "🤝", "orden": 3}
   ```

2. Creá `modulos/crm/clientes/__init__.py` con dos cosas: la metadata
   `MODULO` y un `Blueprint` de Flask llamado `bp` cuya vista principal se
   llame `index`:

   ```python
   from flask import Blueprint, render_template
   from plataforma.auth import modulo_requerido

   MODULO = {
       "nombre": "Cartera de clientes",
       "descripcion": "Alta y seguimiento de clientes.",
       "icono": "🗂️",
       "orden": 1,
   }

   bp = Blueprint("crm_clientes", __name__, template_folder="templates")

   @bp.route("/")
   @modulo_requerido("crm.clientes")   # id = carpeta_categoria.carpeta_modulo
   def index():
       return render_template("crm_clientes.html")
   ```

3. Poné sus plantillas en `modulos/crm/clientes/templates/`.

4. Reiniciá la aplicación. El módulo aparece automáticamente en el menú, en
   la pantalla de inicio, en la edición de planes y en las excepciones por
   usuario. Solo falta que el admin lo asigne a los planes que corresponda.

## Estructura del proyecto

```
plataforma-gestion/
├── run.py                  # arranque: python run.py
├── requirements.txt        # una sola dependencia: Flask
├── plataforma/             # núcleo (no hace falta tocarlo para agregar módulos)
│   ├── __init__.py         # fábrica de la app, descubrimiento de módulos
│   ├── db.py               # esquema SQLite + datos de ejemplo
│   ├── auth.py             # login, sesión, decoradores de permisos
│   ├── admin.py            # panel: usuarios, planes, excepciones
│   ├── registry.py         # auto-descubrimiento de módulos
│   ├── templates/          # base, login, inicio, panel admin
│   └── static/estilo.css   # estilos (modo claro y oscuro)
├── modulos/                # ← acá viven los módulos
│   ├── finanzas/…
│   └── logistica/…
└── instance/               # se crea sola: base de datos y clave de sesión
```

## Decisiones de diseño (y cómo escalar a producción)

Este prototipo prioriza que **toda la lógica de negocio quede demostrada** con
la menor infraestructura posible. Para pasar a producción, el camino
recomendado es:

| Tema | En el prototipo | En producción |
|---|---|---|
| Base de datos | SQLite (archivo local) | PostgreSQL; solo hay que adaptar `plataforma/db.py` o migrar a SQLAlchemy |
| Servidor | Servidor de desarrollo de Flask | `gunicorn` detrás de Nginx/Caddy con HTTPS, o una PaaS (Railway, Render, Fly.io) |
| Pagos | El admin asigna el plan a mano | Pasarela de pagos (en Paraguay: Bancard vPOS, Pagopar; internacional: Stripe/dLocal) con webhook que actualiza `usuarios.plan_id` |
| Seguridad extra | Sesiones firmadas + hash de contraseñas | Agregar protección CSRF (Flask-WTF), límites de intento de login, 2FA opcional |
| Módulos pesados | Páginas renderizadas en el servidor | Un módulo puede ser una app React/Vue embebida; el control de acceso no cambia |
| Multi-empresa | Un usuario = una empresa | Tabla `empresas` con varios usuarios por empresa y roles internos |

La pieza más valiosa es el **modelo de permisos** (`planes`, `plan_modulos`,
`usuario_modulos` y el decorador `modulo_requerido`): esa lógica se traslada
tal cual a cualquier stack (Node/Next.js, Django, Laravel, .NET) si más
adelante preferís otro lenguaje.

## Nota sobre los gráficos

Los colores de las series (azul `#2a78d6` / naranja `#eb6834` en claro,
`#3987e5` / `#d95926` en oscuro) fueron validados para visión normal y
daltonismo, y con contraste ≥ 3:1 sobre la superficie en ambos modos. Si
cambiás la paleta, mantené dos tonos bien separados y no uses solo el color
para distinguir series (la leyenda y los tooltips ya lo cubren).
