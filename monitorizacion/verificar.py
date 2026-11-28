"""Verifica el Excel generado: lo recalcula con LibreOffice y compara PANEL/CALC/EQUIPO con los mismos cálculos en Python.

Uso:  python3 monitorizacion/verificar.py ORIGEN.xlsx GENERADO.xlsx AAAA-MM-DD
(GENERADO tiene que haberse creado con --fecha-panel AAAA-MM-DD)
"""
import datetime as dt
import math
import os
import statistics as st
import subprocess
import sys
import tempfile

import openpyxl

sys.path.insert(0, os.path.dirname(__file__))
from generar_excel import leer_origen  # noqa: E402

PERFIL = '/tmp/lo-recalc-perfil'
XCU = """<?xml version="1.0" encoding="UTF-8"?>
<oor:items xmlns:oor="http://openoffice.org/2001/registry" xmlns:xs="http://www.w3.org/2001/XMLSchema" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
<item oor:path="/org.openoffice.Office.Calc/Formula/Load"><prop oor:name="OOXMLRecalcMode" oor:op="fuse"><value>0</value></prop></item>
</oor:items>"""


def recalcular(ruta):
    os.makedirs(PERFIL + '/user', exist_ok=True)
    with open(PERFIL + '/user/registrymodifications.xcu', 'w') as f:
        f.write(XCU)
    out = tempfile.mkdtemp()
    subprocess.run(['soffice', f'-env:UserInstallation=file://{PERFIL}', '--headless', '--convert-to',
                    'xlsx:Calc MS Excel 2007 XML', '--outdir', out, ruta], check=True, capture_output=True)
    return os.path.join(out, os.path.basename(ruta))


def d(v):
    return v.date() if isinstance(v, dt.datetime) else v


def ruido(datos, col):
    """DE intra-día agrupada de todos los porteros (intentos del mismo portero el mismo día)."""
    grupos = {}
    for f in datos['cmj']:
        if isinstance(f[col], (int, float)) and f[col] > 0:
            grupos.setdefault((f[1], d(f[0])), []).append(f[col])
    gl = sum(len(v) - 1 for v in grupos.values())
    num = sum(sum((x - st.mean(v)) ** 2 for x in v) for v in grupos.values())
    return math.sqrt(num / gl) if gl >= 3 else None


def esperado(datos, portero, fecha, nbase=3, swc_f=0.2, dias=28, validez=14, item_rojo=4, horas_min=6):
    W = [(d(f[0]), f[1], f) for f in datos['wellness']]
    punt = lambda f: sum(f[i] for i in (2, 4, 5, 6, 7, 8)) if all(isinstance(f[i], (int, float)) for i in (2, 4, 5, 6, 7, 8)) else None
    rd = lambda f: (30 - punt(f)) / 24
    mios = [(fe, f) for fe, p, f in W if p == portero and punt(f) is not None and fe <= fecha]
    r = {}
    if mios:
        fw = max(fe for fe, _ in mios)
        r['fecha_w'] = fw
        r['readiness'] = st.mean(rd(f) for fe, f in mios if fe == fw)
        ref = [rd(f) for fe, f in mios if fw - dt.timedelta(days=dias) <= fe < fw]
        r['n_ref'] = len(ref)
        if len(ref) >= 5 and st.stdev(ref) > 0:
            r['z'] = (r['readiness'] - st.mean(ref)) / st.stdev(ref)
        nombres = [(2, 'Sueño'), (4, 'Fatiga física'), (5, 'Fatiga mental'), (6, 'Estrés'), (7, 'Dolor muscular'), (8, 'Tiesura')]
        textos = []
        for fe, f in mios:
            if fe != fw:
                continue
            t = [f'{et} {f[i]}' for i, et in nombres if f[i] >= item_rojo]
            if isinstance(f[3], (int, float)) and f[3] < horas_min:
                t.append(f'{f[3]:.1f}'.replace('.', ',') + ' h de sueño')
            if t:
                textos.append(', '.join(t))
        r['item'] = textos[-1] if textos else None
        r['molestia'] = any(f[9] not in (None, '') for fe, p, f in W if p == portero and fecha - dt.timedelta(days=6) <= fe <= fecha)
    carga = [(d(f[1]), f[2], f[5] * f[6]) for f in datos['carga'] if isinstance(f[5], (int, float)) and isinstance(f[6], (int, float))]
    r['carga7'] = sum(s for fe, p, s in carga if p == portero and fecha - dt.timedelta(days=6) <= fe <= fecha)
    r['carga7prev'] = sum(s for fe, p, s in carga if p == portero and fecha - dt.timedelta(days=13) <= fe <= fecha - dt.timedelta(days=7))
    diarias = [sum(s for fe, p, s in carga if p == portero and fe == fecha - dt.timedelta(days=k)) for k in range(7)]
    if r['carga7'] and st.stdev(diarias) > 0:
        r['monotonia'] = st.mean(diarias) / st.stdev(diarias)
    cmj = [(d(f[0]), f[3]) for f in datos['cmj'] if f[1] == portero and isinstance(f[3], (int, float)) and f[3] > 0]
    hasta = [x for x in cmj if x[0] <= fecha]
    r['ruido'] = ruido(datos, 3)
    if hasta:
        fu = max(fe for fe, _ in hasta)
        r['fecha_cmj'] = fu
        r['cmj'] = st.mean(v for fe, v in hasta if fe == fu)
        r['cmj_vigente'] = (fecha - fu).days <= validez
        dias_test = sorted({fe for fe, _ in cmj})
        if len(dias_test) >= nbase + 1:
            base = st.mean(v for fe, v in cmj if fe <= dias_test[nbase - 1])
            r['cmj_delta'] = r['cmj'] - base
            r['cmj_umbral'] = max(swc_f * st.stdev(v for _, v in cmj), r['ruido'] or 0)
    if 'readiness' not in r:
        r['estado'] = 'SIN DATOS'
    elif r.get('z') is not None and r['z'] <= -1:
        r['estado'] = 'ALERTA'
    else:
        cae = r.get('cmj_vigente') and 'cmj_delta' in r and r['cmj_delta'] < -r['cmj_umbral']
        r['estado'] = 'VIGILAR' if ((r.get('z') is not None and r['z'] <= -0.5) or cae or r.get('item') or r.get('molestia')) else 'OK'
    return r


def cerca(a, b, tol=1e-6):
    return isinstance(a, (int, float)) and isinstance(b, (int, float)) and abs(a - b) <= tol * max(1, abs(b))


def main(origen, generado, fecha_txt):
    fecha = dt.date.fromisoformat(fecha_txt)
    datos = leer_origen(origen)
    wb = openpyxl.load_workbook(recalcular(generado), data_only=True)
    fallos = []
    # 1) sin errores en las hojas de cálculo (salvo #N/A de las series de los gráficos)
    for hoja in ('PANEL', 'EQUIPO', 'CALC'):
        for fila in wb[hoja].iter_rows():
            for c in fila:
                if isinstance(c.value, str) and c.value.startswith('#') and not (hoja == 'CALC' and c.value == '#N/A'):
                    fallos.append(f'{hoja}!{c.coordinate} = {c.value}')
    calc = wb['CALC']
    v = lambda fila: calc.cell(fila, 2).value
    portero = wb['PANEL']['C4'].value
    e = esperado(datos, portero, fecha)
    comprobaciones = [('readiness', v(2)), ('z', v(6)), ('carga7', v(10)), ('carga7prev', v(11)), ('monotonia', v(12)),
                      ('cmj', v(17)), ('cmj_delta', v(22)), ('cmj_umbral', v(21)), ('ruido', v(40)), ('item', (v(39) or None) and str(v(39)).replace('.', ','))]
    for clave, obtenido in comprobaciones:
        if clave == 'item':
            if (e.get('item') or None) != obtenido:
                fallos.append(f'PANEL {portero} ítem: Excel {obtenido!r} vs Python {e.get("item")!r}')
            continue
        if clave in e and e[clave] is not None and not cerca(obtenido, e[clave]):
            fallos.append(f'PANEL {portero} {clave}: Excel {obtenido!r} vs Python {e[clave]!r}')
        if (clave not in e or e[clave] is None) and obtenido not in ('', None, 0):
            fallos.append(f'PANEL {portero} {clave}: Excel {obtenido!r} y Python no tiene dato')
    # gráfico del CMJ: un punto por día, sin repetir
    dias = [calc.cell(f, 14).value for f in range(2, 27) if isinstance(calc.cell(f, 14).value, (int, float, dt.datetime))]
    if len(dias) != len(set(dias)):
        fallos.append(f'CALC: días repetidos en el gráfico del CMJ {dias}')
    eq = wb['EQUIPO']
    activos = [p for p, a in zip(datos['listas']['porteros'], [datos['listas'].get('activos', {}).get(p) for p in datos['listas']['porteros']])
               if a != 'No']
    vistos = [eq.cell(r, 2).value for r in range(6, 12) if eq.cell(r, 2).value]
    if vistos != activos[:6]:
        fallos.append(f'EQUIPO porteros {vistos} vs activos {activos}')
    for r in range(6, 12):
        p = eq.cell(r, 2).value
        if not p:
            continue
        e = esperado(datos, p, fecha)
        for clave, c in [('readiness', 4), ('z', 5), ('carga7', 9), ('cmj', 11), ('cmj_delta', 12), ('cmj_umbral', 15)]:
            obtenido = eq.cell(r, c).value
            if clave in e and not cerca(obtenido, e[clave]):
                fallos.append(f'EQUIPO {p} {clave}: Excel {obtenido!r} vs Python {e[clave]!r}')
        item = eq.cell(r, 6).value
        item = item.replace('.', ',') if isinstance(item, str) else item
        if (e.get('item') or '—') != item and not (item in ('', None) and 'readiness' not in e):
            fallos.append(f'EQUIPO {p} ítem: Excel {item!r} vs Python {e.get("item")!r}')
        if eq.cell(r, 14).value != e['estado']:
            fallos.append(f'EQUIPO {p} estado: Excel {eq.cell(r, 14).value!r} vs Python {e["estado"]!r}')
        print(f"EQUIPO {p}: readiness {eq.cell(r, 4).value!r} z {eq.cell(r, 5).value!r} ítem {item!r} carga7 {eq.cell(r, 9).value!r} "
              f"CMJ {eq.cell(r, 11).value!r} ({eq.cell(r, 10).value!r}) Δ {eq.cell(r, 12).value!r} umbral {eq.cell(r, 15).value!r} "
              f"estado {eq.cell(r, 14).value!r}")
    print('PANEL', portero, {k: v for k, v in comprobaciones})
    print('Ruido CMJ altura', v(40), 'RSI', v(41), 'comparaciones', v(42), v(43))
    for f in fallos:
        print('FALLO', f)
    print('OK' if not fallos else f'{len(fallos)} fallos')
    return 1 if fallos else 0


if __name__ == '__main__':
    sys.exit(main(*sys.argv[1:4]))
