# AutoBit — PMV Marketplace Automotriz (Perú)

Plataforma que conecta dueños de vehículos con talleres mecánicos y tiendas de repuestos en Perú. Permite cotizar servicios, comparar precios entre talleres, comprar repuestos y hacer seguimiento del trabajo, todo desde una webapp PWA.

> **Estado**: PMV completo (10 lotes, 17 phases, ~150 tests). Listo para demo a inversores y para validación con usuarios y talleres reales en Lima.

---

## Stack

- **Python 3.11+**
- **Flask 3.x** + Flask-Login + Flask-WTF + Flask-Mail + Flask-Limiter
- **SQLAlchemy 2.x** + **Flask-Migrate** (Alembic con `render_as_batch=True`)
- **SQLite** con `journal_mode=WAL`, `foreign_keys=ON`, **FTS5** para búsqueda de repuestos
- **Jinja2 + htmx** (server-rendered, sin SPA)
- **Pillow** para validación y resize de imágenes
- **passlib[bcrypt]** + **itsdangerous** para auth y tokens
- **structlog** para logs JSON
- **pytest** + **factory-boy** para testing

Visual: AUTOBIT (rojo bordó `#8E1F2A` protagonista) ejecutado con calidad Apple HIG (tokens semánticos, glassmorphism, spring easings, tipografía system, contraste WCAG AA).

---

## Quickstart (5 comandos)

```powershell
# 1. Clonar y crear venv
python -m venv .venv
.venv\Scripts\activate

# 2. Instalar dependencias
pip install -r requirements.txt

# 3. Configurar variables de entorno
copy .env.example .env

# 4. Aplicar migraciones a instance/giuliano.db
flask db upgrade

# 5. Cargar datos demo (admin + 5 usuarios + 20 talleres + 50 repuestos)
flask seed --demo
```

Ahora arrancá el servidor:

```powershell
flask run
```

Abrí http://localhost:5000.

### Credenciales del seed

| Rol | Email | Contraseña |
|-----|-------|------------|
| **Admin** | `test@giuliano.pe` | `Admin1234` |
| Usuario | `carla.mendoza@example.pe` (y otros 4) | `Usuario1234` |
| Taller | cualquiera de los 20 emails de `seeds/workshops.json` | `Taller1234` |
| Tienda | `central@repuestoslima.pe` | `Tienda1234` |

> Cambiá la contraseña del admin antes de ir a producción.

---

## Comandos (`tasks.py` o Make)

`tasks.py` es la forma cross-platform (Windows/macOS/Linux). En sistemas con `make` también funciona el Makefile.

| Comando | Para qué |
|---|---|
| `python tasks.py dev` | `flask run` con debug + reload |
| `python tasks.py test` | corre `pytest` |
| `python tasks.py test-cov` | `pytest` + reporte de cobertura (term + html) |
| `python tasks.py migrate "msg"` | `flask db migrate -m "msg"` |
| `python tasks.py upgrade` | `flask db upgrade` |
| `python tasks.py seed` | seed básico (admin + usuarios + talleres + parts) |
| `python tasks.py seed-reset` | drop & recreate todo + seed |
| `python tasks.py seed-demo` | seed + 5 cotizaciones + 1 trabajo finalizado |
| `python tasks.py routes` | `flask routes` |
| `python tasks.py shell` | `flask shell` |
| `python tasks.py purge-emails` | borra `NotificationLog` viejo (>180 días) |
| `python tasks.py expire-quotes` | cierra cotizaciones vencidas |
| `python tasks.py release-reservations` | libera reservas de stock vencidas |
| `python tasks.py rotate-audit` | rota `instance/audit.log` manualmente |
| `python tasks.py lint` | corre `ruff` o `pyflakes` si están instalados |
| `python tasks.py format` | corre `black` si está instalado |
| `python tasks.py clean` | limpia caches + uploads + DB de dev (pide confirmación) |

Equivalentes con Make: `make dev`, `make test`, `make seed-demo`, etc.

---

## Estructura del proyecto

```
giuliano/
├── app/
│   ├── __init__.py            create_app() factory
│   ├── config.py              Dev / Test / TestRateLimited / Prod
│   ├── extensions.py          db, login_manager, mail, csrf, migrate, limiter
│   ├── cli.py                 flask seed, expire-quotes, purge-email-log, ...
│   ├── seed.py                Loader idempotente para seeds/*.json
│   ├── models/                SQLAlchemy 2.x — entidades del dominio
│   ├── blueprints/            un dir por módulo (auth, vehicles, ...)
│   │   ├── core/              landing, faq, partners
│   │   ├── auth/              register, login, verify, forgot, reset
│   │   ├── vehicles/          CRUD del garage del usuario
│   │   ├── workshops/         búsqueda geo + perfiles + dashboard taller
│   │   ├── quotes/            request + response + comparativa + accept
│   │   ├── parts/             FTS5 search + dashboard tienda
│   │   ├── checkout/          checkout simulado + reservas de stock
│   │   ├── tracking/          jobs lifecycle + reviews
│   │   ├── notifications/     opt-out + log
│   │   ├── admin/             approval queue + métricas + moderación
│   │   └── media/             /media/<path> con permission check
│   ├── services/              email, geo, geocode, payments, uploads, search
│   ├── utils/                 decorators, tokens, audit, images, geo helpers
│   ├── static/
│   │   ├── css/               tokens.css + base + components + module-specific
│   │   ├── js/                htmx, leaflet, sw.js (PWA), app.js
│   │   └── img / icons/       AUTOBIT logo + Lucide subset (~25 SVGs)
│   └── templates/             base.html + emails/ + errors/ + per-blueprint
├── migrations/                Alembic — render_as_batch=True
│   └── versions/              cc8c → d1f5 → e2a3 → f4b1 → a7c2 → b9c1
├── instance/                  giuliano.db + uploads/ + audit.log (gitignored)
├── tests/                     pytest + factory-boy (143+ tests, 70%+ coverage)
│   ├── conftest.py
│   ├── factories.py
│   ├── test_smoke.py
│   ├── test_security.py
│   ├── test_critical_flows.py
│   ├── test_perf_fts5.py
│   ├── test_reviews.py        (Lote 10)
│   └── test_<blueprint>.py    (auth, vehicles, workshops, quotes, parts, checkout, tracking, admin)
├── seeds/                     users.json, workshops.json, parts.json
├── pyproject.toml             metadata
├── requirements.txt           deps
├── tasks.py                   task runner cross-platform
├── Makefile                   wrapper de tasks.py para entornos con make
├── run.py                     punto de entrada (gunicorn run:app)
├── .env.example               plantilla de configuración
└── README.md                  este archivo
```

---

## Arquitectura — vista general

```
                    ┌───────────────────────────────┐
                    │   Browser (PWA, mobile-first) │
                    └──────────────┬────────────────┘
                                   │  HTTP + htmx
                                   ▼
                    ┌────────────────────────────────────┐
                    │          Flask App Factory         │
                    │   create_app(config) → blueprints  │
                    └──────────────┬─────────────────────┘
                                   │
       ┌──────────────────┬────────┴─────────┬──────────────────┐
       ▼                  ▼                  ▼                  ▼
   Blueprints         Services           Utils              Models
  (HTTP layer)    (business logic)  (decorators,        (SQLAlchemy 2.x)
   - auth          - email           tokens,             ↓
   - vehicles      - geo / geocode   audit, images)    SQLite (WAL + FTS5)
   - workshops     - notifications                       ↓
   - quotes        - payments                          instance/giuliano.db
   - parts         - search (FTS5)
   - checkout      - uploads
   - tracking      - tracking
   - admin         - parts (stock)
   - media

  Cross-cutting:
   - structlog JSON audit log (instance/audit.log, rotación 5MB × 5)
   - Flask-Limiter (login + forgot password rate limiting)
   - Flask-WTF CSRF en todos los forms
   - Pillow validate-and-resize en uploads
   - itsdangerous tokens firmados (verify, reset, unsubscribe)
```

### Flujos críticos

1. **Cotización end-to-end**:
   `usuario` registra → crea vehículo → busca talleres por radio → solicita cotización a 1-5 talleres → talleres responden → comparativa con badges de ahorro → `usuario` selecciona ganador → Order `creada` → checkout simulado → Order `pagada` → tracking del trabajo.

2. **Compra de repuesto post-quote**:
   Tras seleccionar la cotización ganadora, los `repuestos_sugeridos` del taller se buscan por FTS5 contra el catálogo de la tienda → `usuario` agrega 1 repuesto por sugerencia → reserva de stock TTL 15min → checkout → stock decrementado.

3. **Onboarding de negocio**:
   `taller`/`tienda` se registra → `status=pending`, `approval_status=pending` → admin revisa cola `/admin/approvals` → aprobar/rechazar (con motivo) → email al solicitante → si aprobado: login habilitado y dashboard activo.

---

## Visual — AUTOBIT + Apple HIG

El visual es BINDING: las imágenes WhatsApp del cliente (referencias AUTOBIT PERÚ) son la dirección artística. La ejecución sigue **Apple Human Interface Guidelines**: tokens semánticos, tipografía system (-apple-system, SF Pro), spring easings, glassmorphism con fallback, dark mode con contraste WCAG AA.

- **Color protagonista**: `--brand-red: #8E1F2A` (light), `#E5616E` (dark — calculado para AA).
- **Spacing**: grid 4-pt (4, 8, 12, 16, 24, 32, 48, 64).
- **Radii**: `4 / 8 / 12 / 16 / 24` + `pill`.
- **Tipografía**: `--fs-body: 17px` baseline Apple. Headings con `letter-spacing: -0.02em`.
- **Bottom-nav** en mobile y desktop (compatibilidad PWA install).
- **Anti-flash**: inline script en `<head>` setea `data-theme` antes del paint.
- **Glass**: `backdrop-filter: blur(16px)` con fallback `background: var(--background-elevated)` cuando no hay soporte.
- **Skip-to-main link** + focus rings + alt text en imágenes (a11y baseline).

---

## Reglas de negocio (PMV)

- Cap **5 solicitudes de cotización por usuario por 24h**.
- **1-5 talleres** por solicitud (en este PMV; el spec admite hasta 10).
- Solicitud expira a los **7 días** sin respuestas → cierre automático vía cron.
- **Selección de cotización = creación inmediata de Order** (no hay ventana de reversibilidad — N1).
- **Comisión de plataforma OCULTA** al usuario (visible solo en admin) — N5.
- **Stock soft-reserve** TTL 15min en checkout. Cron cada 5 min libera vencidas.
- **Email-only** en PMV (sin SMS, sin push).
- **Reseñas**: `usuario` puntúa de 1 a 5 + comentario opcional **cuando el trabajo está finalizado** y aún no hay reseña — N4. La nota recalcula `Workshop.rating_avg`.
- **Idioma y moneda fijos**: `es-PE`, `S/` (PEN), `+51` — N6.
- **Eliminación de cuenta** out-of-scope PMV — el admin puede suspender desde `/admin/users` — N7.

---

## Cron jobs recomendados

Configurá estos en cron (Linux) o Task Scheduler (Windows):

| Comando | Frecuencia | Para qué |
|---|---|---|
| `flask cli expire-quotes` | diario (1 vez/día) | Cierra cotizaciones vencidas + notifica targets |
| `flask cli release-stale-reservations` | cada 5 min | Libera stock reservado >15 min sin pago |
| `flask cli purge-email-log --days 180` | mensual | Limpia `NotificationLog` antiguo |
| `flask cli rotate-audit-log` | semanal (opcional) | Snapshot manual del audit log |

Linux cron de ejemplo:

```cron
0 3 * * *   cd /opt/giuliano && /opt/giuliano/.venv/bin/flask cli expire-quotes
*/5 * * * * cd /opt/giuliano && /opt/giuliano/.venv/bin/flask cli release-stale-reservations
0 4 1 * *   cd /opt/giuliano && /opt/giuliano/.venv/bin/flask cli purge-email-log --days 180
```

---

## Testing

```powershell
# Toda la suite con cobertura
python tasks.py test-cov

# Subset por archivo
python tasks.py test tests/test_smoke.py

# Filtro por keyword
python tasks.py test -k "review"
```

Cobertura total (Lote 10): ~70% — gate `--cov-fail-under=70` activo. Áreas con menor cobertura son rutas admin (~68%) y `app/utils/mp.py` (0% — ver "Out of scope" abajo).

### Tests críticos

- `tests/test_smoke.py` — 6 tests, <1s. Verifica que la app arranca y que las rutas principales renderizan.
- `tests/test_security.py` — CSRF, ownership, rate-limit, image abuse, oversized uploads.
- `tests/test_critical_flows.py` — los 3 flujos end-to-end del diseño.
- `tests/test_perf_fts5.py` — benchmark FTS5 (p95 < 1ms con 500 parts).
- `tests/test_reviews.py` — feature de reseñas (Lote 10).

---

## Out of scope (PMV)

Estos puntos quedan deliberadamente fuera del PMV. Documentamos su path de reactivación post-PMV:

| Tema | Estado | Reactivación post-PMV |
|---|---|---|
| **Pasarela de pago real** | Stub `app/utils/mp.py` mantenido como base | Reemplazar por Culqi / Niubiz / Yape / Izipay (Perú); el SDK MP queda para Argentina/Latam |
| **App nativa (iOS/Android)** | PWA instalable cubre el caso | Wrap con Capacitor o build nativo cuando haya tracción |
| **Push notifications** | No hay SW push | Web Push API + service worker push handler |
| **SMS / WhatsApp** | Email-only | Provider-side (Twilio / WhatsApp Business API) |
| **Logística avanzada** | Tienda confirma envío manual | Integrar Olva / Shalom / etc. |
| **IA / recomendaciones** | Comparativa basada en reglas (avg + rating) | Modelo de scoring cuando haya datos suficientes |
| **Chat usuario↔taller** | Email + teléfono del perfil | WebSocket / link a WhatsApp |
| **Eliminación de cuenta GDPR-lite** | Admin suspende manualmente | Self-service con borrado diferido + export de datos |

---

## Roadmap post-PMV

Una vez el PMV valide la propuesta de valor con inversores y los primeros 10-20 talleres en Lima:

1. **Pasarela de pago real (Perú)** — Culqi o Niubiz como primera opción. Adapter en `app/services/payments.py`.
2. **Notificaciones push** — Web Push para iOS/Android desde la PWA.
3. **App nativa thin** — Capacitor wrap para mejor presencia en stores, sin reescribir la lógica.
4. **Chat tiempo real** — WebSocket entre `usuario` y `taller` durante el trabajo.
5. **Marketplace de repuestos extendido** — más tiendas, ranking por entrega, reputación.
6. **Programa de fidelización** — beneficios para usuarios recurrentes.
7. **Métricas avanzadas para talleres** — dashboard con ingresos, conversión, tiempo medio.
8. **Multi-ciudad** — extender más allá de Lima Metropolitana.

---

## Criterios de éxito PMV

| # | Criterio | Estado actual (capacidad seed) |
|---|----------|-------------------------------|
| SC-01 | ≥ 50 usuarios activos | Capacidad lista; 5 usuarios demo + onboarding abierto |
| SC-02 | ≥ 20 talleres aprobados | **20 talleres seed en Lima** (cumplido) |
| SC-03 | ≥ 30 cotizaciones cerradas | Capacidad lista; 5 demo + flujo abierto |
| SC-04 | ≥ 10 órdenes pagadas | Capacidad lista; 1 demo + flujo abierto |
| SC-05 | Demo end-to-end < 10 min | Verificado: register → vehículo → cotizar → comparar → checkout → tracking |
| SC-06 | Lighthouse PWA ≥ 90 | Manifest + SW + meta theme-color en su lugar |

---

## License

PRIVATE / WORK-IN-PROGRESS — propietario: cliente AutoBit (SYSLAB). Licencia comercial pendiente.
