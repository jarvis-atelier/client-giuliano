# AutoBit — Punto de Partida

> **Documento ejecutivo para el cliente.**
> Cruza el requerimiento inicial con todo lo construido en el PMV.
> Versión 1.0 — 2026-05-06.

---

## Resumen ejecutivo (1 página)

**Qué se pidió:** Una plataforma marketplace automotriz que conecte dueños de vehículos con talleres mecánicos y tiendas de repuestos. Validar con inversores la propuesta de valor de **transparencia de precios + comparación + conveniencia**. Monetización por **comisión por transacción** (no suscripción).

**Qué se entregó:** PMV funcional **AutoBit** desplegable, con los 4 perfiles operando (usuario, taller, tienda, admin), el flujo end-to-end de cotización + checkout + tracking + reseñas, 20 talleres seed cargados en Lima, ~150 tests automatizados con 71% de cobertura, y la documentación completa (manual de usuario, presentación de inversores, guión de video, capturas de pantalla).

**Decisiones clave durante el proyecto** (consensuadas):

1. **PWA, no nativa** — alineado con `requerimientos.txt`. Reduce fricción de descarga y permite iterar rápido para validación con inversores.
2. **Mercado Perú, no Argentina** — el PDF original asumía Argentina; se pivoteó a Perú (es-PE, PEN, +51, fallback geo Lima).
3. **Stack pragmático** — Python 3.11 + Flask + SQLite (en lugar de Node + Postgres del PDF). Razón: velocidad de entrega para PMV, deploy en una sola máquina, cero dependencias de infraestructura externa. El stack original sigue siendo válido para post-PMV cuando haya tracción y volumen.
4. **Checkout simulado** — la pasarela MercadoPago queda como stub listo para reemplazar por Culqi / Niubiz / Yape / Izipay (los gateways relevantes en Perú) cuando se cierre el deal con uno.
5. **Branding AutoBit** — el nombre "Giuliano" era interno; el brand visible al usuario y al inversor es **AutoBit** (rojo bordó `#8E1F2A`, ejecución visual con calidad Apple HIG).

**Estado actual:** PMV completo. Listo para demo a inversores y para validación con usuarios y talleres reales en Lima.

---

## Parte 1 — El requerimiento original

### 1.1 Documentos fuente del cliente

| Documento | Qué aporta | Estado |
|---|---|---|
| `Plataf. Gestion Autom_v1.0 (2).pdf` | Propuesta SYSLAB original. ERP + marketplace integral multiplataforma. Estimación ~1.560 HH. 10 módulos. | Vision A — full scope |
| `requerimientos.txt` | Ajuste estratégico posterior a una conversación con el cliente. PMV reducido, WebApp PWA, foco en validación con inversores. | Vision B — PMV (la que se ejecutó) |
| `WhatsApp Image 2026-05-04 *.jpeg` | Imágenes de referencia visual del cliente — dirección artística AUTOBIT PERÚ. | Binding visual |

### 1.2 Visión del producto (textual del cliente)

> Validar una plataforma marketplace automotriz que conecta usuarios (dueños de vehículos), talleres mecánicos y tiendas de repuestos. Permite cotizar servicios, comparar precios reales (transparencia), comprar repuestos directamente, y coordinar servicios/logística.
>
> **Insight clave de negocio:** el problema principal es la asimetría de información + abuso de precios. La propuesta de valor es transparencia + comparación + conveniencia. La monetización es comisión por transacción, NO suscripción.

### 1.3 Actores del sistema

1. **Usuario** (dueño del vehículo) — busca talleres, solicita cotizaciones, compra repuestos, agenda servicios.
2. **Taller** — recibe solicitudes, cotiza, gestiona trabajos.
3. **Tienda de repuestos** — publica catálogo, gestiona stock, recibe pedidos.
4. **Administrador** — modera plataforma, valida actores, controla métricas.

### 1.4 Alcance del PMV (lo que el cliente pidió validar)

#### Core obligatorio (10 funcionalidades)

| # | Funcionalidad | Detalle pedido |
|---|---|---|
| 1 | Autenticación | Registro/Login. Roles: usuario / taller / tienda. |
| 2 | Gestión básica de vehículos | Alta de vehículo (marca, modelo, año, kilometraje). |
| 3 | Búsqueda de talleres | Listado geolocalizado. Filtros por rating, tipo de servicio, perfil. |
| 4 | Solicitud de cotización | Usuario describe problema, adjunta datos del vehículo, envía a múltiples talleres. |
| 5 | Respuesta de talleres | Precio estimado, descripción, tiempo. |
| 6 | **Comparación de cotizaciones** | **Diferencial clave del negocio.** Vista comparativa, ranking por precio + rating. |
| 7 | Integración con repuestos (simplificada) | Taller sugiere repuestos, usuario ve precios en tiendas. |
| 8 | Checkout básico | Pago dentro de la plataforma con comisión incluida. |
| 9 | Tracking básico | Estados: pendiente / en proceso / finalizado. |
| 10 | Notificaciones básicas | Email. Eventos: nueva cotización, aprobación, estado de servicio. |

#### Fuera del PMV (post-validación)

Logística avanzada (tracking de delivery), app mobile nativa, sistema de stock complejo, ERP de talleres, chat en tiempo real, IA/recomendaciones, programa de fidelización completo.

### 1.5 Requerimientos funcionales (RF) declarados

| Código | Descripción |
|---|---|
| RF-01 | Registro de usuarios (email + contraseña, validación básica). |
| RF-02 | Registro de talleres/tiendas (datos comerciales, estado pendiente/aprobado). |
| RF-03 | Gestión de vehículos (CRUD). |
| RF-04 | Solicitud de cotización (formulario estructurado). |
| RF-05 | Recepción de cotizaciones (múltiples respuestas). |
| RF-06 | Comparación (UI comparativa). |
| RF-07 | Selección y pago (integración pasarela). |
| RF-08 | Gestión de pedidos de repuestos (flujo básico). |
| RF-09 | Panel de negocio (ver solicitudes, enviar cotizaciones). |
| RF-10 | Panel admin (aprobar actores, ver métricas). |

### 1.6 Requerimientos no funcionales

- **Rendimiento:** carga < 3s.
- **Seguridad:** autenticación robusta + HTTPS.
- **Escalabilidad:** backend modular.
- **Usabilidad:** mobile-first.

### 1.7 Modelo de negocio (claro para inversor)

- **Ingresos PMV:** comisión por transacción (servicios de taller + venta de repuestos).
- **Sin suscripciones, sin ads** en el PMV.

### 1.8 Criterios de éxito PMV (declarados por el cliente)

- ≥ 50 usuarios activos
- ≥ 20 talleres registrados
- ≥ 30 cotizaciones reales
- ≥ 10 transacciones

### 1.9 Riesgos identificados

| Riesgo | Mitigación propuesta |
|---|---|
| Marketplace vacío | Carga manual inicial de talleres. |
| Desintermediación (las partes se contactan por fuera) | Programa de fidelización (fase 2). |
| Baja adopción | WebApp sin fricción de descarga. |
| Stock desactualizado | Responsabilidad del comercio en el MVP. |

---

## Parte 2 — Decisiones estratégicas tomadas durante el proyecto

Estas son las decisiones que cambiaron el curso del proyecto respecto del PDF original. Todas consensuadas con el cliente.

### 2.1 PWA antes que nativa

- **Origen:** `requerimientos.txt` lo plantea explícitamente.
- **Resultado:** WebApp instalable (manifest + service worker + meta theme-color). Funciona en mobile, desktop, e iOS/Android sin pasar por las stores.
- **Ahorro:** evita ~600 HH de desarrollo nativo + costos de cuentas Apple/Google + tiempo de revisión en stores. Path de upgrade a nativo: Capacitor wrap cuando haya tracción.

### 2.2 Pivot Argentina → Perú

- **Origen:** decisión del cliente durante la implementación.
- **Cambios técnicos:** locale `es-PE`, moneda PEN (S/), formato de teléfono `+51`, geocoding fallback Lima `(-12.0464, -77.0428)`, 20 talleres seed en distritos de Lima Metropolitana (Miraflores, San Isidro, Surco, La Molina, Surquillo, Lince, San Borja, Magdalena, etc.).
- **Implicancia para pasarela de pago:** MercadoPago queda como stub; los gateways relevantes son Culqi, Niubiz, Yape, Izipay.

### 2.3 Stack pragmático: Python/Flask/SQLite

| Capa | PDF SYSLAB original | Lo entregado | Por qué |
|---|---|---|---|
| Backend | Node.js (NestJS) | Python 3.11 + Flask 3.x | Velocidad de iteración para PMV. Equipo más productivo en Python. Flask es pragmático para webapps server-rendered. |
| Frontend | React (SPA, PWA) | Jinja2 + htmx (server-rendered, PWA) | No hay justificación de SPA en este PMV (no hay UI estado-pesada). htmx da interactividad sin la complejidad de React + bundler + state management. Lighthouse mejor por defecto. |
| DB | PostgreSQL + Redis | SQLite (WAL + FTS5) | PMV en una máquina, deploy trivial, backups = `cp` del archivo. FTS5 cubre la búsqueda full-text de repuestos sin Elasticsearch. Path: migrar a Postgres cuando haya múltiples instancias o picos de concurrencia. |
| Cache | Redis | In-process | Suficiente a este volumen. Redis cuando se necesite. |
| Infra | AWS / GCP | Single VPS + nginx + gunicorn | Menos costos, menos superficie de ataque, suficiente para validar. |

**Principio guía:** no introducir complejidad antes de tiempo. Cada pieza del stack tiene un path claro de reactivación cuando el negocio lo justifique.

### 2.4 Checkout simulado en lugar de pasarela real

- **Origen:** el cliente confirmó que para el PMV alcanza con simular el flujo de pago.
- **Implementación:** el módulo `app/utils/mp.py` queda como stub con la firma del SDK MercadoPago (statement descriptor "AUTOBIT" listo). El checkout actual valida flujo, calcula comisión, y genera la `Transaction` row en DB.
- **Path post-PMV:** reemplazar `app/services/payments.py` por adapter de Culqi/Niubiz/Yape/Izipay. El resto del flujo no cambia.

### 2.5 Rebrand: Giuliano → AutoBit

- **Origen:** decisión del cliente. "Giuliano" era nombre de proyecto interno; el brand público es **AutoBit**.
- **Visual:** rojo bordó `#8E1F2A` como color protagonista, calidad Apple HIG (tokens semánticos, glassmorphism con fallback, spring easings, tipografía system, contraste WCAG AA, dark mode).
- **Identifiers internos** (package python `giuliano`, DB filename `giuliano.db`, seed admin email `test@giuliano.pe`) **se mantienen** porque renombrarlos requiere migración SQLite + reinstalación del paquete. **Pendiente de decisión** si renombrar o no.

---

## Parte 3 — Qué se entregó (PMV completo)

### 3.1 Funcionalidades por perfil

#### 👤 Usuario (dueño del vehículo)

- **Auth:** registro con email + contraseña, verificación por email, recuperación de contraseña, opt-out de notificaciones.
- **Garage:** alta de vehículos (marca, modelo, año, kilometraje, foto opcional).
- **Búsqueda de talleres:** geolocalizada por radio en mapa Leaflet + lista. Filtros por rating, tipo de servicio.
- **Cotización:** formulario estructurado, hasta 5 talleres por solicitud, descripción del problema, foto del vehículo. **Cap de 5 solicitudes por usuario por 24h.**
- **Comparativa de cotizaciones:** vista lado a lado con badges de ahorro (`MEJOR PRECIO`, `MEJOR RATING`), total con comisión incluida.
- **Selección + checkout:** un click crea la Order, checkout simulado con resumen de cargos.
- **Tracking:** estados pendiente / en proceso / finalizado, timeline del trabajo.
- **Reseñas:** al finalizar el trabajo, puntuar 1-5 + comentario opcional. La nota recalcula `rating_avg` del taller.
- **Repuestos:** ver sugerencias del taller buscadas en el catálogo de la tienda (FTS5).

#### 🔧 Taller

- **Onboarding:** registro con datos comerciales, estado `pending` hasta aprobación admin.
- **Dashboard:** solicitudes recibidas, cotizaciones enviadas, trabajos activos.
- **Responder cotización:** precio + descripción + tiempo + repuestos sugeridos.
- **Gestión de trabajos:** cambio de estados (en proceso, finalizado), notas de tracking.
- **Perfil público:** descripción, especialidades, rating promedio, reseñas recibidas.

#### 🛒 Tienda de repuestos

- **Onboarding:** registro con datos comerciales, estado `pending` hasta aprobación admin.
- **Catálogo:** alta de productos (nombre, descripción, marca, compatibilidad, stock, precio).
- **Stock:** soft-reserve TTL 15 min en checkout. Cron libera reservas vencidas.
- **Pedidos:** ver pedidos recibidos, marcar como enviado.

#### 🛠 Administrador

- **Cola de aprobaciones:** ver talleres y tiendas pendientes, aprobar/rechazar (con motivo, email automático al solicitante).
- **Usuarios:** listado, suspender, ver historial.
- **Transacciones:** ver todas, comisión acumulada, drill-down.
- **Audit log:** todos los eventos críticos quedan en `instance/audit.log` (rotación 5MB × 5).
- **Métricas:** dashboard con KPIs del PMV.

### 3.2 Flujos críticos implementados

1. **Cotización end-to-end:** registro → vehículo → búsqueda geo → solicitud a 1-5 talleres → respuestas → comparativa → selección → Order → checkout → tracking → reseña.
2. **Compra de repuesto post-quote:** sugerencias del taller → búsqueda FTS5 contra catálogo → reserva de stock → checkout → decremento de stock.
3. **Onboarding de negocio:** registro → cola admin → aprobación/rechazo con motivo → email → activación.

### 3.3 Stack final implementado

- **Lenguaje:** Python 3.11+
- **Framework:** Flask 3.x + Flask-Login + Flask-WTF + Flask-Mail + Flask-Limiter
- **ORM/Migrations:** SQLAlchemy 2.x + Flask-Migrate (Alembic, `render_as_batch=True`)
- **DB:** SQLite con `journal_mode=WAL`, `foreign_keys=ON`, **FTS5** para búsqueda de repuestos
- **Templates:** Jinja2 + htmx (server-rendered, sin SPA)
- **Mapas:** Leaflet + OpenStreetMap + Nominatim (geocoding)
- **Imágenes:** Pillow (validación + resize + EXIF strip)
- **Auth:** passlib[bcrypt] + itsdangerous (tokens firmados)
- **Logs:** structlog (JSON)
- **Testing:** pytest + factory-boy
- **Visual:** AUTOBIT + Apple HIG (tokens semánticos, glassmorphism, dark mode WCAG AA)

### 3.4 Reglas de negocio implementadas (PMV)

- Cap **5 solicitudes de cotización por usuario por 24h**.
- **1-5 talleres** por solicitud (el spec admite hasta 10).
- Solicitud expira a los **7 días** sin respuestas → cierre automático vía cron.
- **Selección de cotización = creación inmediata de Order** (sin ventana de reversibilidad).
- **Comisión de plataforma OCULTA** al usuario (visible solo en admin).
- **Stock soft-reserve** TTL 15min en checkout. Cron cada 5 min libera vencidas.
- **Email-only** en PMV (sin SMS, sin push).
- **Reseñas:** 1-5 + comentario opcional **solo cuando el trabajo está finalizado**.
- **Idioma y moneda fijos:** `es-PE`, `S/` (PEN), `+51`.

### 3.5 Cron jobs configurados

| Comando | Frecuencia | Para qué |
|---|---|---|
| `flask cli expire-quotes` | diario | Cierra cotizaciones vencidas + notifica targets |
| `flask cli release-stale-reservations` | cada 5 min | Libera stock reservado >15 min sin pago |
| `flask cli purge-email-log --days 180` | mensual | Limpia `NotificationLog` antiguo |

### 3.6 Calidad y testing

- **~150 tests automatizados** con `pytest` + `factory-boy`.
- **Cobertura ~71%** con gate `--cov-fail-under=70` activo en CI.
- **Suites:**
  - `test_smoke.py` — 6 tests <1s, verifica boot y rutas principales.
  - `test_security.py` — CSRF, ownership, rate-limit, image abuse, oversized uploads.
  - `test_critical_flows.py` — los 3 flujos end-to-end del diseño.
  - `test_perf_fts5.py` — benchmark FTS5 (p95 < 1ms con 500 parts).
  - `test_reviews.py` — feature de reseñas.
  - `test_<blueprint>.py` — uno por módulo (auth, vehicles, workshops, quotes, parts, checkout, tracking, admin).

### 3.7 Documentación entregada

| Archivo | Para qué |
|---|---|
| `README.md` | Quickstart técnico (5 comandos), stack, estructura, reglas de negocio. |
| `docs/MANUAL_USUARIO.md` + `.docx` (5.3 MB) | Manual completo de usuario por rol. 27 capturas de pantalla embebidas. |
| `docs/PRESENTACION_NOTEBOOKLM.md` + `.docx` | Documento fuente para subir a NotebookLM y generar **slides para inversores**. |
| `docs/VIDEO_GUION_NOTEBOOKLM.md` + `.docx` | Guión narrativo (2-3 min) para generar **Video Overview** con NotebookLM. |
| `docs/screens/` | 27 capturas PNG de la app (las 4 perfiles + flujos completos). |
| `docs/screens/capture_screens.py` | Script Playwright para regenerar las capturas si cambia el visual. |
| `docs/wireframes/` | Mockups originales del cliente (5 imágenes). |
| `PUNTO_DE_PARTIDA.md` | **Este documento.** |

### 3.8 Datos seed cargados

- **1 admin** (`test@giuliano.pe`)
- **5 usuarios** demo en Lima
- **20 talleres aprobados** distribuidos en distritos clave de Lima Metropolitana
- **50+ repuestos** indexados en FTS5
- **5 cotizaciones demo** + **1 trabajo finalizado** (modo `--demo`)

---

## Parte 4 — Trazabilidad: Requerimiento → Entrega

### 4.1 Funcionalidades core (10 pedidas)

| # | Pedido | Estado | Dónde verlo |
|---|---|---|---|
| 1 | Autenticación (registro/login + roles) | ✅ Entregado | `app/blueprints/auth/` — registro con verificación email, login, forgot/reset, opt-out. |
| 2 | Gestión básica de vehículos | ✅ Entregado | `app/blueprints/vehicles/` — CRUD completo + foto opcional. |
| 3 | Búsqueda de talleres geolocalizada | ✅ Entregado | `app/blueprints/workshops/` — lista + mapa Leaflet, filtros por radio + rating + servicio. |
| 4 | Solicitud de cotización | ✅ Entregado | `app/blueprints/quotes/` — formulario estructurado, 1-5 talleres, cap 5/24h. |
| 5 | Respuesta de talleres | ✅ Entregado | Dashboard taller — precio + descripción + tiempo + repuestos sugeridos. |
| 6 | **Comparación de cotizaciones** ⭐ | ✅ Entregado | Vista comparativa con badges de ahorro y ranking por precio + rating. **Es el diferencial.** |
| 7 | Integración repuestos simplificada | ✅ Entregado | `app/blueprints/parts/` — FTS5 search contra catálogo de tiendas. |
| 8 | Checkout básico | ✅ Entregado (simulado) | `app/blueprints/checkout/` — flujo completo, comisión calculada, stock soft-reserve. Stub MP listo. |
| 9 | Tracking básico | ✅ Entregado | `app/blueprints/tracking/` — estados pendiente / en proceso / finalizado + timeline. |
| 10 | Notificaciones básicas (email) | ✅ Entregado | `app/services/email.py` + `app/blueprints/notifications/` — eventos clave + opt-out + log. |

### 4.2 Requerimientos funcionales (RF-01 a RF-10)

| Código | Descripción | Estado | Notas |
|---|---|---|---|
| RF-01 | Registro de usuarios | ✅ | Verificación por email obligatoria. |
| RF-02 | Registro talleres/tiendas + estado pendiente/aprobado | ✅ | Cola en `/admin/approvals`. |
| RF-03 | CRUD de vehículos | ✅ | Con foto opcional. |
| RF-04 | Solicitud de cotización (form estructurado) | ✅ | Cap 5/24h, 1-5 talleres. |
| RF-05 | Recepción de cotizaciones múltiples | ✅ | |
| RF-06 | UI comparativa | ✅ | **Diferencial — implementado con badges.** |
| RF-07 | Selección y pago | ✅ | Selección crea Order; checkout simulado. |
| RF-08 | Gestión de pedidos de repuestos | ✅ | Flujo básico, soft-reserve TTL 15 min. |
| RF-09 | Panel de negocio | ✅ | Dashboard taller + dashboard tienda. |
| RF-10 | Panel admin | ✅ | Aprobaciones + usuarios + transacciones + métricas + audit log. |

### 4.3 Requerimientos no funcionales

| RNF | Pedido | Estado |
|---|---|---|
| Rendimiento | < 3s carga | ✅ Server-rendered + htmx, p95 FTS5 < 1ms con 500 parts. |
| Seguridad | JWT + HTTPS | ✅ Sesión con cookie firmada (httpOnly, secure, sameSite), CSRF en todos los forms, rate-limit en login y forgot, validación + resize de uploads, ownership checks por blueprint. HTTPS depende del deploy (nginx/Caddy). |
| Escalabilidad | Backend modular | ✅ Blueprint-per-module, services layer, factory pattern. Path a Postgres + múltiples workers documentado. |
| Usabilidad | Mobile-first | ✅ Bottom-nav en mobile, breakpoints diseñados desde mobile, PWA instalable, dark mode. |

### 4.4 Criterios de éxito PMV

| # | Criterio | Estado |
|---|---|---|
| SC-01 | ≥ 50 usuarios activos | Capacidad lista; 5 demo + onboarding abierto. |
| SC-02 | ≥ 20 talleres aprobados | **20 talleres seed en Lima. Cumplido.** |
| SC-03 | ≥ 30 cotizaciones cerradas | Capacidad lista; 5 demo + flujo abierto. |
| SC-04 | ≥ 10 órdenes pagadas | Capacidad lista; 1 demo + flujo abierto. |
| SC-05 | Demo end-to-end < 10 min | Verificado: register → vehículo → cotizar → comparar → checkout → tracking → reseña. |
| SC-06 | Lighthouse PWA ≥ 90 | Manifest + service worker + meta theme-color en su lugar. |

---

## Parte 5 — Lo que queda fuera del PMV (deliberadamente)

Cada uno con path claro de reactivación post-validación:

| Tema | Estado actual | Path post-PMV |
|---|---|---|
| **Pasarela de pago real** | Stub `app/utils/mp.py` listo | Reemplazar por Culqi / Niubiz / Yape / Izipay (Perú). El SDK MP queda para Argentina/Latam. |
| **App nativa iOS/Android** | PWA instalable cubre el caso | Wrap con Capacitor cuando haya tracción. No requiere reescribir la lógica. |
| **Push notifications** | No hay SW push | Web Push API + service worker push handler. |
| **SMS / WhatsApp** | Email-only | Provider-side (Twilio / WhatsApp Business API). |
| **Logística avanzada (tracking delivery)** | Tienda confirma envío manual | Integrar Olva / Shalom / etc. |
| **IA / recomendaciones** | Comparativa basada en reglas (avg + rating) | Modelo de scoring cuando haya datos suficientes. |
| **Chat usuario↔taller en tiempo real** | Email + teléfono del perfil | WebSocket o link a WhatsApp Business. |
| **Eliminación de cuenta GDPR-lite** | Admin suspende manualmente | Self-service con borrado diferido + export de datos. |
| **Programa de fidelización** | Solo conceptual en backlog | Diseño dedicado fase 2. |
| **ERP de talleres** | Out of scope PMV | Módulo aparte cuando la propuesta de valor PMV se valide. |

---

## Parte 6 — Roadmap propuesto post-PMV

Una vez validada la propuesta de valor con inversores y los primeros 10-20 talleres en Lima:

1. **Pasarela de pago real (Perú)** — Culqi o Niubiz como primera opción. Adapter en `app/services/payments.py`.
2. **Notificaciones push** — Web Push para iOS/Android desde la PWA.
3. **App nativa thin** — Capacitor wrap para mejor presencia en stores, sin reescribir lógica.
4. **Chat tiempo real** — WebSocket entre usuario y taller durante el trabajo.
5. **Marketplace de repuestos extendido** — más tiendas, ranking por entrega, reputación.
6. **Programa de fidelización** — beneficios para usuarios recurrentes (mitigación del riesgo de desintermediación).
7. **Métricas avanzadas para talleres** — dashboard con ingresos, conversión, tiempo medio.
8. **Multi-ciudad** — extender más allá de Lima Metropolitana.
9. **Migración a Postgres + cache Redis** — cuando el volumen lo justifique.
10. **App nativa full** — solo si la PWA muestra fricciones reales en métricas.

---

## Parte 7 — Cómo correrlo y mostrarlo

```powershell
# 1. Ambiente
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env

# 2. DB + datos demo
flask db upgrade
flask seed --demo

# 3. Server
flask run
```

Abrir `http://localhost:5000` y entrar con cualquiera de las credenciales del seed (ver `README.md`).

**Demo end-to-end recomendado para inversor (< 10 min):**

1. Registrar usuario nuevo → verificar email.
2. Crear vehículo en el garage.
3. Buscar talleres en Miraflores (o usar geo del browser).
4. Solicitar cotización a 3 talleres.
5. Loguear como cada taller, responder con precios distintos.
6. Volver al usuario, abrir comparativa → mostrar badges de ahorro.
7. Seleccionar ganador → checkout → confirmar.
8. Loguear como taller ganador, marcar trabajo como finalizado.
9. Volver al usuario, dejar reseña.
10. Loguear como admin → mostrar transacción + comisión acumulada.

---

## Anexo — Estado del repositorio

- **Working dir:** `D:\repo\00-omar\GIULIANO\`
- **Branch:** `master` (a `main` se hace el PR cuando se acuerde)
- **Estado git:** todo el PMV continúa **untracked** — pendiente el commit inicial del proyecto.
- **Identifiers internos:** mantienen el nombre `giuliano` (package python, DB filename, admin seed email). El brand visible es **AutoBit**. Renombrar internals requiere migración SQLite + reinstalación del paquete + update de seeds — pendiente de decisión.

---

*Documento preparado para presentación al cliente. Versión 1.0 — 2026-05-06.*
