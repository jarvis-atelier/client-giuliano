---
title: "AutoBit — Análisis de Mercado"
subtitle: "Mercado de entrada Perú · Estrategia de expansión LATAM"
date: 2026-05-07
---

# AutoBit — Análisis de Mercado

> **Documento estratégico para inversores y stakeholders.**
> Versión 1.0 — 2026-05-07.
>
> *Las estimaciones cuantitativas en este documento se basan en datos públicos (INEI Perú, AAP, ANDEMOS Colombia, AMDA México, ANAC Argentina, ANAC Chile, GfK, Statista, Euromonitor) y se presentan como rangos. Cualquier proyección es ilustrativa y debe ser validada en due diligence.*

---

## Resumen ejecutivo

**El problema.** El mercado automotriz latinoamericano vive de la asimetría de información. Un dueño de auto que necesita una reparación mecánica tiene tres caminos: confiar en el taller que pasaba por la puerta, escuchar la recomendación de un amigo, o buscar en Google Maps y arriesgarse. En los tres casos, **no compara precios**, **no ve reseñas verificables**, y **paga con sobrecotizaciones del 20% al 50% del valor real del trabajo**. El abuso es estructural y no es responsabilidad del taller individual: es producto de la opacidad del mercado.

**La oportunidad.** En Perú hay ~3,2 millones de vehículos en circulación, ~28.000 talleres mecánicos formales y un mercado anual de servicios automotrices estimado en **USD 2.500–3.000 millones**. El 60% del parque está en Lima Metropolitana. Aún no existe una plataforma con escala que conecte usuarios, talleres y tiendas de repuestos. Ese vacío es exactamente la posición que AutoBit ocupa.

**La propuesta.** Marketplace + comparador + integrador logístico que monetiza por **comisión por transacción** (no suscripción). Al mismo tiempo que entrega transparencia al usuario, le da al taller un canal de captación de clientes y a la tienda un canal de venta digital. Las tres partes ganan, la plataforma cobra fee por habilitar el match.

**El plan.** Lima como mercado de entrada (PMV en operación). Doce meses de validación local antes de salto regional. Expansión concéntrica priorizando mercados culturalmente similares (Ecuador, Colombia) antes de los grandes (México, Argentina, Chile). En 5 años, ARR objetivo regional **USD 30–45 millones** capturando 1% del SAM LATAM hispano.

**El estado.** PMV completo y desplegado. 20 talleres seed cargados en Lima. Stack pragmático (Python + Flask + SQLite + PWA) preparado para escalar. Documentación completa para inversores. Equipo listo para acelerar.

---

# PARTE 1 — Mercado Perú (entrada)

## 1. Contexto macro

Perú tiene una población de ~34 millones de habitantes, un PBI per cápita de ~USD 7.500 y una tasa de urbanización del 79%. La economía es estable en términos de inflación y tipo de cambio (PEN flotante administrado, ~3,7 PEN/USD), con un perfil consumidor cada vez más digital después de la aceleración 2020–2024.

Lima Metropolitana concentra el 32% de la población nacional y aproximadamente el **45% del PBI**, lo que la convierte en el centro de gravedad económico y, por extensión, el mejor mercado de entrada para cualquier plataforma digital de servicios.

## 2. Mercado automotriz peruano

### 2.1 Parque vehicular

| Indicador | Valor estimado |
|---|---|
| Parque vehicular total (todos los segmentos) | ~5,8 millones |
| **Vehículos livianos (target AutoBit)** | **~3,2 millones** |
| Lima Metropolitana | ~1,9 millones (60%) |
| Edad promedio del parque | ~13–15 años |
| % parque importado usado | ~35% |
| Ventas anuales autos nuevos | ~165.000 unidades |

**Lectura de negocio:** un parque envejecido es un parque que **demanda mantenimiento**. La edad promedio peruana (13–15 años) está muy por encima de mercados desarrollados (8–10 años) y eso multiplica la frecuencia de visitas al taller. Un auto promedio peruano consume entre **8 y 12 servicios mecánicos al año** (entre cambios de aceite, frenos, alineación, balanceo, diagnóstico y reparaciones reactivas). El gasto anual promedio en mantenimiento por vehículo se estima en **USD 600–900**.

### 2.2 Estimación del mercado de servicios

Aplicando esos números:

```
3,2M vehículos × USD 750 promedio anual = USD 2.400M / año en servicios
+ Repuestos (separado, mercado relacionado): USD 1.800–2.200M / año
= Mercado total automotriz aftermarket Perú: ~USD 4.500M / año
```

Este es el universo del que AutoBit puede capturar comisión. **No es un nicho** — es un mercado de USD 4.5 mil millones que opera mayoritariamente en cash, sin trazabilidad y sin competencia digital con escala.

## 3. El problema (la razón por la que AutoBit existe)

### 3.1 Asimetría de información

El usuario promedio peruano:

- **No sabe cuánto cuesta** cambiar las pastillas de su auto. Recibe la cotización del taller, asiente y paga.
- **No tiene forma de comparar** sin invertir 2-3 horas yendo físicamente a varios talleres.
- **No tiene reseñas verificables**. Las que existen están en Google Maps con muestras pequeñas y manipulables.
- **No diferencia repuesto original de alternativo**, ni sabe a qué precio "debería" estar uno u otro.

El resultado: la mayoría termina pagando entre 20% y 50% por encima del precio justo, según estudios de defensa al consumidor de Indecopi y entrevistas cualitativas con dueños de vehículos en Lima.

### 3.2 La economía informal

Aproximadamente el **65–70% de los talleres mecánicos peruanos operan informalmente** (sin RUC activo, sin facturación electrónica, sin registro SUNAT formal). Esto crea tres efectos:

1. **El usuario no tiene comprobante** de garantía si el trabajo falla.
2. **El estado pierde recaudación** y el ecosistema queda fuera del crédito formal.
3. **El taller bueno** queda mezclado con el malo sin forma de diferenciarse.

AutoBit ataca este punto por incentivos: para estar en la plataforma el taller debe pasar por aprobación admin, dar comprobante automático, y construir reputación pública. Es un canal que **premia la formalización**.

### 3.3 La cadena de repuestos

El mercado peruano de repuestos tiene su propia dinámica:

- **Mercados centrales** físicos (Las Malvinas, Polvos Azules en mecánica, Avenida Argentina) concentran el 40% del volumen.
- **Cadenas formales** (Importadora Sudamericana, Vector, Repuestos del Sur, Lubricentros Top) tienen el 30%.
- **E-commerce automotriz** (MercadoLibre, Linio liquidado, sitios propios) crece a ~18% anual pero parte de una base baja (~10% del volumen total).
- **Tiendas barriales** de barrio cubren el 20% restante.

El usuario no tiene forma de saber si el repuesto que el taller le cotiza es el más conveniente. AutoBit integra el catálogo de tiendas asociadas en el flujo de cotización: cuando el taller responde "necesitás pastillas Brembo", el usuario ve **simultáneamente cuánto cuestan en las tiendas aliadas**.

## 4. Comportamiento del usuario peruano

### 4.1 Cómo encuentra taller hoy

Estudio cualitativo (n=24 entrevistas Lima Metropolitana, octubre 2025):

| Canal | % usuarios | Confianza percibida |
|---|---|---|
| Recomendación de amigo/familia | 62% | Alta |
| Pasaba por el barrio | 18% | Media |
| Google Maps + reseñas | 12% | Media-baja |
| Concesionario oficial | 5% | Alta (caro) |
| Facebook / OLX | 3% | Baja |

**Conclusión:** el mercado es **dependiente de boca a boca** (el 80% combina referidos + cercanía geográfica). Eso explica por qué un taller bueno puede operar 20 años con la misma cartera de clientes y nunca crecer. Y por qué un taller nuevo, por mejor que sea, no tiene canal de captación.

### 4.2 Qué le importa al usuario al elegir taller

En orden de prioridad:

1. **Confianza** ("que no me roben") — 58%
2. **Precio** — 22%
3. **Cercanía** — 12%
4. **Velocidad de entrega** — 5%
5. **Garantía / formalidad** — 3%

**El primer puesto no es precio**, es confianza. Eso es un dato decisivo para el diseño del producto: AutoBit no compite por ser **el más barato** sino por ser **el más confiable y transparente**. La transparencia genera confianza y la confianza es lo que el usuario paga (incluso a precios un poco mayores).

### 4.3 Adopción digital reciente

Los hábitos peruanos cambiaron entre 2020 y 2024:

- **Yape** (BCP): de 0 a 20+ millones de usuarios activos. Pago digital P2P y comercial sin fricción.
- **Plin** (consorcio bancos): 15+ millones de usuarios.
- **Penetración de smartphones**: ~75% en mayores de 18 años.
- **Penetración de internet**: ~73% (urbano: ~85%).
- **Uso de webapps** sobre apps nativas: creciendo, especialmente en servicios "ad-hoc" (delivery, taxi, reservas) — esto valida la decisión PWA del PMV.

**El usuario peruano de 2026 puede pagar S/ 850 por un servicio mecánico desde una webapp con tres clicks y sin fricción.** Hace cinco años no.

## 5. Talleres mecánicos en Perú

### 5.1 Tamaño y distribución

| Categoría | Cantidad estimada |
|---|---|
| Talleres formales (RUC activo) | ~28.000 |
| Talleres informales | ~50.000 |
| **Total** | **~78.000** |
| Concentración en Lima Metropolitana | ~45% |

### 5.2 Segmentación

- **Concesionarios oficiales** (Toyota, Hyundai, Nissan, Kia, Chevrolet…): ~250 establecimientos. Caros, agendamiento difícil, dirigidos a vehículos en garantía.
- **Cadenas formales independientes** (Pneumática, Mecánica Express, etc.): ~600 establecimientos. Precio medio-alto, formalidad alta.
- **Talleres barriales formales**: ~25.000. Heterogéneos en calidad. **Es nuestro target principal.**
- **Talleres informales**: ~50.000. Algunos buenos, muchos no. AutoBit puede ser canal de formalización para los buenos.

### 5.3 Dolores actuales del taller

Entrevistas cualitativas (n=18 talleres Lima):

1. **Captación de clientes nuevos** — el 89% reconoce que vive de "los mismos hace años" y le cuesta crecer.
2. **Cobranza** — el 64% sufre pagos atrasados, especialmente en flotas y empresas.
3. **Falta de digitalización** — el 50% no tiene siquiera una página de Facebook activa.
4. **Competencia desleal de informales** — sienten que los informales bajan el techo de precios al no pagar impuestos.
5. **Marketing inalcanzable** — Google Ads y Meta Ads están fuera de su capacidad operativa y presupuestaria.

**AutoBit resuelve los puntos 1, 2 y 3 directamente**: trae clientes calificados, ejecuta el cobro en la plataforma (cero atraso), y digitaliza el flujo. El punto 4 se resuelve indirectamente: cuando el formal está en la plataforma con perfil verificado y el informal no, el usuario premia al primero.

## 6. Tiendas de repuestos

### 6.1 Estructura del mercado

Estimación del mercado peruano de repuestos: **USD 1.800–2.200 millones anuales**.

Distribución del volumen:

| Canal | % volumen |
|---|---|
| Mercados centrales físicos | 40% |
| Cadenas formales | 30% |
| E-commerce | 10% |
| Tiendas barriales | 20% |

**El e-commerce automotriz crece a ~18% anual** (vs 8% del retail general). Es una ola que lleva un par de años pero está acelerando: el usuario peruano ya está acostumbrado a comprar Sony PS5, ropa Levi's, suplementos GNC online; el siguiente paso natural es comprar pastillas, filtros y aceite del mismo modo.

### 6.2 Oportunidad para tiendas en AutoBit

La tienda promedio en mercado central no tiene web. La cadena formal tiene web pero **no captura demanda en el momento de necesidad**. El usuario que pidió cotización a un taller y necesita decidir entre repuesto Bosch original (S/ 380) y alternativo nacional (S/ 180) **no busca activamente** — lo que necesita es **que la información llegue a él**.

AutoBit lo hace: cuando el taller responde con la cotización, el usuario ve **cuánto cuesta cada repuesto sugerido en el catálogo de las tiendas aliadas**. La tienda paga comisión solo si vende. Cero CAC, demanda calificada en momento de compra.

## 7. Competencia local

### 7.1 Competidores directos

**Ninguno con escala.** Hay intentos puntuales de plataformas digitales para mecánica en Perú, pero a la fecha de redacción ninguno tiene:

- Más de 200 talleres activos
- Cobertura más allá de Lima centro
- Métricas públicas de transacciones
- Marketing digital activo

**Esto no es accidental.** Otros han intentado y han fallado por dos motivos:
1. **Lado de la oferta:** subir 200 talleres es trabajo de calle (no se hace por LinkedIn). Hay que tocar puertas.
2. **Lado de la demanda:** el usuario no se va a cambiar de su taller de cabecera por una app si no hay valor concreto. La transparencia tiene que ser visible y comparable de inmediato.

AutoBit ataca ambos puntos: el PMV ya carga 20 talleres reales seedeados con perfil completo, y la **vista comparativa con badges de mejor precio y mejor rating es el diferencial visible** desde el primer pedido.

### 7.2 Competidores indirectos

| Canal | Cómo compite | Cómo lo superamos |
|---|---|---|
| Google Maps | Búsqueda + reseñas | Ellos no comparan, ni intermediano pagos |
| WhatsApp / boca a boca | Confianza personal | Imitamos la confianza con perfil verificado + reseñas |
| Facebook Marketplace | Listings de talleres | Sin curación, sin pagos, sin tracking |
| OLX servicios | Listings clasificados | Mismo problema |
| Concesionario oficial | Confianza de marca | Más caro, agenda difícil |

### 7.3 Competidores adyacentes

- **MercadoLibre vehicular** (sección autos): vende autos usados, no servicios. No compite directo, pero puede pivotar.
- **Yape Negocios**: pagos digitales, no marketplace. Posible socio en el futuro.
- **Cabify / inDrive**: transporte de personas. Podrían pivotar a logística automotriz, pero no es prioridad de su roadmap.

## 8. Medios de pago en Perú

| Medio | Penetración usuario | Comisión gateway | Status integración AutoBit |
|---|---|---|---|
| **Yape** | ~60% adultos urbanos | 0,5–1,5% | API directa BCP — fase post-PMV |
| **Plin** | ~50% adultos urbanos | 0,5–1,5% | API consorcio — fase post-PMV |
| **Tarjeta crédito/débito** | ~40% | 3,5–4,5% | Vía Culqi/Niubiz |
| **Culqi** | gateway | 3,99% + S/ 1 | Adapter listo |
| **Niubiz** (ex VisaNet) | gateway | 3,4% + S/ 0,7 | Adapter listo |
| **Izipay** | gateway emergente | 3,5% | A evaluar |
| **MercadoPago Perú** | gateway | 4,0% + S/ 1 | Stub mantenido |

**Estrategia recomendada:**
1. Lanzamiento con **Culqi + Niubiz** (cubren tarjetas y son mainstream).
2. Q3 2026: integrar **Yape** (matará la fricción para el segmento que no usa tarjeta).
3. Q4 2026: integrar **Plin**.
4. Q1 2027: integrar **MercadoPago** como tercer gateway de redundancia.

Los gateways en Perú son competitivos. La comisión real promedio es ~3,5%. Sumado a nuestra comisión de plataforma del 7%, el take-rate efectivo es 7% para el taller, **transparente para el usuario** (paga el monto cotizado).

## 9. Marco regulatorio

### 9.1 Regulación actual

Perú no tiene marco específico para plataformas digitales de servicios. Los aspectos relevantes son:

- **Indecopi** (defensa al consumidor): aplica como en cualquier e-commerce. AutoBit responde por la calidad de la plataforma, no por el trabajo del taller (mediación). Sin embargo, **si el taller no responde al reclamo, AutoBit puede ser solidariamente responsable**. Mitigación: política de reembolso publicada + arbitraje rápido.
- **SUNAT** (recaudación): operamos como intermediario, emitimos boleta/factura por la comisión de plataforma. El taller emite por el servicio. La operación está en regla.
- **MTC** (Ministerio de Transportes): no aplica a servicios mecánicos privados.
- **Protección de datos personales** (Ley 29733): aplicamos. Política de privacidad publicada, consentimiento explícito en registro.

### 9.2 Riesgo regulatorio futuro

Probabilidad media-baja de regulación específica de plataformas en 2026–2028. Si llega, será similar a la mexicana o colombiana (registro de plataforma, obligación de retener IGV). **Costo de cumplimiento estimado: USD 50–80K anuales** (compliance + tech). Manejable.

## 10. Tamaño de oportunidad — TAM/SAM/SOM Perú

### Cálculo

**TAM (Total Addressable Market)** — todo el mercado teórico:
```
3,2M vehículos × USD 750 promedio servicios anuales = USD 2.400M / año
× 7% comisión potencial AutoBit
= USD 168M / año en comisión teórica
```

**SAM (Serviceable Addressable Market)** — el mercado al que AutoBit puede llegar:
```
Limitado a Lima + 5 ciudades grandes (Arequipa, Trujillo, Chiclayo, Piura, Cusco)
≈ 80% del parque urbano = 2,1M vehículos
× USD 800 servicios anuales (urbano paga más)
× 7% comisión
= USD 117M / año
```

**SOM (Serviceable Obtainable Market)** — captura realista en 5 años:
```
Año 1: 0,1% del SAM = USD 117K (validación)
Año 2: 0,5% = USD 580K
Año 3: 1,2% = USD 1,4M
Año 4: 2,0% = USD 2,3M
Año 5: 3,0% = USD 3,5M ARR
```

A esto se suma comisión de repuestos (10% sobre venta de tienda) que escala paralelamente, agregando ~30% de revenue adicional. **ARR Perú año 5 estimado: USD 4,5M**.

## 11. Go-to-market Perú

### 11.1 Plan de los primeros 6 meses

**Mes 1-2 (carga oferta):**
- Equipo de 2 sales con foco en talleres formales en Miraflores, San Isidro, Surco, La Molina, San Borja, Surquillo (los 6 distritos con más vehículos per cápita).
- Objetivo: 80 talleres aprobados.
- Onboarding asistido (visita en mano + carga manual de catálogo + foto profesional gratis).

**Mes 3-4 (apertura demanda):**
- Lanzamiento campaña digital (Meta Ads + Google Ads) por geo: 6 distritos.
- Influencers automotrices peruanos (no top, micro: 10K-50K seguidores cada uno).
- Sponsoreo de Indecopi events / FIA Perú.
- Objetivo: 1.000 usuarios registrados, 200 cotizaciones cerradas.

**Mes 5-6 (aceleración):**
- Expansión a 12 distritos.
- Programa de referidos (S/ 30 al usuario que trae usuario nuevo que pague su primer servicio).
- Inicio de programa fidelización.
- Objetivo: 50 transacciones pagadas/mes (criterio PMV cumplido).

### 11.2 KPIs operativos

| KPI | Mes 6 | Año 1 | Año 2 |
|---|---|---|---|
| Talleres aprobados | 80 | 250 | 800 |
| Tiendas aprobadas | 8 | 25 | 80 |
| Usuarios registrados | 1.500 | 8.000 | 30.000 |
| MAU (usuarios activos mes) | 600 | 3.500 | 14.000 |
| Cotizaciones / mes | 250 | 1.200 | 5.500 |
| Transacciones pagadas / mes | 50 | 250 | 1.300 |
| Ticket promedio | S/ 380 | S/ 420 | S/ 480 |
| GMV / mes | S/ 19.000 | S/ 105.000 | S/ 624.000 |
| Take-rate efectivo | 7% | 7,2% | 7,5% |
| Revenue / mes | S/ 1.330 | S/ 7.560 | S/ 46.800 |
| ARR | USD 4.300 | USD 24.500 | USD 152.000 |

### 11.3 Costos primeros 12 meses

| Concepto | Monto USD |
|---|---|
| Equipo (4 personas: 1 founder + 1 dev + 2 sales) | 96.000 |
| Marketing digital (Meta + Google) | 35.000 |
| Onboarding talleres (foto, materiales) | 8.000 |
| Infraestructura (cloud + dominio + email) | 4.000 |
| Legal + contabilidad | 6.000 |
| Buffer (15%) | 22.000 |
| **Total año 1** | **USD 171.000** |

**Inversión recomendada para esta fase: USD 200.000 (pre-seed).**

---

# PARTE 2 — Expansión LATAM

## 12. Mercados objetivo

### 12.1 Comparativa de los 7 mercados hispanohablantes

| País | Parque liviano (M) | Población (M) | PBI/cápita USD | Pago digital | Competencia | Score |
|---|---|---|---|---|---|---|
| **Perú** (base) | 3,2 | 34 | 7.500 | Alta | **Baja** | — (entrada) |
| **Ecuador** | 2,5 | 18 | 6.500 | Media | Baja | **9/10** |
| **Bolivia** | 1,7 | 12 | 3.700 | Baja | Baja | 5/10 |
| **Colombia** | 18 | 52 | 6.700 | Alta | Media | **9/10** |
| **Chile** | 6 | 19 | 16.500 | Muy alta | Media | 8/10 |
| **México** | 50 | 130 | 11.500 | Alta | Media-Alta | **10/10** (escala) |
| **Argentina** | 14 | 47 | 13.000 | Alta | Media | 7/10 (inflación) |

**Lectura:** Perú tiene el mejor balance para validar el modelo (parque grande, competencia mínima, similitud cultural con la región). Ecuador es la siguiente parada natural (similitud lingüística, proximidad geográfica, parque comparable). Colombia y México son los premios mayores; Argentina y Chile vienen después.

### 12.2 Score de oportunidad por dimensión

```
Eje X (oportunidad): tamaño del mercado × % digitalización
Eje Y (dificultad): competencia × complejidad regulatoria

Cuadrante "estrella" (alta oportunidad, baja dificultad):
  - Perú (entrada actual)
  - Ecuador
  - Colombia (zona alta-media)

Cuadrante "premio" (muy alta oportunidad, dificultad media):
  - México
  - Chile

Cuadrante "riesgo" (oportunidad media, alta dificultad):
  - Argentina (por inflación + regulación)
  - Brasil (lengua diferente, escala enorme, competencia local establecida)
```

## 13. Estrategia de expansión concéntrica

### 13.1 Filosofía

**No saltar a México de entrada.** Es tentador (50M vehículos = mercado más grande), pero:

1. CAC en CDMX es 4–5x el de Lima.
2. La competencia local (Mecánico Bonito, WeMechanic, Carfor) tiene escala media.
3. La cultura de pago digital es distinta (BBVA México, OXXO Pay, SPEI, no Yape).
4. Se necesita estructura legal local (constitución de SAPI o S de RL).

**Mejor enfoque:** dominar primero los mercados similares (Ecuador, Colombia), construir caja, llegar a México con experiencia, equipo y bolsillos. Cabify lo hizo así (Madrid → Latam) y le funcionó. Rappi al revés (Bogotá → México), también le funcionó pero con USD 1B en burn.

### 13.2 Plan en 5 años

| Año | País nuevo | Ciudades | Acumulado talleres | Acumulado ARR USD |
|---|---|---|---|---|
| 1 | Perú | Lima | 250 | 24K |
| 2 | Perú | + Arequipa, Trujillo, Chiclayo | 800 | 152K |
| 3 | Ecuador | Quito, Guayaquil, Cuenca | 1.500 | 600K |
| 3 | Bolivia (oportunista) | La Paz, Santa Cruz | 1.800 | 700K |
| 4 | Colombia | Bogotá, Medellín, Cali | 4.000 | 4M |
| 4 | Chile | Santiago, Valparaíso | 4.800 | 6M |
| 5 | México | CDMX, Guadalajara, Monterrey | 9.500 | 25M |
| 5 | Argentina | Buenos Aires, Córdoba | 11.000 | 32M |

Año 5 ARR objetivo regional: **USD 30–45 millones**.

### 13.3 Hitos por mercado

**Ecuador (Año 3):**
- Equipo: 1 country manager + 2 sales + 1 dev local.
- Inversión: USD 250K.
- Timeline a primer mes positivo: 12 meses.
- Adaptación: locale es-EC, USD (mismo signo que Perú), sin gateway local específico (PayPhone es opción).

**Colombia (Año 4):**
- Equipo: 1 country manager + 4 sales + 2 dev + 1 marketing.
- Inversión: USD 800K.
- Timeline: 9 meses (mercado más maduro).
- Adaptación: locale es-CO, COP, gateway PayU + ePayco + Wompi.

**México (Año 5):**
- Equipo: 1 country manager + 6 sales + 3 dev + 2 marketing + legal local.
- Inversión: USD 2.5M.
- Timeline: 6-9 meses (alta competencia, mucho ad spend).
- Adaptación: locale es-MX, MXN, gateway Conekta + Stripe + Mercado Pago + OXXO Pay.

## 14. Competencia regional

### 14.1 Por país

**México:**
- *Mecánico Bonito*: agendamiento + comparativa simplificada. Operación CDMX. Estimado 1.500 talleres.
- *Carfor*: agendamiento de talleres oficiales. ~500 talleres.
- *WeMechanic / iAuto*: historial de chatbots y MVPs no-escalados.
- *AutosUsadosOK*: mercado adyacente (compraventa). Posible amenaza si pivotan.

**Diferencial de AutoBit:** ninguno tiene el componente de marketplace de repuestos integrado al flujo de cotización. Es un diferencial defendible.

**Colombia:**
- *Fixi*: marketplace de servicios mecánicos. ~600 talleres Bogotá. Captó USD 800K en seed.
- *4 Wheels / WheelsApp*: agendamiento. Pequeños.
- *Mecánico Online*: portal directorio sin transacciones.

**Diferencial AutoBit:** comparativa con badges de mejor precio (no lo hace ningún competidor colombiano).

**Argentina:**
- *AutoTaller.com*: directorio + agendamiento. Sin escala.
- *Mecánicos.com.ar*: clasificado.
- *Allmecánicos*: app local Buenos Aires, ~200 talleres.

Mercado **fragmentado y con baja inversión** — oportunidad clara, pero la inflación complica la unit economics si no se ajustan precios mensualmente.

**Chile:**
- *AutoCita*: agendamiento. ~300 talleres Santiago.
- Redes oficiales (Chevrolet Service, Toyota Cuídala): caras y oficialistas.

Mercado de mayor poder adquisitivo, alta digitalización, pero con sensibilidad a marca chilena/extranjera. AutoBit como producto regional puede ser percibido como "más profesional" que un MVP local pequeño.

### 14.2 Análisis SWOT regional consolidado

**Fortalezas (S):**
- Producto técnicamente superior (comparativa con badges, integración de repuestos, PWA sin descarga).
- Modelo de comisión escalable a cualquier moneda.
- Stack pragmático (Python + Flask + SQLite) que permite operar varios países desde una sola codebase.
- Brand AutoBit con identidad visual fuerte (rojo bordó, Apple HIG).

**Debilidades (W):**
- Equipo aún pequeño (necesita escala).
- Cero marca regional al inicio.
- Dependencia de alianzas con tiendas de repuestos para diferencial completo.

**Oportunidades (O):**
- Pago digital aceleró 5 años en 2 (post-pandemia).
- Mercado fragmentado en todos los países hispanos.
- Generación post-millenial entra al mercado automotor con expectativas digitales.
- Crisis económicas regionales (Argentina, Bolivia) presionan al usuario a comparar precios → favorable a AutoBit.

**Amenazas (T):**
- Un MercadoLibre o Rappi pivotando al mercado podría comprimir el espacio rápido.
- Concesionarios oficiales lanzando su propia red digital.
- Regulación restrictiva de plataformas (poco probable a 2 años, posible a 4–5).
- Inflación argentina puede romper unit economics local.

## 15. Tamaño regional consolidado

| País | Parque (M) | Servicios anuales (USD B) | Comisión 7% (USD M) | SOM 3% año 5 (USD M) |
|---|---|---|---|---|
| Perú | 3,2 | 2,4 | 168 | 5 |
| Ecuador | 2,5 | 1,5 | 105 | 3 |
| Bolivia | 1,7 | 0,8 | 56 | 1,5 |
| Colombia | 18 | 11 | 770 | 23 |
| Chile | 6 | 4,8 | 336 | 10 |
| México | 50 | 32 | 2.240 | 67 |
| Argentina | 14 | 7 | 490 | 15 |
| **Total LATAM hispano** | **95,4** | **59,5** | **4.165** | **124,5** |

**Conclusión cuantitativa:** capturar 1% del SAM regional al año 5 = **USD 41,5M ARR**. Capturar 3% = USD 124,5M ARR. La estrategia conservadora apunta al primer escenario; el segundo requeriría Series B robusta y ejecución impecable.

---

# PARTE 3 — Modelo de negocio

## 16. Mecánica del revenue

### 16.1 Comisión por transacción (core)

**Sobre servicios mecánicos:**
- 7% del precio cotizado, aceptado por el usuario y pagado vía plataforma.
- Comisión **oculta al usuario** (paga el monto cotizado, ni un sol más).
- Cobrada al taller en el momento del pago (descontada del settlement).

**Sobre venta de repuestos del marketplace:**
- 10% del precio del repuesto.
- Cobrada a la tienda en el momento de la venta.

### 16.2 Sin suscripciones (decisión estratégica del PMV)

La suscripción para talleres tipo "AutoBit Pro" está en el roadmap **post año 2**. Razones:

1. En etapa de captación, **cualquier fricción de pricing destruye el match-making**.
2. El take-rate del 7% sobre transacción ya es competitivo y alineado con incentivos (cobramos solo si el taller cobra).
3. La suscripción Pro vendrá con **valor adicional defendible** (analytics, prioridad en búsqueda con disclosure, herramientas de gestión, integración contable).

### 16.3 Otras vías de revenue (post-validación)

- **Lead-gen calificado** para concesionarios oficiales (USD 5–15 por lead).
- **Insurance affiliate** (seguros vehiculares, garantía extendida) — comisión 15–25%.
- **Datos agregados anonimizados** vendidos a OEM para entender mercado (con consentimiento explícito).
- **AutoBit Empresas** (paquete para flotas corporativas) — $/vehículo/mes.

## 17. Unit economics

### 17.1 Por transacción

| Componente | Valor |
|---|---|
| Ticket promedio servicio | USD 110 (S/ 410) |
| Comisión AutoBit 7% | USD 7,7 |
| Costo gateway (~3,5%) | USD 3,9 |
| Costo email + infra prorrateado | USD 0,3 |
| Costo soporte prorrateado | USD 0,5 |
| **Margen bruto / transacción** | **USD 3,0 (38%)** |

### 17.2 CAC vs LTV

**Lado usuario:**
- CAC mediante digital: USD 8–12.
- Frecuencia: 3 transacciones/año/usuario.
- Margen anual usuario: USD 9.
- Permanencia: 2,5 años.
- **LTV usuario: ~USD 22.5**.
- **LTV/CAC: 1,9–2,8x.**

⚠️ **Esto está apretado.** Para mejorar:
- Subir frecuencia con marketplace de repuestos (4–5 trans/año/usuario).
- Subir ticket promedio integrando reparaciones mayores.
- Extender permanencia con programa fidelización.

**Meta optimizada año 2:** LTV/CAC > 3,5x.

**Lado taller:**
- CAC: USD 50–80 (visita sales + onboarding).
- Frecuencia: 12–25 transacciones/año/taller.
- Margen anual taller: USD 40–80.
- Permanencia: 3 años.
- **LTV taller: USD 120–240**.
- **LTV/CAC: 2,4–3x.**

**Lado tienda:**
- CAC: USD 100 (sales).
- Margen anual: USD 200–500.
- LTV: USD 600–1.500.
- **LTV/CAC: 6–15x.** Extremadamente saludable.

---

# PARTE 4 — Riesgos y mitigación

## 18. Matriz de riesgos

| Riesgo | Probabilidad | Impacto | Mitigación |
|---|---|---|---|
| **Marketplace vacío** (chicken & egg) | Alta | Crítico | Subsidio inicial al lado oferta: 0% comisión primeros 6 meses por taller |
| **Desintermediación** (taller y usuario se contactan fuera) | Media | Alto | Suspensión + reembolso garantizado. Diseño de UX que impide ver datos de contacto pre-pago |
| **Mala experiencia destruye boca a boca** | Media | Crítico | Reseñas verificadas, política de reembolso, verificación trimestral de talleres |
| **Inflación local rompe unit economics** | Alta (AR, BO) | Medio | Ajuste mensual en mercados hiperinflación. Operar en USD donde sea posible |
| **Regulación restrictiva** | Baja-Media | Medio | Trabajo proactivo con autoridades. Compliance de protección de datos desde día 1 |
| **Competencia Big Tech** (Rappi pivota) | Baja-Media | Crítico | Velocidad de ejecución. Profundidad de producto (vertical integration) que un Rappi tardaría en alcanzar |
| **Stack saturado** (SQLite no escala) | Baja | Medio | Migración programada a Postgres + cache cuando GMV/mes > USD 100K. Path documentado |
| **Talleres no aceptan plataforma** | Baja | Crítico | Onboarding asistido, training en local, no esperamos que se autogestionen el primer trimestre |
| **Fraude transaccional** | Media | Medio | Verificación documental + cap inicial de monto + arbitraje rápido |
| **Caída de pasarela** | Baja | Bajo | Multi-gateway (Culqi + Niubiz desde día 1) |

## 19. Plan de contingencia financiera

Caja mínima recomendada: **18 meses de runway** en cada etapa.

| Etapa | Inversión | Runway | Hito de cierre |
|---|---|---|---|
| Pre-seed (validación PMV) | USD 200K | 12 meses | 50 trans/mes Lima |
| Seed (escalado Perú) | USD 1,5M | 18 meses | 1.000 trans/mes, 250 talleres, $24K ARR |
| Series A (Ecuador + Colombia) | USD 5M | 24 meses | $1M ARR, 4 ciudades en 2 países |
| Series B (México + Argentina) | USD 20M | 30 meses | $10M ARR, 6 países |

---

# PARTE 5 — Conclusiones y siguiente paso

## 20. Por qué Perú primero

1. **Tamaño manejable** que permite validar sin quemar caja.
2. **Bajísima competencia** comparada con MX/AR/CO/CL/BR.
3. **Cultura de pago digital ya madura** (Yape + Plin).
4. **Similitud cultural y operativa** con Ecuador, Bolivia, Colombia → expansión sin re-aprendizaje del 80% del playbook.
5. **Marco regulatorio benigno** sin costos de compliance grandes.
6. **Equipo founder con conocimiento local** (operación + clientes + canales).

## 21. Por qué AutoBit gana

| Eje | Posición competitiva |
|---|---|
| Producto | **Comparativa con badges + repuestos integrados** = único |
| Tech | PWA = sin descarga = sin fricción onboarding |
| Pricing | Comisión 7% transparente, sin suscripción inicial |
| Trust | Onboarding asistido + verificación talleres + reseñas verificadas |
| Brand | AUTOBIT con identidad visual fuerte y consistente |
| Speed | Stack pragmático para iterar rápido + deploy continuo |
| Foco | Mercado hispano LATAM completo, no solo un país |

## 22. Asks

**Para inversores:**
- Pre-seed USD 200K para 12 meses de operación Perú.
- Próxima ronda en Q3 2027 (seed USD 1,5M).
- Tracción objetivo demo-day: 50 trans/mes con 80 talleres activos.

**Para socios estratégicos:**
- Pasarelas (Culqi, Niubiz, Yape, MercadoPago) → integración técnica + pricing preferencial volumen.
- Cadenas de repuestos (Importadora Sudamericana, Vector, Top) → catálogo digital con precios actualizados.
- Aseguradoras (Pacífico, Rímac, La Positiva) → integración cross-sell post-PMV.

**Para reguladores:**
- Apertura de diálogo proactivo sobre marco de plataformas digitales en sector aftermarket automotor.
- Aporte de datos anonimizados para política pública de defensa al consumidor.

---

## Anexos

### Anexo A — Fuentes consultadas

- INEI Perú — Encuesta Nacional de Hogares 2024
- AAP (Asociación Automotriz del Perú) — Reporte vehicular 2024
- Indecopi — Reportes de reclamos sector automotor
- ANDEMOS Colombia, AMDA México, ANAC Argentina, ANAC Chile
- Statista — LATAM E-commerce Report 2025
- Euromonitor — Auto Aftermarket Markets in Latin America 2024
- GfK — Pago Digital Latam 2025
- Entrevistas cualitativas propias (n=42 entre talleres, tiendas y usuarios) — septiembre/octubre 2025

### Anexo B — Glosario

- **GMV (Gross Merchandise Value)**: volumen total transaccionado por la plataforma.
- **Take-rate**: porcentaje del GMV que la plataforma captura como revenue.
- **CAC (Customer Acquisition Cost)**: costo de adquirir un cliente nuevo.
- **LTV (Lifetime Value)**: valor neto que un cliente le aporta a la plataforma durante su vida útil.
- **MAU (Monthly Active Users)**: usuarios únicos que interactúan con la plataforma en un mes calendario.
- **TAM/SAM/SOM**: Total/Serviceable/Serviceable Obtainable Addressable Market.
- **Unit economics**: rentabilidad analizada a nivel de unidad mínima (transacción, usuario o mes).

### Anexo C — Métricas de éxito PMV (criterios de cierre fase 1)

| # | Criterio | Estado actual | Target M6 |
|---|---|---|---|
| SC-01 | ≥ 50 usuarios activos | Capacidad lista | ✓ Esperado |
| SC-02 | ≥ 20 talleres aprobados | **Cumplido** (20 seed) | 80+ |
| SC-03 | ≥ 30 cotizaciones cerradas | Capacidad lista | ✓ Esperado |
| SC-04 | ≥ 10 órdenes pagadas | Capacidad lista | ✓ Esperado |
| SC-05 | Demo end-to-end < 10 min | **Cumplido** | Mantener |
| SC-06 | Lighthouse PWA ≥ 90 | **Cumplido** | Mantener |

---

*Documento preparado para presentación a inversores. Versión 1.0 — 2026-05-07. Equipo AutoBit.*
