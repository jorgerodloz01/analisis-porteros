"""Genera el Excel de monitorización de porteros (rediseño 28/11/2026) a partir del MAESTRO actual.

Uso:  python3 monitorizacion/generar_excel.py ORIGEN.xlsx DESTINO.xlsx [--fecha-panel AAAA-MM-DD]

- Lee los datos de entrada del libro actual (wellness, carga, saltos, fuerza y listas de CONFIG/AJUSTES).
- Escribe un libro nuevo con PANEL, EQUIPO, hojas de datos (tablas), AJUSTES y CALC (oculta).
- Solo funciones clásicas (más MAXIFS/STDEV.S con su prefijo _xlfn), para que Excel y LibreOffice calculen igual.
- --fecha-panel fija la fecha del PANEL y de EQUIPO (para verificar); sin ella, usan HOY().
"""
import datetime as dt
import sys

import openpyxl
import xlsxwriter

# ── Paleta y tipografía ──────────────────────────────────────────────────────────
NAVY, NAVY_2, INK, MUTED, LINE, BG = '#1F3864', '#2F4A7D', '#1A1A1A', '#5F6B7A', '#D5DBE5', '#F4F6FA'
VERDE, AMBAR, ROJO = '#2E7D32', '#B26A00', '#C62828'
VERDE_BG, AMBAR_BG, ROJO_BG = '#E3F1E4', '#FFF1DB', '#FBE3E3'
FUENTE = 'Calibri'
FIN = 3000  # última fila que miran las fórmulas (sobra para muchas temporadas)

# ── Hojas de datos: (hoja, tabla, columnas de entrada, columnas calculadas) ──────
WELLNESS_COLS = ['Fecha', 'Portero', 'Calidad del sueño', 'Horas de sueño', 'Fatiga física', 'Fatiga mental', 'Estrés',
                 'Dolor muscular', 'Tiesura general', 'Observaciones']
CARGA_COLS = ['Nº de sesión', 'Fecha', 'Portero', 'Microciclo', 'Tipo de sesión', 'Duración (min)', 'RPE', 'Observaciones']
CMJ_COLS = ['Fecha', 'Portero', 'Microciclo', 'Altura de salto (cm)', 'RSI-mod (m/s)', 'Tiempo para despegar (ms)', 'Fuerza (N)',
            'Fuerza relativa (N/kg)', 'Potencia (W)', 'Potencia relativa (W/kg)', 'Velocidad media (m/s)',
            'Velocidad de despegue (m/s)', 'Tiempo de vuelo (ms)', 'Observaciones']
DJ_COLS = ['Fecha', 'Portero', 'Microciclo', 'Altura del cajón (cm)', 'RSI (m/s)', 'Altura de salto (cm)', 'Tiempo de vuelo (ms)',
           'Tiempo de contacto (ms)', 'Stiffness vertical (kN/m)', 'DRI', 'Observaciones']
AB_COLS = ['Fecha', 'Portero', 'Microciclo', 'Altura de salto (cm)', 'Fuerza (N)', 'Fuerza relativa (N/kg)', 'Potencia (W)',
           'Potencia relativa (W/kg)', 'Velocidad media (m/s)', 'Velocidad de despegue (m/s)', 'Tiempo de vuelo (ms)', 'Observaciones']
SJ_COLS = ['Fecha', 'Portero', 'Microciclo', 'Altura de salto (cm)', 'Fuerza (N)', 'Fuerza relativa (N/kg)', 'Potencia (W)',
           'Potencia relativa (W/kg)', 'Velocidad media (m/s)', 'Velocidad de despegue (m/s)', 'Tiempo de vuelo (ms)', 'Observaciones']
UNI_COLS = ['Fecha', 'Portero', 'Microciclo', 'Salto', 'Altura izquierda (cm)', 'Altura derecha (cm)', 'Tiempo de vuelo izquierda (ms)',
            'Tiempo de vuelo derecha (ms)', 'Fuerza izquierda (N)', 'Fuerza derecha (N)', 'Potencia izquierda (W)', 'Potencia derecha (W)',
            'Observaciones']
FV_COLS = ['Fecha', 'Portero', 'Salto', 'F0 (N/kg)', 'V0 (m/s)', 'Pmax (W/kg)', 'Desequilibrio F-V (%)', 'Déficit', 'Pendiente F-V',
           'Pendiente óptima', 'R²', 'Cargas (kg)', 'Alturas (cm)', 'Observaciones']
MOV_COLS = ['Fecha', 'Portero', 'Test', 'Izquierda (°)', 'Derecha (°)', 'Observaciones']
FUERZA_COLS = ['Fecha', 'Portero', 'Microciclo', 'Ejercicio', 'Carga (kg)', 'Repeticiones', 'RIR', 'Velocidad media (m/s)',
               '1RM por velocidad (kg)', 'Observaciones']

FILA_CAB = 4  # fila (1-based) de la cabecera de cada tabla; los datos empiezan en la 5

PARAMS = [
    ('Readiness · z ámbar', None, 'zAmbar', -0.5, 'Por debajo de este z (frente a su propia media), aviso ámbar.'),
    ('Readiness · z rojo', None, 'zRojo', -1.0, 'Por debajo de este z, aviso rojo.'),
    ('Readiness · días de referencia', None, 'DiasRef', 28, 'Días anteriores con los que se calcula su media y su DE.'),
    ('Saltos · días de la línea base', 'Saltos · registros de la línea base', 'NBase', 3,
     'La línea base es la media de sus primeros N días de test (con todos los intentos de cada día).'),
    ('Saltos · factor SWC (× DE)', None, 'FactorSWC', 0.2, 'SWC = factor × DE de sus saltos de la temporada.'),
    ('Saltos · validez del test (días)', None, 'DiasValidez', 14,
     'Un test más antiguo se sigue viendo, pero no cuenta para el Estado ni se colorea.'),
    ('Wellness · ítem en rojo desde', None, 'ItemRojo', 4, 'Un ítem con esta puntuación o peor (1-5) sale como aviso aunque el readiness sea bueno.'),
    ('Wellness · horas de sueño mínimas', None, 'HorasMin', 6, 'Dormir menos de estas horas también sale como aviso.'),
]


def col(n):  # 1 → A
    s = ''
    while n:
        n, r = divmod(n - 1, 26)
        s = chr(65 + r) + s
    return s


def rng(hoja, letra):
    h = f"'{hoja}'" if ' ' in hoja else hoja
    return f"{h}!${letra}${FILA_CAB + 1}:${letra}${FIN}"


W = {k: rng('WELLNESS', k) for k in 'ABCDEFGHIJKLM'}
C = {k: rng('CARGA', k) for k in 'ABCDEFGHI'}
J = {k: rng('CMJ', k) for k in 'ABCDEOPQRST'}  # O-T: columnas auxiliares ocultas (ruido y día de test)
DJ = {k: rng('DROP JUMP', k) for k in 'ABDE'}
AB = {k: rng('ABALAKOV', k) for k in 'ABD'}


# ── Lectura del libro actual ─────────────────────────────────────────────────────
def leer_tabla(wb, nombre_tabla, columnas):
    for ws in wb.worksheets:
        if nombre_tabla in ws.tables:
            t = ws.tables[nombre_tabla]
            c1, r1, c2, r2 = openpyxl.utils.range_boundaries(t.ref)
            cab = [ws.cell(r1, c).value for c in range(c1, c2 + 1)]
            idx = {h: c1 + i for i, h in enumerate(cab)}
            filas = []
            for r in range(r1 + 1, r2 + 1):
                fila = [ws.cell(r, idx[h]).value if h in idx else None for h in columnas]
                if 'Fecha' in columnas and isinstance(fila[columnas.index('Fecha')], (int, float)):  # fecha sin formato (nº de serie de Excel)
                    fila[columnas.index('Fecha')] = dt.datetime(1899, 12, 30) + dt.timedelta(days=fila[columnas.index('Fecha')])
                filas.append(fila)
            return filas
    return []


def leer_origen(ruta):
    wb = openpyxl.load_workbook(ruta)
    hay = lambda v: v not in (None, '')
    wellness = [f for f in leer_tabla(wb, 'tblWellness', WELLNESS_COLS) if hay(f[0]) and hay(f[1]) and any(hay(v) for v in f[2:9])]
    carga = [f for f in leer_tabla(wb, 'tblCarga', CARGA_COLS) if hay(f[1]) and hay(f[2])]
    cmj = [f for f in leer_tabla(wb, 'tblCMJ', CMJ_COLS) if hay(f[0]) and hay(f[1])]
    dj = [f for f in leer_tabla(wb, 'tblDropJump', DJ_COLS) if hay(f[0]) and hay(f[1])]
    ab = [f for f in leer_tabla(wb, 'tblAbalakov', AB_COLS) if hay(f[0]) and hay(f[1])]
    viejos = leer_tabla(wb, 'tblFuerza', ['Fecha', 'Portero', 'Microciclo', 'Ejercicio', 'Carga total movida (kg)', 'Repeticiones',
                                          'Velocidad media (m/s)', 'Observaciones'])
    nuevos = [f for f in leer_tabla(wb, 'tblFuerza', FUERZA_COLS) if hay(f[0]) and hay(f[1])]
    if any(hay(f[4]) or hay(f[7]) for f in nuevos):  # tabla ya con las columnas del rediseño
        fuerza = nuevos
    else:
        fuerza = [[f[0], f[1], f[2], f[3], f[4], f[5], None, f[6], None, f[7]] for f in viejos if hay(f[0]) and hay(f[1])]
    sj = [f for f in leer_tabla(wb, 'tblSJ', SJ_COLS) if hay(f[0]) and hay(f[1])]
    uni = [f for f in leer_tabla(wb, 'tblUnipodal', UNI_COLS) if hay(f[0]) and hay(f[1])]
    fv = [f for f in leer_tabla(wb, 'tblPerfilFV', FV_COLS) if hay(f[0]) and hay(f[1])]
    mov = [f for f in leer_tabla(wb, 'tblMovilidad', MOV_COLS) if hay(f[0]) and hay(f[1])]
    hoja = wb['AJUSTES'] if 'AJUSTES' in wb.sheetnames else wb['CONFIG']
    lista = lambda c: [hoja.cell(r, c).value for r in range(2, 40) if hay(hoja.cell(r, c).value)]
    cab = {str(hoja.cell(1, c).value).upper(): c for c in range(1, 30) if hoja.cell(1, c).value}
    listas = {
        'porteros': lista(cab.get('PORTEROS', 1)),
        'microciclos': lista(cab.get('MICROCICLOS', 2)),
        'tipos': lista(cab.get('TIPOS DE SESIÓN', 4)),
        'ejercicios': lista(cab.get('EJERCICIOS', 6)),
    }
    c_portero, c_activo = cab.get('PORTEROS', 1), cab.get('ACTIVO')
    listas['activos'] = {hoja.cell(r, c_portero).value: hoja.cell(r, c_activo).value for r in range(2, 40)
                         if c_activo and hay(hoja.cell(r, c_portero).value)}
    listas['params'] = {}
    if 'PARÁMETRO' in cab and 'VALOR' in cab:
        for r in range(2, 30):
            et, v = hoja.cell(r, cab['PARÁMETRO']).value, hoja.cell(r, cab['VALOR']).value
            if hay(et) and isinstance(v, (int, float)):
                listas['params'][et] = v
    # porteros que aparecen en los datos y no en la lista
    for p in [f[1] for f in wellness + cmj + dj + ab] + [f[2] for f in carga]:
        if p and p not in listas['porteros']:
            listas['porteros'].append(p)
    orden = lambda filas, i: sorted(filas, key=lambda f: (f[i] if isinstance(f[i], dt.datetime) else dt.datetime.min))
    return {'wellness': orden(wellness, 0), 'carga': orden(carga, 1), 'cmj': orden(cmj, 0), 'dj': orden(dj, 0),
            'ab': orden(ab, 0), 'fuerza': orden(fuerza, 0), 'sj': orden(sj, 0), 'uni': orden(uni, 0), 'fv': orden(fv, 0),
            'mov': orden(mov, 0), 'listas': listas}


# ── Construcción ─────────────────────────────────────────────────────────────────
class Libro:
    def __init__(self, ruta):
        self.wb = xlsxwriter.Workbook(ruta, {'use_future_functions': True})
        self.wb.set_properties({'title': "Monitorización de porteros · FC L'Escala 26/27", 'author': 'Jorge Rodríguez'})
        self.f = {}

    def fmt(self, **k):
        clave = tuple(sorted(k.items()))
        if clave not in self.f:
            base = {'font_name': FUENTE, 'font_size': 10, 'font_color': INK, 'valign': 'vcenter'}
            base.update(k)
            self.f[clave] = self.wb.add_format(base)
        return self.f[clave]


def cabecera_hoja(L, ws, titulo, nota, ancho_cols):
    ws.hide_gridlines(2)
    ws.set_row(0, 30)
    ws.write(0, 0, titulo, L.fmt(bold=True, font_size=18, font_color=NAVY))
    ws.write(1, 0, nota, L.fmt(italic=True, font_color=MUTED))
    ws.set_row(2, 8)


def hoja_datos(L, nombre, tabla, cols, filas, calc_cols, anchos, nota, fmts_col=None, validaciones=None, ocultas=0):
    """ocultas: cuántas de las últimas columnas calculadas son auxiliares (se ocultan)."""
    ws = L.wb.add_worksheet(nombre)
    cabecera_hoja(L, ws, nombre if nombre != 'CARGA' else 'CARGA INTERNA (sRPE)', nota, anchos)
    fmts_col = fmts_col or {}
    fecha_f = L.fmt(num_format='dd/mm/yyyy', align='center')
    columnas = []
    for h in cols:
        c = {'header': h, 'header_format': L.fmt(bold=True, font_color='#FFFFFF', bg_color=NAVY, text_wrap=True, align='center')}
        if h == 'Fecha':
            c['format'] = fecha_f
        elif h in fmts_col:
            c['format'] = L.fmt(**fmts_col[h])
        columnas.append(c)
    for i, (h, formula, f) in enumerate(calc_cols):
        aux = i >= len(calc_cols) - ocultas
        columnas.append({'header': h, 'formula': formula, 'format': L.fmt(**f),
                         'header_format': L.fmt(bold=True, font_color='#FFFFFF', bg_color='#8A94A6' if aux else NAVY_2,
                                                text_wrap=True, align='center')})
    n = max(1, len(filas))
    datos = [[(v.date() if isinstance(v, dt.datetime) else v) for v in f] + [None] * len(calc_cols) for f in filas] or None
    primera = FILA_CAB - 1
    ws.add_table(primera, 0, primera + n, len(columnas) - 1, {
        'name': tabla, 'columns': columnas, 'style': 'Table Style Light 15', 'autofilter': True})
    for i, f in enumerate(filas):
        for j, v in enumerate(f):
            if v in (None, ''):
                continue
            if isinstance(v, (dt.datetime, dt.date)):
                ws.write_datetime(primera + 1 + i, j, v if isinstance(v, dt.datetime) else dt.datetime.combine(v, dt.time()), fecha_f)
            elif j < len(cols) and cols[j] in fmts_col:
                ws.write(primera + 1 + i, j, v, L.fmt(**fmts_col[cols[j]]))
            else:
                ws.write(primera + 1 + i, j, v)
    ws.set_row(primera, 32)
    for j, a in enumerate(anchos):
        ws.set_column(j, j, a)
    ws.freeze_panes(FILA_CAB, 2)
    for v in validaciones or []:
        letra, opciones = v
        ws.data_validation(f'{letra}{FILA_CAB + 1}:{letra}{FIN}', opciones)
    if ocultas:
        ws.set_column(len(columnas) - ocultas, len(columnas) - 1, 10, None, {'hidden': True})
    return ws


def item_en_rojo():
    """Columna calculada de tblWellness: ítems con ItemRojo o peor y horas de sueño por debajo de HorasMin."""
    t = lambda c: f'tblWellness[@[{c}]]'
    partes = [f'IF(N({t(c)})>=ItemRojo,", {et} "&{t(c)},"")' for c, et in
              [('Calidad del sueño', 'Sueño'), ('Fatiga física', 'Fatiga física'), ('Fatiga mental', 'Fatiga mental'),
               ('Estrés', 'Estrés'), ('Dolor muscular', 'Dolor muscular'), ('Tiesura general', 'Tiesura')]]
    partes.append(f'IF(AND(ISNUMBER({t("Horas de sueño")}),N({t("Horas de sueño")})<HorasMin),", "&FIXED({t("Horas de sueño")},1)&" h de sueño","")')
    return f'=IF({t("Puntuación (6-30)")}="","",MID(' + '&'.join(partes) + ',3,200))'


def aux_saltos(tabla, columna, sufijo):
    """Tres columnas auxiliares (ocultas) por variable de salto, todas independientes del orden de las filas:
    inv: 1/nº de intentos de ese portero ese día · dia: nº de día de test del portero · dev: (intento − media del día)²."""
    v, p, f = f'{tabla}[@[{columna}]]', f'{tabla}[@[Portero]]', f'{tabla}[@[Fecha]]'
    V, P, F = f'{tabla}[[{columna}]]', f'{tabla}[[Portero]]', f'{tabla}[[Fecha]]'
    hay = f'N({v})>0'
    return [
        (f'aux inv {sufijo}', f'=IF({hay},1/COUNTIFS({P},{p},{F},{f},{V},">0"),"")', {}),
        (f'aux dia {sufijo}', f'=IF({hay},ROUND(SUMIFS({tabla}[[aux inv {sufijo}]],{P},{p},{F},"<"&{f}),0)+1,"")', {}),
        (f'aux dev {sufijo}', f'=IF({hay},({v}-AVERAGEIFS({V},{P},{p},{F},{f},{V},">0"))^2,"")', {}),
    ]


def construir(datos, destino, fecha_panel=None):
    L = Libro(destino)
    wb = L.wb
    listas = datos['listas']
    hoy = f'DATE({fecha_panel.year},{fecha_panel.month},{fecha_panel.day})' if fecha_panel else 'TODAY()'

    panel = wb.add_worksheet('PANEL')
    equipo = wb.add_worksheet('EQUIPO')
    comparar = wb.add_worksheet('COMPARAR')
    progreso = wb.add_worksheet('PROGRESO')

    # ── Hojas de datos ──
    escala = {'validate': 'integer', 'criteria': 'between', 'minimum': 1, 'maximum': 5,
              'error_message': 'Escala de 1 (mejor) a 5 (peor).'}
    lista_porteros = {'validate': 'list', 'source': '=Porteros', 'error_type': 'warning'}
    hoja_datos(L, 'WELLNESS', 'tblWellness', WELLNESS_COLS, datos['wellness'],
               [('Puntuación (6-30)', '=IF(COUNT(tblWellness[@[Calidad del sueño]],tblWellness[@[Fatiga física]:[Tiesura general]])<6,"",'
                                      'SUM(tblWellness[@[Calidad del sueño]],tblWellness[@[Fatiga física]:[Tiesura general]]))', {'align': 'center'}),
                ('Readiness (%)', '=IF(tblWellness[@[Puntuación (6-30)]]="","",(30-tblWellness[@[Puntuación (6-30)]])/24)',
                 {'num_format': '0%', 'align': 'center', 'bold': True}),
                ('Ítem en rojo', item_en_rojo(), {'font_color': '#7A4A00', 'font_size': 9, 'text_wrap': True})],
               [11, 17, 9, 9, 9, 9, 9, 9, 9, 34, 11, 11, 24],
               'Escalas de 1 (mejor estado) a 5 (peor). Readiness = (30 − puntuación) / 24. «Ítem en rojo»: cualquier ítem malo aunque el total sea bueno. '
               'Las filas las añade el robot desde Tally; también puedes escribir a mano.',
               {h: {'align': 'center'} for h in WELLNESS_COLS[2:9]} | {'Horas de sueño': {'align': 'center', 'num_format': '0.0'},
                                                                      'Observaciones': {'text_wrap': True}},
               [('B', lista_porteros), ('C', escala), ('E', escala), ('F', escala), ('G', escala), ('H', escala), ('I', escala),
                ('D', {'validate': 'decimal', 'criteria': 'between', 'minimum': 0, 'maximum': 24})])
    ws_w = wb.get_worksheet_by_name('WELLNESS')
    ws_w.conditional_format(f'L{FILA_CAB + 1}:L{FIN}', {'type': '3_color_scale', 'min_type': 'num', 'min_value': 0.4, 'mid_type': 'num',
                                                      'mid_value': 0.7, 'max_type': 'num', 'max_value': 1, 'min_color': '#F4B6B6',
                                                      'mid_color': '#FFE3A8', 'max_color': '#BFE3C2'})

    hoja_datos(L, 'CARGA', 'tblCarga', CARGA_COLS, datos['carga'],
               [('sRPE (UA)', '=IF(OR(tblCarga[@[Duración (min)]]="",tblCarga[@[RPE]]=""),"",tblCarga[@[Duración (min)]]*tblCarga[@[RPE]])',
                 {'align': 'center', 'bold': True, 'num_format': '#,##0'})],
               [9, 11, 17, 11, 16, 10, 7, 34, 10],
               'Una fila por portero y sesión. sRPE = minutos × RPE (escala CR-10). El robot la rellena con el RPE de Tally y tu «Sesión del día».',
               {'Nº de sesión': {'align': 'center'}, 'Duración (min)': {'align': 'center'}, 'RPE': {'align': 'center'},
                'Microciclo': {'align': 'center'}, 'Observaciones': {'text_wrap': True}},
               [('C', lista_porteros), ('D', {'validate': 'list', 'source': '=Microciclos', 'error_type': 'warning'}),
                ('E', {'validate': 'list', 'source': '=Tipos', 'error_type': 'warning'}),
                ('G', {'validate': 'integer', 'criteria': 'between', 'minimum': 0, 'maximum': 10, 'error_message': 'RPE de 0 a 10.'}),
                ('F', {'validate': 'integer', 'criteria': '>=', 'value': 0})])

    num1 = {'align': 'center', 'num_format': '0.0'}
    num2 = {'align': 'center', 'num_format': '0.00'}
    num0 = {'align': 'center', 'num_format': '0'}
    hoja_datos(L, 'CMJ', 'tblCMJ', CMJ_COLS, datos['cmj'], aux_saltos('tblCMJ', 'Altura de salto (cm)', 'altura')
               + aux_saltos('tblCMJ', 'RSI-mod (m/s)', 'rsi'),
               [11, 17, 10, 10, 9, 11, 9, 10, 9, 10, 10, 10, 10, 28],
               'Countermovement jump. Una fila por intento (los del mismo día se promedian y sirven para calcular el ruido de la medida). '
               'En dorado, la mejor marca de cada portero.',
               {'Microciclo': {'align': 'center'}, 'Altura de salto (cm)': num1 | {'bold': True}, 'RSI-mod (m/s)': num2 | {'bold': True},
                'Tiempo para despegar (ms)': num0, 'Fuerza (N)': num1, 'Fuerza relativa (N/kg)': num1, 'Potencia (W)': num1,
                'Potencia relativa (W/kg)': num1, 'Velocidad media (m/s)': num2, 'Velocidad de despegue (m/s)': num2,
                'Tiempo de vuelo (ms)': num0, 'Observaciones': {'text_wrap': True}},
               [('B', lista_porteros), ('C', {'validate': 'list', 'source': '=Microciclos', 'error_type': 'warning'})], ocultas=6)
    hoja_datos(L, 'DROP JUMP', 'tblDropJump', DJ_COLS, datos['dj'], [],
               [11, 17, 10, 10, 9, 10, 10, 10, 11, 9, 28],
               'Indica siempre la altura del cajón: no compares RSI entre alturas distintas.',
               {'Microciclo': {'align': 'center'}, 'Altura del cajón (cm)': num0, 'RSI (m/s)': num2 | {'bold': True},
                'Altura de salto (cm)': num1, 'Tiempo de vuelo (ms)': num0, 'Tiempo de contacto (ms)': num0,
                'Stiffness vertical (kN/m)': num1, 'DRI': num2, 'Observaciones': {'text_wrap': True}},
               [('B', lista_porteros), ('C', {'validate': 'list', 'source': '=Microciclos', 'error_type': 'warning'})])
    hoja_datos(L, 'ABALAKOV', 'tblAbalakov', AB_COLS, datos['ab'], [],
               [11, 17, 10, 10, 9, 10, 9, 10, 10, 10, 10, 28],
               'Salto Abalakov (con brazos). Se registra aparte y no se mezcla con el CMJ.',
               {'Microciclo': {'align': 'center'}, 'Altura de salto (cm)': num1 | {'bold': True}, 'Fuerza (N)': num1,
                'Fuerza relativa (N/kg)': num1, 'Potencia (W)': num1, 'Potencia relativa (W/kg)': num1, 'Velocidad media (m/s)': num2,
                'Velocidad de despegue (m/s)': num2, 'Tiempo de vuelo (ms)': num0, 'Observaciones': {'text_wrap': True}},
               [('B', lista_porteros), ('C', {'validate': 'list', 'source': '=Microciclos', 'error_type': 'warning'})])
    hoja_datos(L, 'SQUAT JUMP', 'tblSJ', SJ_COLS, datos.get('sj', []), [],
               [11, 17, 10, 10, 9, 10, 9, 10, 10, 10, 10, 28],
               'Salto desde parado (sin contramovimiento, manos en la cintura). Comparado con el CMJ indica cuánto aprovecha el ciclo '
               'estiramiento-acortamiento.',
               {'Microciclo': {'align': 'center'}, 'Altura de salto (cm)': num1 | {'bold': True}, 'Fuerza (N)': num1,
                'Fuerza relativa (N/kg)': num1, 'Potencia (W)': num1, 'Potencia relativa (W/kg)': num1, 'Velocidad media (m/s)': num2,
                'Velocidad de despegue (m/s)': num2, 'Tiempo de vuelo (ms)': num0, 'Observaciones': {'text_wrap': True}},
               [('B', lista_porteros), ('C', {'validate': 'list', 'source': '=Microciclos', 'error_type': 'warning'})])
    u = lambda c: f'tblUnipodal[@[{c}]]'
    ws_u = hoja_datos(L, 'UNIPODAL', 'tblUnipodal', UNI_COLS, datos.get('uni', []),
                      [('Asimetría (%)', f'=IF(OR({u("Tiempo de vuelo izquierda (ms)")}="",{u("Tiempo de vuelo derecha (ms)")}=""),"",'
                                         f'ABS({u("Tiempo de vuelo izquierda (ms)")}-{u("Tiempo de vuelo derecha (ms)")})/'
                                         f'MAX({u("Tiempo de vuelo izquierda (ms)")},{u("Tiempo de vuelo derecha (ms)")})*100)',
                        {'align': 'center', 'bold': True, 'num_format': '0.0'}),
                       ('Pierna mejor', f'=IF(OR({u("Altura izquierda (cm)")}="",{u("Altura derecha (cm)")}=""),"",'
                                        f'IF({u("Altura izquierda (cm)")}>{u("Altura derecha (cm)")},"Izquierda",'
                                        f'IF({u("Altura izquierda (cm)")}<{u("Altura derecha (cm)")},"Derecha","Igual")))', {'align': 'center'})],
                      [11, 17, 10, 8, 10, 10, 10, 10, 10, 10, 10, 10, 28, 10, 11],
                      'CMJ a una pierna. Asimetría = diferencia de tiempo de vuelo / el mayor (como My Jump Lab). En naranja desde el 10 % y en rojo '
                      'desde el 15 %: referencia práctica habitual, no un punto de corte validado; interprétala con su evolución.',
                      {'Microciclo': {'align': 'center'}, 'Salto': {'align': 'center'}, 'Altura izquierda (cm)': num1,
                       'Altura derecha (cm)': num1, 'Tiempo de vuelo izquierda (ms)': num0, 'Tiempo de vuelo derecha (ms)': num0,
                       'Fuerza izquierda (N)': num1, 'Fuerza derecha (N)': num1, 'Potencia izquierda (W)': num1,
                       'Potencia derecha (W)': num1, 'Observaciones': {'text_wrap': True}},
                      [('B', lista_porteros), ('C', {'validate': 'list', 'source': '=Microciclos', 'error_type': 'warning'})])
    asim = lambda ws, letra: [ws.conditional_format(f'{letra}{FILA_CAB + 1}:{letra}{FIN}', {'type': 'cell', 'criteria': '>=', 'value': v,
                              'format': L.fmt(bg_color=bg, font_color=fc)}) for v, bg, fc in [(15, ROJO_BG, ROJO), (10, AMBAR_BG, AMBAR)]]
    asim(ws_u, 'N')
    hoja_datos(L, 'PERFIL F-V', 'tblPerfilFV', FV_COLS, datos.get('fv', []), [],
               [11, 17, 8, 9, 9, 10, 11, 14, 10, 10, 7, 14, 18, 28],
               'Perfil fuerza-velocidad en salto (método de Samozino): saltos con cargas crecientes. Desequilibrio = distancia entre la pendiente real '
               'y la óptima; «déficit de fuerza» indica que hay más margen trabajando cargas altas. Repite el test cada 8-12 semanas.',
               {'Salto': {'align': 'center'}, 'F0 (N/kg)': num1 | {'bold': True}, 'V0 (m/s)': num2 | {'bold': True},
                'Pmax (W/kg)': num1 | {'bold': True}, 'Desequilibrio F-V (%)': num1, 'Déficit': {'align': 'center'},
                'Pendiente F-V': num2, 'Pendiente óptima': num2, 'R²': {'align': 'center', 'num_format': '0.000'},
                'Cargas (kg)': {'align': 'center'}, 'Alturas (cm)': {'align': 'center'}, 'Observaciones': {'text_wrap': True}},
               [('B', lista_porteros)])
    ws_f = hoja_datos(L, 'FUERZA', 'tblFuerza', FUERZA_COLS, datos['fuerza'],
                      [('1RM estimado (kg)', '=IF(N(tblFuerza[@[1RM por velocidad (kg)]])>0,tblFuerza[@[1RM por velocidad (kg)]],'
                                             'IF(OR(tblFuerza[@[Carga (kg)]]="",tblFuerza[@[Repeticiones]]=""),"",'
                                             'tblFuerza[@[Carga (kg)]]*(1+(tblFuerza[@[Repeticiones]]+N(tblFuerza[@[RIR]]))/30)))',
                        {'align': 'center', 'bold': True, 'num_format': '0.0'})],
                      [11, 17, 10, 20, 10, 11, 7, 11, 12, 28, 12],
                      'Una fila por serie de referencia. 1RM estimado: el que da el encoder (Vitruve) por la velocidad si lo apuntas; si no, '
                      'carga × (1 + (reps + RIR) / 30) (Epley ajustado por repeticiones en reserva).',
                      {'Microciclo': {'align': 'center'}, 'Carga (kg)': num1, 'Repeticiones': num0, 'RIR': num0,
                       'Velocidad media (m/s)': num2, '1RM por velocidad (kg)': num1, 'Observaciones': {'text_wrap': True}},
                      [('B', lista_porteros), ('C', {'validate': 'list', 'source': '=Microciclos', 'error_type': 'warning'}),
                       ('D', {'validate': 'list', 'source': '=Ejercicios', 'error_type': 'warning'})])

    F_ = {k: rng('FUERZA', k) for k in 'ABDEHK'}
    ws_f.write(3, 12, 'RESUMEN', L.fmt(bold=True, font_color='#FFFFFF', bg_color=NAVY, align='center'))
    ws_f.write(3, 13, '', L.fmt(bg_color=NAVY))
    ws_f.set_column(12, 13, 20)
    elegir = L.fmt(bold=True, font_color=NAVY, bg_color='#FFF8E1', border=1, border_color=NAVY)
    ws_f.write(4, 12, 'Portero', L.fmt(font_color=MUTED))
    ws_f.write(4, 13, listas['porteros'][0] if listas['porteros'] else '', elegir)
    ws_f.data_validation('N5', {'validate': 'list', 'source': '=PorterosActivos'})
    ws_f.write(5, 12, 'Ejercicio', L.fmt(font_color=MUTED))
    ws_f.write(5, 13, listas['ejercicios'][0] if listas['ejercicios'] else '', elegir)
    ws_f.data_validation('N6', {'validate': 'list', 'source': '=Ejercicios'})
    ult = f'1/(1/MAXIFS({F_["A"]},{F_["B"]},$N$5,{F_["D"]},$N$6))'
    for i, (et, formula, nf) in enumerate([
            ('Último registro', f'=IFERROR({ult},"—")', 'dd/mm/yyyy'),
            ('Última carga (kg)', f'=IFERROR(AVERAGEIFS({F_["E"]},{F_["B"]},$N$5,{F_["D"]},$N$6,{F_["A"]},{ult}),"—")', '0.0'),
            ('Última velocidad (m/s)', f'=IFERROR(AVERAGEIFS({F_["H"]},{F_["B"]},$N$5,{F_["D"]},$N$6,{F_["A"]},{ult}),"—")', '0.00'),
            ('Último 1RM estimado (kg)', f'=IFERROR(AVERAGEIFS({F_["K"]},{F_["B"]},$N$5,{F_["D"]},$N$6,{F_["A"]},{ult}),"—")', '0.0'),
            ('Mejor 1RM estimado (kg)', f'=IFERROR(1/(1/MAXIFS({F_["K"]},{F_["B"]},$N$5,{F_["D"]},$N$6)),"—")', '0.0')]):
        ws_f.write(7 + i, 12, et, L.fmt(border=1, border_color=LINE))
        ws_f.write_formula(7 + i, 13, formula, L.fmt(border=1, border_color=LINE, bold=True, align='center', num_format=nf))

    m = lambda c: f'tblMovilidad[@[{c}]]'
    ws_m = hoja_datos(L, 'MOVILIDAD', 'tblMovilidad', MOV_COLS, datos.get('mov', []),
                      [('Asimetría (%)', f'=IF(OR({m("Izquierda (°)")}="",{m("Derecha (°)")}=""),"",'
                                         f'ABS({m("Izquierda (°)")}-{m("Derecha (°)")})/MAX({m("Izquierda (°)")},{m("Derecha (°)")})*100)',
                        {'align': 'center', 'bold': True, 'num_format': '0.0'})],
                      [11, 17, 28, 11, 11, 28, 11],
                      'Rango de movimiento por lado (My Jump Lab · My ROM). Asimetría = diferencia / el lado mayor. En naranja desde el 10 % y en rojo '
                      'desde el 15 % (referencia práctica, no validada). Mide siempre con la misma técnica y a la misma hora.',
                      {'Test': {}, 'Izquierda (°)': num1, 'Derecha (°)': num1, 'Observaciones': {'text_wrap': True}},
                      [('B', lista_porteros), ('C', {'validate': 'list', 'source': ['Rotación interna de hombro', 'Rotación externa de hombro',
                       'Flexión de hombro', 'Rotación interna de cadera', 'Rotación externa de cadera', 'Dorsiflexión de tobillo'],
                       'error_type': 'warning'})])
    asim(ws_m, 'G')

    # Barras de datos y mejor marca de cada portero (dorado) en las columnas clave de las hojas de datos
    oro = wb.add_format({'bg_color': '#FFF4CC', 'font_color': '#7A5A00', 'bold': True})
    for hoja, letra, fp, mejor in [('CMJ', 'D', 'B', 'max'), ('CMJ', 'E', 'B', 'max'), ('ABALAKOV', 'D', 'B', 'max'),
                                   ('SQUAT JUMP', 'D', 'B', 'max'), ('DROP JUMP', 'E', 'B', 'max'), ('FUERZA', 'K', 'B', 'max'),
                                   ('CARGA', 'I', 'C', None), ('UNIPODAL', 'N', 'B', 'min')]:
        h = wb.get_worksheet_by_name(hoja)
        zona = f'{letra}{FILA_CAB + 1}:{letra}{FIN}'
        if mejor:
            fx = 'MAXIFS' if mejor == 'max' else 'MINIFS'
            crit = f',$D${FILA_CAB + 1}:$D${FIN},$D{FILA_CAB + 1}' if hoja == 'DROP JUMP' else ''  # DJ: mejor por altura de cajón
            h.conditional_format(zona, {'type': 'formula', 'format': oro, 'criteria':
                                        f'=AND(ISNUMBER({letra}{FILA_CAB + 1}),{letra}{FILA_CAB + 1}={fx}(${letra}${FILA_CAB + 1}:${letra}${FIN},'
                                        f'${fp}${FILA_CAB + 1}:${fp}${FIN},${fp}{FILA_CAB + 1}{crit}))'})
        if hoja != 'UNIPODAL':
            h.conditional_format(zona, {'type': 'data_bar', 'bar_color': '#9DB3D9', 'bar_solid': True, 'bar_no_border': True})

    # ── AJUSTES ──
    aj = wb.add_worksheet('AJUSTES')
    aj.hide_gridlines(2)
    cab = L.fmt(bold=True, font_color='#FFFFFF', bg_color=NAVY, align='center')
    celda_l = L.fmt(border=1, border_color=LINE)
    for c, (titulo, valores) in enumerate([('PORTEROS', listas['porteros']), ('MICROCICLOS', listas['microciclos']),
                                           ('TIPOS DE SESIÓN', listas['tipos']), ('EJERCICIOS', listas['ejercicios'])]):
        aj.write(0, c * 2, titulo, cab)
        aj.set_column(c * 2, c * 2, 20)
        aj.set_column(c * 2 + 1, c * 2 + 1, 2)
        for r, v in enumerate(valores):
            aj.write(r + 1, c * 2, v, celda_l)
    # ACTIVO, al lado de cada portero (vacío o «Sí» = activo; «No» = fuera de EQUIPO y del PANEL, sin borrar datos)
    aj.set_column(1, 1, 8)
    aj.write(0, 1, 'ACTIVO', cab)
    activo_f = L.fmt(border=1, border_color=LINE, align='center')
    for r, p in enumerate(listas['porteros']):
        aj.write(r + 1, 1, listas.get('activos', {}).get(p) or 'Sí', activo_f)
    aj.data_validation('B2:B40', {'validate': 'list', 'source': ['Sí', 'No']})
    aj.conditional_format('A2:B40', {'type': 'formula', 'criteria': '=$B2="No"',
                                      'format': wb.add_format({'font_color': '#9AA6B8', 'italic': True})})
    aj.write(0, 8, 'PARÁMETRO', cab)
    aj.write(0, 9, 'VALOR', cab)
    aj.write(0, 10, 'QUÉ SIGNIFICA', cab)
    aj.set_column(8, 8, 34)
    aj.set_column(9, 9, 9)
    aj.set_column(10, 10, 78)
    guardados = listas.get('params', {})
    for r, (et, alias, nombre, defecto, nota) in enumerate(PARAMS):
        valor = guardados.get(et, guardados.get(alias, defecto))
        aj.write(r + 1, 8, et, celda_l)
        aj.write(r + 1, 9, valor, L.fmt(border=1, border_color=LINE, bold=True, align='center', bg_color='#FFF8E1'))
        aj.write(r + 1, 10, nota, L.fmt(font_color=MUTED, text_wrap=True))
        wb.define_name(nombre, f'=AJUSTES!$J${r + 2}')
    r = len(PARAMS) + 2
    aj.write(r, 8, 'CALCULADO CON TUS DATOS (no se edita)', cab)
    aj.write(r, 9, '', cab)
    aj.write(r, 10, '', cab)
    calc_f = L.fmt(border=1, border_color=LINE, align='center', font_color=NAVY)
    for k, (et, formula, nf, nota) in enumerate([
            ('Ruido del CMJ · altura (cm)', '=IF(CALC!B40="","—",CALC!B40)', '0.00',
             '=IF(CALC!B40="","Hacen falta al menos 3 intentos repetidos (dos saltos el mismo día).",'
             '"Variación entre intentos del mismo día, con todos los porteros ("&CALC!B42&" comparaciones). Un cambio menor es ruido.")'),
            ('Ruido del CMJ · RSI-mod (m/s)', '=IF(CALC!B41="","—",CALC!B41)', '0.000',
             '=IF(CALC!B41="","Hacen falta al menos 3 intentos repetidos.","Igual, para el RSI-mod ("&CALC!B43&" comparaciones).")')]):
        aj.write(r + 1 + k, 8, et, celda_l)
        aj.write_formula(r + 1 + k, 9, formula, L.fmt(border=1, border_color=LINE, align='center', font_color=NAVY, num_format=nf))
        aj.write_formula(r + 1 + k, 10, nota, L.fmt(font_color=MUTED, text_wrap=True))
    aj.write(r + 4, 8, 'Umbral de cambio real de cada portero = el mayor entre su SWC y el ruido. Lo ves en el PANEL.',
             L.fmt(italic=True, font_color=MUTED))
    aj.write(r + 5, 8, 'Para añadir un portero, escríbelo en PORTEROS. Para quitarlo sin perder sus datos, pon «No» en ACTIVO.',
             L.fmt(italic=True, font_color=MUTED))
    for nombre, letra in [('Porteros', 'A'), ('Microciclos', 'C'), ('Tipos', 'E'), ('Ejercicios', 'G')]:
        wb.define_name(nombre, f'=OFFSET(AJUSTES!${letra}$2,0,0,MAX(1,COUNTA(AJUSTES!${letra}$2:${letra}$40)),1)')
    wb.define_name('PorterosActivos', '=OFFSET(CALC!$R$2,0,0,MAX(1,SUMPRODUCT(--(CALC!$R$2:$R$41<>""))),1)')

    # ── CALC (oculta): todo lo del portero y la fecha del PANEL ──
    calc = wb.add_worksheet('CALC')
    calc.hide()
    wb.define_name('Sel', '=PANEL!$C$4')
    wb.define_name('FechaRef', '=PANEL!$H$4')
    def nz(expr):  # MAXIFS/MINIFS dan 0 si no hay nada: lo convierto en ""
        return f'IFERROR(1/(1/({expr})),"")'
    filas_calc = [
        ('Fecha último wellness', nz(f'MAXIFS({W["A"]},{W["B"]},Sel,{W["A"]},"<="&FechaRef,{W["K"]},">=6")'), False),
        ('Readiness', f'IF(B1="","",AVERAGEIFS({W["L"]},{W["B"]},Sel,{W["A"]},B1))', False),
        ('Media de referencia', f'IFERROR(AVERAGEIFS({W["L"]},{W["B"]},Sel,{W["A"]},">="&(B1-DiasRef),{W["A"]},"<"&B1,{W["K"]},">=6"),"")', False),
        ('DE de referencia', f'IF(B1="","",IFERROR(STDEV.S(IF(({W["B"]}=Sel)*({W["A"]}>=B1-DiasRef)*({W["A"]}<B1)*ISNUMBER({W["K"]}),{W["L"]})),""))', True),
        ('Días de referencia', f'IF(B1="",0,COUNTIFS({W["B"]},Sel,{W["A"]},">="&(B1-DiasRef),{W["A"]},"<"&B1,{W["K"]},">=6"))', False),
        ('z readiness', 'IF(OR(B2="",B3="",B4="",B5<5),"",IF(N(B4)=0,"",(B2-B3)/B4))', False),
        ('Dolor muscular (último)', f'IF(B1="","",AVERAGEIFS({W["H"]},{W["B"]},Sel,{W["A"]},B1))', False),
        ('Molestia (7 días)', f'IFERROR(LOOKUP(2,1/(({W["B"]}=Sel)*({W["A"]}<=FechaRef)*({W["A"]}>=FechaRef-6)*({W["J"]}<>"")),{W["J"]}),"")', False),
        ('Fecha molestia', f'IFERROR(LOOKUP(2,1/(({W["B"]}=Sel)*({W["A"]}<=FechaRef)*({W["A"]}>=FechaRef-6)*({W["J"]}<>"")),{W["A"]}),"")', False),
        ('Carga 7 días', f'SUMIFS({C["I"]},{C["C"]},Sel,{C["B"]},">="&(FechaRef-6),{C["B"]},"<="&FechaRef)', False),
        ('Carga 7 días anteriores', f'SUMIFS({C["I"]},{C["C"]},Sel,{C["B"]},">="&(FechaRef-13),{C["B"]},"<="&(FechaRef-7))', False),
        ('Monotonía', 'IF(B10=0,"",IFERROR(AVERAGE(E2:E8)/STDEV.S(E2:E8),""))', False),
        ('Strain', 'IF(B12="","",B10*B12)', False),
        ('Fecha último RPE', nz(f'MAXIFS({C["B"]},{C["C"]},Sel,{C["B"]},"<="&FechaRef,{C["G"]},">=0")'), False),
        ('Último RPE', f'IF(B14="","",AVERAGEIFS({C["G"]},{C["C"]},Sel,{C["B"]},B14))', False),
    ]
    def bloque_salto(b, v, dia, fila_ruido):
        """b: fila (1-based) donde empieza el bloque · v: rango de la variable · dia: rango auxiliar «día nº» de esa variable."""
        ultimo_base = nz(f'MAXIFS({J["A"]},{J["B"]},Sel,{dia},NBase)')
        return [
            ('Fecha último', nz(f'MAXIFS({J["A"]},{J["B"]},Sel,{J["A"]},"<="&FechaRef,{v},">0")'), False),
            ('Último (media del día)', f'IF(B{b}="","",AVERAGEIFS({v},{J["B"]},Sel,{J["A"]},B{b},{v},">0"))', False),
            ('Nº de días de test', f'MAXIFS({dia},{J["B"]},Sel)', False),
            ('Último día de la línea base', f'IF(B{b + 2}<NBase,"",{ultimo_base})', False),
            ('Línea base', f'IF(B{b + 3}="","",AVERAGEIFS({v},{J["B"]},Sel,{dia},"<="&NBase))', False),
            ('Umbral de cambio real', f'IF(B{b + 2}<NBase+1,"",MAX(FactorSWC*STDEV.S(IF(({J["B"]}=Sel)*({v}>0),{v})),N(B{fila_ruido})))', True),
            ('Cambio vs base', f'IF(OR(B{b + 1}="",B{b + 4}=""),"",B{b + 1}-B{b + 4})', False),
            ('Mejor de la temporada', nz(f'MAXIFS({v},{J["B"]},Sel)'), False),
        ]
    filas_calc += bloque_salto(16, J['D'], J['P'], 40)         # 16-23 CMJ altura
    filas_calc += bloque_salto(24, J['E'], J['S'], 41)         # 24-31 RSI-mod
    filas_calc += [
        ('DJ fecha último', nz(f'MAXIFS({DJ["A"]},{DJ["B"]},Sel,{DJ["A"]},"<="&FechaRef,{DJ["E"]},">0")'), False),          # 32
        ('DJ RSI último', f'IF(B32="","",AVERAGEIFS({DJ["E"]},{DJ["B"]},Sel,{DJ["A"]},B32))', False),                       # 33
        ('DJ cajón', f'IF(B32="","",AVERAGEIFS({DJ["D"]},{DJ["B"]},Sel,{DJ["A"]},B32))', False),                           # 34
        ('DJ mejor RSI', nz(f'MAXIFS({DJ["E"]},{DJ["B"]},Sel)'), False),                                                    # 35
        ('Abalakov fecha último', nz(f'MAXIFS({AB["A"]},{AB["B"]},Sel,{AB["A"]},"<="&FechaRef,{AB["D"]},">0")'), False),   # 36
        ('Abalakov último', f'IF(B36="","",AVERAGEIFS({AB["D"]},{AB["B"]},Sel,{AB["A"]},B36))', False),                    # 37
        ('Abalakov mejor', nz(f'MAXIFS({AB["D"]},{AB["B"]},Sel)'), False),                                                  # 38
        ('Ítem en rojo (último wellness)',
         f'IF(B1="","",IFERROR(LOOKUP(2,1/(({W["B"]}=Sel)*({W["A"]}=B1)*({W["M"]}<>"")),{W["M"]}),""))', False),           # 39
        ('Ruido CMJ altura (todos)', 'IF(B42<3,"",SQRT(SUM(' + J['Q'] + ')/B42))', False),                                # 40
        ('Ruido CMJ RSI-mod (todos)', 'IF(B43<3,"",SQRT(SUM(' + J['T'] + ')/B43))', False),                               # 41
        ('Comparaciones del ruido (altura)', f'COUNTIF({J["D"]},">0")-ROUND(SUM({J["O"]}),0)', False),                      # 42
        ('Comparaciones del ruido (RSI)', f'COUNTIF({J["E"]},">0")-ROUND(SUM({J["R"]}),0)', False),                         # 43
    ]
    calc.set_column(0, 0, 26)
    calc.set_column(1, 1, 14)
    for i, (etiqueta, formula, matriz) in enumerate(filas_calc):
        calc.write(i, 0, etiqueta)
        if matriz:
            calc.write_array_formula(i, 1, i, 1, '{=' + formula + '}')
        else:
            calc.write_formula(i, 1, '=' + formula)
    # cargas diarias de los 7 días (para la monotonía)
    for k in range(7):
        calc.write_formula(1 + k, 3, f'=FechaRef-{6 - k}', L.fmt(num_format='dd/mm'))
        calc.write_formula(1 + k, 4, f'=SUMIFS({C["I"]},{C["C"]},Sel,{C["B"]},D{2 + k})')
    # gráficos: readiness 28 días (G:I), carga 8 semanas (K:L), CMJ últimos 25 tests (N:P)
    calc.write_row(0, 6, ['Día', 'Readiness', 'Su media'])
    for k in range(28):
        r = 1 + k
        calc.write_formula(r, 6, f'=FechaRef-{27 - k}', L.fmt(num_format='dd/mm'))
        calc.write_formula(r, 7, f'=IFERROR(AVERAGEIFS({W["L"]},{W["B"]},Sel,{W["A"]},G{r + 1},{W["K"]},">=6"),NA())')
        calc.write_formula(r, 8, '=IF($B$3="",NA(),$B$3)')
    calc.write_row(0, 10, ['Semana (lunes)', 'sRPE'])
    for k in range(8):
        r = 1 + k
        calc.write_formula(r, 10, f'=FechaRef-WEEKDAY(FechaRef,2)+1-7*{7 - k}', L.fmt(num_format='dd/mm'))
        calc.write_formula(r, 11, f'=SUMIFS({C["I"]},{C["C"]},Sel,{C["B"]},">="&K{r + 1},{C["B"]},"<="&(K{r + 1}+6))')
    calc.write_row(0, 13, ['Día de test', 'Altura CMJ', 'RSI-mod'])
    for k in range(25, 0, -1):  # fila 26 = último día; cada fila de arriba, el día de test anterior
        r = k  # 0-based
        if k == 25:
            dia = f'=IFERROR(1/(1/MAXIFS({J["A"]},{J["B"]},Sel,{J["D"]},">0",{J["A"]},"<="&FechaRef)),NA())'
        else:
            dia = f'=IF(ISNA(N{r + 2}),NA(),IFERROR(1/(1/MAXIFS({J["A"]},{J["B"]},Sel,{J["D"]},">0",{J["A"]},"<"&N{r + 2})),NA()))'
        calc.write_formula(r, 13, dia, L.fmt(num_format='dd/mm'))
        calc.write_formula(r, 14, f'=IF(ISNA(N{r + 1}),NA(),AVERAGEIFS({J["D"]},{J["B"]},Sel,{J["A"]},N{r + 1},{J["D"]},">0"))')
        calc.write_formula(r, 15, f'=IF(ISNA(N{r + 1}),NA(),IFERROR(AVERAGEIFS({J["E"]},{J["B"]},Sel,{J["A"]},N{r + 1},{J["E"]},">0"),NA()))')
    calc.write(0, 17, 'Porteros activos')
    for k in range(40):
        calc.write_array_formula(1 + k, 17, 1 + k, 17,
                                 '{=IFERROR(INDEX(AJUSTES!$A$2:$A$40,SMALL(IF((AJUSTES!$A$2:$A$40<>"")*(AJUSTES!$B$2:$B$40<>"No"),'
                                 f'ROW(AJUSTES!$A$2:$A$40)-1),{k + 1})),"")}}')

    construir_panel(L, panel, listas, hoy)
    construir_equipo(L, equipo, hoy)
    inicio = min([f[0] for f in datos['wellness'] + datos['cmj'] if isinstance(f[0], dt.datetime)] + [dt.datetime.now()]).date()
    construir_comparar(L, comparar, listas, hoy, inicio)
    construir_progreso(L, progreso, listas, inicio)
    panel.activate()
    wb.close()


# ── COMPARAR: dos porteros, cualquier métrica, rango de fechas, mejores y peores marcas ──
# (nombre, hoja, columna valor, columna fecha, columna portero, columna criterio o None, criterio, mejor = max|min, formato)
METRICAS = [
    ('CMJ · altura (cm)', 'CMJ', 'D', 'A', 'B', None, '', 'max', '1'),
    ('CMJ · RSI-mod (m/s)', 'CMJ', 'E', 'A', 'B', None, '', 'max', '2'),
    ('Abalakov · altura (cm)', 'ABALAKOV', 'D', 'A', 'B', None, '', 'max', '1'),
    ('Squat jump · altura (cm)', 'SQUAT JUMP', 'D', 'A', 'B', None, '', 'max', '1'),
    ('Drop jump 40 cm · RSI (m/s)', 'DROP JUMP', 'E', 'A', 'B', 'D', '40', 'max', '2'),
    ('Readiness (%)', 'WELLNESS', 'L', 'A', 'B', None, '', 'max', 'pct'),
    ('Horas de sueño', 'WELLNESS', 'D', 'A', 'B', None, '', 'max', '1'),
    ('Sentadilla · 1RM (kg)', 'FUERZA', 'K', 'A', 'B', 'D', 'Sentadilla', 'max', '1'),
    ('Press banca · 1RM (kg)', 'FUERZA', 'K', 'A', 'B', 'D', 'Press banca', 'max', '1'),
    ('Perfil F-V · Pmax (W/kg)', 'PERFIL F-V', 'F', 'A', 'B', None, '', 'max', '1'),
    ('Perfil F-V · F0 (N/kg)', 'PERFIL F-V', 'D', 'A', 'B', None, '', 'max', '1'),
    ('Unipodal · asimetría (%)', 'UNIPODAL', 'N', 'A', 'B', None, '', 'min', '1'),
]
NUM = '>=-1E9'  # criterio «es un número» (excluye vacíos y textos)


def _crit(m):
    """Par (rango, criterio) del filtro de la métrica; sin filtro, «es un número» sobre la propia columna."""
    nombre, hoja, v, f, p, c, cv, *_ = m
    return (rng(hoja, c), f'"{cv}"') if c else (rng(hoja, v), f'"{NUM}"')


def nombres_metrica(wb, pre, celda):
    """Nombres {pre}Val, {pre}Fecha, {pre}Por, {pre}Crit (rangos de la métrica elegida en `celda`) y {pre}CV, {pre}Dir, {pre}Fmt."""
    n = len(METRICAS)
    wb.define_name(f'{pre}K', f'=MAX(1,IFERROR(MATCH({celda},CALC2!$A$2:$A${n + 1},0),1))')
    for nombre, idx in [('Val', 2), ('Fecha', 3), ('Por', 4)]:
        wb.define_name(pre + nombre, f'=CHOOSE({pre}K,' + ','.join(rng(m[1], m[idx]) for m in METRICAS) + ')')
    wb.define_name(f'{pre}Crit', f'=CHOOSE({pre}K,' + ','.join(_crit(m)[0] for m in METRICAS) + ')')
    for nombre, letra in [('CV', 'D'), ('Dir', 'B'), ('Fmt', 'C')]:
        wb.define_name(pre + nombre, f'=INDEX(CALC2!${letra}$2:${letra}${n + 1},{pre}K)')


def meses_temporada(inicio):
    """12 meses desde el mes de `inicio`: [(etiqueta, primer día, primer día del mes siguiente)]."""
    nombres = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic']
    out, y, m = [], inicio.year, inicio.month
    for _ in range(12):
        y2, m2 = (y + 1, 1) if m == 12 else (y, m + 1)
        out.append((f'{nombres[m - 1]} {str(y)[2:]}', dt.date(y, m, 1), dt.date(y2, m2, 1)))
        y, m = y2, m2
    return out


def bloque_primeros_ultimos(hoja, fila, pre, P, extra=''):
    """Escribe en `hoja` (fila 0-based, columnas O:V) los valores de los 3 primeros y los 3 últimos registros (intentos) del
    portero P y sus medias. Orden: fecha y, dentro del mismo día, el orden de las filas. extra: condición añadida en forma
    de producto, p. ej. '*(cmpFecha>=cmpDesde)'. Devuelve las referencias (media primeros, media últimos)."""
    ok = (f'({pre}Por={P})*ISNUMBER({pre}Val)*IF({pre}CV="{NUM}",ISNUMBER({pre}Crit),{pre}Crit&""={pre}CV&""){extra}')
    clave = f'({pre}Fecha+ROW({pre}Fecha)/1000000)'
    r = fila + 1
    for j, (fx, k) in enumerate([('SMALL', 1), ('SMALL', 2), ('SMALL', 3), ('LARGE', 1), ('LARGE', 2), ('LARGE', 3)]):
        hoja.write_array_formula(fila, 14 + j, fila, 14 + j,
                                 f'{{=IFERROR(INDEX({pre}Val,MATCH({fx}(IF({ok},{clave}),{k}),{clave},0)),"")}}')
    hoja.write_formula(fila, 20, f'=IF(COUNT(O{r}:Q{r})=0,"",AVERAGE(O{r}:Q{r}))')
    hoja.write_formula(fila, 21, f'=IF(COUNT(R{r}:T{r})=0,"",AVERAGE(R{r}:T{r}))')
    return f'U{r}', f'V{r}'


def construir_comparar(L, ws, listas, hoy, inicio):
    wb = L.wb
    calc2 = wb.add_worksheet('CALC2')
    calc2.hide()
    n = len(METRICAS)
    calc2.write_row(0, 0, ['Métrica', 'Mejor', 'Formato', 'Criterio'])
    for i, m in enumerate(METRICAS):
        calc2.write_row(1 + i, 0, [m[0], m[7], m[8], m[6] if m[5] else NUM])
    wb.define_name('Metricas', f'=CALC2!$A$2:$A${n + 1}')
    nombres_metrica(wb, 'cmp', 'COMPARAR!$I$4')
    nombres_metrica(wb, 'prg', 'PROGRESO!$G$4')
    wb.define_name('cmpDesde', '=IF(COMPARAR!$N$4="",0,COMPARAR!$N$4)')
    wb.define_name('cmpHasta', '=IF(COMPARAR!$N$5="",2958465,COMPARAR!$N$5)')
    nz = lambda e: f'IFERROR(1/(1/({e})),"")'

    # ── Cabecera y selectores ──
    ws.hide_gridlines(2)
    ws.set_column(0, 0, 2)
    ws.set_column(1, 1, 26)
    ws.set_column(2, 13, 11.5)
    ws.set_column(14, 14, 2)
    ws.set_row(0, 34)
    banda = L.fmt(bold=True, font_size=18, font_color='#FFFFFF', bg_color=NAVY, valign='vcenter', indent=1)
    ws.merge_range('B1:N1', "COMPARAR PORTEROS · FC L'ESCALA 26/27", banda)
    ws.merge_range('B2:N2', 'Elige dos porteros, una métrica y, si quieres, un rango de fechas (vacío = toda la temporada). '
                   'Mejor y peor son el mejor y el peor intento; último y media, la media de cada día de test.',
                   L.fmt(italic=True, font_color=MUTED, font_size=9))
    et = L.fmt(font_color=MUTED, align='right', valign='vcenter')
    sel = L.fmt(bold=True, font_color=NAVY, bg_color='#FFF8E1', border=1, border_color=NAVY, valign='vcenter')
    sel_f = L.fmt(bold=True, font_color=NAVY, bg_color='#FFF8E1', border=1, border_color=NAVY, num_format='dd/mm/yyyy', align='center')
    activos = [p for p in listas['porteros'] if (listas.get('activos', {}).get(p) or 'Sí') != 'No'] or ['']
    ws.set_row(3, 22)
    ws.set_row(4, 22)
    ws.write('B4', 'Portero A', et)
    ws.merge_range('C4:D4', activos[0], sel)
    ws.write('E4', 'Portero B', et)
    ws.merge_range('F4:G4', activos[1] if len(activos) > 1 else activos[0], sel)
    ws.write('H4', 'Métrica', et)
    ws.merge_range('I4:K4', METRICAS[0][0], sel)
    ws.write('M4', 'Desde', et)
    ws.write_blank('N4', None, sel_f)
    ws.write('M5', 'Hasta', et)
    ws.write_blank('N5', None, sel_f)
    for c in ('C4', 'F4'):
        ws.data_validation(c, {'validate': 'list', 'source': '=PorterosActivos'})
    ws.data_validation('I4', {'validate': 'list', 'source': '=Metricas'})
    for c in ('N4', 'N5'):
        ws.data_validation(c, {'validate': 'date', 'criteria': '>', 'value': dt.date(2000, 1, 1), 'ignore_blank': True})

    # ── Tarjetas de estadísticos (filas 7-17) ──
    cab_a = L.fmt(bold=True, font_color='#FFFFFF', bg_color=NAVY, align='center', valign='vcenter')
    cab_b = L.fmt(bold=True, font_color='#FFFFFF', bg_color='#C55A11', align='center', valign='vcenter')
    ws.set_row(6, 22)
    ws.write('B7', '', L.fmt(bg_color=NAVY))
    ws.merge_range('C7:E7', '', cab_a)
    ws.write_formula('C7', '=$C$4', cab_a)
    ws.merge_range('F7:H7', '', cab_b)
    ws.write_formula('F7', '=$F$4', cab_b)
    tail = lambda P: f'cmpCrit,cmpCV,cmpFecha,">="&cmpDesde,cmpFecha,"<="&cmpHasta,cmpPor,{P},cmpVal,"{NUM}"'
    filas = [
        ('Mejor', lambda P, c: f'=IF(cmpDir="max",{nz(f"MAXIFS(cmpVal,{tail(P)})")},{nz(f"MINIFS(cmpVal,{tail(P)})")})', 'v'),
        ('   cuándo', lambda P, c: f'=IF({c}8="","",{nz(f"MINIFS(cmpFecha,{tail(P)},cmpVal,{c}8)")})', 'f'),
        ('Peor', lambda P, c: f'=IF(cmpDir="max",{nz(f"MINIFS(cmpVal,{tail(P)})")},{nz(f"MAXIFS(cmpVal,{tail(P)})")})', 'v'),
        ('   cuándo', lambda P, c: f'=IF({c}10="","",{nz(f"MINIFS(cmpFecha,{tail(P)},cmpVal,{c}10)")})', 'f'),
        ('Último (media del día)', lambda P, c: f'=IF({c}13="","",AVERAGEIFS(cmpVal,cmpPor,{P},cmpFecha,{c}13,cmpVal,"{NUM}",cmpCrit,cmpCV))', 'v'),
        ('   cuándo', lambda P, c: f'={nz(f"MAXIFS(cmpFecha,{tail(P)})")}', 'f'),
        ('Media', lambda P, c: f'=IFERROR(AVERAGEIFS(cmpVal,{tail(P)}),"")', 'v'),
        ('Nº de registros', lambda P, c: f'=COUNTIFS({tail(P)})', 'n'),
        ('Último respecto a su mejor', lambda P, c: f'=IF(OR({c}12="",{c}8=""),"",IF(cmpDir="max",{c}12/{c}8,{c}8/{c}12))', 'p'),
        ('Último respecto a su media', lambda P, c: f'=IF(OR({c}12="",{c}14=""),"",{c}12-{c}14)', 'd'),
    ]
    base = dict(border=1, border_color=LINE, align='center', valign='vcenter')
    fmts = {'v': L.fmt(bold=True, font_size=13, font_color=INK, num_format='0.00', **base),
            'f': L.fmt(font_color=MUTED, num_format='dd/mm/yyyy', **base),
            'n': L.fmt(font_color=INK, **base),
            'p': L.fmt(bold=True, num_format='0%', **base),
            'd': L.fmt(bold=True, num_format='+0.00;-0.00;0.00', **base)}
    etq = L.fmt(border=1, border_color=LINE, font_color=INK, valign='vcenter', indent=1)
    for i, (et_, formula, tipo) in enumerate(filas):
        r = 7 + i
        ws.set_row(r, 20 if tipo != 'f' else 16)
        ws.write(r, 1, et_, etq if tipo != 'f' else L.fmt(border=1, border_color=LINE, font_color=MUTED, font_size=9, indent=1))
        for c0, P, letra in [(2, '$C$4', 'C'), (5, '$F$4', 'F')]:
            ws.merge_range(r, c0, r, c0 + 2, '', fmts[tipo])
            ws.write_formula(r, c0, formula(P, letra), fmts[tipo])
    # formato del número según la métrica
    for rango in ('C8:H8', 'C10:H10', 'C12:H12', 'C14:H14', 'C17:H17'):
        ws.conditional_format(rango, {'type': 'formula', 'criteria': '=cmpFmt="pct"', 'format': wb.add_format({'num_format': '0%' if rango != 'C17:H17' else '+0%;-0%;0%'})})
        ws.conditional_format(rango, {'type': 'formula', 'criteria': '=cmpFmt="1"', 'format': wb.add_format({'num_format': '0.0' if rango != 'C17:H17' else '+0.0;-0.0;0.0'})})
    semaforo = [('>=', 0.98, VERDE_BG, VERDE), ('between', (0.95, 0.98), AMBAR_BG, AMBAR), ('<', 0.95, ROJO_BG, ROJO)]
    for crit, val, bg, fc in semaforo:
        regla = {'type': 'cell', 'criteria': crit, 'format': wb.add_format({'bg_color': bg, 'font_color': fc})}
        regla.update({'minimum': val[0], 'maximum': val[1]} if crit == 'between' else {'value': val})
        ws.conditional_format('C16:H16', regla)
    for formula, fc in [('=AND(ISNUMBER(C17),IF(cmpDir="max",C17>0,C17<0))', VERDE), ('=AND(ISNUMBER(C17),IF(cmpDir="max",C17<0,C17>0))', ROJO)]:
        ws.conditional_format('C17:H17', {'type': 'formula', 'criteria': formula, 'format': wb.add_format({'font_color': fc})})
    # el mejor de los dos, en negrita con fondo
    for r in (8, 12, 14):
        for c, otro in (('C', 'F'), ('F', 'C')):
            ws.conditional_format(f'{c}{r}', {'type': 'formula', 'criteria': f'=AND(ISNUMBER({c}{r}),ISNUMBER({otro}{r}),'
                                  f'IF(cmpDir="max",{c}{r}>{otro}{r},{c}{r}<{otro}{r}))', 'format': wb.add_format({'bg_color': '#E8EEF8', 'font_color': NAVY})})
    # 3 primeros y 3 últimos días de test (dentro del rango de fechas) y progreso
    rango = '*(cmpFecha>=cmpDesde)*(cmpFecha<=cmpHasta)'
    refs = [bloque_primeros_ultimos(calc2, 1 + i, 'cmp', P, rango) for i, P in enumerate(('COMPARAR!$C$4', 'COMPARAR!$F$4'))]
    prog_f = L.fmt(bold=True, font_size=13, num_format='+0%;-0%;0%', **base)
    for i, (et_, fmt_) in enumerate([('Media de sus 3 primeros tests', fmts['v']), ('Media de sus 3 últimos tests', fmts['v']),
                                     ('Progreso (+ = mejora)', prog_f)]):
        r = 17 + i
        ws.set_row(r, 22)
        ws.write(r, 1, et_, L.fmt(border=1, border_color=LINE, font_color=INK, valign='vcenter', indent=1, bold=i == 2,
                                  bg_color='#EEF3FA'))
        for c0, (pri, ult) in zip((2, 5), refs):
            if i == 0:
                fx = f'=IF(CALC2!{pri}="","",CALC2!{pri})'
            elif i == 1:
                fx = f'=IF(CALC2!{ult}="","",CALC2!{ult})'
            else:
                a_, b_ = f'{col(c0 + 1)}18', f'{col(c0 + 1)}19'
                fx = f'=IF(OR({a_}="",{b_}="",N({a_})=0,N({b_})=0),"",IF(cmpDir="max",{b_}/{a_}-1,{a_}/{b_}-1))'
            ws.merge_range(r, c0, r, c0 + 2, '', fmt_)
            ws.write_formula(r, c0, fx, fmt_)
    for rango_ in ('C18:H19',):
        ws.conditional_format(rango_, {'type': 'formula', 'criteria': '=cmpFmt="pct"', 'format': wb.add_format({'num_format': '0%'})})
        ws.conditional_format(rango_, {'type': 'formula', 'criteria': '=cmpFmt="1"', 'format': wb.add_format({'num_format': '0.0'})})
    ws.conditional_format('C20:H20', {'type': 'cell', 'criteria': '>', 'value': 0.005, 'format': wb.add_format({'bg_color': VERDE_BG, 'font_color': VERDE})})
    ws.conditional_format('C20:H20', {'type': 'cell', 'criteria': '<', 'value': -0.005, 'format': wb.add_format({'bg_color': ROJO_BG, 'font_color': ROJO})})
    ws.merge_range('B21:H21', '«Último respecto a su mejor»: verde desde el 98 %, ámbar 95-98 %, rojo por debajo. En azul, el mejor de los dos. '
                   'Progreso = media de sus 3 últimos tests (intentos) frente a sus 3 primeros (en asimetría, bajar es mejorar).',
                   L.fmt(italic=True, font_color=MUTED, font_size=8))

    # ── Serie de la evolución (CALC2 G:I) y datos del gráfico de barras (K:M) ──
    calc2.write_row(0, 6, ['Día', 'A', 'B'])
    PUNTOS = 120
    for k in range(PUNTOS):
        r = 1 + k
        prev = '">="&cmpDesde' if k == 0 else f'">"&G{r}'
        sig = lambda P: (f'IFERROR(1/(1/MINIFS(cmpFecha,cmpFecha,{prev},cmpFecha,"<="&cmpHasta,cmpPor,{P},cmpVal,"{NUM}",'
                         f'cmpCrit,cmpCV)),9E9)')
        dia = f'MIN({sig("COMPARAR!$C$4")},{sig("COMPARAR!$F$4")})'
        guard = '' if k == 0 else f'IF(ISNA(G{r}),NA(),'
        calc2.write_formula(r, 6, f'={guard}IF({dia}>=9E9,NA(),{dia}){")" if k else ""}', L.fmt(num_format='dd/mm/yy'))
        for c, P in ((7, 'COMPARAR!$C$4'), (8, 'COMPARAR!$F$4')):
            calc2.write_formula(r, c, f'=IF(ISNA($G{r + 1}),NA(),IFERROR(AVERAGEIFS(cmpVal,cmpFecha,$G{r + 1},cmpPor,{P},'
                                      f'cmpVal,"{NUM}",cmpCrit,cmpCV),NA()))')
    calc2.write_row(0, 10, ['', 'A', 'B'])
    for i, (et_, fila) in enumerate([('Mejor', 8), ('Último', 12), ('Media', 14)]):
        calc2.write(1 + i, 10, et_)
        calc2.write_formula(1 + i, 11, f'=IF(COMPARAR!C{fila}="",NA(),COMPARAR!C{fila})')
        calc2.write_formula(1 + i, 12, f'=IF(COMPARAR!F{fila}="",NA(),COMPARAR!F{fila})')

    azul, naranja = NAVY, '#C55A11'
    ch = wb.add_chart({'type': 'scatter', 'subtype': 'straight_with_markers'})
    for c, color, nombre in ((7, azul, '=COMPARAR!$C$4'), (8, naranja, '=COMPARAR!$F$4')):
        ch.add_series({'name': nombre, 'categories': ['CALC2', 1, 6, PUNTOS, 6], 'values': ['CALC2', 1, c, PUNTOS, c],
                       'line': {'color': color, 'width': 2.25}, 'marker': {'type': 'circle', 'size': 6,
                       'fill': {'color': color}, 'border': {'color': '#FFFFFF'}}})
    ch.set_title({'name': '=COMPARAR!$I$4', 'name_font': {'size': 12, 'color': NAVY, 'bold': True}})
    ch.set_x_axis({'num_format': 'dd/mm', 'num_font': {'size': 8, 'color': MUTED}, 'line': {'color': LINE},
                   'major_gridlines': {'visible': False}})
    ch.set_y_axis({'num_font': {'size': 8, 'color': MUTED}, 'major_gridlines': {'visible': True, 'line': {'color': '#EEF1F6'}},
                   'line': {'none': True}})
    ch.set_legend({'position': 'top', 'font': {'size': 9}})
    ch.set_chartarea({'border': {'color': LINE}})
    ch.show_na_as_empty_cell()
    ws.insert_chart('B42', ch, {'x_scale': 2.16, 'y_scale': 1.15})
    bar = wb.add_chart({'type': 'column'})
    for c, color, nombre in ((11, azul, '=COMPARAR!$C$4'), (12, naranja, '=COMPARAR!$F$4')):
        bar.add_series({'name': nombre, 'categories': ['CALC2', 1, 10, 3, 10], 'values': ['CALC2', 1, c, 3, c],
                        'fill': {'color': color}, 'gap': 80,
                        'data_labels': {'value': True, 'font': {'size': 8, 'color': INK}}})
    bar.set_title({'name': 'Mejor · último · media', 'name_font': {'size': 11, 'color': NAVY, 'bold': True}})
    bar.set_legend({'position': 'top', 'font': {'size': 9}})
    bar.set_y_axis({'visible': False, 'major_gridlines': {'visible': False}})
    bar.set_x_axis({'num_font': {'size': 9}, 'line': {'color': LINE}})
    bar.set_chartarea({'border': {'color': LINE}})
    ws.insert_chart('J7', bar, {'x_scale': 0.82, 'y_scale': 0.86})

    # ── Récords de la temporada (toda la temporada, todas las métricas) ──
    # ── Media por mes (barras) y primeros 3 frente a últimos 3 ──
    meses = meses_temporada(inicio)
    calc2.write_row(0, 23, ['Mes', 'A', 'B', 'desde', 'hasta'])
    for i, (et_, d1, d2) in enumerate(meses):
        r = 1 + i
        calc2.write(r, 23, et_)
        calc2.write_datetime(r, 26, dt.datetime.combine(d1, dt.time()))
        calc2.write_datetime(r, 27, dt.datetime.combine(d2, dt.time()))
        for c, P in ((24, 'COMPARAR!$C$4'), (25, 'COMPARAR!$F$4')):
            calc2.write_formula(r, c, f'=IFERROR(AVERAGEIFS(cmpVal,cmpPor,{P},cmpFecha,">="&$AA{r + 1},cmpFecha,"<"&$AB{r + 1},'
                                      f'cmpVal,"{NUM}",cmpCrit,cmpCV),NA())')
    calc2.write_row(4, 10, ['', 'A', 'B'])
    for i, (et_, fila) in enumerate([('3 primeros tests', 18), ('3 últimos tests', 19)]):
        calc2.write(5 + i, 10, et_)
        calc2.write_formula(5 + i, 11, f'=IF(COMPARAR!C{fila}="",NA(),COMPARAR!C{fila})')
        calc2.write_formula(5 + i, 12, f'=IF(COMPARAR!F{fila}="",NA(),COMPARAR!F{fila})')
    mes = wb.add_chart({'type': 'column'})
    for c, color, nombre in ((24, azul, '=COMPARAR!$C$4'), (25, naranja, '=COMPARAR!$F$4')):
        mes.add_series({'name': nombre, 'categories': ['CALC2', 1, 23, 12, 23], 'values': ['CALC2', 1, c, 12, c],
                        'fill': {'color': color}, 'gap': 60, 'overlap': -10})
    mes.set_title({'name': 'Media por mes', 'name_font': {'size': 11, 'color': NAVY, 'bold': True}})
    mes.set_legend({'position': 'top', 'font': {'size': 9}})
    mes.set_x_axis({'num_font': {'size': 9}, 'line': {'color': LINE}})
    mes.set_y_axis({'num_font': {'size': 8, 'color': MUTED}, 'major_gridlines': {'visible': True, 'line': {'color': '#EEF1F6'}},
                    'line': {'none': True}})
    mes.set_chartarea({'border': {'color': LINE}})
    mes.show_na_as_empty_cell()
    ws.insert_chart('B23', mes, {'x_scale': 1.42, 'y_scale': 1.2})
    pu = wb.add_chart({'type': 'column'})
    for c, color, nombre in ((11, azul, '=COMPARAR!$C$4'), (12, naranja, '=COMPARAR!$F$4')):
        pu.add_series({'name': nombre, 'categories': ['CALC2', 5, 10, 6, 10], 'values': ['CALC2', 5, c, 6, c],
                       'fill': {'color': color}, 'gap': 70, 'data_labels': {'value': True, 'font': {'size': 8}}})
    pu.set_title({'name': 'Primeros 3 tests frente a últimos 3', 'name_font': {'size': 11, 'color': NAVY, 'bold': True}})
    pu.set_legend({'position': 'top', 'font': {'size': 9}})
    pu.set_y_axis({'visible': False, 'major_gridlines': {'visible': False}})
    pu.set_chartarea({'border': {'color': LINE}})
    ws.insert_chart('J23', pu, {'x_scale': 0.82, 'y_scale': 1.2})

    r0 = 62
    ws.set_row(r0 - 1, 26)
    ws.merge_range(r0 - 1, 1, r0 - 1, 13, 'RÉCORDS DE LA TEMPORADA', L.fmt(bold=True, font_size=13, font_color='#FFFFFF', bg_color=NAVY,
                                                                           valign='vcenter', indent=1))
    ws.set_row(r0, 18)
    ws.set_row(r0 + 1, 28)
    ws.write(r0, 1, '', L.fmt(bg_color=NAVY_2))
    ws.merge_range(r0, 2, r0, 6, '', L.fmt(bold=True, font_color='#FFFFFF', bg_color=NAVY_2, align='center'))
    ws.write_formula(r0, 2, '=$C$4', L.fmt(bold=True, font_color='#FFFFFF', bg_color=NAVY_2, align='center'))
    ws.merge_range(r0, 7, r0, 11, '', L.fmt(bold=True, font_color='#FFFFFF', bg_color='#C55A11', align='center'))
    ws.write_formula(r0, 7, '=$F$4', L.fmt(bold=True, font_color='#FFFFFF', bg_color='#C55A11', align='center'))
    ws.merge_range(r0, 12, r0 + 1, 13, 'Mejor del equipo', L.fmt(bold=True, font_size=9, font_color='#FFFFFF',
                   bg_color=NAVY_2, align='center', valign='vcenter'))
    for c0, bg in ((2, NAVY_2), (7, '#C55A11')):
        for j, h in enumerate(['Mejor', 'Fecha', 'Último', 'Fecha', '% de su mejor']):
            ws.write(r0 + 1, c0 + j, h, L.fmt(bold=True, font_size=9, font_color='#FFFFFF', bg_color=bg, align='center',
                                               valign='vcenter', text_wrap=True))
    ws.write(r0 + 1, 1, 'Métrica', L.fmt(bold=True, font_size=9, font_color='#FFFFFF', bg_color=NAVY_2, valign='vcenter', indent=1))
    for i, m in enumerate(METRICAS):
        r = r0 + 2 + i
        nombre, hoja, v, f, p, c, cv, mejor, fm = m
        V, F, P = rng(hoja, v), rng(hoja, f), rng(hoja, p)
        CR, CV = _crit(m)
        nf = {'1': '0.0', '2': '0.00', 'pct': '0%'}[fm]
        zebra = '#F7F9FC' if i % 2 else '#FFFFFF'
        b = dict(border=1, border_color=LINE, align='center', bg_color=zebra)
        ws.set_row(r, 19)
        ws.write(r, 1, nombre, L.fmt(border=1, border_color=LINE, bg_color=zebra, indent=1, bold=True, font_color=INK))
        mx, mn = ('MAXIFS', 'MINIFS') if mejor == 'max' else ('MINIFS', 'MAXIFS')
        for c0, sel_ in ((2, '$C$4'), (7, '$F$4')):
            L_ = col(c0 + 1)
            ws.write_formula(r, c0, f'={nz(f"{mx}({V},{P},{sel_},{CR},{CV})")}', L.fmt(bold=True, num_format=nf, **b))
            ws.write_formula(r, c0 + 1, f'=IF({L_}{r + 1}="","",{nz(f"MINIFS({F},{P},{sel_},{V},{L_}{r + 1},{CR},{CV})")})',
                             L.fmt(num_format='dd/mm/yy', font_color=MUTED, font_size=9, **b))
            fu = f'{col(c0 + 4)}{r + 1}'
            ws.write_formula(r, c0 + 3, f'={nz(f"MAXIFS({F},{P},{sel_},{V},\"{NUM}\",{CR},{CV})")}',
                             L.fmt(num_format='dd/mm/yy', font_color=MUTED, font_size=9, **b))
            ws.write_formula(r, c0 + 2, f'=IF({fu}="","",AVERAGEIFS({V},{P},{sel_},{F},{fu},{V},"{NUM}",{CR},{CV}))', L.fmt(num_format=nf, **b))
            ul, me = f'{col(c0 + 3)}{r + 1}', f'{L_}{r + 1}'
            pct = f'{ul}/{me}' if mejor == 'max' else f'{me}/{ul}'
            ws.write_formula(r, c0 + 4, f'=IF(OR({ul}="",{me}="",N({me})=0,N({ul})=0),"",{pct})', L.fmt(bold=True, num_format='0%', **b))
        a_, b_ = f'C{r + 1}', f'H{r + 1}'
        cmp = '>' if mejor == 'max' else '<'
        ws.merge_range(r, 12, r, 13, '', L.fmt(bold=True, font_color=NAVY, **b))
        ws.write_formula(r, 12, f'=IF(AND({a_}="",{b_}=""),"",IF({b_}="",$C$4,IF({a_}="",$F$4,IF({a_}{cmp}{b_},$C$4,'
                                f'IF({a_}={b_},"Empate",$F$4)))))', L.fmt(bold=True, font_color=NAVY, **b))
    fin = r0 + 2 + n
    for rango in (f'G{r0 + 3}:G{fin}', f'L{r0 + 3}:L{fin}'):
        for crit, val, bg, fc in semaforo:
            regla = {'type': 'cell', 'criteria': crit, 'format': wb.add_format({'bg_color': bg, 'font_color': fc})}
            regla.update({'minimum': val[0], 'maximum': val[1]} if crit == 'between' else {'value': val})
            ws.conditional_format(rango, regla)
    ws.merge_range(fin, 1, fin, 13, 'Mejor = mejor intento de la temporada. Último = media del último día de test. «% de su mejor»: verde desde el 98 %, '
                   'ámbar 95-98 %, rojo por debajo (en asimetría, menos es mejor). Drop jump solo desde 40 cm para no mezclar alturas.',
                   L.fmt(italic=True, font_color=MUTED, font_size=8, text_wrap=True))
    ws.set_row(fin, 24)
    ws.freeze_panes(5, 0)
    ws.set_landscape()
    ws.set_paper(9)
    ws.fit_to_pages(1, 0)


def construir_progreso(L, ws, listas, inicio):
    """Un portero frente a sí mismo: dos periodos, media por mes, últimos 12 días de test y primeros 3 frente a últimos 3."""
    wb = L.wb
    c3 = wb.add_worksheet('CALC3')
    c3.hide()
    nz = lambda e: f'IFERROR(1/(1/({e})),"")'
    azul, gris = NAVY, '#9AA6B8'
    ws.hide_gridlines(2)
    ws.set_column(0, 0, 2)
    ws.set_column(1, 1, 26)
    ws.set_column(2, 13, 11.5)
    ws.set_row(0, 34)
    ws.merge_range('B1:N1', 'PROGRESO INDIVIDUAL · CADA PORTERO FRENTE A SÍ MISMO',
                   L.fmt(bold=True, font_size=18, font_color='#FFFFFF', bg_color=NAVY, valign='vcenter', indent=1))
    ws.merge_range('B2:N2', 'Elige portero y métrica, y dos periodos para compararlo consigo mismo (vacío = sin límite). '
                   'La media por mes, los últimos 12 días de test y el progreso (3 primeros frente a 3 últimos tests) usan toda la temporada.',
                   L.fmt(italic=True, font_color=MUTED, font_size=9))
    et = L.fmt(font_color=MUTED, align='right', valign='vcenter')
    sel = L.fmt(bold=True, font_color=NAVY, bg_color='#FFF8E1', border=1, border_color=NAVY, valign='vcenter')
    sel_f = L.fmt(bold=True, font_color=NAVY, bg_color='#FFF8E1', border=1, border_color=NAVY, num_format='dd/mm/yyyy', align='center')
    activos = [p for p in listas['porteros'] if (listas.get('activos', {}).get(p) or 'Sí') != 'No'] or ['']
    for r in (3, 4):
        ws.set_row(r, 22)
    ws.write('B4', 'Portero', et)
    ws.merge_range('C4:D4', activos[0], sel)
    ws.data_validation('C4', {'validate': 'list', 'source': '=PorterosActivos'})
    ws.write('F4', 'Métrica', et)
    ws.merge_range('G4:I4', METRICAS[0][0], sel)
    ws.data_validation('G4', {'validate': 'list', 'source': '=Metricas'})
    meses = meses_temporada(inicio)
    p1 = (meses[0][1], meses[2][2] - dt.timedelta(days=1))
    p2 = (meses[3][1], meses[5][2] - dt.timedelta(days=1))
    ws.write('B5', 'Periodo 1 (desde · hasta)', et)
    ws.write_datetime('C5', dt.datetime.combine(p1[0], dt.time()), sel_f)
    ws.write_datetime('D5', dt.datetime.combine(p1[1], dt.time()), sel_f)
    ws.write('F5', 'Periodo 2', et)
    ws.write_datetime('G5', dt.datetime.combine(p2[0], dt.time()), sel_f)
    ws.write_datetime('H5', dt.datetime.combine(p2[1], dt.time()), sel_f)
    for c in ('C5', 'D5', 'G5', 'H5'):
        ws.data_validation(c, {'validate': 'date', 'criteria': '>', 'value': dt.date(2000, 1, 1), 'ignore_blank': True})

    P = 'PROGRESO!$C$4'
    base_t = f'prgCrit,prgCV,prgPor,{P},prgVal,"{NUM}"'
    per = lambda d, h: f'{base_t},prgFecha,">="&IF({d}="",0,{d}),prgFecha,"<="&IF({h}="",2958465,{h})'
    t1, t2 = per('PROGRESO!$C$5', 'PROGRESO!$D$5'), per('PROGRESO!$G$5', 'PROGRESO!$H$5')
    base = dict(border=1, border_color=LINE, align='center', valign='vcenter')
    v_f = L.fmt(bold=True, font_size=13, num_format='0.00', **base)
    n_f = L.fmt(**base)
    d_f = L.fmt(bold=True, num_format='+0.00;-0.00;0.00', **base)
    p_f = L.fmt(bold=True, num_format='+0%;-0%;0%', **base)
    cab = L.fmt(bold=True, font_color='#FFFFFF', bg_color=NAVY, align='center', valign='vcenter')
    cab2 = L.fmt(bold=True, font_color='#FFFFFF', bg_color=gris, align='center', valign='vcenter')
    etq = L.fmt(border=1, border_color=LINE, font_color=INK, valign='vcenter', indent=1)
    ws.set_row(6, 22)
    ws.write('B7', 'Periodo 1 frente a periodo 2', L.fmt(bold=True, font_color='#FFFFFF', bg_color=NAVY, indent=1, valign='vcenter'))
    ws.merge_range('C7:D7', 'Periodo 1', cab2)
    ws.merge_range('E7:F7', 'Periodo 2', cab)
    ws.write('G7', 'Cambio', cab)
    ws.write('H7', 'Cambio (%)', cab)
    stats = [('Mejor', lambda t: f'=IF(prgDir="max",{nz(f"MAXIFS(prgVal,{t})")},{nz(f"MINIFS(prgVal,{t})")})', True),
             ('Media', lambda t: f'=IFERROR(AVERAGEIFS(prgVal,{t}),"")', True),
             ('Peor', lambda t: f'=IF(prgDir="max",{nz(f"MINIFS(prgVal,{t})")},{nz(f"MAXIFS(prgVal,{t})")})', True),
             ('Nº de registros', lambda t: f'=COUNTIFS({t})', False)]
    for i, (et_, fx, valor) in enumerate(stats):
        r = 7 + i
        ws.set_row(r, 22)
        ws.write(r, 1, et_, etq)
        for c0, t in ((2, t1), (4, t2)):
            ws.merge_range(r, c0, r, c0 + 1, '', v_f if valor else n_f)
            ws.write_formula(r, c0, fx(t), v_f if valor else n_f)
        a_, b_ = f'C{r + 1}', f'E{r + 1}'
        if valor:
            ws.write_formula(r, 6, f'=IF(OR({a_}="",{b_}=""),"",{b_}-{a_})', d_f)
            ws.write_formula(r, 7, f'=IF(OR({a_}="",{b_}="",N({a_})=0),"",IF(prgDir="max",{b_}/{a_}-1,{a_}/{b_}-1))', p_f)
        else:
            ws.write_formula(r, 6, f'=IF(OR({a_}="",{b_}=""),"",{b_}-{a_})', L.fmt(num_format='+0;-0;0', **base))
            ws.write(r, 7, '', n_f)
    # bloque temporada
    ws.set_row(12, 22)
    ws.merge_range('B13:H13', 'Toda la temporada', L.fmt(bold=True, font_color='#FFFFFF', bg_color=NAVY, indent=1, valign='vcenter'))
    pri, ult = bloque_primeros_ultimos(c3, 1, 'prg', P)
    tt = base_t
    temporada = [
        ('Mejor marca', f'=IF(prgDir="max",{nz(f"MAXIFS(prgVal,{tt})")},{nz(f"MINIFS(prgVal,{tt})")})', v_f),
        ('   cuándo', f'=IF(C14="","",{nz(f"MINIFS(prgFecha,{tt},prgVal,C14)")})', L.fmt(font_color=MUTED, num_format='dd/mm/yyyy', **base)),
        ('Media de sus 3 primeros tests', f'=IF(CALC3!{pri}="","",CALC3!{pri})', v_f),
        ('Media de sus 3 últimos tests', f'=IF(CALC3!{ult}="","",CALC3!{ult})', v_f),
        ('Progreso (+ = mejora)', '=IF(OR(C16="",C17="",N(C16)=0,N(C17)=0),"",IF(prgDir="max",C17/C16-1,C16/C17-1))',
         L.fmt(bold=True, font_size=14, num_format='+0%;-0%;0%', **base)),
    ]
    for i, (et_, fx, f_) in enumerate(temporada):
        r = 13 + i
        ws.set_row(r, 22 if i != 1 else 16)
        ws.write(r, 1, et_, etq if i != 1 else L.fmt(border=1, border_color=LINE, font_color=MUTED, font_size=9, indent=1))
        ws.merge_range(r, 2, r, 7, '', f_)
        ws.write_formula(r, 2, fx, f_)
    for rg in ('C8:F10', 'C14:H14', 'C16:H17'):
        ws.conditional_format(rg, {'type': 'formula', 'criteria': '=prgFmt="pct"', 'format': wb.add_format({'num_format': '0%'})})
        ws.conditional_format(rg, {'type': 'formula', 'criteria': '=prgFmt="1"', 'format': wb.add_format({'num_format': '0.0'})})
    for rg in ('H8:H10', 'C18:H18'):
        ws.conditional_format(rg, {'type': 'cell', 'criteria': '>', 'value': 0.005, 'format': wb.add_format({'bg_color': VERDE_BG, 'font_color': VERDE})})
        ws.conditional_format(rg, {'type': 'cell', 'criteria': '<', 'value': -0.005, 'format': wb.add_format({'bg_color': ROJO_BG, 'font_color': ROJO})})
    ws.merge_range('B19:H19', 'Cambio (%) y progreso: en verde mejora, en rojo empeora (en asimetría, bajar es mejorar). Con pocos registros, interprétalo con cautela.',
                   L.fmt(italic=True, font_color=MUTED, font_size=8))

    # ── Datos de los gráficos (CALC3) ──
    c3.write_row(0, 0, ['Mes', 'Media', 'desde', 'hasta'])
    for i, (et_, d1, d2) in enumerate(meses):
        r = 1 + i
        c3.write(r, 0, et_)
        c3.write_datetime(r, 2, dt.datetime.combine(d1, dt.time()))
        c3.write_datetime(r, 3, dt.datetime.combine(d2, dt.time()))
        c3.write_formula(r, 1, f'=IFERROR(AVERAGEIFS(prgVal,{tt},prgFecha,">="&C{r + 1},prgFecha,"<"&D{r + 1}),NA())')
    c3.write_row(0, 5, ['Día', 'Media', 'fecha'])
    for k in range(12):
        r = 12 - k  # fila 12 = último día; así el gráfico va de izquierda (antiguo) a derecha (reciente)
        if k == 0:
            g = f'={nz(f"MAXIFS(prgFecha,{tt})")}'
        else:
            g = f'=IF(H{r + 2}="","",{nz(f"MAXIFS(prgFecha,{tt},prgFecha,{chr(34)}<{chr(34)}&H{r + 2})")})'
        c3.write_formula(r, 7, g)
        c3.write_formula(r, 5, f'=IF(H{r + 1}="","",TEXT(H{r + 1},"dd/mm"))')
        c3.write_formula(r, 6, f'=IF(H{r + 1}="",NA(),AVERAGEIFS(prgVal,{tt},prgFecha,H{r + 1}))')
    c3.write_row(0, 9, ['', 'Periodo 1', 'Periodo 2'])
    for i, (et_, fila) in enumerate([('Mejor', 8), ('Media', 9), ('Peor', 10)]):
        c3.write(1 + i, 9, et_)
        c3.write_formula(1 + i, 10, f'=IF(PROGRESO!C{fila}="",NA(),PROGRESO!C{fila})')
        c3.write_formula(1 + i, 11, f'=IF(PROGRESO!E{fila}="",NA(),PROGRESO!E{fila})')

    eje_y = {'num_font': {'size': 8, 'color': MUTED}, 'major_gridlines': {'visible': True, 'line': {'color': '#EEF1F6'}}, 'line': {'none': True}}
    per_ch = wb.add_chart({'type': 'column'})
    for c, color, nombre in ((10, gris, 'Periodo 1'), (11, azul, 'Periodo 2')):
        per_ch.add_series({'name': nombre, 'categories': ['CALC3', 1, 9, 3, 9], 'values': ['CALC3', 1, c, 3, c],
                           'fill': {'color': color}, 'gap': 70, 'data_labels': {'value': True, 'font': {'size': 8}}})
    per_ch.set_title({'name': 'Periodo 1 frente a periodo 2', 'name_font': {'size': 11, 'color': NAVY, 'bold': True}})
    per_ch.set_legend({'position': 'top', 'font': {'size': 9}})
    per_ch.set_y_axis({'visible': False, 'major_gridlines': {'visible': False}})
    per_ch.set_chartarea({'border': {'color': LINE}})
    ws.insert_chart('J4', per_ch, {'x_scale': 0.82, 'y_scale': 1.15})
    mes = wb.add_chart({'type': 'column'})
    mes.add_series({'name': 'Media del mes', 'categories': ['CALC3', 1, 0, 12, 0], 'values': ['CALC3', 1, 1, 12, 1],
                    'fill': {'color': azul}, 'gap': 50, 'data_labels': {'value': True, 'num_format': '0.0', 'font': {'size': 8}},
                    'trendline': {'type': 'linear', 'name': 'Tendencia', 'line': {'color': '#C55A11', 'width': 1.5, 'dash_type': 'dash'}}})
    mes.set_title({'name': '=PROGRESO!$G$4', 'name_font': {'size': 12, 'color': NAVY, 'bold': True}})
    mes.set_legend({'position': 'top', 'font': {'size': 9}})
    mes.set_y_axis(eje_y)
    mes.set_x_axis({'num_font': {'size': 9}, 'line': {'color': LINE}})
    mes.set_chartarea({'border': {'color': LINE}})
    mes.show_na_as_empty_cell()
    ws.insert_chart('B21', mes, {'x_scale': 2.16, 'y_scale': 1.15})
    dias = wb.add_chart({'type': 'column'})
    dias.add_series({'name': 'Media del día de test', 'categories': ['CALC3', 1, 5, 12, 5], 'values': ['CALC3', 1, 6, 12, 6],
                     'fill': {'color': '#2F75B5'}, 'gap': 40, 'data_labels': {'value': True, 'num_format': '0.0', 'font': {'size': 8}}})
    dias.set_title({'name': 'Últimos 12 días de test', 'name_font': {'size': 11, 'color': NAVY, 'bold': True}})
    dias.set_legend({'none': True})
    dias.set_y_axis(eje_y)
    dias.set_x_axis({'num_font': {'size': 9}, 'line': {'color': LINE}})
    dias.set_chartarea({'border': {'color': LINE}})
    dias.show_na_as_empty_cell()
    ws.insert_chart('B39', dias, {'x_scale': 2.16, 'y_scale': 1.15})
    ws.freeze_panes(5, 0)
    ws.set_landscape()
    ws.set_paper(9)
    ws.fit_to_pages(1, 0)


def tarjeta(L, ws, c0, titulo, valor, fmt_valor, subs, cf_reglas):
    """Tarjeta de 3 columnas: título (fila 6), valor (7-8), tres líneas de detalle (9-11)."""
    borde = {'bg_color': '#FFFFFF', 'border': 1, 'border_color': LINE}
    ws.merge_range(5, c0, 5, c0 + 2, titulo, L.fmt(bold=True, font_size=9, font_color=MUTED, align='center', **borde))
    ws.merge_range(6, c0, 7, c0 + 2, '', L.fmt(bold=True, font_size=24, font_color=NAVY, align='center', **fmt_valor, **borde))
    ws.write_formula(6, c0, valor, L.fmt(bold=True, font_size=24 if 'text_wrap' not in fmt_valor else 13, font_color=NAVY,
                                         align='center', **fmt_valor, **borde))
    for i, s in enumerate(subs):
        ws.merge_range(8 + i, c0, 8 + i, c0 + 2, '', L.fmt(font_size=9, font_color=MUTED, align='center', **borde))
        ws.write_formula(8 + i, c0, s, L.fmt(font_size=9, font_color=MUTED if i else INK, align='center', **borde))
    celda = f'{col(c0 + 1)}7'
    for formula, color, fondo in cf_reglas:
        ws.conditional_format(f'{col(c0 + 1)}7:{col(c0 + 3)}8', {'type': 'formula', 'criteria': formula,
                                                               'format': L.wb.add_format({'bg_color': fondo, 'font_color': color})})


def construir_panel(L, ws, listas, hoy):
    ws.hide_gridlines(2)
    ws.set_column(0, 0, 2)
    ws.set_column(1, 15, 10.5)
    ws.set_column(16, 16, 2)
    ws.set_row(0, 34)
    ws.merge_range(0, 1, 0, 15, "MONITORIZACIÓN DE PORTEROS · FC L'ESCALA 26/27",
                   L.fmt(bold=True, font_size=20, font_color='#FFFFFF', bg_color=NAVY, align='left', indent=1))
    ws.merge_range(1, 1, 1, 15, 'Elige el portero y la fecha. Todo se calcula con los datos hasta ese día.',
                   L.fmt(italic=True, font_color=MUTED))
    ws.write(3, 1, 'Portero', L.fmt(bold=True, font_color=MUTED, align='right'))
    ws.merge_range(3, 2, 3, 4, listas['porteros'][0] if listas['porteros'] else '',
                   L.fmt(bold=True, font_size=14, font_color=NAVY, bg_color='#FFF8E1', border=2, border_color=NAVY))
    ws.data_validation('C4', {'validate': 'list', 'source': '=PorterosActivos'})
    ws.write(3, 6, 'Fecha', L.fmt(bold=True, font_color=MUTED, align='right'))
    ws.merge_range(3, 7, 3, 8, '', L.fmt(bold=True, font_size=14, font_color=NAVY, bg_color='#FFF8E1', border=2,
                                         border_color=NAVY, num_format='dd/mm/yyyy', align='center'))
    ws.write_formula(3, 7, f'={hoy}', L.fmt(bold=True, font_size=14, font_color=NAVY, bg_color='#FFF8E1', border=2,
                                             border_color=NAVY, num_format='dd/mm/yyyy', align='center'))
    ws.merge_range(3, 9, 3, 15, '← por defecto, hoy; escribe otra fecha para ver cómo estaba ese día',
                   L.fmt(italic=True, font_size=9, font_color=MUTED))
    ws.set_row(4, 6)
    for r in (6, 7):
        ws.set_row(r, 22)
    verde = ('#1B5E20', VERDE_BG)
    ambar = ('#7A4A00', AMBAR_BG)
    rojo = ('#8E1B1B', ROJO_BG)
    tarjeta(L, ws, 1, 'READINESS', '=IF(CALC!B2="","—",CALC!B2)', {'num_format': '0%'},
            ['=IF(CALC!B1="","Sin wellness",IF(CALC!B1<FechaRef-2,"⚠ Último wellness: ","Wellness del ")&TEXT(CALC!B1,"dd/mm"))',
             '=IF(CALC!B3="","Sin referencia todavía","Su media (4 sem.): "&FIXED(CALC!B3*100,0)&" %")',
             '=IF(CALC!B6="",IF(CALC!B5<5,"Pocos días para comparar",""),"z = "&IF(CALC!B6>0,"+","")&FIXED(CALC!B6,1)&" frente a su media")'],
            [('=IF(ISNUMBER(CALC!$B$6),CALC!$B$6<=zRojo,FALSE)', *rojo), ('=IF(ISNUMBER(CALC!$B$6),CALC!$B$6<=zAmbar,FALSE)', *ambar),
             ('=ISNUMBER(CALC!$B$6)', *verde)])
    tarjeta(L, ws, 4, 'MOLESTIAS E ÍTEMS', '=IF(CALC!B8<>"",CALC!B8,IF(CALC!B39<>"",CALC!B39,"Sin avisos"))', {'text_wrap': True},
            ['=IF(CALC!B8<>"","Molestia anotada el "&TEXT(CALC!B9,"dd/mm"),IF(CALC!B39<>"","Ítem en rojo · wellness del "&TEXT(CALC!B1,"dd/mm"),'
             '"Ni molestias (7 días) ni ítems en rojo"))',
             '=IF(CALC!B7="","","Dolor muscular (último wellness): "&CALC!B7&"/5")',
             '=IF(AND(CALC!B8<>"",CALC!B39<>""),"Ítem en rojo: "&CALC!B39,"")'],
            [('=OR(CALC!$B$8<>"",CALC!$B$39<>"")', *ambar)])
    tarjeta(L, ws, 7, 'CARGA 7 DÍAS (sRPE)', '=CALC!B10', {'num_format': '#,##0" UA"'},
            ['="7 días anteriores: "&FIXED(CALC!B11,0)&" UA"',
             '=IF(CALC!B12="","Monotonía: —","Monotonía "&FIXED(CALC!B12,1)&" · Strain "&FIXED(CALC!B13,0))',
             '=IF(CALC!B14="","Sin RPE registrado","Último RPE: "&CALC!B15&" ("&TEXT(CALC!B14,"dd/mm")&")")'], [])
    for c0, titulo, b, unidad, nd in [(10, 'CMJ · ALTURA', 16, ' cm', 1), (13, 'CMJ · RSI-MOD', 24, '', 2)]:
        viejo = f'(FechaRef-CALC!B{b}>DiasValidez)'
        vigente = f'IF(ISNUMBER(CALC!$B${b}),FechaRef-CALC!$B${b}<=DiasValidez,FALSE)'
        hay = f'AND(ISNUMBER(CALC!$B${b + 6}),ISNUMBER(CALC!$B${b + 5}))'
        tarjeta(L, ws, c0, titulo, f'=IF(CALC!B{b + 1}="","—",CALC!B{b + 1})', {'num_format': '0.0' if nd == 1 else '0.00'},
                [f'=IF(CALC!B{b}="","Sin tests",IF({viejo},"⚠ Test del "&TEXT(CALC!B{b},"dd/mm")&" (hace "&(FechaRef-CALC!B{b})&" días)",'
                 f'"Test del "&TEXT(CALC!B{b},"dd/mm")))',
                 f'=IF(CALC!B{b + 4}="","Pocos días de test para la línea base","Base "&FIXED(CALC!B{b + 4},{nd})&"{unidad} · Δ "&IF(CALC!B{b + 6}>0,"+","")&FIXED(CALC!B{b + 6},{nd})&"{unidad}")',
                 f'=IF(OR(CALC!B{b + 5}="",CALC!B{b + 6}=""),"",IF({viejo},"Test antiguo: no se valora",'
                 f'IF(ABS(CALC!B{b + 6})>CALC!B{b + 5},IF(CALC!B{b + 6}>0,"▲ Mejora real (umbral ","▼ Bajada real (umbral "),"Cambio dentro del ruido (umbral ±")'
                 f'&FIXED(CALC!B{b + 5},{nd})&"{unidad})"))'],
                [(f'=IF({hay},IF({vigente},CALC!$B${b + 6}<-CALC!$B${b + 5},FALSE),FALSE)', *rojo),
                 (f'=IF({hay},IF({vigente},CALC!$B${b + 6}>CALC!$B${b + 5},FALSE),FALSE)', *verde),
                 (f'=IF(ISNUMBER(CALC!$B${b}),FechaRef-CALC!$B${b}>DiasValidez,FALSE)', '#8A94A6', '#F1F3F7')])

    # Últimos tests
    r0 = 12
    cab = L.fmt(bold=True, font_color='#FFFFFF', bg_color=NAVY, align='center', font_size=9)
    ws.merge_range(r0, 1, r0, 4, 'ÚLTIMOS TESTS', cab)
    ws.merge_range(r0, 5, r0, 6, 'Fecha', cab)
    ws.merge_range(r0, 7, r0, 8, 'Último', cab)
    ws.merge_range(r0, 9, r0, 10, 'Mejor temporada', cab)
    ws.merge_range(r0, 11, r0, 12, 'vs línea base', cab)
    celda = L.fmt(border=1, border_color=LINE, align='center')
    filas = [('CMJ · altura (cm)', 'CALC!B16', 'CALC!B17', 'CALC!B23', 'CALC!B22', '0.0'),
             ('CMJ · RSI-mod (m/s)', 'CALC!B24', 'CALC!B25', 'CALC!B31', 'CALC!B30', '0.00'),
             ('="Drop jump · RSI (m/s)"&IF(CALC!B34="",""," · cajón "&FIXED(CALC!B34,0)&" cm")', 'CALC!B32', 'CALC!B33', 'CALC!B35', None, '0.00'),
             ('Abalakov · altura (cm)', 'CALC!B36', 'CALC!B37', 'CALC!B38', None, '0.0')]
    for i, (et, fe, ul, me, de, nf) in enumerate(filas):
        r = r0 + 1 + i
        if et.startswith('='):
            ws.merge_range(r, 1, r, 4, '', L.fmt(border=1, border_color=LINE, bold=True))
            ws.write_formula(r, 1, et, L.fmt(border=1, border_color=LINE, bold=True))
        else:
            ws.merge_range(r, 1, r, 4, et, L.fmt(border=1, border_color=LINE, bold=True))
        for c, expr, f in [(5, fe, 'dd/mm/yyyy'), (7, ul, nf), (9, me, nf)]:
            ws.merge_range(r, c, r, c + 1, '', celda)
            ws.write_formula(r, c, f'=IF({expr}="","—",{expr})', L.fmt(border=1, border_color=LINE, align='center', num_format=f))
        ws.merge_range(r, 11, r, 12, '', celda)
        if de:
            ws.write_formula(r, 11, f'=IF({de}="","—",IF({de}>0,"+","")&FIXED({de},{2 if nf == "0.00" else 1}))', celda)
        else:
            ws.write(r, 11, '—', L.fmt(border=1, border_color=LINE, align='center', font_color=MUTED))
    for i, (_, fe, *_r) in enumerate(filas):
        ws.conditional_format(r0 + 1 + i, 1, r0 + 1 + i, 12, {
            'type': 'formula', 'criteria': f'=IF(ISNUMBER({fe.replace("CALC!B", "CALC!$B$")}),FechaRef-{fe.replace("CALC!B", "CALC!$B$")}>DiasValidez,FALSE)',
            'format': L.wb.add_format({'font_color': '#9AA6B8', 'italic': True})})
    ws.merge_range(r0, 13, r0 + 4, 15, 'Línea base: media de sus primeros días de test. Un cambio es real si supera el umbral: el mayor entre su SWC '
                   'y el ruido de la medida (lo que varían dos intentos el mismo día). En gris, tests de más de los días de validez. Todo se ajusta en AJUSTES.',
                   L.fmt(italic=True, font_size=9, font_color=MUTED, text_wrap=True, valign='top'))

    # Gráficos
    wb = L.wb
    def estilo(ch, titulo):
        ch.set_title({'name': titulo, 'name_font': {'name': FUENTE, 'size': 11, 'bold': True, 'color': NAVY}})
        ch.set_legend({'position': 'bottom', 'font': {'name': FUENTE, 'size': 9}})
        ch.set_chartarea({'border': {'color': LINE}})
        ch.set_plotarea({'border': {'none': True}})
    g1 = wb.add_chart({'type': 'line'})
    g1.add_series({'name': 'Readiness', 'categories': '=CALC!$G$2:$G$29', 'values': '=CALC!$H$2:$H$29',
                   'line': {'color': NAVY, 'width': 2.25}, 'marker': {'type': 'circle', 'size': 5, 'fill': {'color': NAVY}, 'border': {'color': NAVY}}})
    g1.add_series({'name': 'Su media (4 sem.)', 'categories': '=CALC!$G$2:$G$29', 'values': '=CALC!$I$2:$I$29',
                   'line': {'color': '#9AA6B8', 'width': 1.25, 'dash_type': 'dash'}})
    g1.set_y_axis({'min': 0, 'max': 1, 'num_format': '0%', 'major_gridlines': {'visible': True, 'line': {'color': '#EEF1F6'}},
                   'num_font': {'size': 9}})
    g1.set_x_axis({'num_format': 'dd/mm', 'num_font': {'size': 8, 'rotation': -45}})
    g1.show_na_as_empty_cell()
    g1.show_blanks_as('span')
    estilo(g1, 'Readiness · últimos 28 días')
    ws.insert_chart(18, 1, g1, {'x_scale': 1.32, 'y_scale': 1.15})
    g2 = wb.add_chart({'type': 'column'})
    g2.add_series({'name': 'sRPE semanal (UA)', 'categories': '=CALC!$K$2:$K$9', 'values': '=CALC!$L$2:$L$9',
                   'fill': {'color': NAVY_2}, 'gap': 60, 'data_labels': {'value': True, 'num_format': '#,##0;;', 'font': {'size': 8}}})
    g2.set_y_axis({'num_format': '#,##0', 'major_gridlines': {'visible': True, 'line': {'color': '#EEF1F6'}}, 'num_font': {'size': 9}})
    g2.set_x_axis({'num_format': 'dd/mm', 'num_font': {'size': 9}, 'name': 'Semana (lunes)', 'name_font': {'size': 9, 'bold': False}})
    g2.set_legend({'none': True})
    estilo(g2, 'Carga semanal · 8 semanas')
    g2.set_legend({'none': True})
    ws.insert_chart(18, 9, g2, {'x_scale': 1.0, 'y_scale': 1.15})
    g3 = wb.add_chart({'type': 'scatter', 'subtype': 'straight_with_markers'})
    g3.add_series({'name': 'Altura CMJ (cm)', 'categories': '=CALC!$N$2:$N$26', 'values': '=CALC!$O$2:$O$26',
                   'line': {'color': NAVY, 'width': 2.25}, 'marker': {'type': 'circle', 'size': 6, 'fill': {'color': NAVY}, 'border': {'color': NAVY}}})
    g3.add_series({'name': 'RSI-mod (m/s)', 'categories': '=CALC!$N$2:$N$26', 'values': '=CALC!$P$2:$P$26', 'y2_axis': True,
                   'line': {'color': '#C25E00', 'width': 2}, 'marker': {'type': 'diamond', 'size': 6, 'fill': {'color': '#C25E00'}, 'border': {'color': '#C25E00'}}})
    g3.set_y_axis({'name': 'cm', 'num_format': '0', 'major_gridlines': {'visible': True, 'line': {'color': '#EEF1F6'}}, 'num_font': {'size': 9}})
    g3.set_y2_axis({'name': 'm/s', 'num_format': '0.00', 'num_font': {'size': 9}})
    g3.set_x_axis({'num_format': 'dd/mm', 'num_font': {'size': 8}, 'major_gridlines': {'visible': False}})
    g3.show_na_as_empty_cell()
    estilo(g3, 'CMJ · evolución de la temporada')
    ws.insert_chart(35, 1, g3, {'x_scale': 2.3, 'y_scale': 1.15})
    ws.set_landscape()
    ws.set_paper(9)
    ws.fit_to_pages(1, 1)
    ws.print_area('A1:Q52')


def construir_equipo(L, ws, hoy):
    ws.hide_gridlines(2)
    ws.set_column(0, 0, 2)
    # B Portero · C Últ. wellness · D Readiness · E z · F Ítem en rojo · G Molestias · H Últ. RPE · I Carga 7 d
    # J Últ. CMJ · K CMJ · L Δ CMJ · M RSI-mod · N Estado · O (oculta) umbral de cambio real del CMJ
    anchos = [18, 10, 10, 10, 18, 24, 13, 10, 10, 9, 10, 9, 11]
    for i, a in enumerate(anchos):
        ws.set_column(1 + i, 1 + i, a)
    ws.set_column(14, 14, None, None, {'hidden': True})
    ws.set_row(0, 34)
    ws.merge_range(0, 1, 0, 13, "EQUIPO DE PORTEROS · ESTADO A FECHA", L.fmt(bold=True, font_size=20, font_color='#FFFFFF',
                                                                           bg_color=NAVY, indent=1))
    ws.write(2, 1, 'Fecha', L.fmt(bold=True, font_color=MUTED, align='right'))
    ws.write_formula(2, 2, f'={hoy}', L.fmt(bold=True, font_size=11, font_color=NAVY, bg_color='#FFF8E1', border=2,
                                           border_color=NAVY, num_format='dd/mm/yyyy', align='center'))
    ws.merge_range(2, 3, 2, 13, '← por defecto, hoy. Para el cuerpo técnico: imprime esta hoja (A4 apaisado).',
                   L.fmt(italic=True, font_size=9, font_color=MUTED))
    cabs = ['Portero', 'Último wellness', 'Readiness', 'vs su media (z)', 'Ítem en rojo', 'Molestias (7 días)', 'Último RPE',
            'Carga 7 días', 'Último CMJ', 'CMJ (cm)', 'Δ CMJ vs base', 'RSI-mod', 'Estado']
    cab = L.fmt(bold=True, font_color='#FFFFFF', bg_color=NAVY, align='center', text_wrap=True)
    ws.set_row(4, 30)
    for i, h in enumerate(cabs):
        ws.write(4, 1 + i, h, cab)
    F = '$C$3'
    base = L.fmt(border=1, border_color=LINE, align='center')
    for k in range(6):
        r = 5 + k
        R = r + 1
        p = f'$B{R}'
        ws.set_row(r, 26)
        ws.write_formula(r, 1, f'=IF(CALC!$R{2 + k}="","",CALC!$R{2 + k})', L.fmt(border=1, border_color=LINE, bold=True))
        ws.write_formula(r, 2, f'=IF({p}="","",IFERROR(1/(1/MAXIFS({W["A"]},{W["B"]},{p},{W["A"]},"<="&{F},{W["K"]},">=6")),"—"))',
                         L.fmt(border=1, border_color=LINE, align='center', num_format='dd/mm'))
        ws.write_formula(r, 3, f'=IF(OR({p}="",$C{R}="—"),"",AVERAGEIFS({W["L"]},{W["B"]},{p},{W["A"]},$C{R}))',
                         L.fmt(border=1, border_color=LINE, align='center', num_format='0%', bold=True))
        z = (f'IF(OR($D{R}="",COUNTIFS({W["B"]},{p},{W["A"]},">="&($C{R}-DiasRef),{W["A"]},"<"&$C{R},{W["K"]},">=6")<5),"",'
             f'IFERROR(($D{R}-AVERAGEIFS({W["L"]},{W["B"]},{p},{W["A"]},">="&($C{R}-DiasRef),{W["A"]},"<"&$C{R},{W["K"]},">=6"))/'
             f'STDEV.S(IF(({W["B"]}={p})*({W["A"]}>=$C{R}-DiasRef)*({W["A"]}<$C{R})*ISNUMBER({W["K"]}),{W["L"]})),""))')
        ws.write_array_formula(r, 4, r, 4, '{=IFERROR(' + z + ',"")}', L.fmt(border=1, border_color=LINE, align='center', num_format='+0.0;-0.0;0.0'))
        ws.write_formula(r, 5, f'=IF(OR({p}="",$C{R}="—"),"",IFERROR(LOOKUP(2,1/(({W["B"]}={p})*({W["A"]}=$C{R})*({W["M"]}<>"")),{W["M"]}),"—"))',
                         L.fmt(border=1, border_color=LINE, text_wrap=True, font_size=9, align='center'))
        ws.write_formula(r, 6, f'=IF({p}="","",IFERROR(LOOKUP(2,1/(({W["B"]}={p})*({W["A"]}<={F})*({W["A"]}>={F}-6)*({W["J"]}<>"")),{W["J"]}),"—"))',
                         L.fmt(border=1, border_color=LINE, text_wrap=True, font_size=9))
        fr = f'MAXIFS({C["B"]},{C["C"]},{p},{C["B"]},"<="&{F},{C["G"]},">=0")'
        ws.write_formula(r, 7, f'=IF({p}="","",IFERROR(AVERAGEIFS({C["G"]},{C["C"]},{p},{C["B"]},1/(1/{fr}))&" ("&TEXT({fr},"dd/mm")&")","—"))', base)
        ws.write_formula(r, 8, f'=IF({p}="","",SUMIFS({C["I"]},{C["C"]},{p},{C["B"]},">="&({F}-6),{C["B"]},"<="&{F}))',
                         L.fmt(border=1, border_color=LINE, align='center', num_format='#,##0'))
        ws.write_formula(r, 9, f'=IF({p}="","",IFERROR(1/(1/MAXIFS({J["A"]},{J["B"]},{p},{J["A"]},"<="&{F},{J["D"]},">0")),"—"))',
                         L.fmt(border=1, border_color=LINE, align='center', num_format='dd/mm'))
        ws.write_formula(r, 10, f'=IF(OR({p}="",$J{R}="—"),"",AVERAGEIFS({J["D"]},{J["B"]},{p},{J["A"]},$J{R},{J["D"]},">0"))',
                         L.fmt(border=1, border_color=LINE, align='center', num_format='0.0'))
        ws.write_formula(r, 11, f'=IF(OR($K{R}="",MAXIFS({J["P"]},{J["B"]},{p})<NBase+1),"",IFERROR($K{R}-AVERAGEIFS({J["D"]},{J["B"]},{p},{J["P"]},"<="&NBase),""))',
                         L.fmt(border=1, border_color=LINE, align='center', num_format='+0.0;-0.0;0.0'))
        ws.write_formula(r, 12, f'=IF(OR({p}="",$J{R}="—"),"",IFERROR(AVERAGEIFS({J["E"]},{J["B"]},{p},{J["A"]},$J{R},{J["E"]},">0"),""))',
                         L.fmt(border=1, border_color=LINE, align='center', num_format='0.00'))
        caida = f'IF(AND(ISNUMBER($L{R}),ISNUMBER($O{R})),$L{R}<-$O{R},FALSE)'
        vigente_y_cae = f'IF(ISNUMBER($J{R}),IF({F}-$J{R}<=DiasValidez,{caida},FALSE),FALSE)'
        ws.write_formula(r, 13, f'=IF({p}="","",IF($C{R}="—","SIN DATOS",IF(IF(ISNUMBER($E{R}),$E{R}<=zRojo,FALSE),"ALERTA",'
                                f'IF(OR(IF(ISNUMBER($E{R}),$E{R}<=zAmbar,FALSE),{vigente_y_cae},AND($F{R}<>"",$F{R}<>"—"),AND($G{R}<>"",$G{R}<>"—")),'
                                f'"VIGILAR","OK"))))',
                         L.fmt(border=1, border_color=LINE, align='center', bold=True))
        umbral = (f'IF(OR({p}="",MAXIFS({J["P"]},{J["B"]},{p})<NBase+1),"",'
                  f'MAX(FactorSWC*STDEV.S(IF(({J["B"]}={p})*({J["D"]}>0),{J["D"]})),N(CALC!$B$40)))')
        ws.write_array_formula(r, 14, r, 14, '{=IFERROR(' + umbral + ',"")}')
    wbf = L.wb.add_format
    vig = 'IF(ISNUMBER($J6),$C$3-$J6<=DiasValidez,FALSE)'
    hayd = 'AND(ISNUMBER($L6),ISNUMBER($O6))'
    reglas = [('N6:N11', '=$N6="ALERTA"', ROJO_BG, '#8E1B1B', False), ('N6:N11', '=$N6="VIGILAR"', AMBAR_BG, '#7A4A00', False),
              ('N6:N11', '=$N6="OK"', VERDE_BG, '#1B5E20', False),
              ('D6:E11', '=IF(ISNUMBER($E6),$E6<=zRojo,FALSE)', ROJO_BG, '#8E1B1B', False),
              ('D6:E11', '=IF(ISNUMBER($E6),$E6<=zAmbar,FALSE)', AMBAR_BG, '#7A4A00', False),
              ('L6:L11', f'=IF({hayd},IF({vig},$L6<-$O6,FALSE),FALSE)', ROJO_BG, '#8E1B1B', False),
              ('L6:L11', f'=IF({hayd},IF({vig},$L6>$O6,FALSE),FALSE)', VERDE_BG, '#1B5E20', False),
              ('J6:M11', '=IF(ISNUMBER($J6),$C$3-$J6>DiasValidez,FALSE)', None, '#9AA6B8', True),
              ('C6:C11', '=IF(ISNUMBER($C6),$C$3-$C6>2,FALSE)', AMBAR_BG, '#7A4A00', False),
              ('F6:F11', '=AND($F6<>"",$F6<>"—")', AMBAR_BG, '#7A4A00', False),
              ('G6:G11', '=AND($G6<>"",$G6<>"—")', AMBAR_BG, '#7A4A00', False)]
    for rango, f, fondo, color, cursiva in reglas:
        formato = {'font_color': color, 'italic': cursiva} | ({'bg_color': fondo} if fondo else {})
        ws.conditional_format(rango, {'type': 'formula', 'criteria': f, 'format': wbf(formato)})
    ws.merge_range(12, 1, 15, 13,
                   'Estado: ALERTA si el readiness está muy por debajo de su propia media (z ≤ z rojo de AJUSTES). '
                   'VIGILAR si está algo por debajo (z ≤ z ámbar), si tiene un ítem en rojo en el último wellness, si hay una molestia anotada en los '
                   'últimos 7 días o si el CMJ ha bajado más que su umbral de cambio real (el mayor entre su SWC y el ruido de la medida). '
                   'Los tests de salto en gris tienen más días que la validez de AJUSTES y no cuentan para el Estado. '
                   'Fecha del wellness en ámbar: hace más de 2 días que no responde. Son ayudas para decidir, no diagnósticos.',
                   L.fmt(italic=True, font_size=9, font_color=MUTED, text_wrap=True, valign='top'))
    ws.set_landscape()
    ws.set_paper(9)
    ws.fit_to_pages(1, 1)
    ws.print_area('A1:N16')


def main(argv):
    if len(argv) < 3:
        print(__doc__)
        return 2
    fecha = None
    if '--fecha-panel' in argv:
        fecha = dt.date.fromisoformat(argv[argv.index('--fecha-panel') + 1])
    datos = leer_origen(argv[1])
    construir(datos, argv[2], fecha)
    print(f"Wellness {len(datos['wellness'])} · Carga {len(datos['carga'])} · CMJ {len(datos['cmj'])} · DJ {len(datos['dj'])} · "
          f"Abalakov {len(datos['ab'])} · Fuerza {len(datos['fuerza'])} · SJ {len(datos['sj'])} · Unipodal {len(datos['uni'])} · "
          f"Perfil F-V {len(datos['fv'])} · Movilidad {len(datos['mov'])} · Porteros {datos['listas']['porteros']}")
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
