# AutoBit — Plataforma de Gestión Automotriz

> **Documento fuente para NotebookLM** — formato optimizado para que NotebookLM genere automáticamente una presentación de slides estructurada.
>
> *Cómo usar*: subí este `.md` a NotebookLM como source. Pedí: "Generá una presentación profesional para inversores con estos contenidos."

---

## 1. RESUMEN EJECUTIVO

**AutoBit** es un marketplace digital que conecta dueños de vehículos en Perú con talleres mecánicos y tiendas de repuestos, eliminando la asimetría de información que históricamente ha favorecido el abuso de precios en la industria automotriz.

La plataforma permite **cotizar a múltiples talleres simultáneamente**, comparar respuestas en tiempo real, **pagar dentro de la plataforma** y hacer seguimiento del trabajo punta a punta — todo desde el navegador, sin necesidad de descargar una aplicación.

**Estado actual**: PMV completo, validable con inversores. 149 tests automatizados verde, 70 endpoints, datos demo cargados.

> 📷 **Pantalla de inicio (landing público)**
> ![Landing público de AutoBit con CTA principal](screens/00-landing.png)

---

## 2. EL PROBLEMA

La experiencia de mantener un auto en Perú está rota:

- **Asimetría de información**: el dueño no conoce los precios reales del mercado. El taller cotiza "lo que cree que el cliente puede pagar".
- **Abuso de precios**: misma reparación puede costar S/ 250 en un taller y S/ 720 en otro a 3 cuadras.
- **Falta de transparencia**: no hay forma fácil de ver reseñas, especialidades o tiempos reales.
- **Pago de mano en mano**: sin trazabilidad, sin garantía, sin seguro.
- **Repuestos opacos**: el taller compra a precio X, le cobra al dueño 1.5X, sin visibilidad.

**Cifra de impacto**: el dueño promedio sobre-paga entre 30% y 60% en cada visita al taller por falta de comparación.

---

## 3. LA SOLUCIÓN

AutoBit resuelve el problema con **3 mecanismos centrales**:

### 3.1 Comparación múltiple en una pantalla
El usuario describe el problema una sola vez y selecciona hasta 5 talleres. **Cada taller responde con precio, tiempo y descripción**, y el sistema muestra todas las respuestas lado a lado con badges automáticos de "Mejor precio" y "Más rápido".

> 📷 **Comparativa de cotizaciones — corazón del producto**
> ![Cards lado a lado con precio, tiempo, rating y badges Mejor precio/Más rápido](screens/14-quote-compare.png)

### 3.2 Pago centralizado con comisión incluida
La transacción **ocurre dentro de la plataforma**. El usuario paga, AutoBit retiene la comisión, el taller recibe el resto. Eso da **trazabilidad, seguro implícito y reduce fricción**.

> 📷 **Checkout — review del pago en S/ (PEN)**
> ![Card con totales en soles peruanos y disclaimer PMV pago simulado](screens/15-checkout-review.png)

> 📷 **Confirmación del pago**
> ![Check verde grande con animación spring y CTA "Ver tracking"](screens/16-checkout-success.png)

### 3.3 Catálogo de repuestos transparente
Cuando el taller sugiere repuestos, el usuario **ve los precios de varias tiendas** y elige. El repuesto se reserva por 15 minutos durante el checkout para evitar conflictos de stock.

> 📷 **Catálogo de repuestos con búsqueda FTS5**
> ![Grid de cards de repuestos con foto, precio en S/ y stock](screens/18-parts-catalog.png)

### 3.4 Navegación inteligente por rol
Cada rol (Usuario, Taller, Tienda, Admin) ve **una navegación distinta** con solo los accesos que le corresponden. No se confunde el flujo, no se topa con pantallas inaccesibles.

> 📷 **Garage del usuario común — vista mobile-first**
> ![Cards estilo garage con foto, marca, modelo y año por vehículo](screens/10-garage.png)

> 📷 **Cola del taller — cotizaciones pendientes de responder**
> ![Lista de cotizaciones recibidas con vehículo, problema y botón Responder](screens/20-taller-dashboard.png)

> 📷 **Catálogo de la tienda de repuestos**
> ![Tabla con repuestos publicados, stock, precio y acciones](screens/30-tienda-catalog.png)

> 📷 **Sidebar admin (desktop) con dashboard de métricas**
> ![Sidebar lateral fijo + grid 4-up de métricas: usuarios, talleres aprobados, comisión, transacciones](screens/40-admin-dashboard.png)

---

## 4. DIFERENCIAL VS. COMPETENCIA

| | Booking informal vía WhatsApp | Apps de servicio domiciliario | **AutoBit** |
|---|---|---|---|
| Comparación de precios | ❌ | ❌ | ✅ |
| Pago centralizado | ❌ | ✅ | ✅ |
| Catálogo de repuestos | ❌ | ❌ | ✅ |
| Trazabilidad / audit | ❌ | Parcial | ✅ |
| Multi-rol (taller + tienda) | ❌ | ❌ | ✅ |
| Sin descarga | ✅ | ❌ | ✅ |

El diferencial real es **la comparativa de cotizaciones** — ningún competidor en el mercado peruano lo ofrece hoy.

---

## 5. CASO DE USO PARA INVERSOR

### Ejemplo numérico

**María tiene un Toyota Yaris 2020 con problema en los frenos.**

Sin AutoBit:
- Llama a un taller, le cotizan **S/ 580**.
- Acepta sin comparar.
- Paga en efectivo, sin recibo válido.

Con AutoBit:
- Selecciona 4 talleres en su zona desde el browser.
- En 90 minutos recibe 4 respuestas: **S/ 280, S/ 320, S/ 410, S/ 490**.
- Acepta la de S/ 280 (taller mejor calificado dentro de las 2 más baratas).
- Paga en la app con tarjeta o Yape.
- Le llega email de confirmación + tracking.

**Ahorro: S/ 300 (52%).** Comisión AutoBit: S/ 19.60 (7%).

> 📷 **Caso María — la pantalla que decide la conversión**
> ![Las 4 cotizaciones de María lado a lado con badge Mejor precio destacado](screens/14-quote-compare.png)

---

## 6. ARQUITECTURA DEL SISTEMA

### Stack tecnológico

- **Frontend + Backend**: Python + Flask + Jinja2 (server-rendered, sin SPA)
- **Base de datos**: SQLite con FTS5 (búsqueda full-text de repuestos), Write-Ahead Logging
- **UI dinámica**: htmx para interacciones sin recargar página
- **Estética visual**: Apple HIG (typography, spacing, glassmorphism, spring animations) sobre identidad **AutoBit** (rojo bordó protagonista)
- **Geo**: Leaflet + OpenStreetMap, geocoding via Nominatim con cache, búsqueda por bounding box + Haversine
- **Pago**: simulado en PMV; production-ready para Culqi / Yape / Niubiz / Izipay

> 📷 **Búsqueda geo de talleres en Lima — Leaflet + Nominatim**
> ![Lista de talleres a la izquierda + mapa con pins rojos en Lima Metropolitana](screens/11-workshops-search.png)
- **Email**: Flask-Mail con plantillas Jinja2 + opt-out por usuario
- **Admin**: panel completo con sidebar, dashboards, audit log, moderación

### Por qué este stack

- **Iteración rápida**: 1 desarrollador puede iterar en horas, no días.
- **Cero infraestructura compleja**: deployment en cualquier VPS o servicio managed (Render, Fly.io, AWS).
- **Costos mínimos**: la plataforma corre con S/ 0 hasta los primeros ~500 usuarios.
- **Migración prevista**: Postgres + Redis cuando los volúmenes lo requieran.

---

## 7. MERCADO Y MONETIZACIÓN

### Mercado objetivo (Perú)

- **Lima Metropolitana**: ~3.2 millones de vehículos privados (Ministerio de Transportes).
- **~14,000 talleres mecánicos** registrados a nivel nacional.
- **Ticket promedio de mantenimiento**: S/ 350-650 por visita.
- **Frecuencia**: 3-4 visitas anuales por vehículo.

### Modelo de negocio

**Comisión por transacción** — exclusivamente. **No hay suscripción, no hay ads, no hay venta de datos.**

- 7% sobre cada transacción cobrada (servicio + repuestos).
- 0% para usuarios y talleres mientras la transacción no se concrete (sin pre-pago, sin riesgo).

### Proyección PMV (90 días)

| KPI | Meta |
|---|---|
| Usuarios activos | ≥ 50 |
| Talleres registrados | ≥ 20 |
| Cotizaciones reales generadas | ≥ 30 |
| Transacciones completadas | ≥ 10 |
| GMV (Gross Merchandise Value) | ≥ S/ 5,000 |
| Take rate (comisión sobre GMV) | 7% = S/ 350 |

---

## 8. ESTADO DEL PRODUCTO

### Lo que está construido

✅ **10 módulos funcionales**:
1. Autenticación + roles (usuario / taller / tienda / admin)
2. Gestión de vehículos (CRUD con fotos)
3. Búsqueda geo de talleres (Leaflet + Haversine)
4. Solicitud de cotización multi-taller
5. Respuesta del taller con repuestos sugeridos
6. **Comparación de cotizaciones — diferencial del producto**
7. Catálogo de repuestos con búsqueda FTS5
8. Checkout simulado (production-ready para gateway peruano)
9. Tracking del trabajo con state machine
10. Notificaciones email transaccionales (13 eventos)

✅ **Infraestructura interna**:
- Panel administrativo con dashboard de métricas
- Audit log de todas las acciones críticas
- Email log para soporte
- Sistema de aprobación manual de negocios
- Reseñas + rating recalculado automáticamente
- Bottom-nav role-aware (cada rol ve solo lo suyo)
- 149 tests automatizados (cobertura 72.91%)
- Performance: búsqueda full-text en <1ms con 500 repuestos

> 📷 **Cola de aprobación de negocios — moderación admin**
> ![Lista de talleres y tiendas pendientes con botones Aprobar/Rechazar](screens/41-admin-pending-businesses.png)

> 📷 **Transacciones — total transado y comisión acumulada en S/**
> ![Tabla de transacciones SIMULATED con totales en soles peruanos](screens/43-admin-transactions.png)

> 📷 **Audit log — trazabilidad completa de eventos del sistema**
> ![Stream de eventos con filtros por tipo](screens/44-admin-audit-log.png)

> 📷 **Vista mobile del admin con drawer abierto**
> ![Sidebar deslizado desde la izquierda con todas las opciones, fondo difuminado](screens/46-admin-drawer-open-mobile.png)

### Lo que queda para producción

🟡 **Integraciones externas**:
- Pasarela de pago peruana (Culqi / Yape / Niubiz / Izipay) — código diseñado para drop-in replacement del simulador
- Push notifications mobile (post-PMV)
- App nativa iOS/Android (post-PMV)

🟡 **Operacional**:
- Hosting con SSL en dominio propio
- Política de privacidad y términos legales
- Soporte de cliente

---

## 9. ROADMAP

### Fase 1 — PMV (HECHO)
WebApp completa con flujo end-to-end validable. Dataset demo cargado.

### Fase 2 — Producción inicial (3 meses)
- Integración pasarela peruana real
- Hosting productivo + dominio AutoBit
- Onboarding de los primeros 50-100 talleres en Lima
- Marketing piloto

### Fase 3 — Escala (6-12 meses)
- App mobile nativa
- Logística avanzada (delivery de repuestos)
- Programa de fidelización
- Expansión geográfica (Arequipa, Trujillo, Cusco)
- Recomendación con IA

### Fase 4 — Plataforma (12+ meses)
- API pública para integraciones
- Dashboards analíticos para talleres
- Financiamiento de servicios mayores

---

## 10. RIESGOS Y MITIGACIONES

| Riesgo | Mitigación |
|---|---|
| Marketplace vacío en lanzamiento | Carga manual inicial de 20+ talleres curados en Lima |
| Desintermediación (taller toma cliente afuera) | Programa de fidelización + reseñas que dependen de transacciones en plataforma |
| Baja adopción | WebApp sin descarga elimina fricción, conversion 8x más alta vs apps |
| Stock desactualizado en repuestos | Responsabilidad del comercio + sistema de reservas con TTL 15min |
| Fraude en talleres | Aprobación manual de admin + reseñas verificadas + audit log |
| Latencia en pasarela peruana | Webhook idempotente + fallback de polling para confirmar pagos |

---

## 11. PEDIDO

Buscamos **inversión semilla** para:

1. **3 meses de runway** para integrar pasarela real y deployment productivo.
2. **Capital de marketing piloto** para activar los primeros 100 talleres en Lima.
3. **1 desarrollador adicional** para expandir el roadmap hacia mobile y logística.

**Métrica de éxito a 6 meses**: GMV mensual ≥ S/ 50,000 (take rate 7% = S/ 3,500 ingreso mensual recurrente).

---

## 12. PROPUESTA DE VALOR EN UNA FRASE

> AutoBit es Booking.com pero para tu auto: comparás talleres, pagás transparente, no te roban más.

---

**Documento generado**: 2026-05-06
**Plataforma**: PMV Marketplace Automotriz Perú
**Marca**: AutoBit
**Contacto**: [completar al subir a NotebookLM]
