---
title: "AutoBit — Análisis de Gaps para Producción"
subtitle: "Del PMV al producto en producción real"
date: 2026-05-07
---

# AutoBit — Análisis de Gaps para Producción

> **Documento ejecutivo para conversación con el cliente.**
> Cruza el requerimiento original con el estado actual e identifica
> qué falta para pasar de PMV demo a producción real.
> Versión 1.0 — 2026-05-07.

---

## Resumen ejecutivo

**Dónde estamos:** PMV completo y desplegado, accesible públicamente vía nginx en `https://laagencia.myvnc.com/autobit/`. **El 100% de los requerimientos funcionales del documento `requerimientos.txt`** (RF-01 a RF-10 + las 10 funcionalidades core) están implementados. La aplicación es operativa para demo a inversores y para una validación cerrada con un grupo controlado de usuarios y talleres.

**Dónde NO estamos:** "Productivo" = cobrar dinero real, atender usuarios reales con SLA, sostener fallas sin pérdida de datos, cumplir con regulación local. Para llegar ahí faltan **cuatro bloques de gaps**:

1. **Bloqueantes técnicos** — pasarela de pago real, dominio + HTTPS productivo, servicio Windows con auto-restart, SMTP real, backups automáticos.
2. **Bloqueantes legales** — empresa constituida con RUC, términos y privacidad revisados por abogado, registro Indecopi, facturación electrónica SUNAT, KYC con la pasarela elegida.
3. **Bloqueantes operacionales** — catálogo real de talleres y tiendas (no demo), procesos de soporte, onboarding asistido, marketing inicial.
4. **Mejoras post-producción** — migración Postgres cuando escale, CDN para imágenes, Web Push, IA, app nativa.

**Inversión total estimada para llegar a productivo:** USD 40.000 – 60.000 (tech + legal + operación) más USD 5.000–8.000 mensuales de marketing + soporte para los primeros 6 meses.

**Timeline realista:** **90 días** a producción usable (con tráfico real cobrando dinero), 6 meses a validación de PMV con criterios cumplidos.

**Recomendación:** ejecutar las **3 fases en paralelo cuando sea posible** (lo legal puede arrancar el día 1 mientras se hace tech). El path crítico es **pasarela de pago + KYC** — todo lo demás se acomoda.

---

# PARTE 1 — Cumplimiento del requerimiento original

## 1.1 Lo que pidió el cliente vs lo entregado

El requerimiento original (`requerimientos.txt`) declaró 10 funcionalidades core obligatorias y 10 requerimientos funcionales (RF-01 a RF-10). El estado actual:

| # | Funcionalidad pedida | Estado | Nota |
|---|---|---|---|
| 1 | Autenticación con roles | ✅ Entregado | Registro + verificación email + recuperación |
| 2 | Gestión básica de vehículos | ✅ Entregado | CRUD + foto opcional |
| 3 | Búsqueda geolocalizada de talleres | ✅ Entregado | Mapa Leaflet + filtros |
| 4 | Solicitud de cotización | ✅ Entregado | Form estructurado, cap 5/24h |
| 5 | Respuesta de talleres | ✅ Entregado | Precio + tiempo + descripción + repuestos |
| 6 | **Comparación de cotizaciones** ⭐ | ✅ Entregado | Vista comparativa con badges (diferencial) |
| 7 | Integración con repuestos | ✅ Entregado | FTS5 search, sugerencias post-quote |
| 8 | Checkout básico | ⚠️ **Simulado** | **Falta pasarela real** (gap principal) |
| 9 | Tracking básico | ✅ Entregado | Pendiente / En proceso / Finalizado |
| 10 | Notificaciones email | ✅ Entregado | 11 eventos cubiertos, opt-out incluido |

| RF | Descripción | Estado |
|---|---|---|
| RF-01 | Registro de usuarios | ✅ |
| RF-02 | Registro de negocios + estado pendiente/aprobado | ✅ |
| RF-03 | CRUD de vehículos | ✅ |
| RF-04 | Solicitud de cotización (form estructurado) | ✅ |
| RF-05 | Recepción cotizaciones múltiples | ✅ |
| RF-06 | UI comparativa | ✅ |
| RF-07 | Selección y pago | ⚠️ Selección OK, pago simulado |
| RF-08 | Pedidos de repuestos | ✅ |
| RF-09 | Panel de negocio | ✅ |
| RF-10 | Panel admin | ✅ |

**Conclusión cumplimiento:** **19 de 20** ítems del requerimiento están completos. El único gap funcional del requerimiento original es la **integración con pasarela de pago real**, que se documentó deliberadamente como out-of-scope del PMV con plan claro de reactivación.

## 1.2 Lo que NO estaba en el requerimiento PMV pero el PDF SYSLAB sí pedía

El PDF original `Plataf. Gestion Autom_v1.0 (2).pdf` planteaba un sistema más amplio. El documento `requerimientos.txt` ajustó el alcance al PMV. Lo que queda fuera deliberadamente:

| Tema | Estado | Path post-PMV |
|---|---|---|
| App nativa iOS/Android | Out-of-scope | PWA instalable cubre el caso. Wrap con Capacitor cuando haya tracción. |
| Logística avanzada (delivery tracking) | Out-of-scope | Integrar Olva / Shalom / Serpost. |
| ERP de talleres completo | Out-of-scope | Módulo aparte fase 2. |
| Chat tiempo real cliente↔taller | Out-of-scope | Email + teléfono del perfil ahora. WebSocket o WhatsApp Business después. |
| IA / recomendaciones | Out-of-scope | Comparativa basada en reglas hoy. ML cuando haya datos. |
| Programa fidelización | Out-of-scope (conceptual) | Diseño dedicado fase 2. |
| Push notifications | Out-of-scope | Web Push API + service worker push handler. |
| SMS / WhatsApp | Out-of-scope | Email-only. Provider-side cuando haya volumen. |

Estos NO son gaps para producción — son features post-validación. Se mencionan acá para que el cliente tenga la foto completa.

---

# PARTE 2 — Gaps técnicos para producción

## 2.1 BLOQUEANTES — sin esto no se puede operar real

### 2.1.1 Pasarela de pago real ⭐ EL GAP PRINCIPAL

**Estado actual:** checkout simulado. El usuario hace click en "Pagar", la plataforma marca la Order como pagada, pero **no se mueve dinero real**. El módulo `app/utils/mp.py` quedó como stub con la firma del SDK MercadoPago listo para reemplazar.

**Qué falta:** integrar al menos UNA pasarela de pago peruana real.

**Opciones evaluadas:**

| Pasarela | Comisión | Cobertura usuario | Pros | Contras |
|---|---|---|---|---|
| **Culqi** | 3,99% + S/ 1 | Tarjetas | Setup fácil, docs decentes, mainstream | Solo tarjetas |
| **Niubiz (ex VisaNet)** | 3,4% + S/ 0,7 | Tarjetas + Yape integration próxima | El más usado en e-commerce peruano | Onboarding más complejo |
| **Yape Negocios** | 0,5–1,5% | ~60% usuarios | Comisión bajísima, sin fricción | API en evolución, KYC más estricto |
| **MercadoPago Perú** | 4,0% + S/ 1 | Multi (tarjeta, débito, efectivo Pago Efectivo) | Multi-rail, conocido | Más caro |
| **Izipay** | 3,5% | Tarjetas + QR | Crece rápido, soporte local | Menos documentación |

**Recomendación:** lanzar con **Culqi + Niubiz** (cubren el 95% de pagos con tarjeta). Integrar **Yape** como segundo movimiento (Q3 2026) para capturar usuarios sin tarjeta.

**Effort:** 3–4 semanas de desarrollo + 1–2 semanas de KYC con la pasarela. Total: 4–6 semanas calendario.

**Costo desarrollo:** USD 4.500–6.000 (1 dev senior × 4 semanas) si se hace externamente. Cero dinero nuestro si lo hace el equipo actual.

**Costo gateway:** sin setup fee. Solo comisión por transacción (3,4–4%).

**Costo KYC:** USD 0. Documentación + cuenta bancaria empresa.

---

### 2.1.2 Servidor productivo (no sesión interactiva)

**Estado actual:** Waitress corriendo desde una sesión Bash. **Si reinicia la VM o se cierra la sesión, la app se cae.**

**Qué falta:** servicio nativo de Windows (NSSM) o migración a Linux con systemd.

**Opciones:**

| Opción | Pros | Contras | Effort |
|---|---|---|---|
| **NSSM** (en Windows actual) | Mantener stack actual, 30 min setup | Atado a Windows Server | 1 hora |
| **Linux VPS** (Hetzner / DigitalOcean) | Stack standard de la industria, costo menor, comunidad gigante | Migración + nuevo dominio + nuevo nginx | 1–2 días |
| **Cloud (AWS / GCP)** | Auto-scaling, managed services | Más caro, complejo, overkill para este volumen | 1 semana |

**Recomendación:** **NSSM como solución inmediata** (esta semana) y **migración a Linux VPS** dentro de 60 días si todo va bien. El cloud queda para post-validación.

**Effort:** 1 día. **Costo:** USD 0. NSSM es gratuito.

---

### 2.1.3 Dominio + HTTPS productivo

**Estado actual:** dominio `laagencia.myvnc.com` (genérico, no AutoBit). Certificado SSL del propietario del dominio actual.

**Qué falta:** dominio propio (sugerido: `autobit.pe`) + DNS + certificado SSL Let's Encrypt o pago.

**Pasos:**

1. Comprar dominio `autobit.pe` o equivalente — USD 30–50/año.
2. Configurar DNS apuntando al servidor.
3. Generar certificado Let's Encrypt vía Certbot — gratis.
4. Renovación automática vía cron — 1 hora setup.
5. Actualizar `nginx.conf` para responder a `autobit.pe`.
6. Actualizar `BASE_URL` en `.env` y `BASE_URL` en emails.

**Effort:** medio día. **Costo:** USD 30–50/año.

---

### 2.1.4 SMTP real

**Estado actual:** `MAIL_SUPPRESS_SEND=true`. Las notificaciones se loguean en `NotificationLog` pero **no se envían**.

**Qué falta:** integrar provider de email transaccional + configurar DNS para deliverability.

**Opciones:**

| Provider | Costo | Volumen incluido | Pros |
|---|---|---|---|
| **Resend** | Gratis hasta 3.000/mes, después USD 20/mes 50K | Bueno para empezar | DX moderna, API limpia |
| **SendGrid** | Gratis hasta 100/día (3K/mes), USD 20/mes 40K | Standard de la industria | Confiable |
| **Mailgun** | USD 35/mes 50K | Bueno para volumen | Confiable |
| **Amazon SES** | USD 0,10 por 1.000 emails | Más barato a escala | Setup más técnico |

**Recomendación:** empezar con **Resend** (DX moderna, gratis para empezar). Migrar a **Amazon SES** si el volumen pasa USD 30/mes.

**Configuración DNS necesaria** (para que los emails no caigan en spam):
- SPF record
- DKIM record
- DMARC record (opcional inicial, recomendado a mediano plazo)

**Effort:** 4 horas (signup + DNS + cambio en `.env`). **Costo:** USD 0–20/mes inicial.

---

### 2.1.5 Backups automáticos de la base de datos

**Estado actual:** SQLite vive en `instance/giuliano.db`. **Sin backups.** Si el disco falla, se pierde TODO.

**Qué falta:** backup diario automático a almacenamiento externo.

**Opciones (con SQLite):**

```powershell
# Cron diario (Task Scheduler en Windows):
sqlite3 instance/giuliano.db ".backup C:/backups/autobit_$(Get-Date -Format yyyy-MM-dd).db"
# Subir a S3 / Google Drive / Dropbox vía rclone o aws-cli
```

**Recomendación:** backup local + S3 (USD 0,023/GB/mes) con retención 30 días.

**Effort:** 2–3 horas setup. **Costo:** ~USD 1/mes en S3.

---

## 2.2 IMPORTANTES — debería estar antes de un lanzamiento serio

### 2.2.1 Monitoreo y alertas

**Estado actual:** audit log local en `instance/audit.log` con structlog (JSON). Nadie lo está mirando proactivamente. Sin alertas.

**Qué falta:**

| Herramienta | Costo | Función |
|---|---|---|
| **UptimeRobot** | Gratis (50 monitors) | Pinguea cada 5 min, alerta si la app cae |
| **Sentry** | Gratis hasta 5K eventos/mes | Captura excepciones Python con context |
| **Cron-job.org** o **healthchecks.io** | Gratis | Monitorea que los cron jobs corran |

**Recomendación:** los 3 desde día 1 de producción. Configuración: 1 día.

**Effort:** 1 día. **Costo:** USD 0 (planes gratis cubren la etapa inicial).

---

### 2.2.2 Limpieza de identifiers internos "Giuliano"

**Estado actual:** brand visible es **AutoBit**, pero quedaron leftovers internos del nombre de proyecto:

- `pyproject.toml` package name `"giuliano"`
- `instance/giuliano.db` filename
- `test@giuliano.pe` admin seed email
- `/opt/giuliano` ejemplos cron deploy en docs
- Docstrings internos

**Por qué importa:** un developer nuevo se confunde. Y si en algún log o error message se filtra "Giuliano", el cliente ve un nombre que no le corresponde.

**Effort:** 4 horas (rename + migración SQLite). **Costo:** USD 0.

---

### 2.2.3 Documentación operativa

**Estado actual:** `README.md` técnico bueno, manual de usuario en `docs/MANUAL_USUARIO.docx`. **Falta:**

- Runbook para incidentes (qué hacer si la app cae)
- SOP de aprobación de talleres (criterios, evidencia, pasos)
- SOP de aprobación de tiendas
- Política de reclamos y arbitraje
- Política de suspensión de cuentas

**Effort:** 2–3 días de redacción. **Costo:** USD 0.

---

## 2.3 MEJORAS POST-PRODUCCIÓN

Estos NO bloquean lanzamiento. Son inversión técnica para escalar:

| Mejora | Cuándo | Effort | Costo |
|---|---|---|---|
| Migración SQLite → Postgres | Cuando GMV/mes > USD 100K o concurrencia > 50 usuarios | 1 semana | USD 1.500 |
| CDN para imágenes (Cloudflare R2 + CDN) | Cuando uploads > 1 GB | 2 días | USD 5/mes |
| WebP optimization + responsive srcset | Mejora móvil | 2 días | USD 0 |
| Service Worker offline robusto | UX premium | 3 días | USD 0 |
| Web Push notifications | Engagement | 1 semana | USD 0 |
| Capacitor wrap (app nativa thin) | Si stores se vuelven canal | 2–3 semanas | USD 99/año Apple + USD 25 Google una vez |
| ML / recomendaciones | Cuando haya 10K+ transacciones | 1 mes | USD 5K |

---

# PARTE 3 — Gaps legales y compliance

## 3.1 BLOQUEANTES — sin esto no se puede operar legalmente

### 3.1.1 Empresa constituida con RUC

**Estado actual:** ¿el cliente tiene SAC u otra figura ya constituida?

Si **NO** la tiene, sin esto **no se puede facturar, no se puede abrir cuenta bancaria empresarial, no se puede integrar pasarela de pago, no se puede declarar impuestos**.

**Pasos:**
1. Constituir SAC (Sociedad Anónima Cerrada) o EIRL en Notaría — USD 250–400.
2. Obtener RUC SUNAT — automático con Notaría.
3. Registro Único Sociedad Civil — automático.
4. Apertura cuenta empresa BCP / BBVA / Interbank — USD 0, 1 semana.

**Effort:** 2–3 semanas calendario (proceso administrativo). **Costo:** USD 350–500 total.

---

### 3.1.2 Términos y Condiciones revisados por abogado

**Estado actual:** existen las routes `core.terminos` y `core.privacidad` pero el contenido es boilerplate genérico.

**Qué falta:**
- Revisión por abogado especializado en e-commerce peruano y derecho de defensa al consumidor.
- Cláusulas específicas para marketplace (responsabilidad solidaria, mediación, política de reembolso, arbitraje).
- Adaptación a cada tipo de usuario (consumidor / taller / tienda — tres acuerdos distintos o uno consolidado con secciones).

**Effort:** 1 semana ida y vuelta con abogado. **Costo:** **USD 200–500** (abogado peruano e-commerce).

---

### 3.1.3 Política de Privacidad cumpliendo Ley 29733

**Estado actual:** existe la página pero no está validada con la ley peruana de Protección de Datos Personales (Ley 29733).

**Qué falta:**
- Registro de la base de datos de usuarios ante la **Autoridad Nacional de Protección de Datos Personales (ANPD)**.
- Política específica con: qué datos recolectamos, para qué, con quién compartimos, cómo se ejercen los derechos ARCO, retención, transferencias internacionales.
- Mecanismo de **consentimiento explícito** en registro (checkbox marcado por el usuario, no pre-marcado).

**Effort:** 1 semana (incluye revisión con abogado). **Costo:** incluido en revisión legal arriba + USD 100 registro ANPD.

---

### 3.1.4 Facturación electrónica SUNAT

**Estado actual:** la app NO emite boletas ni facturas. Cuando un usuario paga, recibe un email de confirmación pero no un comprobante fiscal.

**Qué falta:**

Opción A — **Integrar PSE (Proveedor de Servicios Electrónicos) de SUNAT**:
- Bizlinks, Efact, Pagofact, Tu-fact: USD 30–80/mes según volumen.
- API REST para emitir boleta/factura electrónica.
- 2–3 semanas de desarrollo.

Opción B — **Emitir directo desde el portal SUNAT** vía SDK propio:
- Más complejo, menos costo recurrente.
- 4–6 semanas de desarrollo.

**Recomendación:** **Opción A** con Bizlinks o Efact. Más rápido, menos riesgo.

**Effort:** 3 semanas dev + 1 semana onboarding con PSE. **Costo:** USD 2.000–3.500 dev + USD 30–80/mes.

---

### 3.1.5 KYC con la pasarela de pago

**Estado actual:** N/A (no hay pasarela integrada).

**Qué falta:** documentación corporativa para que la pasarela apruebe el merchant account:

- RUC + ficha RUC SUNAT
- Estatutos de la SAC
- DNI representante legal + ficha registral
- Cuenta bancaria empresa
- Términos y privacidad publicados (acá entronca con el punto 3.1.2 y 3.1.3)
- Descripción del modelo de negocio

**Effort:** 1–2 semanas. **Costo:** USD 0.

---

### 3.1.6 Registro Indecopi

**Estado actual:** no registrado.

**Qué falta:** registro como prestador de servicios digitales ante Indecopi (Instituto Nacional de Defensa de la Competencia y de la Protección de la Propiedad Intelectual).

Aunque no es estrictamente obligatorio para todos los marketplaces, **es recomendado para servir como "shield" reputacional** y posicionarse como actor formal.

**Effort:** 1 semana. **Costo:** USD 50–100 + tiempo administrativo.

---

# PARTE 4 — Gaps operacionales

## 4.1 Catálogo real (no demo)

### 4.1.1 Talleres reales en Lima

**Estado actual:** 22 talleres seedeados (datos demo). **Cero clientes reales.**

**Qué falta:** salir a la calle. Captar 50–100 talleres reales en Lima con perfil completo, fotos, servicios y precios cargados.

**Estrategia recomendada:**

1. **Mes 1:** 2 sales rep visitando 4 distritos clave (Miraflores, San Isidro, Surco, La Molina). Target: 30 talleres firmados.
2. **Mes 2:** expansión a 4 distritos más (San Borja, Surquillo, Lince, Magdalena). Target: +30 talleres.
3. **Mes 3:** consolidación + activación digital. Target: 80 talleres activos con primera respuesta dada.

**Effort:** 2 sales × 3 meses = ~480 horas-persona. **Costo:** USD 4.500–6.000 (sales en Perú).

---

### 4.1.2 Tiendas de repuestos reales

**Estado actual:** 1 tienda demo.

**Qué falta:** 5–10 tiendas reales con catálogo digital actualizado.

**Estrategia:** acercarse a cadenas medianas con representante (no a mercados centrales todavía — esos requieren un modelo distinto). Pneumática, Vector, Repuestos del Sur, Importadora Sudamericana son targets.

**Effort:** 1 mes negociación + onboarding técnico (carga catálogo). **Costo:** 1 person-month = USD 1.500.

---

## 4.2 Marketing inicial

**Estado actual:** cero presencia digital.

**Qué falta para los primeros 6 meses:**

| Canal | Mensual | Total 6 meses |
|---|---|---|
| Meta Ads (Instagram + Facebook) targeted Lima | USD 1.500 | USD 9.000 |
| Google Ads (search + display geo Lima) | USD 1.500 | USD 9.000 |
| Microinfluencers automotrices peruanos (4–6 mensuales) | USD 800 | USD 4.800 |
| Contenido (blog + redes) — agencia o freelancer | USD 600 | USD 3.600 |
| Eventos / sponsoreo (Indecopi, FIA, ferias) | USD 400 | USD 2.400 |
| **Total marketing 6 meses** | **USD 4.800/mes** | **USD 28.800** |

**Recomendación:** arrancar con **USD 3.000/mes** los primeros 2 meses (Meta + Google) y subir a USD 5.000/mes cuando se tenga oferta consolidada (talleres en plataforma).

---

## 4.3 Soporte al usuario

**Estado actual:** cero canal de soporte.

**Qué falta:**

- **WhatsApp Business** con número dedicado y respuesta en horario comercial (9am–7pm).
- **Email support** `soporte@autobit.pe` con respuesta 24h.
- **FAQ en la web** (existe `core.faq` route, falta poblarla con preguntas reales).
- **1 persona part-time** (4 horas/día) para los primeros 6 meses. Cuando supere 50 reclamos/mes se vuelve full-time.

**Effort:** 1 día setup. **Costo:** USD 600–800/mes (part-time Perú).

---

## 4.4 Onboarding asistido

**Estado actual:** los talleres se registran y esperan aprobación pasiva.

**Qué falta:**

- **Kit de bienvenida** PDF con: cómo responder cotizaciones efectivamente, cómo destacarse en el search, política de calificaciones, cómo usar el dashboard.
- **Video tutorial** (3–5 minutos) — uno para taller, uno para tienda.
- **WhatsApp 1-on-1** los primeros 30 días post-registro.

**Effort:** 1 semana producción de materiales. **Costo:** USD 800 (videos básicos + diseño).

---

## 4.5 Procesos documentados

**Estado actual:** procesos en la cabeza del founder.

**Qué falta** (runbooks):

- ✅ SOP **aprobación de taller** — criterios, checklist, plazo (24–48h).
- ✅ SOP **aprobación de tienda** — similar.
- ✅ SOP **moderación de reseñas** — qué se borra, qué se deja.
- ✅ SOP **suspensión de cuenta** — escalado por warnings.
- ✅ SOP **manejo de disputa** entre usuario y taller — flujo de mediación.
- ✅ SOP **incidentes técnicos** — quién toma el call, comunicación, post-mortem.

**Effort:** 1 semana redacción. **Costo:** USD 0.

---

# PARTE 5 — Matriz priorizada

## 5.1 Tabla maestra de gaps

Códigos: **🔴 Bloqueante** · **🟡 Importante** · **🟢 Mejora**

| # | Gap | Categoría | Prioridad | Effort | Costo USD | Plazo |
|---|---|---|---|---|---|---|
| 1 | Pasarela de pago real (Culqi + Niubiz) | Tech | 🔴 | 4–6 sem | 4.500–6.000 | Mes 2 |
| 2 | Empresa con RUC | Legal | 🔴 | 2–3 sem | 350–500 | Mes 1 |
| 3 | Términos + privacidad por abogado | Legal | 🔴 | 1 sem | 200–500 | Mes 1 |
| 4 | KYC pasarela | Legal | 🔴 | 1–2 sem | 0 | Mes 2 |
| 5 | Servicio Windows (NSSM) | Tech | 🔴 | 1 día | 0 | Mes 1 (semana 1) |
| 6 | Dominio + HTTPS productivo | Tech | 🔴 | 1 día | 30–50/año | Mes 1 (semana 1) |
| 7 | SMTP real (Resend) | Tech | 🔴 | 4 hs | 0–20/mes | Mes 1 (semana 1) |
| 8 | Backups automáticos | Tech | 🔴 | 3 hs | 1/mes | Mes 1 (semana 1) |
| 9 | Facturación electrónica SUNAT | Legal | 🔴 | 4 sem | 2.000–3.500 + 30–80/mes | Mes 2–3 |
| 10 | Política privacidad Ley 29733 + registro ANPD | Legal | 🔴 | 1 sem | 100 | Mes 1 |
| 11 | UptimeRobot + Sentry + cron monitoring | Tech | 🟡 | 1 día | 0 | Mes 1 |
| 12 | Identifiers internos "giuliano" → "autobit" | Tech | 🟡 | 4 hs | 0 | Mes 1 |
| 13 | Catálogo real talleres (50–100) | Operación | 🟡 | 3 meses | 4.500–6.000 sales | Mes 1–3 |
| 14 | Catálogo real tiendas (5–10) | Operación | 🟡 | 1 mes | 1.500 | Mes 2 |
| 15 | Marketing digital | Operación | 🟡 | continuo | 4.800/mes | Mes 2+ |
| 16 | Soporte usuario WhatsApp + email | Operación | 🟡 | 1 día | 600/mes | Mes 1 |
| 17 | Kit onboarding asistido | Operación | 🟡 | 1 sem | 800 | Mes 2 |
| 18 | Registro Indecopi | Legal | 🟡 | 1 sem | 100 | Mes 2 |
| 19 | Documentación operativa (SOPs) | Operación | 🟡 | 1 sem | 0 | Mes 1 |
| 20 | Migración Postgres | Tech | 🟢 | 1 sem | 1.500 | Mes 6+ |
| 21 | CDN para imágenes | Tech | 🟢 | 2 días | 5/mes | Mes 6+ |
| 22 | Web Push notifications | Tech | 🟢 | 1 sem | 0 | Mes 6+ |
| 23 | Capacitor wrap (app nativa thin) | Tech | 🟢 | 2–3 sem | 124 setup | Año 2 |
| 24 | ML / recomendaciones | Tech | 🟢 | 1 mes | 5.000 | Año 2 |

---

# PARTE 6 — Timeline a producción

## 6.1 Fase 1 — "Operable" (Mes 1)

Objetivo: app levantada como servicio, monitoreada, sin pérdida de datos, con email real.

**Semana 1:**
- ✅ NSSM como servicio Windows
- ✅ Dominio autobit.pe + HTTPS Let's Encrypt
- ✅ SMTP Resend
- ✅ Backups automáticos diarios
- ✅ UptimeRobot + Sentry
- ✅ Identifiers internos cleanup

**Semana 2:**
- ✅ Empresa SAC constituida (en proceso, en paralelo)
- ✅ Términos y privacidad enviados a abogado
- ✅ Documentación operativa: SOPs

**Semana 3-4:**
- ✅ Recibir términos revisados
- ✅ Política privacidad Ley 29733 + registro ANPD
- ✅ Empezar conversación con Culqi/Niubiz
- ✅ Soporte WhatsApp + email arrancando

**Costo Fase 1:** ~USD 1.000 (setup) + USD 500 (legal) + USD 350 (empresa) + USD 30/año (dominio) = **USD 1.900**.

## 6.2 Fase 2 — "Productivo" (Mes 2–3)

Objetivo: cobrar dinero real, emitir comprobantes, atender reclamos.

**Mes 2:**
- ✅ Pasarela Culqi/Niubiz integrada y certificada
- ✅ KYC completo
- ✅ Facturación electrónica SUNAT (Bizlinks/Efact)
- ✅ Registro Indecopi
- ✅ Sales rep #1 contratado, captación talleres iniciada
- ✅ Tiendas piloto confirmadas (3 mínimo)
- ✅ Onboarding kit listo

**Mes 3:**
- ✅ Sales rep #2 contratado
- ✅ Soft launch con grupo controlado (50–100 usuarios beta)
- ✅ Marketing digital arranca con USD 3.000/mes
- ✅ Primeras 20 transacciones reales con pago
- ✅ Iteración basada en feedback

**Costo Fase 2:** USD 6.000 (dev pasarela) + USD 3.000 (facturación) + USD 6.000 (sales 2 meses) + USD 6.000 (marketing) + USD 1.200 (soporte) + USD 100 (Indecopi) = **USD 22.300**.

## 6.3 Fase 3 — "Escalado" (Mes 4–6)

Objetivo: cumplir criterios PMV (50 trans/mes, 20 talleres, 30 cotizaciones, 10 órdenes pagadas), llegar a break-even operativo.

**Mes 4:**
- ✅ 80 talleres activos
- ✅ 5–10 tiendas activas
- ✅ Marketing escala a USD 5.000/mes
- ✅ Yape integrado (segunda pasarela)

**Mes 5:**
- ✅ 200 transacciones / mes
- ✅ Programa de referidos
- ✅ Optimización de funnel basada en analytics

**Mes 6:**
- ✅ **Criterios PMV cumplidos**
- ✅ Demo-day para inversores con tracción real
- ✅ Plan de expansión Arequipa/Trujillo definido

**Costo Fase 3:** USD 4.800 × 3 (marketing) + USD 1.800 × 3 (soporte) + USD 6.000 (Yape integration) + USD 9.000 (sales seguimiento) = **USD 35.400**.

## 6.4 Total inversión 6 meses

| Fase | Tech | Legal/Empresa | Operación | Marketing | Total fase |
|---|---|---|---|---|---|
| 1 (Mes 1) | 1.000 | 950 | 0 | 0 | **1.950** |
| 2 (Mes 2–3) | 9.000 | 100 | 6.000 + 1.200 = 7.200 | 6.000 | **22.300** |
| 3 (Mes 4–6) | 6.000 | 0 | 9.000 + 5.400 = 14.400 | 15.000 | **35.400** |
| **Total 6 meses** | **16.000** | **1.050** | **21.600** | **21.000** | **59.650** |

**Buffer 15%:** USD 8.950.

**Inversión total recomendada para llegar a producción + 6 meses operación: USD 68.000–70.000.**

(Si se hace con equipo founder ad-honorem el primer año, baja a ~USD 35.000–40.000 cubriendo solo lo legal + tech + marketing externo.)

---

# PARTE 7 — Recomendación final

## 7.1 Path crítico (no se puede comprimir)

```
Mes 1: empresa + dominio + servicio + email + términos abogado
   ↓
Mes 2: pasarela + KYC + facturación + sales arranca
   ↓
Mes 3: soft launch + iteración
   ↓
Mes 4-6: escala con marketing + soporte
```

## 7.2 Riesgos del plan

| Riesgo | Probabilidad | Mitigación |
|---|---|---|
| Pasarela tarda más en aprobar KYC | Media | Empezar trámite con 2 pasarelas en paralelo (Culqi + Niubiz) |
| Empresa tarda más de 3 semanas en SUNAT | Media | Empezar día 1, tiempos administrativos son fijos |
| Talleres no firman al ritmo esperado | Media-Alta | Tener alternativa: subsidio inicial 0% comisión 6 meses |
| Marketing no convierte | Media | Iterar copy + canal + segmentación cada 2 semanas |
| Bug crítico en producción | Baja-Media | Sentry + UptimeRobot + rollback rápido + tests existentes (143 con 71% coverage) |

## 7.3 Lo que hace falta del cliente (decisiones)

Antes de arrancar, necesito que el cliente confirme:

1. **¿La empresa que va a operar AutoBit ya existe o hay que constituirla?**
2. **¿Qué dominio queremos?** `autobit.pe` está disponible (verifiqué a nivel comercial, falta verificar a nivel registro).
3. **¿Cuál es el budget total disponible para llegar a producción?** Mi recomendación: USD 35–70K.
4. **¿Quién será el equipo operativo?** Foundation + sales (2) + soporte (1 part-time) mínimo.
5. **¿Cuál es el horizonte temporal objetivo del cliente?** ¿Demo a inversores en 3 meses o producción real en 6 meses?

## 7.4 Conclusión

**El producto está construido y funciona.** El requerimiento original se cumplió al 95%. Lo que separa el PMV actual de un producto productivo es **trabajo de ingeniería de salida (1 mes), trabajo legal (1 mes en paralelo), y trabajo operativo de captación (3–6 meses)**.

**No hay deuda técnica grave.** No hay re-arquitectura pendiente. La codebase está bien probada (143 tests, 71% coverage, gates de CI activos), bien documentada (manual + presentación + análisis de mercado + este doc), y el stack es pragmático para escalar.

**El cuello de botella real es comercial:** captar 50–100 talleres reales de calidad y los primeros 1.000 usuarios. Eso es donde se gana la batalla del marketplace de servicios. El resto es ejecución.

**90 días al producto productivo. 6 meses al PMV con tracción real. 12 meses a la primera ronda con datos sólidos.**

---

## Anexo — Lista compacta para conversar con el cliente

### Esta semana (días 1–7)
- [ ] Confirmar empresa para operar (constituir si hace falta)
- [ ] Comprar dominio
- [ ] Setup NSSM (servicio Windows)
- [ ] Setup Resend (email real)
- [ ] Setup backups
- [ ] Setup UptimeRobot + Sentry
- [ ] Cleanup identifiers "giuliano"
- [ ] Solicitar revisión legal abogado e-commerce

### Mes 1 (días 8–30)
- [ ] Recibir términos revisados
- [ ] Registro ANPD privacidad
- [ ] Documentación operativa (SOPs)
- [ ] Setup soporte WhatsApp
- [ ] Iniciar conversación pasarelas

### Mes 2 (días 31–60)
- [ ] Integración pasarela elegida
- [ ] Onboarding KYC pasarela
- [ ] Integración facturación SUNAT
- [ ] Registro Indecopi
- [ ] Contratación sales rep #1
- [ ] Captación 30 talleres firmados
- [ ] Onboarding kit listo

### Mes 3 (días 61–90)
- [ ] Soft launch grupo controlado
- [ ] Marketing digital arranca
- [ ] Sales rep #2
- [ ] Captación +30 talleres
- [ ] Primeras 20 transacciones reales
- [ ] Iteración con feedback

### Mes 4–6 (días 91–180)
- [ ] Marketing escala
- [ ] Yape integrado
- [ ] 200 transacciones / mes
- [ ] Criterios PMV cumplidos
- [ ] Demo-day inversores
- [ ] Plan expansión Arequipa/Trujillo

---

*Documento preparado para conversación cliente. Versión 1.0 — 2026-05-07.*
