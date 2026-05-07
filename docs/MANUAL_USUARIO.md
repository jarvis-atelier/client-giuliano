# Manual de Usuario — AutoBit

> **Plataforma de gestión automotriz multiplataforma** — Marketplace que conecta dueños de vehículos con talleres mecánicos y tiendas de repuestos en Perú.

---

## Tabla de contenidos

1. [Qué es AutoBit](#1-que-es-autobit)
2. [Conceptos básicos](#2-conceptos-basicos)
3. [Cómo registrarse](#3-como-registrarse)
4. [Cómo iniciar sesión](#4-como-iniciar-sesion)
5. [Navegación por rol](#5-navegacion-por-rol)
6. [Guía para Usuario común (dueño de vehículo)](#6-guia-para-usuario-comun)
7. [Guía para Taller mecánico](#7-guia-para-taller-mecanico)
8. [Guía para Tienda de repuestos](#8-guia-para-tienda-de-repuestos)
9. [Guía para Administrador](#9-guia-para-administrador)
10. [Preguntas frecuentes](#10-preguntas-frecuentes)
11. [Apéndice: capturas de pantalla](#11-apendice-capturas)

---

## 1. Qué es AutoBit

AutoBit es una **WebApp** que permite a los dueños de vehículos:

- Registrar sus autos en un "garage digital".
- Solicitar **cotizaciones** a múltiples talleres simultáneamente.
- **Comparar precios y reseñas** en una sola pantalla.
- **Pagar dentro de la plataforma** sin chequear de mano en mano.
- Hacer seguimiento del trabajo en tiempo real.
- Comprar repuestos sugeridos por el taller con precios transparentes.

Para los talleres y tiendas, AutoBit es un canal de adquisición de clientes con cobro automático y validación de identidad.

**No es una app de descargar.** Funciona en cualquier navegador moderno (Chrome, Edge, Safari, Firefox), tanto en mobile como desktop.

> 📷 **Captura: pantalla de inicio (landing público)**
> ![Pantalla de inicio AutoBit](screens/00-landing.png)

---

## 2. Conceptos básicos

### Roles del sistema

| Rol | Quién es | Qué hace |
|---|---|---|
| 👤 **Usuario** | Dueño del vehículo | Registra autos, pide cotizaciones, compara, paga, califica |
| 🔧 **Taller** | Mecánico / taller mecánico | Recibe solicitudes, cotiza, gestiona trabajos en proceso |
| 🏪 **Tienda** | Vendedor de repuestos | Publica catálogo, gestiona stock, procesa pedidos |
| 👑 **Administrador** | Equipo AutoBit | Modera, aprueba negocios, ve métricas, audita |

### Flujo principal: cotización end-to-end

1. **Usuario** registra su auto y describe el problema.
2. Selecciona hasta 5 talleres y envía la solicitud.
3. **Talleres** reciben notificación y responden con precio + tiempo + descripción.
4. **Usuario** compara las respuestas en una pantalla con badges "Mejor precio" y "Más rápido".
5. **Usuario** acepta una cotización → se crea automáticamente la Orden.
6. **Usuario** paga (PMV: pago simulado; producción: pasarela real).
7. **Taller** ejecuta el trabajo y va actualizando el estado: `pendiente → en proceso → finalizado`.
8. **Usuario** califica el servicio cuando finaliza.

---

## 3. Cómo registrarse

1. Ingresá a la plataforma: `https://laagencia.myvnc.com/autobit/` (o `https://datacivis.myvnc.com/autobit/`).
2. Hacé click en **"Crear cuenta"** o navegá a `/auth/register`.
3. Elegí qué tipo de cuenta querés:
   - **Usuario** — soy dueño de un auto y busco talleres.
   - **Taller** — tengo un taller y quiero recibir clientes.
   - **Tienda** — vendo repuestos y quiero un canal de venta.
4. Completá email + contraseña (mínimo 10 caracteres con mayúsculas y números).
5. Confirmá la contraseña y dale a **"Crear cuenta"**.

> 📷 **Captura: registro con role picker**
> ![Pantalla de registro con 3 cards Usuario/Taller/Tienda](screens/03-register.png)

### ⚠ Importante: aprobación manual de talleres y tiendas

Si te registraste como **Taller** o **Tienda**, tu cuenta queda en estado `pendiente` hasta que un administrador la apruebe. Mientras tanto vas a ver:

> 📷 **Captura: pantalla "esperando aprobación"**
> ![Mensaje "Tu cuenta está en revisión"](screens/04-awaiting-approval.png)

Vas a recibir un email cuando seas aprobado o rechazado (con motivo).

Los **Usuarios** se activan inmediatamente, no necesitan aprobación.

---

## 4. Cómo iniciar sesión

1. Ingresá a la home: `https://[host]/autobit/`
2. Hacé click en **"Ingresar"** (esquina superior derecha) o navegá a `/auth/login`.
3. Email + contraseña → **"Entrar"**.
4. Si tildás **"Recordame"**, no te pide login por 30 días en ese dispositivo.

> 📷 **Captura: login**
> ![Form de login con campos email + password](screens/05-login.png)

Después del login, te llevamos automáticamente al dashboard correspondiente a tu rol:

- **Usuario** → Home con tu garage y cotizaciones recientes
- **Taller** → Cola de cotizaciones por responder (`/dashboard/quotes`)
- **Tienda** → Tus listings de catálogo (`/dashboard/parts/listings`)
- **Admin** → Panel administrativo (`/admin/`)

### ¿Te olvidaste la contraseña?

Click en **"¿Olvidaste tu contraseña?"** debajo del form. Te llega un email con un link de recupero válido por 1 hora.

> 📷 **Captura: recuperar contraseña**
> ![Form para ingresar email y recibir link de recupero](screens/06-forgot.png)

---

## 5. Navegación por rol

AutoBit muestra **una navegación distinta para cada rol**, así sólo ves lo que podés usar. No vas a tocar un link que te tire "Sin permiso".

### 👤 Usuario común — bottom-nav (5 íconos)

| Ícono | Etiqueta | Adónde lleva |
|---|---|---|
| 🏠 | **Home** | Landing personal con tu garage |
| 🔧 | **Servicios** | Buscar talleres |
| ➕ (rojo) | **+ Cotización nueva** | Crear una solicitud |
| 🚗 | **Vehículos** | Tu garage de autos |
| 📥 | **Pedidos** | Tus cotizaciones y órdenes |

### 🔧 Taller — bottom-nav (5 íconos)

| Ícono | Etiqueta | Adónde lleva |
|---|---|---|
| 📥 | **Cola** | Cotizaciones pendientes de responder |
| 🕐 | **Trabajos** | Trabajos asignados (pendiente / en proceso / finalizado) |
| 🔧 (rojo, central) | **Mi taller** | Editar tu perfil de taller |
| 📍 | **Buscar** | Lista pública de talleres |
| 👤 | **Perfil** | Tu perfil de taller (mismo que el central) |

### 🏪 Tienda — bottom-nav (5 íconos)

| Ícono | Etiqueta | Adónde lleva |
|---|---|---|
| 📦 | **Catálogo** | Tus repuestos publicados |
| 🔍 | **Buscar** | Catálogo público de repuestos |
| ➕ (rojo, central) | **+ Agregar** | Subir un nuevo repuesto |
| 🏠 | **Home** | Pantalla principal |
| 👤 | **Perfil** | Volver a tu catálogo |

### 👑 Administrador — sidebar lateral (no bottom-nav)

El admin ve un **sidebar fijo a la izquierda** en desktop, con 8 secciones:

- Dashboard
- Usuarios
- Talleres y tiendas (con badge de pendientes)
- Trabajos
- Transacciones
- Catálogo
- Audit log
- Email log

En el footer del sidebar: theme toggle (sol/luna) + Cerrar sesión.

En **mobile**, el sidebar se colapsa y aparece un **botón rojo flotante** arriba a la izquierda. Tocalo para abrir el menú.

> 📷 **Captura: sidebar admin (desktop)**
> ![Sidebar admin con menú completo](screens/40-admin-dashboard.png)

> 📷 **Captura: drawer admin abierto en mobile**
> ![Drawer mobile con todas las secciones](screens/46-admin-drawer-open-mobile.png)

> 💡 **Bypass admin**: el admin puede acceder a CUALQUIER pantalla de cualquier rol (vehículos, talleres, cotizaciones, etc.) para auditar y moderar. Eso es por diseño.

---

## 6. Guía para Usuario común

### 6.1 Tu garage — registrar un vehículo

1. Desde la home, andá a **"Vehículos"** en el menú inferior.
2. Click en **"Agregar vehículo"** (botón rojo).
3. Completá:
   - **Marca** (Toyota, Hyundai, Kia, etc.)
   - **Modelo** (Yaris, Accent, Sportage, etc.)
   - **Año** (entre 1950 y el actual + 1)
   - **Kilometraje actual**
   - **Patente** (formato peruano AAA-NNN o NNN-AAA)
   - **Color, combustible, transmisión** (opcional pero recomendado)
   - **Foto** (opcional, JPG/PNG/WebP, máx 5 MB)
4. Click en **"Guardar"**.

> 📷 **Captura: garage con varios autos**
> ![Cards estilo garage con foto + marca + modelo + año](screens/10-garage.png)

### 6.2 Buscar talleres

1. Andá a **"Servicios"** desde el bottom-nav.
2. Vas a ver una lista de talleres aprobados con:
   - Foto + nombre
   - Rating (estrellas y cantidad de reviews)
   - Distancia desde tu ubicación (si activaste "Usar mi ubicación")
   - Servicios que ofrecen (frenos, aceite, alineación, etc.)
3. Filtros disponibles:
   - **Texto libre** — busca en nombre + descripción
   - **Servicio** — frenos, aceite, suspensión, etc.
   - **Rating mínimo** — 3, 4 o 5 estrellas
   - **Radio en km** — desde tu ubicación
4. En desktop, también ves un **mapa interactivo** con los talleres marcados.

> 📷 **Captura: búsqueda de talleres con mapa**
> ![Lista a la izquierda + mapa Leaflet a la derecha con pins rojos](screens/11-workshops-search.png)

### 6.3 Pedir una cotización

1. Click en **"+ Cotización nueva"** (ícono rojo central del bottom-nav).
2. **Paso 1**: elegí qué auto + describí el problema (mínimo 20 caracteres).
   - Ejemplo: *"Necesito cambio de pastillas de freno delanteras y revisar un ruido al frenar."*
   - Indicá la **urgencia**: baja, media o alta.
3. **Paso 2**: seleccioná **hasta 5 talleres** entre los que aparecen en tu zona.
4. Click en **"Enviar solicitud"**.

> 📷 **Captura: paso 1 del formulario**
> ![Form con vehículo selector + textarea de problema + urgencia](screens/12-quote-step1.png)

> 📌 **Límite de spam**: máximo 5 cotizaciones por día por usuario.

### 6.4 Comparar respuestas — el corazón de AutoBit ⭐

Cuando uno o varios talleres respondan, vas a verlas en **"Pedidos"** del bottom-nav. Click en la cotización abierta.

En la pantalla **"Comparar"** vas a ver:

- Una **tarjeta por taller** que respondió, con:
  - Precio (en S/)
  - Tiempo estimado de trabajo
  - Rating del taller
  - Distancia
  - Validez de la oferta (countdown)
- **Badges automáticos**:
  - 🟢 **"Mejor precio"** — la oferta más barata
  - 🔴 **"Más rápido"** — la que termina antes
  - **"Mejor opción"** — combinación de precio + rating + tiempo
- **Sortear** por: precio, rating, tiempo.

> 📷 **Captura: comparativa con badges**
> ![Cards con badges Mejor precio + Más rápido + savings vs avg](screens/14-quote-compare.png)

Click en **"Aceptar y continuar"** del taller que elijas. Se crea inmediatamente una **Orden** y los demás talleres son notificados que no fueron seleccionados.

### 6.5 Pagar (simulación PMV)

Después de aceptar, vas a la pantalla de revisión:

> 📷 **Captura: review del checkout**
> ![Card con totales en S/ + disclaimer "PMV pago simulado"](screens/15-checkout-review.png)

1. Revisás el resumen: servicio + total en soles peruanos.
2. Click en **"Continuar al pago"** (botón rojo).
3. Te confirma el pago al instante (en producción: redirect a Culqi/Yape/Niubiz).
4. Ves la pantalla de **éxito** con animación + CTA "Ver tracking".

> 📷 **Captura: éxito del pago**
> ![Check verde grande + "¡Pago confirmado!"](screens/16-checkout-success.png)

### 6.6 Tracking del trabajo

Andá a **"Pedidos"** y click en el job activo. Vas a ver:

- Estado actual: `pendiente`, `en proceso` o `finalizado`.
- **Timeline** con cada cambio de estado, autor y timestamp.
- Datos del taller asignado (teléfono, email, dirección).
- Resumen de la orden y total pagado.

> 📷 **Captura: lista de trabajos**
> ![Lista con jobs y status badges](screens/17-tracking-list.png)

> 📷 **Captura: tracking detail**
> ![Timeline vertical con dots + cards de cada evento](screens/17-tracking-detail.png)

### 6.7 Calificar el servicio

Cuando el taller marca el job como `finalizado`, en la pantalla de tracking aparece un form para dejar reseña:

- Rating de 1 a 5 estrellas.
- Comentario opcional.

Tu reseña recalcula el `rating_avg` del taller automáticamente.

### 6.8 Comprar repuestos

Si la cotización aceptada tiene **repuestos sugeridos**, vas a verlos listados con un link **"Buscar precios"**.

1. Click → te lleva al catálogo filtrado por el repuesto sugerido.
2. Compará precios entre tiendas (sortear por precio o stock).
3. Click en **"Elegir esta opción"** del listing que prefieras.
4. El repuesto se agrega a tu Orden actual.
5. La tienda envía al taller, vos no tenés que mover un dedo.

> 📷 **Captura: catálogo de repuestos**
> ![Grid de cards con foto + nombre + precio + stock](screens/18-parts-catalog.png)

> 📌 **Reserva de stock**: cuando agregás un repuesto a tu orden, queda **reservado por 15 minutos** mientras pagás. Si no pagás en ese tiempo, vuelve a estar disponible.

---

## 7. Guía para Taller mecánico

### 7.1 Tu dashboard

Después de loguearte, aterrizás en **"Cola"** del bottom-nav (`/dashboard/quotes`) — la **cola de cotizaciones pendientes**.

> 📷 **Captura: cola del taller**
> ![Lista de cotizaciones recibidas con vehículo + descripción problema + botón "Responder"](screens/20-taller-dashboard.png)

### 7.2 Responder una cotización

1. Click en una cotización pendiente.
2. Vas a ver:
   - Datos del vehículo del usuario (marca, modelo, año, km).
   - Descripción del problema escrita por el usuario.
3. Completá tu respuesta:
   - **Precio estimado** en PEN (S/)
   - **Descripción del trabajo** que vas a hacer
   - **Tiempo estimado** en días
   - **Repuestos sugeridos** (opcional, lista de nombre + cantidad + precio aprox)
4. Click en **"Enviar cotización"**.

> 📷 **Captura: form de respuesta del taller**
> ![Form con campos precio + descripción + tiempo + repuestos sugeridos](screens/21-taller-respond.png)

### 7.3 Cuando ganás una cotización

Si el usuario te elige, recibís un email + ves el job en **"Trabajos"**. El job arranca en estado `pendiente`.

> 📷 **Captura: lista de trabajos del taller**
> ![Vista de jobs asignados al taller](screens/22-taller-jobs.png)

Para avanzar:

1. Click en el job → **"Marcar en proceso"** cuando empezás.
2. Cuando terminás → **"Marcar finalizado"**.

> 📷 **Captura: tracking desde el lado del taller**
> ![Vista del job con CTAs de transición de estado](screens/22-taller-job-tracking.png)

### 7.4 Tu perfil

Click en **"Mi taller"** (ícono central del bottom-nav) para editar:

- Nombre del negocio + descripción
- Dirección, ciudad, barrio (con mapa)
- Teléfono, email de contacto
- Servicios que ofrecés (multi-select del catálogo)
- Foto de logo + foto de banner
- Horarios

Estos datos los ven los usuarios cuando buscan talleres.

> 📷 **Captura: perfil del taller**
> ![Form de edición del taller](screens/23-taller-profile.png)

---

## 8. Guía para Tienda de repuestos

### 8.1 Tu catálogo

Después de loguearte, aterrizás en **"Catálogo"** (`/dashboard/parts/listings`) — tus repuestos publicados.

> 📷 **Captura: catálogo de la tienda**
> ![Tabla con repuestos: nombre + stock + precio + acciones (editar/desactivar)](screens/30-tienda-catalog.png)

### 8.2 Agregar un repuesto

1. Click en **"+ Agregar"** (ícono central del bottom-nav).
2. Completá:
   - Nombre, marca, modelo compatible
   - Año mínimo / año máximo de compatibilidad
   - Código OEM (opcional pero ayuda a aparecer en búsquedas)
   - Precio en PEN (S/)
   - Stock inicial
   - Días de entrega estimados
   - Descripción
   - Foto
3. **Guardar**.

> 📷 **Captura: form nuevo repuesto**
> ![Form para agregar un repuesto al catálogo](screens/31-tienda-new-listing.png)

### 8.3 Cuando alguien te compra

- El sistema reserva el stock por 15 minutos automáticamente.
- Si el usuario paga: el stock se decrementa real, recibís email con datos del taller destino.
- Si no paga en 15 min: la reserva se libera automáticamente.

---

## 9. Guía para Administrador

### 9.1 Dashboard

Login como admin → aterrizás en `/admin/`. Vas a ver:

> 📷 **Captura: dashboard admin**
> ![Sidebar a la izquierda + grid 4-up de métricas: usuarios, talleres aprobados, comisión acumulada, transacciones](screens/40-admin-dashboard.png)

Métricas mostradas:

- **Usuarios activos** (totales y de hoy)
- **Talleres aprobados** + pendientes a revisar
- **Tiendas aprobadas** + pendientes
- **Comisión acumulada** (en S/)
- **Cotizaciones de los últimos 30 días**
- **Total transado**
- **Catálogo de repuestos**
- **Pendientes a revisar** con CTA directo a la cola

### 9.2 Aprobar talleres y tiendas nuevos

Andá a **"Talleres y tiendas"** → ahí ves la cola de cuentas pendientes.

> 📷 **Captura: cola de aprobación**
> ![Lista con cuentas pendientes + botones "Aprobar" y "Rechazar"](screens/41-admin-pending-businesses.png)

Por cada cuenta pendiente:

- Click en **"Aprobar"** → la cuenta se activa, el dueño recibe email de bienvenida.
- Click en **"Rechazar"** → te pide motivo (mínimo 10 chars), se notifica al dueño con el motivo.

### 9.3 Gestionar usuarios

Andá a **"Usuarios"** → ves todos los usuarios con filtros por rol, estado, fecha.

> 📷 **Captura: gestión de usuarios**
> ![Tabla con todos los usuarios + filtros](screens/42-admin-users.png)

Por cada usuario podés:

- Ver detalle
- **Suspender** (queda inactivo, no puede loguear)
- **Reactivar**
- Cambiar rol (de usuario a taller, etc.)

### 9.4 Auditoría

> 📷 **Captura: transacciones**
> ![Lista de transacciones SIMULATED con totales en S/](screens/43-admin-transactions.png)

> 📷 **Captura: audit log**
> ![Stream de eventos del sistema con filtros](screens/44-admin-audit-log.png)

- **`/admin/transactions`**: todas las transacciones (incluso las simuladas con `SIMULATED-*`). Total transado y comisión acumulada en el header.
- **`/admin/audit-log`**: log de eventos del sistema (login, fallos, transiciones de estado, etc.) con filtro por tipo de evento.
- **`/admin/email-log`**: emails enviados (para auditoría y debugging).

### 9.5 Vista mobile del admin

> 📷 **Captura: dashboard admin en mobile (drawer cerrado)**
> ![Pantalla con FAB rojo arriba a la izquierda + cards de métricas](screens/45-admin-dashboard-mobile.png)

> 📷 **Captura: drawer abierto en mobile**
> ![Sidebar deslizado desde la izquierda con todas las opciones](screens/46-admin-drawer-open-mobile.png)

En mobile el sidebar se colapsa. Tocá el **botón rojo flotante** arriba a la izquierda para abrirlo.

---

## 10. Preguntas frecuentes

**¿Necesito descargar una app?**
No. AutoBit corre en cualquier browser moderno. Funciona en mobile y desktop por igual.

**¿Cómo se cobra la comisión?**
La comisión por transacción está incluida en el precio que ve el usuario (default 7%). El taller recibe el monto neto. En el PMV está simulado; en producción se procesa con la pasarela peruana (Culqi / Yape / Niubiz / Izipay).

**¿Puedo registrar más de un auto?**
Sí, todos los que quieras. El garage no tiene límite.

**¿Cuánto tiempo tarda la aprobación de un taller / tienda?**
Manual por un administrador. Dependiendo del horario, entre 2 horas y 1 día hábil.

**¿Cómo me protegen del fraude?**
- Aprobación manual de talleres y tiendas.
- Pagos centralizados en la plataforma (no transferencias directas).
- Audit log completo de todas las acciones críticas.
- Rate-limiting en login y password reset.

**Olvidé mi contraseña.**
En el login, click en "¿Olvidaste tu contraseña?" → ingresás tu email → te llega un link válido por 1 hora.

**No me llega el email de password reset.**
Revisá tu bandeja de spam. Si no aparece tras 5 minutos, contactá al admin (PMV).

**¿Por qué dice "PMV — pago simulado"?**
Es la fase de validación con inversores. La pasarela real (Culqi/Yape/Niubiz) se integra después de la validación inicial. El flujo end-to-end ya funciona idéntico al de producción.

**¿Por qué cuando entro me lleva a un dashboard y no a la home pública?**
AutoBit redirige según tu rol post-login: usuario al landing, taller a la cola, tienda al catálogo, admin al panel. Eso evita que veas pantallas que no podés usar.

---

## 11. Apéndice: capturas

Las capturas están en `docs/screens/`. Para regenerarlas automáticamente con el dataset de seed:

```powershell
cd D:\repo\00-omar\GIULIANO
.venv\Scripts\activate
pip install playwright
playwright install chromium
python docs/screens/capture_screens.py
```

El script inicia un Chromium headless, loguea con cada rol del seed, navega cada pantalla del manual y guarda los PNG en `docs/screens/`. Toma ~90 segundos en correr.

### Convenciones de nombres

| Prefijo | Sección |
|---|---|
| `00-` a `09-` | Auth (landing, login, register, recuperar) |
| `10-` a `19-` | Vistas de Usuario común |
| `20-` a `29-` | Vistas de Taller |
| `30-` a `39-` | Vistas de Tienda |
| `40-` a `49-` | Vistas de Administrador |

---

**Versión del documento**: 2.0 — PMV Marketplace Automotriz Perú
**Marca**: AutoBit
**Última actualización**: 2026-05-06
