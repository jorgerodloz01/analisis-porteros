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

## Ajustes del 28/11 (tras revisar los datos reales)

- **Umbral de cambio real del CMJ = máx(SWC, ruido).** Con SWC = 0,2 × DE, Jona tenía 0,26 cm y 9 de cada 10 cambios entre tests lo superaban (mediana 1,2 cm): era ruido. Ruido = DE intra-día agrupada de todos los porteros (intentos del mismo portero el mismo día), calculada en columnas auxiliares ocultas de `tblCMJ`, independientes del orden de las filas. Con los datos de pretemporada: 1,35 cm (10 comparaciones) y 0,044 m/s en RSI-mod. Incluye el efecto de aprendizaje entre el 1.er y el 2.º intento (Jona mejora siempre el 2.º), así que es algo conservador. Con 2 intentos por día, el ruido de la diferencia entre dos medias diarias por variación intra-sesión es exactamente ese valor (√2·σ/√2); el ruido biológico entre días no está incluido.
- **Línea base = primeros NBase días de test** (antes, primeras NBase filas: con 2 intentos por día eran 2 días).
- **Validez del test (14 días por defecto):** un test más antiguo se ve en gris y no cuenta para el Estado.
- **Ítem en rojo:** columna calculada de `tblWellness` (ítem ≥ 4 o < 6 h de sueño); sale en el PANEL y en EQUIPO y pasa el Estado a VIGILAR. En los datos hasta el 28/11, 5 de 123 registros tenían readiness ≥ 60 % con un ítem en 4-5 (los 5, calidad del sueño).
- **ACTIVO en AJUSTES:** «No» quita al portero de EQUIPO, del PANEL y de FUERZA sin borrar sus datos. Al regenerar se conservan ACTIVO y los parámetros.
- Gráfico del CMJ: un punto por día de test (antes, uno por intento).
