"""Añade al Excel de monitorización lo que falte de una exportación AMS de My Jump Lab (carpeta o .zip).

Uso:  python3 monitorizacion/importar_myjump.py EXPORTACION ORIGEN.xlsx DESTINO.xlsx [--porteros "Nombre 1|Nombre 2"]

- Solo añade: un salto que ya está (mismo día, portero y altura, contando repeticiones) no se duplica.
- CMJ → CMJ · CMJFree → ABALAKOV · DJ → DROP JUMP · SJ → SQUAT JUMP · CMJ a una pierna → UNIPODAL ·
  perfil F-V → PERFIL F-V · My ROM → MOVILIDAD · test carga-velocidad (Vitruve u otro) → FUERZA (una fila por carga).
- El microciclo de cada fila nueva sale de lo ya apuntado ese día en CARGA o CMJ.
- Volver a ejecutarlo con la misma exportación no añade nada (record_id y altura se repiten).
"""
import collections
import csv
import datetime as dt
import io
import math
import os
import sys
import zipfile

sys.path.insert(0, os.path.dirname(__file__))
from generar_excel import construir, leer_origen  # noqa: E402

PORTEROS = ['Jonatan Morilla', 'Oriol Dalmau']
EJERCICIOS = {'Squat': 'Sentadilla', 'Bench-press': 'Press banca'}
ROM = {'Shoulder internal rotation': 'Rotación interna de hombro', 'Shoulder external rotation': 'Rotación externa de hombro',
       'Shoulder flexion': 'Flexión de hombro', 'Hip internal rotation': 'Rotación interna de cadera',
       'Hip external rotation': 'Rotación externa de cadera', 'Dorsiflexion': 'Dorsiflexión de tobillo'}
DEFICIT = {'force_deficit': 'Déficit de fuerza', 'velocity_deficit': 'Déficit de velocidad', 'well_balanced': 'Equilibrado'}
OBS = 'Importado de My Jump Lab'


def leer_csvs(origen):
    """Devuelve {nombre.csv: [filas dict]} desde una carpeta o un .zip."""
    out = {}
    if zipfile.is_zipfile(origen):
        with zipfile.ZipFile(origen) as z:
            for n in z.namelist():
                if n.endswith('.csv'):
                    out[os.path.basename(n)] = list(csv.DictReader(io.TextIOWrapper(z.open(n), encoding='utf-8-sig')))
    else:
        for n in os.listdir(origen):
            if n.endswith('.csv'):
                with open(os.path.join(origen, n), encoding='utf-8-sig') as f:
                    out[n] = list(csv.DictReader(f))
    return out


def num(s, n=None):
    if s in ('', None):
        return None
    v = float(s)
    return v if n is None else (round(v) if n == 0 else round(v, n))


def fecha(s):
    return dt.datetime.fromisoformat(s)


def anadir(existentes, nuevas, i_fecha, i_portero, i_clave):
    """Añade a `existentes` las `nuevas` que no estén ya, contando repeticiones de (día, portero, clave).
    Las filas existentes sin dato en la clave (días preparados vacíos) se sustituyen si llega una medida de ese día."""
    k = lambda f: ((f[i_fecha].date() if isinstance(f[i_fecha], dt.datetime) else f[i_fecha]), f[i_portero],
                   round(float(f[i_clave]), 1) if isinstance(f[i_clave], (int, float)) else f[i_clave])
    resto = collections.Counter(k(f) for f in existentes if f[i_clave] not in (None, ''))
    anadidas = []
    for f in nuevas:
        if resto[k(f)] > 0:
            resto[k(f)] -= 1
            continue
        anadidas.append(f)
    dias = {(k(f)[0], f[i_portero]) for f in anadidas}
    existentes[:] = [f for f in existentes if f[i_clave] not in (None, '') or
                     ((f[i_fecha].date() if isinstance(f[i_fecha], dt.datetime) else f[i_fecha]), f[i_portero]) not in dias]
    existentes.extend(anadidas)
    existentes.sort(key=lambda f: f[i_fecha] if isinstance(f[i_fecha], dt.datetime) else dt.datetime.min)
    return len(anadidas)


def importar(csvs, datos, porteros):
    md = {}
    for f in datos['carga']:
        if isinstance(f[1], dt.datetime) and f[3]:
            md.setdefault(f[1].date(), f[3])
    for f in datos['cmj']:
        if isinstance(f[0], dt.datetime) and f[2]:
            md.setdefault(f[0].date(), f[2])
    mio = lambda filas: sorted([x for x in filas if x['athlete_name'] in porteros], key=lambda x: (x['date'], x['time']))
    saltos = mio(csvs.get('jump_tests.csv', []))
    res = {}

    def salto(x, con_rsi):
        h, bm, F, P = num(x['jump_height_cm']), num(x['body_mass_kg']), num(x['mean_force_n']), num(x['mean_power_w'])
        fila = [fecha(x['date']), x['athlete_name'], md.get(fecha(x['date']).date()), round(h, 1)]
        if con_rsi:
            fila += [num(x['rsi_mod'], 2), num(x['time_to_takeoff_ms'], 0)]
        return fila + [num(x['mean_force_n'], 1), round(F / bm, 1) if F and bm else None, num(x['mean_power_w'], 1),
                       round(P / bm, 1) if P and bm else None, num(x['mean_velocity_mps'], 2),
                       round(math.sqrt(2 * 9.81 * h / 100), 2), num(x['flight_time_ms'], 0), OBS]

    res['CMJ'] = anadir(datos['cmj'], [salto(x, True) for x in saltos if x['jump_type'] == 'CMJ'], 0, 1, 3)
    res['ABALAKOV'] = anadir(datos['ab'], [salto(x, False) for x in saltos if x['jump_type'] == 'CMJFree'], 0, 1, 3)
    res['SQUAT JUMP'] = anadir(datos['sj'], [salto(x, False) for x in saltos if x['jump_type'] == 'SJ'], 0, 1, 3)

    dj = []
    for x in [x for x in saltos if x['jump_type'] == 'DJ']:
        obs = OBS
        if x['box_height_m'] not in ('', '40'):
            obs += f"; cajón de {x['box_height_m']} cm (protocolo: 40 cm)"
        mismo_cmj = any(c['date'] == x['date'] and c['athlete_name'] == x['athlete_name'] and c['jump_type'] == 'CMJ'
                        and c['jump_height_cm'] == x['jump_height_cm'] for c in saltos)
        if mismo_cmj:
            obs += '; REVISAR: misma altura que un CMJ de ese día, posible error de registro'
        dj.append([fecha(x['date']), x['athlete_name'], md.get(fecha(x['date']).date()), num(x['box_height_m']), num(x['rsi'], 2),
                   num(x['jump_height_cm'], 1), num(x['flight_time_ms'], 0), num(x['contact_time_ms'], 0),
                   num(x['vertical_stiffness_knm'], 1), num(x['dri'], 2), obs])
    res['DROP JUMP'] = anadir(datos['dj'], dj, 0, 1, 5)

    uni = [[fecha(x['date']), x['athlete_name'], md.get(fecha(x['date']).date()), x['jump_type'].upper(),
            num(x['jump_height_left_cm'], 1), num(x['jump_height_right_cm'], 1), num(x['flight_time_left_ms'], 0),
            num(x['flight_time_right_ms'], 0), num(x['mean_force_left_n'], 1), num(x['mean_force_right_n'], 1),
            num(x['mean_power_left_w'], 1), num(x['mean_power_right_w'], 1), OBS] for x in mio(csvs.get('single_leg_jump.csv', []))]
    res['UNIPODAL'] = anadir(datos['uni'], uni, 0, 1, 4)

    fv = []
    for x in mio(csvs.get('fv_profile.csv', [])):
        cargas = ' / '.join(f"{num(x[f'load_{i}_kg']):g}" for i in range(1, 5) if x.get(f'load_{i}_kg'))
        alturas = ' / '.join(f"{num(x[f'jump_height_{i}_cm'], 1):g}" for i in range(1, 5) if x.get(f'jump_height_{i}_cm'))
        fv.append([fecha(x['date']), x['athlete_name'], x['jump_type'], num(x['f0_nkg'], 1), num(x['v0_mps'], 2), num(x['pmax_wkg'], 1),
                   num(x['fv_imbalance_pct'], 1), DEFICIT.get(x['deficit_type'], x['deficit_type']), num(x['sfv'], 2),
                   num(x['sfv_optimal'], 2), num(x['r2'], 3), cargas, alturas, OBS])
    res['PERFIL F-V'] = anadir(datos['fv'], fv, 0, 1, 3)

    mov = [[fecha(x['date']), x['athlete_name'], ROM.get(x['exercise'], x['exercise']), num(x['angle_left_deg'], 1),
            num(x['angle_right_deg'], 1), OBS] for x in mio(csvs.get('rom.csv', []))]
    res['MOVILIDAD'] = anadir(datos['mov'], mov, 0, 1, 3)

    fu = []
    for x in mio(csvs.get('vbt_full_test.csv', [])):
        for i in range(1, 5):
            if x.get(f'load_{i}_kg'):
                fu.append([fecha(x['date']), x['athlete_name'], md.get(fecha(x['date']).date()), EJERCICIOS.get(x['exercise'], x['exercise']),
                           num(x[f'load_{i}_kg']), None, None, num(x[f'mean_velocity_{i}_mps'], 2), num(x['one_rm_kg'], 1),
                           f"Perfil carga-velocidad, R² = {num(x['r2'], 3):g} ({OBS})"])
    for x in mio(csvs.get('vbt_quick_test.csv', [])):
        fu.append([fecha(x['date']), x['athlete_name'], md.get(fecha(x['date']).date()), EJERCICIOS.get(x['exercise'], x['exercise']),
                   num(x['load_kg']), None, None, num(x['mean_velocity_mps'], 2), num(x['one_rm_kg'], 1), f"Test rápido ({OBS})"])
    # Filas ya importadas sin el 1RM por velocidad: se completa (mismo día, portero, ejercicio y carga).
    rm = {(f[0].date(), f[1], f[3], f[4]): f[8] for f in fu}
    for f in datos['fuerza']:
        k = ((f[0].date() if isinstance(f[0], dt.datetime) else f[0]), f[1], f[3], f[4])
        if f[8] in (None, '') and rm.get(k):
            f[8] = rm[k]
            res['FUERZA · 1RM por velocidad completado'] = res.get('FUERZA · 1RM por velocidad completado', 0) + 1
    res['FUERZA'] = anadir(datos['fuerza'], fu, 0, 1, 4)
    for t in ('Sentadilla', 'Press banca'):
        if any(f[3] == t for f in datos['fuerza']) and t not in datos['listas']['ejercicios']:
            datos['listas']['ejercicios'].append(t)

    # Errata conocida del Excel: fuerza relativa 252 N/kg (25,2) en un CMJ.
    for f in datos['cmj']:
        if f[7] == 252:
            f[7] = 25.2
            res['corregida fuerza relativa 252 → 25,2'] = 1
    return res


def main(argv):
    if len(argv) < 4:
        print(__doc__)
        return 2
    porteros = argv[argv.index('--porteros') + 1].split('|') if '--porteros' in argv else PORTEROS
    datos = leer_origen(argv[2])
    res = importar(leer_csvs(argv[1]), datos, porteros)
    construir(datos, argv[3])
    for k, v in res.items():
        print(f'{k}: {v}')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
