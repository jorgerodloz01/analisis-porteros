// Reel de tarea: lectura de tarea.txt y cálculos puros (sin ffmpeg ni disco).

const sinTildes = s => s.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase();

export function parseTiempo(s) {
  const txt = String(s).trim().replace(',', '.');
  if (!/^\d+(:\d+){0,2}(\.\d+)?$/.test(txt)) throw new Error(`No entiendo el tiempo «${s}». Escríbelo como 3:12 o 1:02:03.`);
  const partes = txt.split(':').map(Number);
  for (const p of partes.slice(1)) if (p >= 60) throw new Error(`En «${s}» los minutos y segundos van de 0 a 59.`);
  return partes.reduce((acc, p) => acc * 60 + p, 0);
}

export function parsePos(s) {
  const t = sinTildes(String(s).trim());
  if (t === 'izquierda') return 0;
  if (t === 'centro') return 0.5;
  if (t === 'derecha') return 1;
  const m = t.match(/^(\d+(?:[.,]\d+)?)\s*%$/);
  if (!m) throw new Error(`No entiendo el encuadre «${s}». Usa izquierda, centro, derecha o un porcentaje (45%).`);
  const v = Number(m[1].replace(',', '.'));
  if (v < 0 || v > 100) throw new Error(`El encuadre «${s}» tiene que estar entre 0 y 100 %.`);
  return v / 100;
}

const RANGO = /(\d[\d:.,]*)\s*-\s*(\d[\d:.,]*)/;

function parseTramo(valor, n, videoPorDefecto) {
  const m = valor.match(RANGO);
  if (!m) throw new Error(`Tramo ${n}: falta el inicio y el fin, por ejemplo «3:12-3:16».`);
  const archivo = valor.slice(0, m.index).trim() || videoPorDefecto;
  if (!archivo) throw new Error(`Tramo ${n}: no sé de qué vídeo es. Pon una línea «video:» o el archivo delante del tiempo.`);
  const ini = parseTiempo(m[1]), fin = parseTiempo(m[2]);
  if (fin <= ini) throw new Error(`Tramo ${n}: el fin (${m[2]}) tiene que ser después del inicio (${m[1]}).`);
  let pos = 0.5, lento = false;
  for (const tok of valor.slice(m.index + m[0].length).trim().split(/\s+/).filter(Boolean)) {
    if (sinTildes(tok) === 'lento') lento = true;
    else pos = parsePos(tok);
  }
  return { archivo, ini, fin, pos, lento };
}

export function parseTarea(texto) {
  const campos = {}, tramosTxt = [];
  for (const linea of texto.replace(/^\uFEFF/, '').split(/\r?\n/)) {
    const l = linea.trim();
    if (!l || l.startsWith('#')) continue;
    const i = l.indexOf(':');
    if (i < 0) continue;
    const clave = sinTildes(l.slice(0, i).trim()), valor = l.slice(i + 1).trim();
    if (clave === 'tramo') { if (valor) tramosTxt.push(valor); } else campos[clave] = valor;
  }
  if (!campos.titulo) throw new Error('Falta el título (línea «titulo:»).');
  if (!campos.objetivo) throw new Error('Falta el objetivo (línea «objetivo:»).');
  if (!tramosTxt.length) throw new Error('Falta al menos un tramo de vídeo (línea «tramo: 3:12-3:16»).');
  const tramos = tramosTxt.map((v, i) => parseTramo(v, i + 1, campos.video));
  const claves = [1, 2, 3, 4, 5].map(k => campos[`clave${k}`]).filter(Boolean);
  return {
    titulo: campos.titulo, subtitulo: campos.subtitulo || '', objetivo: campos.objetivo, reglas: campos.reglas || '',
    claves, organizacion: campos.organizacion || '', variantes: campos.variantes || '', microciclo: campos.microciclo || '',
    carga: campos.carga || '', hashtags: campos.hashtags || '', video: campos.video || '', tramos,
    sonido: sinTildes(campos.sonido || 'si') !== 'no', girar: sinTildes(campos.girar || ''),
  };
}

const MINIMO = id => (id.startsWith('clave') ? 2 : 2.6);
const HUECO = 0.15;

// Reparte los rótulos entre el final del gancho y el final del reel, con un mínimo por rótulo
// y el tiempo sobrante proporcional al número de palabras.
export function planTextos(total, gancho, items) {
  const desde0 = gancho + HUECO, hasta0 = total - 0.1;
  const disponible = hasta0 - desde0 - HUECO * (items.length - 1);
  const necesario = items.reduce((s, it) => s + MINIMO(it.id), 0);
  if (disponible < necesario) {
    throw new Error(`Faltan ${(necesario - disponible).toFixed(1)} s de vídeo para que se lean los rótulos: añade un tramo o quita algún texto.`);
  }
  const palabras = items.map(it => Math.max(1, it.texto.split(/\s+/).filter(Boolean).length));
  const totalPalabras = palabras.reduce((a, b) => a + b, 0);
  const extra = disponible - necesario;
  let t = desde0;
  return items.map((it, i) => {
    const dur = MINIMO(it.id) + extra * palabras[i] / totalPalabras;
    const tramo = { id: it.id, desde: t, hasta: t + dur };
    t += dur + HUECO;
    return tramo;
  });
}

export function envolver(texto, max, maxLineas = 3) {
  const lineas = [];
  for (const palabra of texto.split(/\s+/).filter(Boolean)) {
    const ultima = lineas.at(-1);
    if (ultima !== undefined && (ultima + ' ' + palabra).length <= max) lineas[lineas.length - 1] = ultima + ' ' + palabra;
    else lineas.push(palabra);
  }
  if (lineas.length > maxLineas) throw new Error(`Acorta este texto, no cabe en ${maxLineas} líneas: «${texto}»`);
  return lineas;
}

// Recorte vertical 9:16 de un fotograma horizontal; pos 0 = izquierda, 1 = derecha.
export function recorte(anchoFuente, altoFuente, pos) {
  const w = Math.min(anchoFuente, Math.round(altoFuente * 9 / 16));
  return { w, h: altoFuente, x: Math.floor((anchoFuente - w) * pos) };
}

export const HASHTAGS = '#entrenadordeporteros #porteros #goalkeepertraining #portero #goalkeeper';

export function textoPost(t) {
  const tags = t.hashtags || HASHTAGS;
  if ((tags.match(/#/g) || []).length > 5) throw new Error('Instagram admite como máximo 5 hashtags por publicación.');
  const lineas = [`${t.titulo}${t.subtitulo ? ` | ${t.subtitulo}` : ''}`, ''];
  if (t.objetivo) lineas.push(`Objetivo: ${t.objetivo}`);
  if (t.organizacion) lineas.push(`Organización: ${t.organizacion}`);
  if (t.reglas) lineas.push(`Reglas: ${t.reglas}`);
  if (t.claves.length) lineas.push(`Claves: ${t.claves.map((c, i) => `${i + 1}) ${c}`).join(' ')}`);
  if (t.variantes) lineas.push(`Variantes: ${t.variantes}`);
  const micro = [t.microciclo, t.carga].filter(Boolean).join(' · ');
  if (micro) lineas.push(`Microciclo: ${micro}`);
  lineas.push('', tags);
  return lineas.join('\n') + '\n';
}
