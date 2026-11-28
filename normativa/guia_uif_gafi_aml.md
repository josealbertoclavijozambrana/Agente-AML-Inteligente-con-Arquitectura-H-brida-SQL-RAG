# Guía de Referencia Normativa AML/CFT (Estándares GAFI / UIF)

## 1. Marco General y Enfoque Basado en Riesgos (Recomendación 1 del GAFI)
Las entidades financieras deben identificar, evaluar y comprender sus riesgos de Lavado de Activos (LA) y Financiamiento del Terrorismo (FT), aplicando medidas proporcionales al nivel de riesgo detectado. Todo monitoreo transaccional debe contrastar las operaciones reales contra el perfil económico y transaccional declarado del cliente (KYC).

## 2. Debida Diligencia del Cliente (DDC / KYC - Recomendación 10 del GAFI)
- Identificar y verificar la identidad del cliente utilizando documentos, datos o información confiable de fuentes independientes.
- Aplicar **Debida Diligencia Reforzada (EDD)** cuando existan señales de alto riesgo, operaciones inusuales, clientes PEP (Personas Expuestas Políticamente, Recomendación 12) o incongruencias entre los ingresos declarados y los montos operados.
- Solicitar respaldo documental del origen lícito de los fondos (facturas, contratos, declaraciones impositivas, estados financieros o comprobantes de venta de activos).

## 3. Tipologías Principales de Lavado de Dinero (Señales de Alerta UIF)

### 3.1 Estructuración o Pitufeo (Smurfing)
Consiste en fraccionar un monto elevado en múltiples transacciones más pequeñas, generalmente realizadas el mismo día o en días consecutivos, con montos repetitivos o cercanos a los umbrales de reporte obligatorio o de control interno, con el objetivo de evadir controles y alertas automáticas.
- **Indicador clave:** 4 o más operaciones en una misma jornada o ventana corta con montos similares cuyo acumulado supera significativamente el perfil habitual del cliente.
- **Acción recomendada:** Consolidar las operaciones por jornada/semana, requerir justificación económica inmediata y evaluar emisión de ROS si no existe sustento comercial verificable.

### 3.2 Desviación del Perfil Transaccional (Reglas 900000 / 900003)
Ocurre cuando un cliente realiza una o más operaciones cuyo monto, frecuencia, velocidad o canal se aparta sustancialmente (por ejemplo, más de 3 a 4 veces) de su promedio histórico o del promedio de su segmento económico.
- **Acción recomendada:** Contrastar con actividad económica (CIIU), profesión y antigüedad del cliente; ejecutar llamada de verificación o solicitud de respaldo documental.

### 3.3 Identidad Fragmentada / Múltiples Códigos de Cliente
Cuando una misma persona natural o jurídica opera bajo dos o más códigos internos de cliente (`CustomerId`) o múltiples cuentas paralelas sin justificación operativa clara, dispersando el volumen total para ocultar el monto real acumulado.
- **Acción recomendada:** Unificar la vista consolidada de riesgo del sujeto, escalar a Cumplimiento y TI para saneamiento de maestro de clientes, e incluir todos los códigos vinculados en el análisis de ROS.

### 3.4 Operaciones en Horarios Inusuales o Alta Velocidad
Concentración reiterada de transferencias en horario nocturno o de madrugada (00:00 a 05:59) o transferencias encadenadas de entrada y salida inmediata (*pass-through* / cuentas puente) hacia múltiples beneficiarios no relacionados.
- **Acción recomendada:** Verificar geolocalización, dispositivo de confianza, relación con contrapartes destino y patrón de cuentas puente.

## 4. Criterios para el Reporte de Operación Sospechosa (ROS - Recomendación 20 del GAFI)
Un Reporte de Operación Sospechosa (ROS) ante la Unidad de Investigaciones Financieras (UIF) debe emitirse con prontitud cuando existan indicios razonables de que los fondos provienen de actividad ilícita o carecen de fundamento económico o legal aparente.

### Estructura mínima recomendada de un ROS:
1. **Datos del Sujeto Investigado:** Nombre completo, documento de identidad, código(s) de cliente, ocupación/CIIU, condición PEP y segmento de riesgo.
2. **Resumen Ejecutivo de la Sospecha:** Descripción clara y objetiva del porqué la operación es inusual o sospechosa.
3. **Cronología y Evidencia Cuantitativa:** Fechas, montos, monedas, canales, número de operaciones, promedios vs. montos atípicos y cuentas destino/contrapartes principales.
4. **Tipologías y Señales de Alerta Identificadas:** Vínculo con reglas internas (ej. 900000) y estándares GAFI/UIF.
5. **Gestiones Realizadas y Conclusión del Oficial de Cumplimiento:** Documentación solicitada, resultados de verificación y recomendación final (remisión a UIF, monitoreo reforzado o cierre justificado).

### Principio de Confidencialidad (Prohibición de "Tipping-Off" - Recomendación 21 del GAFI)
Está estrictamente prohibido informar o alertar al cliente o a terceros no autorizados que está siendo objeto de una investigación AML o de un Reporte de Operación Sospechosa (ROS).
