// Reel de tarea: de un clip horizontal (o vertical) a un reel 1080×1920 con tu marca, la portada y el texto del post.
// Uso:  node reels/reel-tarea.mjs "<carpeta con tarea.txt>"     (o arrastra la carpeta encima de «Crear reel.cmd»)
import { readFile, writeFile, copyFile, mkdtemp, rm, stat } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join, resolve, dirname, isAbsolute, basename } from 'node:path';
import { fileURLToPath } from 'node:url';
import { run, probe } from '../video/render.js';
import { parseTarea, planTextos, envolver, recorte, textoPost } from './tarea.js';

const AQUI = dirname(fileURLToPath(import.meta.url));
const W = 1080, H = 1920, FPS = 30;
const NEGRO = '0x0A0F1C', AZUL = '0x2F6BFF', AZUL_CLARO = '0x9DB8FF', GRIS_CLARO = '0xD6DEEE';
const X0 = 72, MARCA_Y = 292, TITULO_Y = 372, TARJETA_W = 860, TARJETA_FONDO = 1232;
const n3 = x => Number(x).toFixed(3);

const ENCODE = ['-c:v', 'libx264', '-preset', 'veryfast', '-crf', '18', '-profile:v', 'high', '-pix_fmt', 'yuv420p', '-r', String(FPS),
  '-c:a', 'aac', '-ar', '48000', '-ac', '2', '-b:a', '160k', '-movflags', '+faststart'];

// ── Gráficos (PNG con transparencia hechos con ffmpeg) ─────────────────────────────
let nTxt = 0;
async function txt(dir, contenido) {
  const nombre = `t${String(nTxt++).padStart(3, '0')}.txt`;
  await writeFile(join(dir, nombre), contenido, 'utf8');
  return nombre;
}
const draw = (archivo, fuente, size, color, x, y, sombra = false) =>
  `drawtext=fontfile=${fuente}:textfile=${archivo}:fontsize=${size}:fontcolor=${color}:x=${x}:y=${y}` +
  (sombra ? ':shadowcolor=black@0.7:shadowx=2:shadowy=2' : '');

// Rectángulos sólidos o semitransparentes pintados con geq (drawbox no escribe la transparencia en RGBA). El último de la lista queda encima.
const hex = c => [1, 3, 5].map(i => parseInt(c.slice(2).padStart(6, '0').slice(i - 1, i + 1), 16));
function pintar(rects) {
  if (!rects.length) return [];
  const dentro = r => `between(X\\,${r.x}\\,${r.x + r.w - 1})*between(Y\\,${r.y}\\,${r.y + r.h - 1})`;
  const canal = k => rects.reduce((resto, r) => `if(${dentro(r)}\\,${k < 3 ? hex(r.color)[k] : Math.round(255 * (r.a ?? 1))}\\,${resto})`, '0');
  return [`geq=r='${canal(0)}':g='${canal(1)}':b='${canal(2)}':a='${canal(3)}'`];
}

async function png(ffmpeg, dir, nombre, w, h, filtros, rects = []) {
  await run(ffmpeg, ['-y', '-hide_banner', '-loglevel', 'error', '-f', 'lavfi', '-i', `color=c=black@0:s=${w}x${h},format=rgba`,
    '-frames:v', '1', '-vf', ['format=rgba', ...pintar(rects), ...filtros].join(','), nombre], dir);
  return nombre;
}

async function graficos(ffmpeg, dir, t, plan) {
  const g = {};
  g.degradado = await png(ffmpeg, dir, 'degradado.png', W, 760, [`geq=r=0:g=0:b=0:a='255*0.72*pow(1-Y/H\\,1.5)'`]);

  g.marca = await png(ffmpeg, dir, 'marca.png', 760, 48, [draw(await txt(dir, 'JR  ·  GOALKEEPER PERFORMANCE'), 'f_bold.otf', 28, 'white', 34, 10, true)],
    [{ x: 0, y: 14, w: 18, h: 18, color: AZUL }]);

  // Título grande del gancho: panel oscuro con la barra azul, como las tarjetas
  const lineas = envolver(t.titulo.toUpperCase(), 14, 3);
  const sub = t.subtitulo ? envolver(t.subtitulo, 30, 1) : [];
  const fT = [];
  for (const [i, l] of lineas.entries()) fT.push(draw(await txt(dir, l), 'f_black.otf', 84, 'white', 44, 34 + i * 94));
  let altoT = 34 + lineas.length * 94;
  if (sub.length) { fT.push(draw(await txt(dir, sub[0]), 'f_semi.otf', 40, AZUL_CLARO, 44, altoT + 8)); altoT += 8 + 50; }
  altoT += 26;
  g.titulo = await png(ffmpeg, dir, 'titulo.png', TARJETA_W, altoT, fT,
    [{ x: 0, y: 0, w: TARJETA_W, h: altoT, color: NEGRO, a: 0.84 }, { x: 0, y: 0, w: 12, h: altoT, color: AZUL }]);

  // Título compacto (resto del reel)
  const comp = envolver(t.titulo.toUpperCase(), 26, 2);
  const fC = [];
  for (const [i, l] of comp.entries()) fC.push(draw(await txt(dir, l), 'f_black.otf', 44, 'white', 34, 14 + i * 52));
  const altoC = comp.length * 52 + 24;
  g.compacto = await png(ffmpeg, dir, 'compacto.png', TARJETA_W, altoC, fC,
    [{ x: 0, y: 0, w: TARJETA_W, h: altoC, color: NEGRO, a: 0.78 }, { x: 0, y: 0, w: 8, h: altoC, color: AZUL }]);

  // Tarjetas
  g.tarjetas = [];
  for (const p of plan) {
    const etiqueta = p.id === 'objetivo' ? 'OBJETIVO' : p.id === 'reglas' ? 'REGLAS' : `CLAVE ${p.id.slice(5)}`;
    const cuerpo = envolver(p.texto, 30, p.id.startsWith('clave') ? 2 : 3);
    const alto = 34 + 28 + 20 + cuerpo.length * 58 + 26;
    const f = [draw(await txt(dir, etiqueta), 'f_bold.otf', 28, AZUL_CLARO, 44, 34)];
    for (const [i, l] of cuerpo.entries()) f.push(draw(await txt(dir, l), 'f_semi.otf', 44, 'white', 44, 34 + 28 + 20 + i * 58));
    const rects = [{ x: 0, y: 0, w: TARJETA_W, h: alto, color: NEGRO, a: 0.86 }, { x: 0, y: 0, w: 10, h: alto, color: AZUL }];
    g.tarjetas.push({ ...p, png: await png(ffmpeg, dir, `tarjeta_${p.id}.png`, TARJETA_W, alto, f, rects), alto });
  }
  return g;
}

async function portadaTexto(ffmpeg, dir, t) {
  const lineas = envolver(t.titulo.toUpperCase(), 14, 3);
  const centro = '(w-text_w)/2';
  const f = [draw(await txt(dir, 'JR  ·  GOALKEEPER PERFORMANCE'), 'f_bold.otf', 28, 'white', centro, 318)];
  const y0 = 960 - Math.round((lineas.length * 118) / 2) - 40;
  for (const [i, l] of lineas.entries()) f.push(draw(await txt(dir, l), 'f_black.otf', 108, 'white', centro, y0 + i * 118));
  const yBarra = y0 + lineas.length * 118 + 14;
  if (t.subtitulo) f.push(draw(await txt(dir, envolver(t.subtitulo, 34, 1)[0]), 'f_semi.otf', 44, GRIS_CLARO, centro, yBarra + 44));
  f.push(draw(await txt(dir, '@jorgerodriguez_edp'), 'f_semi.otf', 34, GRIS_CLARO, centro, 1590));
  return png(ffmpeg, dir, 'portada_texto.png', W, H, f, [{ x: (W - 160) / 2, y: yBarra, w: 160, h: 12, color: AZUL }]);
}

// ── Vídeo base: tramos recortados a 9:16, cámara lenta opcional ──────────────────────
const girar = s => (s === 'derecha' ? 'transpose=1,' : s === 'izquierda' ? 'transpose=2,' : '');

function filtroTramo(k, tr, info, giro) {
  const ancho = giro ? info.height : info.width, alto = giro ? info.width : info.height;
  const c = recorte(ancho, alto, tr.pos);
  const lento = tr.lento ? ',setpts=2*PTS' : '';
  return `[${k}:v]${girar(giro)}crop=${c.w}:${c.h}:${c.x}:0,scale=${W}:${H}:flags=lanczos,setsar=1,setpts=PTS-STARTPTS${lento},fps=${FPS},format=yuv420p[v${k}]`;
}

async function main(argv) {
  const objetivo = argv[2];
  if (!objetivo) throw new Error('Arrastra la carpeta del reel encima de «Crear reel.cmd» (o pasa la carpeta como argumento).');
  let carpeta = resolve(objetivo);
  if ((await stat(carpeta)).isFile()) carpeta = dirname(carpeta);
  const tareaTxt = join(carpeta, 'tarea.txt');
  const t = parseTarea(await readFile(tareaTxt, 'utf8').catch(() => { throw new Error(`No encuentro tarea.txt en ${carpeta}. Copia la plantilla de reels\\plantilla.`); }));
  const giro = t.girar;
  const cfg = await readFile(join(AQUI, '..', 'video', 'config.json'), 'utf8').then(JSON.parse, () => ({}));
  const ffmpeg = cfg.ffmpeg ?? 'ffmpeg', ffprobe = cfg.ffprobe ?? 'ffprobe';

  // Vídeos: rutas relativas a la carpeta del reel; duración y tamaño
  const infos = new Map();
  for (const tr of t.tramos) {
    tr.ruta = isAbsolute(tr.archivo) ? tr.archivo : join(carpeta, tr.archivo);
    if (!infos.has(tr.ruta)) {
      await stat(tr.ruta).catch(() => { throw new Error(`No encuentro el vídeo ${tr.ruta}`); });
      infos.set(tr.ruta, await probe(tr.ruta, ffprobe));
    }
    const info = infos.get(tr.ruta);
    if (tr.fin > info.duration + 0.05) throw new Error(`El tramo ${n3(tr.ini)}-${n3(tr.fin)} s se sale del vídeo ${basename(tr.ruta)} (dura ${info.duration.toFixed(1)} s).`);
    tr.dur = tr.fin - tr.ini;
    tr.durFinal = tr.lento ? tr.dur * 2 : tr.dur;
  }
  const total = t.tramos.reduce((s, tr) => s + tr.durFinal, 0);
  const gancho = t.tramos[0].durFinal;
  const avisos = [];
  if (gancho < 1.5) avisos.push(`El primer tramo (el gancho) dura ${gancho.toFixed(1)} s: con menos de 1,5 s apenas se lee el título.`);
  if (total > 90) avisos.push(`El reel dura ${total.toFixed(0)} s: para tareas, 20-45 s funcionan mejor.`);
  for (const [ruta, info] of infos) {
    const alto = giro ? info.width : info.height;
    if (alto < H) avisos.push(`${basename(ruta)} es de ${alto}p: el recorte vertical se amplía y se verá algo menos nítido. Graba en 4K.`);
  }

  const items = [{ id: 'objetivo', texto: t.objetivo }, ...(t.reglas ? [{ id: 'reglas', texto: t.reglas }] : []),
    ...t.claves.map((c, i) => ({ id: `clave${i + 1}`, texto: c }))];
  const plan = planTextos(total, gancho, items).map((p, i) => ({ ...p, texto: items[i].texto }));

  const dir = await mkdtemp(join(tmpdir(), 'reel-tarea-'));
  try {
    await copyFile(join(AQUI, 'fuentes', 'InterDisplay-Black.otf'), join(dir, 'f_black.otf'));
    await copyFile(join(AQUI, 'fuentes', 'Inter-SemiBold.otf'), join(dir, 'f_semi.otf'));
    await copyFile(join(AQUI, 'fuentes', 'Inter-Bold.otf'), join(dir, 'f_bold.otf'));
    console.log('Preparando rótulos…');
    const g = await graficos(ffmpeg, dir, t, plan);

    // Entradas: un -ss/-t por tramo y los PNG en bucle
    const args = ['-y', '-hide_banner', '-loglevel', 'error'];
    t.tramos.forEach(tr => args.push('-ss', n3(tr.ini), '-t', n3(tr.dur), '-i', tr.ruta));
    const imgs = [g.degradado, g.marca, g.titulo, g.compacto, ...g.tarjetas.map(x => x.png)];
    imgs.forEach(p => args.push('-loop', '1', '-framerate', String(FPS), '-t', n3(total), '-i', p));
    const nT = t.tramos.length, idx = i => nT + i;

    const f = [];
    t.tramos.forEach((tr, k) => {
      f.push(filtroTramo(k, tr, infos.get(tr.ruta), giro));
      const conAudio = t.sonido && infos.get(tr.ruta).hasAudio && !tr.lento;
      f.push(conAudio
        ? `[${k}:a]asetpts=PTS-STARTPTS,aresample=48000,aformat=channel_layouts=stereo,atrim=0:${n3(tr.dur)}[a${k}]`
        : `aevalsrc=0|0:s=48000:d=${n3(tr.durFinal)},aformat=channel_layouts=stereo[a${k}]`);
    });
    f.push(`${t.tramos.map((_, k) => `[v${k}][a${k}]`).join('')}concat=n=${nT}:v=1:a=1[base][aud]`);

    const fade = (a, b) => `format=rgba,fade=t=in:st=${n3(a)}:d=0.3:alpha=1,fade=t=out:st=${n3(Math.max(a, b - 0.3))}:d=0.3:alpha=1`;
    f.push(`[${idx(0)}:v]format=rgba[deg]`, `[base][deg]overlay=0:0[b0]`);
    f.push(`[${idx(1)}:v]format=rgba[mar]`, `[b0][mar]overlay=${X0}:${MARCA_Y}[b1]`);
    f.push(`[${idx(2)}:v]${fade(0, gancho - 0.05)}[tit]`,
      `[b1][tit]overlay=x='${X0}-40*max(0\\,1-t/0.35)':y=${TITULO_Y}:enable='between(t,0,${n3(gancho)})'[b2]`);
    f.push(`[${idx(3)}:v]${fade(gancho, total)}[com]`, `[b2][com]overlay=${X0}:${TITULO_Y}:enable='between(t,${n3(gancho)},${n3(total)})'[b3]`);
    let ultimo = 'b3';
    g.tarjetas.forEach((c, i) => {
      const sig = `c${i}`;
      f.push(`[${idx(4 + i)}:v]${fade(c.desde, c.hasta)}[tj${i}]`,
        `[${ultimo}][tj${i}]overlay=x='${X0}-36*max(0\\,1-(t-${n3(c.desde)})/0.35)':y=${TARJETA_FONDO - c.alto}:enable='between(t,${n3(c.desde)},${n3(c.hasta)})'[${sig}]`);
      ultimo = sig;
    });
    f.push(`[${ultimo}]format=yuv420p[vout]`, `[aud]${t.sonido ? 'loudnorm=I=-16:TP=-1.5:LRA=11,' : ''}aresample=48000[aout]`);

    const salida = join(carpeta, 'reel.mp4');
    console.log(`Montando el reel (${total.toFixed(1)} s, ${nT} tramos)…`);
    await run(ffmpeg, [...args, '-filter_complex', f.join(';'), '-map', '[vout]', '-map', '[aout]', '-t', n3(total), ...ENCODE, salida], dir);

    // Portada: fotograma del centro del gancho, oscurecido, con el título centrado en la franja 3:4
    const p0 = t.tramos[0];
    const pt = await portadaTexto(ffmpeg, dir, t);
    await run(ffmpeg, ['-y', '-hide_banner', '-loglevel', 'error', '-ss', n3(p0.ini + p0.dur / 2), '-i', p0.ruta, '-i', pt,
      '-filter_complex', `[0:v]${filtroTramo(0, { ...p0, lento: false }, infos.get(p0.ruta), giro).replace(/^\[0:v\]/, '').replace(/\[v0\]$/, '')},drawbox=x=0:y=0:w=iw:h=ih:color=black@0.5:t=fill[f];[f][1:v]overlay=0:0`,
      '-frames:v', '1', join(carpeta, 'portada.png')], dir);

    await writeFile(join(carpeta, 'texto-post.txt'), textoPost(t), 'utf8');
    console.log(`\nListo en ${carpeta}:\n  reel.mp4 (${total.toFixed(1)} s)\n  portada.png\n  texto-post.txt`);
    for (const a of avisos) console.log(`  ⚠ ${a}`);
  } finally {
    await rm(dir, { recursive: true, force: true });
  }
}

main(process.argv).catch(e => { console.error(`\nNo se pudo crear el reel: ${e.message}`); process.exit(1); });
