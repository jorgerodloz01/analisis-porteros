import { test } from 'node:test';
import assert from 'node:assert/strict';
import { parseTiempo, parsePos, parseTarea, planTextos, envolver, recorte, textoPost } from '../reels/tarea.js';

test('parseTiempo acepta m:ss, h:mm:ss, segundos y decimales', () => {
  assert.equal(parseTiempo('3:12'), 192);
  assert.equal(parseTiempo('1:02:03'), 3723);
  assert.equal(parseTiempo('45'), 45);
  assert.equal(parseTiempo('0:07,5'), 7.5);
  assert.throws(() => parseTiempo('3:75'), /segundos/);
  assert.throws(() => parseTiempo('abc'), /tiempo/);
});

test('parsePos traduce izquierda, centro, derecha y porcentajes', () => {
  assert.equal(parsePos('izquierda'), 0);
  assert.equal(parsePos('centro'), 0.5);
  assert.equal(parsePos('DERECHA'), 1);
  assert.equal(parsePos('45%'), 0.45);
  assert.throws(() => parsePos('140%'), /0 y 100/);
});

const EJEMPLO = `# comentario
titulo: Blocaje + 2.ª acción
subtitulo: 2 porteros + entrenador
objetivo: Blocar y recuperar posición para un segundo remate.
reglas: Si rechaza, el segundo balón entra a 2 toques.
clave1: Apoyos activos antes del golpeo
clave2: Manos por delante del cuerpo
clave3:
organizacion: Tiro desde 11 m; segundo balón desde el lateral.
microciclo: MD-3
carga: 3×6 rep · 1:3
video: GX010012.MP4
tramo: 3:12-3:16 centro lento
tramo: 1:05-1:11 izquierda
tramo: otra toma.mp4 0:10-0:15 60%
`;

test('parseTarea lee campos, claves no vacías y tramos con archivo opcional', () => {
  const t = parseTarea(EJEMPLO);
  assert.equal(t.titulo, 'Blocaje + 2.ª acción');
  assert.deepEqual(t.claves, ['Apoyos activos antes del golpeo', 'Manos por delante del cuerpo']);
  assert.equal(t.tramos.length, 3);
  assert.deepEqual(t.tramos[0], { archivo: 'GX010012.MP4', ini: 192, fin: 196, pos: 0.5, lento: true });
  assert.deepEqual(t.tramos[1], { archivo: 'GX010012.MP4', ini: 65, fin: 71, pos: 0, lento: false });
  assert.deepEqual(t.tramos[2], { archivo: 'otra toma.mp4', ini: 10, fin: 15, pos: 0.6, lento: false });
});

test('parseTarea exige título, objetivo y al menos un tramo, y explica qué falta', () => {
  assert.throws(() => parseTarea('objetivo: x\ntramo: 0:01-0:03'), /título/);
  assert.throws(() => parseTarea('titulo: x\ntramo: 0:01-0:03'), /objetivo/);
  assert.throws(() => parseTarea('titulo: x\nobjetivo: y'), /tramo/);
  assert.throws(() => parseTarea('titulo: x\nobjetivo: y\nvideo: a.mp4\ntramo: 0:05-0:03'), /fin.*después/);
  assert.throws(() => parseTarea('titulo: x\nobjetivo: y\ntramo: 0:01-0:03'), /vídeo/);
});

test('planTextos reparte los rótulos tras el gancho, sin solaparse y con mínimos', () => {
  const items = [{ id: 'objetivo', texto: 'Blocar y recuperar posición' }, { id: 'reglas', texto: 'Dos toques' },
    { id: 'clave1', texto: 'Apoyos activos' }, { id: 'clave2', texto: 'Manos delante' }];
  const p = planTextos(24, 3, items);
  assert.equal(p.length, 4);
  assert.ok(p[0].desde >= 3);
  for (let i = 1; i < p.length; i++) assert.ok(p[i].desde >= p[i - 1].hasta);
  assert.ok(p.at(-1).hasta <= 24);
  assert.ok(p.every(x => x.hasta - x.desde >= (x.id.startsWith('clave') ? 2 : 2.6) - 1e-9));
});

test('planTextos avisa cuando no hay vídeo suficiente para los rótulos', () => {
  const items = [{ id: 'objetivo', texto: 'a' }, { id: 'reglas', texto: 'b' }, { id: 'clave1', texto: 'c' }];
  assert.throws(() => planTextos(6, 3, items), /Faltan .* s de vídeo/);
});

test('envolver corta por palabras y respeta el máximo de líneas', () => {
  assert.deepEqual(envolver('Manos por delante del cuerpo', 14), ['Manos por', 'delante del', 'cuerpo']);
  assert.throws(() => envolver('una frase demasiado larga para caber en dos líneas de este ancho', 12, 2), /Acorta/);
});

test('recorte vertical 9:16 dentro del fotograma según la posición', () => {
  assert.deepEqual(recorte(3840, 2160, 0.5), { w: 1215, h: 2160, x: 1312 });
  assert.deepEqual(recorte(3840, 2160, 0), { w: 1215, h: 2160, x: 0 });
  assert.deepEqual(recorte(3840, 2160, 1), { w: 1215, h: 2160, x: 2625 });
  assert.equal(recorte(1920, 1080, 0.5).w % 2, 0);
});

test('textoPost arma la descripción con máximo 5 hashtags', () => {
  const t = parseTarea(EJEMPLO);
  const txt = textoPost(t);
  assert.match(txt, /^Blocaje \+ 2\.ª acción \| 2 porteros \+ entrenador/);
  assert.match(txt, /Objetivo: Blocar/);
  assert.match(txt, /Claves: 1\) Apoyos activos antes del golpeo 2\) Manos por delante del cuerpo/);
  assert.match(txt, /Microciclo: MD-3 · 3×6 rep · 1:3/);
  assert.equal((txt.match(/#/g) || []).length, 5);
  assert.throws(() => textoPost({ ...t, hashtags: '#a #b #c #d #e #f' }), /5 hashtags/);
});

test('parseTarea ignora la marca BOM que añaden algunos editores', () => {
  const t = parseTarea('﻿titulo: X\nobjetivo: Y\nvideo: a.mp4\ntramo: 0:01-0:03');
  assert.equal(t.titulo, 'X');
});
