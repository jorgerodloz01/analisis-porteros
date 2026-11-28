# Análisis Porteros

App web para iPad que registra las acciones de tus porteros durante un partido, tanto en directo como en diferido, y genera un informe por partido y el acumulado de la temporada. Es gratuita, funciona sin conexión y los datos se guardan solo en tu iPad.

## 1. Publicarla (una sola vez, gratis)

1. Crea una cuenta en [github.com](https://github.com) si no la tienes.
2. Crea un repositorio nuevo, por ejemplo `analisis-porteros`, con visibilidad **Public**. GitHub Pages es gratis en repositorios públicos. El código queda público, pero tus datos no, porque nunca salen del iPad.
3. Sube el contenido de esta carpeta al repositorio. Puedes usar «Add file → Upload files» y arrastrar todos los archivos y carpetas, o `git push`.
4. En el repositorio, ve a **Settings → Pages**. En «Build and deployment», elige «Deploy from a branch», rama `main` y carpeta `/ (root)`, y pulsa **Save**.
5. En 1 o 2 minutos tendrás la dirección `https://TU-USUARIO.github.io/analisis-porteros/`.

## 2. Instalarla en el iPad

1. Abre esa dirección en **Safari** (tiene que ser Safari).
2. Pulsa **Compartir** y luego **Añadir a pantalla de inicio**.
3. Ábrela desde el icono. Se abre a pantalla completa y, tras la primera carga, funciona **sin conexión**.

## 3. Uso

1. **Configuración**: añade tus porteros (nombre, dorsal y foto) y, si quieres, la plantilla con dorsales para elegir el receptor de los pases. La temporada se crea sola.
2. **Partidos → Nuevo partido**: indica la fecha, el rival, la condición de local o visitante, la competición, los porteros con sus minutos jugados y el once (opcional).
3. **Registro**:
   - **Iniciar** arranca el cronómetro. Cambia de parte con los botones **1.ª parte / 2.ª parte**. Los botones ±10″ y ±1′ sirven para cuadrar el reloj con el partido o con el vídeo en diferido; puedes pausarlo cuando pauses el vídeo.
   - Elige la pestaña (Defensa / Distribución / ABP) y el tipo de acción. Toca en el campo o la portería y elige las opciones. Cada toque avanza al siguiente paso.
   - Los pasos con ★ son obligatorios y el resto puedes saltarlos. Pulsa **Guardar**.
   - El minuto se toma al elegir la acción. Puedes corregirlo con el botón ⏱ (admite añadido: `45+2`, `90+3`).
   - **Balón a la espalda** (pestaña Defensa): registra los pases a la espalda de la defensa con la decisión (sale / se queda), igual que los centros. Sale en el informe y en la temporada.
   - **🎬 Marcar** (abajo a la izquierda): un toque guarda el instante para el vídeo sin interrumpir lo que estés registrando. Aparece un aviso para etiquetarla (colocación en centro, finalización sin tiro, otra). Las marcas **no cuentan en las estadísticas**; sirven para que esas jugadas salgan en el vídeo.
   - **↶ Deshacer última** borra la última acción guardada. Si cambias de acción con datos sin guardar, la app te pregunta antes de descartarlos.
   - La portería y el lado del penalti se registran **vistos desde el campo**, como en la imagen de la TV.
   - Para editar una acción, tócala en el registro de la derecha. Para borrarla, pulsa ✕.
   - Al guardar un gol, el marcador en contra se actualiza solo. Los goles a favor se suman con +.
4. **Informe**: muestra las estadísticas, los mapas y la lista de acciones con su minuto. **PDF** abre la impresión de Safari, desde donde puedes «Guardar en Archivos» o compartirlo. **CSV** descarga los datos para Excel.
5. **Temporada**: muestra el acumulado por portero (totales, métricas por 90 minutos y evolución partido a partido) y la comparación entre porteros, con filtros por competición y condición.

**Antes de empezar la temporada**, revisa y ajusta los **[criterios operativos de registro](docs/criterios-operativos.md)**: qué cuenta como gol evitable, presión alta, rechace peligroso, etc. Fijarlos de antemano es lo que hace comparables los datos de todos los partidos.

## 4. Copias de seguridad (importante)

Los datos viven **solo en este iPad**, en el almacenamiento de Safari. Si borras los datos de Safari, desinstalas la app o pierdes el iPad, se pierden.

- Al **Finalizar** un partido, la app te propone exportar una copia. Se abre «Compartir»: elige **Guardar en Archivos** (mejor en iCloud Drive). La copia solo se da por hecha si la guardas.
- En **Configuración → Copia de seguridad** puedes exportar o importar cuando quieras. Al importar se **sustituyen** todos los datos actuales.
- Si pasan más de 7 días sin copia, aparece un aviso.

## 5. Actualizaciones

Cada vez que publiques cambios en el código, **sube el número `VERSION` de `sw.js`** (por ejemplo, de `1.1.0` a `1.1.1`). El iPad descarga la versión nueva completa en segundo plano y la usa **a partir de la siguiente vez** que abras la app. Si no cambias `VERSION`, el iPad seguirá usando la versión anterior.

## 6. Vídeo automático del portero (en el PC)

Convierte un partido registrado en la app en el vídeo con todas las acciones del portero, rotuladas, y otro solo con las paradas.

**Lo que necesitas (una vez):** Node.js (ya lo tienes) y ffmpeg. Si la herramienta avisa de que falta ffmpeg, abre PowerShell y ejecuta `winget install --id Gyan.FFmpeg -e`; después cierra y vuelve a abrir la herramienta.

**Cada semana:**
1. Registra el partido en la app (en diferido: pausa el cronómetro cuando pauses el vídeo) y, al finalizar, guarda la copia de seguridad en **iCloud Drive**.
2. Haz doble clic en **«Abrir herramienta de video.cmd»**. Se abre una página en el navegador; deja abierta la ventana negra mientras la usas.
3. **Vídeo:** propone el vídeo de partido más reciente de Descargas. **Partido:** propone la copia más reciente de Descargas o iCloud Drive (si iCloud no sincroniza en el PC, bájala a Descargas desde icloud.com o mandándotela por WhatsApp/correo, o elígela con «📂 Elegir otra copia…»); elige partido y portero.
4. **Pitidos:** lleva el vídeo al pitido inicial de cada parte y pulsa «Pitido 1.ª/2.ª parte = aquí». Se recuerdan para ese vídeo.
5. **Calcular clips:** revisa la lista; puedes quitar un clip, verlo o moverlo 2 segundos.
6. **Generar:** escribe la jornada y pulsa Generar. Se guardan en la carpeta del portero dentro de `VÍDEO ANÁLISIS 26-27`:
   - `Vídeo Análisis <Portero> vs <Rival> J<n>.mp4`
   - `PARADAS <Portero> vs <Rival> J<n>.mp4` (en `PARADAS <PORTERO>` si existe)

**Cómo corta:** la app apunta el minuto cuando eliges la acción, es decir, unos segundos después de la jugada, así que cada clip empieza antes: tiros y salidas 10 s antes y 4 después; centros 12/4; distribución 4/6; ABP defensiva 15/5; marcas 12/4. Las acciones seguidas se unen en un solo clip. Puedes cambiar los márgenes copiando `video/config.ejemplo.json` como `video/config.json`.

El vídeo original no se modifica y nada sale de tu PC.

## Notas sobre las métricas

- **% paradas** = paradas / tiros a puerta. A puerta = gol, blocaje, rechace o córner. «Fuera / poste» no cuenta como tiro a puerta.
- **Éxito en distribución** = completado o 2.ª jugada ganada. La **línea de destino** se calcula por tercios del campo: tercio propio = 1.ª línea, tercio medio = 2.ª, tercio rival = 3.ª.
- **Centros**: «intervención» es el % de centros en los que sale el portero; «éxito» se calcula solo sobre los centros en los que sale; «decisión correcta» usa tu valoración.
- Todos los porcentajes muestran el número de acciones, por ejemplo **67 % (4/6)**. Con muestras pequeñas, interprétalos con cautela.
- No se calcula xG ni goles evitados por modelo: requeriría un modelo entrenado. El campo «¿Gol evitable?» recoge tu criterio experto.

## Desarrollo

- Pruebas de lógica: `npm test`
- Pruebas en navegador (Playwright, tamaño iPad): `node e2e/setup.mjs`, `register-live.mjs`, `report.mjs`, `season.mjs` y `offline.mjs`
- Iconos: `node scripts/make-icons.mjs`
- Herramienta de vídeo: `npm run video`; prueba completa con vídeo sintético (ffmpeg + Playwright): `npm run e2e:video`

## 7. Wellness de Tally → Excel de monitorización

Lee las respuestas del formulario de wellness por la API de Tally y las escribe en la tabla `tblWellness` (hoja WELLNESS) a través del propio Excel, como si las teclearas: no toca fórmulas, formatos ni gráficos, y puedes seguir escribiendo filas a mano.

**Primera vez** (PowerShell, en la carpeta de la app; el Excel cerrado). Si la carpeta no es un repositorio git (sale «not a git repository»), conviértela una vez con
`git init -b main; git remote add origin https://github.com/jorgerodloz01/analisis-porteros.git; git fetch origin; git reset --hard origin/main; git branch -u origin/main`

```
git pull
node wellness\sincronizar.mjs --simular
```

Te pide la clave de la API (Tally → Settings → API keys) y la guarda solo en este PC (`%APPDATA%\porteros\tally.json`). `--simular` enseña qué filas añadiría sin guardar nada. Si está bien, repite sin `--simular`. Una sola vez: `node wellness\sincronizar.mjs --preparar-excel` (reintroduce las fórmulas TAKE del DASHBOARD y AGGREGATE de FUERZA, que el archivo traía mal grabadas, y añade a Lluis Tarrés a la lista de porteros de CONFIG).

**Día a día:** doble clic en **«Actualizar wellness.cmd»** con el Excel cerrado.

**Reglas:**
- Un wellness por portero y día: si alguien envía dos veces, vale el último (si no, el readiness sumaría los dos).
- Si el día ya tiene datos en el Excel, no se toca; si es un día preparado vacío, se rellena; si no existe, va a la primera fila libre.
- Solo escribe días desde el último que ya tiene datos en el Excel: la historia escrita a mano no se toca. `--todo` para incluir también días anteriores.
- Horas de sueño: el centro de la franja elegida (menos de 5 → 4,5; 5-6 → 5,5; 7-8 → 7,5; +8 → 8,5).
- Dolor: si la pregunta de Tally es de 1 a 10, se pasa a 1-5 (1-2→1, 3-4→2, 5-6→3, 7-8→4, 9-10→5) y queda anotado en Observaciones. Cuando la pregunta sea de 1 a 5, no se convierte.
- Molestias (zonas marcadas y texto) van a Observaciones. Valores fuera de escala: celda vacía y aviso.
- Apodos («Jona», «Uri») → nombre del Excel. Un nombre desconocido entra igual y sale un aviso.
- Sin API: `node wellness\sincronizar.mjs --csv RUTA_DEL_CSV` con el CSV descargado de Tally.

**RPE y carga (hoja CARGA Y READINESS):**
- Una vez: `node wellness\sincronizar.mjs --crear-formularios` crea en tu Tally dos formularios y te da sus enlaces: «RPE de la sesión» (porteros: nombre, RPE 0-10 con la escala CR-10 de Foster y comentario) y «Sesión del día» (tú: microciclo, tipo de sesión, minutos y, si no es hoy, la fecha).
- Los porteros responden el RPE unos 30 min después de entrenar; tú, la sesión del día. Cada sincronización junta los dos por fecha y escribe una fila por portero: nº de sesión (sigue la numeración del Excel), fecha, portero, microciclo, tipo, minutos, RPE y observaciones. sRPE, cargas y ACWR los calculan las fórmulas del Excel.
- Si falta tu «Sesión del día», la fila entra sin minutos ni MD y se completa en la siguiente sincronización cuando la mandes. Nunca sobrescribe una celda que ya tenga algo.

Opcional: `wellness/config.json` con `{ "libro": "...", "porteros": ["..."], "alias": { "apodo": "Nombre" }, "formId": "..." }`. Cada sincronización queda apuntada en `wellness/registro.txt`.

## 8. Excel de monitorización (rediseño 28/11/2026)

`monitorizacion/generar_excel.py ORIGEN.xlsx DESTINO.xlsx` genera el Excel limpio (PANEL, EQUIPO, WELLNESS, CARGA, CMJ, DROP JUMP, ABALAKOV, FUERZA, AJUSTES) con los datos del anterior. `monitorizacion/verificar.py` lo recalcula con LibreOffice y comprueba readiness, z, carga, monotonía, CMJ, Δ y SWC frente a los mismos cálculos en Python. Diseño y decisiones: `docs/superpowers/specs/2026-11-28-excel-monitorizacion-design.md`. El robot de Tally busca `tblWellness` y `tblCarga` en cualquier hoja.

## 9. Reel de tarea para Instagram (`reels/`)

De un clip de la cámara a un reel 1080×1920 con la marca, más `portada.png` y `texto-post.txt`, con el ffmpeg que ya usa la herramienta de vídeo.

1. Doble clic en **Nuevo reel.cmd**: crea `Videos\REELS\<fecha> <nombre>` con `tarea.txt` y lo abre.
2. Copia el clip a esa carpeta y rellena `tarea.txt`: título, objetivo, reglas, claves y los tramos (`inicio-fin`, encuadre `izquierda | centro | derecha | 45%`, `lento` opcional; el primero es el gancho).
3. Arrastra la carpeta encima de **Crear reel.cmd**.

Recorte vertical 9:16 del plano horizontal (con 4K queda a 1215×2160), panel oscuro con barra azul para títulos y tarjetas, textos dentro de la zona segura (marca a 292 px, tarjetas por encima de 1232 px) y portada con el título centrado en la franja 3:4 del perfil. Fuentes Inter incluidas (licencia OFL en `reels/fuentes`). Pruebas: `node --test tests/reels-tarea.test.js`.
