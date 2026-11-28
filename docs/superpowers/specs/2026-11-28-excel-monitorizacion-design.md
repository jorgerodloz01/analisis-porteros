# Excel de monitorización de porteros · rediseño (28/11/2026)

**Aprobado por Jorge:** opción A (rehacer limpio desde cero), sin ACWR y sin «Cambio % peor→mejor». Mantener los saltos (CMJ, DJ, Abalakov) tal cual.

## Por qué
El MAESTRO actual (generado por otra herramienta) tiene ~14.000 fórmulas auxiliares (CONFIG, DATOS_DASH, COMPARATIVA), vistas fijas para Jona y Uri, un resumen de carga congelado al 24/07, datos repetidos y métricas débiles. Jorge quiere menos paja, más automático, más profesional y más visual.

## Objetivos
- Ver de un vistazo el estado de un portero (PANEL) y de todos (EQUIPO), para cualquier fecha.
- Cualquier portero de AJUSTES aparece en todas las vistas (Lluis incluido).
- Pocas fórmulas (cientos), rápidas; el robot de Tally sigue funcionando.
- Métricas defendibles: readiness frente a la propia media del portero (z), saltos frente a línea base con SWC, carga semanal con monotonía y strain (Foster).

## No objetivos / anti-objetivos
- Nada de ACWR ni de «cambio % peor→mejor».
- No inventar datos: si faltan registros, se dice («Pocos registros», «Sin wellness desde…»).
- No tocar las columnas de entrada de los saltos (son las de My Jump Lab).

## Hojas
PANEL, EQUIPO, WELLNESS (tblWellness), CARGA (tblCarga), CMJ (tblCMJ), DROP JUMP (tblDropJump), ABALAKOV (tblAbalakov), FUERZA (tblFuerza), AJUSTES, CALC (oculta).
- Entradas de WELLNESS y CARGA con los mismos títulos de columna que usa el robot.
- WELLNESS calcula Puntuación (6-30) y Readiness (%) = (30 − puntuación)/24. CARGA calcula sRPE (UA) = minutos × RPE.
- FUERZA: carga, repeticiones, RIR y velocidad; 1RM estimado = carga × (1 + (reps + RIR)/30) (Epley ajustado por RIR).

## Métodos (decisiones mías, ajustables en AJUSTES)
- Readiness: último wellness en o antes de la fecha; z frente a la media y DE de sus 28 días anteriores. Ámbar z ≤ −0,5; rojo z ≤ −1.
- Saltos: línea base = media de sus 3 primeros registros de la temporada; SWC = 0,2 × DE de sus registros.
- Carga: suma de sRPE de 7 días; 7 días anteriores; monotonía = media diaria / DE diaria (7 días, con ceros); strain = carga 7 días × monotonía.

## Enfoques considerados
A (elegido) generar el libro nuevo con un script y migrar datos; B limpiar el libro actual (descartado: arrastra la estructura de dos porteros); C panel web aparte (descartado: Jorge quiere Excel).

## Cómo se construye y verifica
`monitorizacion/generar_excel.py` (xlsxwriter, funciones clásicas con prefijos _xlfn) lee el MAESTRO actual y escribe el nuevo. `monitorizacion/verificar.py` lo recalcula con LibreOffice y compara PANEL/EQUIPO con los mismos cálculos hechos en Python. El robot busca las tablas por nombre en cualquier hoja. El MAESTRO antiguo se guarda como copia de seguridad.
