# CLAUDE.md

## Proyecto activo: Plataforma de Gestión Multi-Módulo

El trabajo principal de este repositorio está en **`plataforma-gestion/`**: una
plataforma web (Flask + SQLite, español, voseo paraguayo, montos en guaraníes)
que alberga herramientas ("módulos") con acceso controlado por planes de pago.
Leé `plataforma-gestion/README.md` antes de tocar nada — documenta la
arquitectura, el modelo de permisos y cómo crear módulos.

La rama de trabajo es `claude/multi-module-management-platform-kb94o0`
(PR #1 en borrador). El historial de commits de `plataforma-gestion/` cuenta
la evolución del proyecto.

### Estado actual (agosto 2026)

Implementado y verificado:

1. Login con contraseña (hash + sesión); en login fallido se conserva el email.
2. Roles admin/cliente; planes de pago que habilitan módulos; excepciones por
   usuario (conceder/revocar). Control real en servidor (403), candados en UI.
3. Organizaciones madre: los usuarios de una misma organización comparten
   todos los datos de los módulos; dashboards con auto-refresh de 30 s.
4. Modal "Mejorá tu plan" (mockup humorístico) al tocar módulos bloqueados.
5. Artifacts por módulo: el admin asigna HTML/JS que se ejecuta en un iframe
   sandboxeado dentro del módulo (Administración → Artifacts).
6. Módulos personalizados creados desde el panel sin programar (Administración
   → Módulos), con categorías/submenús nuevos en caliente; contenido = artifact.
7. Registro de auditoría por organización (página Actividad) y auditoría
   global para el admin.
8. Migraciones automáticas de esquema en `plataforma/db.py::_migrar`.

Módulos de código: finanzas (dashboard, flujo de caja, simulador de créditos,
ejecución presupuestaria) y logística (dashboard, pedidos).

### Convenciones del proyecto

- Interfaz y código comentado en español; trato de "vos".
- Una sola dependencia (Flask). No agregar dependencias sin necesidad real.
- Datos de módulos SIEMPRE filtrados por `organizacion_id` (nunca por usuario).
- Toda mutación de datos llama a `auditar(accion, detalle)` antes del commit.
- Vistas de módulo protegidas con `@modulo_requerido("categoria.modulo")`.
- Colores de gráficos: paleta validada para daltonismo (ver README, sección
  "Nota sobre los gráficos").
- Probar con el `test_client` de Flask y verificar visualmente con Chromium
  antes de commitear. Cuentas demo: admin@plataforma.com/admin123,
  demo@plataforma.com/demo123, gerente@plataforma.com/gerente123.

### Pendientes conversados con el usuario (no empezados)

- Artifact de ejemplo completo (CRM básico o simulador de compras) para un
  módulo personalizado.
- Integración de pasarela de pagos real (Paraguay: Bancard vPOS, Pagopar) con
  webhook que actualice `usuarios.plan_id`.
- Camino a producción: PostgreSQL, gunicorn + HTTPS, CSRF, límite de intentos
  de login (ver tabla del README).
