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
FUERZA_COLS = ['Fecha', 'Portero', 'Microciclo', 'Ejercicio', 'Carga (kg)', 'Repeticiones', 'RIR', 'Velocidad media (m/s)', 'Observaciones']

FILA_CAB = 4  # fila (1-based) de la cabecera de cada tabla; los datos empiezan en la 5


def col(n):  # 1 → A
    s = ''
    while n:
        n, r = divmod(n - 1, 26)
        s = chr(65 + r) + s
    return s


def rng(hoja, letra):
    h = f"'{hoja}'" if ' ' in hoja else hoja
    return f"{h}!${letra}${FILA_CAB + 1}:${letra}${FIN}"


W = {k: rng('WELLNESS', l) for k, l in zip('A B C D E F G H I J K L'.split(), 'A B C D E F G H I J K L'.split())}
C = {k: rng('CARGA', k) for k in 'ABCDEFGHI'}
J = {k: rng('CMJ', k) for k in 'ABCDE'}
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
    fuerza = [[f[0], f[1], f[2], f[3], f[4], f[5], None, f[6], f[7]] for f in viejos if hay(f[0]) and hay(f[1])]
    hoja = wb['AJUSTES'] if 'AJUSTES' in wb.sheetnames else wb['CONFIG']
    lista = lambda c: [hoja.cell(r, c).value for r in range(2, 40) if hay(hoja.cell(r, c).value)]
    cab = {str(hoja.cell(1, c).value).upper(): c for c in range(1, 30) if hoja.cell(1, c).value}
    listas = {
        'porteros': lista(cab.get('PORTEROS', 1)),
        'microciclos': lista(cab.get('MICROCICLOS', 2)),
        'tipos': lista(cab.get('TIPOS DE SESIÓN', 4)),
        'ejercicios': lista(cab.get('EJERCICIOS', 6)),
    }
    # porteros que aparecen en los datos y no en la lista
    for p in [f[1] for f in wellness + cmj + dj + ab] + [f[2] for f in carga]:
        if p and p not in listas['porteros']:
            listas['porteros'].append(p)
    orden = lambda filas, i: sorted(filas, key=lambda f: (f[i] if isinstance(f[i], dt.datetime) else dt.datetime.min))
    return {'wellness': orden(wellness, 0), 'carga': orden(carga, 1), 'cmj': orden(cmj, 0), 'dj': orden(dj, 0),
            'ab': orden(ab, 0), 'fuerza': orden(fuerza, 0), 'listas': listas}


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


def hoja_datos(L, nombre, tabla, cols, filas, calc_cols, anchos, nota, fmts_col=None, validaciones=None):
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
    for h, formula, f in calc_cols:
        columnas.append({'header': h, 'formula': formula, 'format': L.fmt(**f),
                         'header_format': L.fmt(bold=True, font_color='#FFFFFF', bg_color=NAVY_2, text_wrap=True, align='center')})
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
    return ws


def construir(datos, destino, fecha_panel=None):
    L = Libro(destino)
    wb = L.wb
    listas = datos['listas']
    hoy = f'DATE({fecha_panel.year},{fecha_panel.month},{fecha_panel.day})' if fecha_panel else 'TODAY()'

    panel = wb.add_worksheet('PANEL')
    equipo = wb.add_worksheet('EQUIPO')

    # ── Hojas de datos ──
    escala = {'validate': 'integer', 'criteria': 'between', 'minimum': 1, 'maximum': 5,
              'error_message': 'Escala de 1 (mejor) a 5 (peor).'}
    lista_porteros = {'validate': 'list', 'source': '=Porteros', 'error_type': 'warning'}
    hoja_datos(L, 'WELLNESS', 'tblWellness', WELLNESS_COLS, datos['wellness'],
               [('Puntuación (6-30)', '=IF(COUNT(tblWellness[@[Calidad del sueño]],tblWellness[@[Fatiga física]:[Tiesura general]])<6,"",'
                                      'SUM(tblWellness[@[Calidad del sueño]],tblWellness[@[Fatiga física]:[Tiesura general]]))', {'align': 'center'}),
                ('Readiness (%)', '=IF(tblWellness[@[Puntuación (6-30)]]="","",(30-tblWellness[@[Puntuación (6-30)]])/24)',
                 {'num_format': '0%', 'align': 'center', 'bold': True})],
               [11, 17, 9, 9, 9, 9, 9, 9, 9, 34, 11, 11],
               'Escalas de 1 (mejor estado) a 5 (peor). Readiness = (30 − puntuación) / 24. Las filas las añade el robot desde Tally; también puedes escribir a mano.',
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
    hoja_datos(L, 'CMJ', 'tblCMJ', CMJ_COLS, datos['cmj'], [],
               [11, 17, 10, 10, 9, 11, 9, 10, 9, 10, 10, 10, 10, 28],
               'Countermovement jump. Copia los valores de My Jump Lab tal cual (una fila por test).',
               {'Microciclo': {'align': 'center'}, 'Altura de salto (cm)': num1 | {'bold': True}, 'RSI-mod (m/s)': num2 | {'bold': True},
                'Tiempo para despegar (ms)': num0, 'Fuerza (N)': num1, 'Fuerza relativa (N/kg)': num1, 'Potencia (W)': num1,
                'Potencia relativa (W/kg)': num1, 'Velocidad media (m/s)': num2, 'Velocidad de despegue (m/s)': num2,
                'Tiempo de vuelo (ms)': num0, 'Observaciones': {'text_wrap': True}},
               [('B', lista_porteros), ('C', {'validate': 'list', 'source': '=Microciclos', 'error_type': 'warning'})])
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
    ws_f = hoja_datos(L, 'FUERZA', 'tblFuerza', FUERZA_COLS, datos['fuerza'],
                      [('1RM estimado (kg)', '=IF(OR(tblFuerza[@[Carga (kg)]]="",tblFuerza[@[Repeticiones]]=""),"",'
                                             'tblFuerza[@[Carga (kg)]]*(1+(tblFuerza[@[Repeticiones]]+N(tblFuerza[@[RIR]]))/30))',
                        {'align': 'center', 'bold': True, 'num_format': '0.0'})],
                      [11, 17, 10, 20, 10, 11, 7, 11, 28, 12],
                      'Una fila por serie de referencia. 1RM estimado = carga × (1 + (reps + RIR) / 30) (Epley ajustado por repeticiones en reserva).',
                      {'Microciclo': {'align': 'center'}, 'Carga (kg)': num1, 'Repeticiones': num0, 'RIR': num0,
                       'Velocidad media (m/s)': num2, 'Observaciones': {'text_wrap': True}},
                      [('B', lista_porteros), ('C', {'validate': 'list', 'source': '=Microciclos', 'error_type': 'warning'}),
                       ('D', {'validate': 'list', 'source': '=Ejercicios', 'error_type': 'warning'})])

    F_ = {k: rng('FUERZA', k) for k in 'ABDEHJ'}
    ws_f.write(3, 11, 'RESUMEN', L.fmt(bold=True, font_color='#FFFFFF', bg_color=NAVY, align='center'))
    ws_f.write(3, 12, '', L.fmt(bg_color=NAVY))
    ws_f.set_column(11, 11, 20)
    ws_f.set_column(12, 12, 20)
    elegir = L.fmt(bold=True, font_color=NAVY, bg_color='#FFF8E1', border=1, border_color=NAVY)
    ws_f.write(4, 11, 'Portero', L.fmt(font_color=MUTED))
    ws_f.write(4, 12, listas['porteros'][0] if listas['porteros'] else '', elegir)
    ws_f.data_validation('M5', {'validate': 'list', 'source': '=Porteros'})
    ws_f.write(5, 11, 'Ejercicio', L.fmt(font_color=MUTED))
    ws_f.write(5, 12, listas['ejercicios'][0] if listas['ejercicios'] else '', elegir)
    ws_f.data_validation('M6', {'validate': 'list', 'source': '=Ejercicios'})
    ult = f'1/(1/MAXIFS({F_["A"]},{F_["B"]},$M$5,{F_["D"]},$M$6))'
    for i, (et, formula, nf) in enumerate([
            ('Último registro', f'=IFERROR({ult},"—")', 'dd/mm/yyyy'),
            ('Última carga (kg)', f'=IFERROR(AVERAGEIFS({F_["E"]},{F_["B"]},$M$5,{F_["D"]},$M$6,{F_["A"]},{ult}),"—")', '0.0'),
            ('Última velocidad (m/s)', f'=IFERROR(AVERAGEIFS({F_["H"]},{F_["B"]},$M$5,{F_["D"]},$M$6,{F_["A"]},{ult}),"—")', '0.00'),
            ('Último 1RM estimado (kg)', f'=IFERROR(AVERAGEIFS({F_["J"]},{F_["B"]},$M$5,{F_["D"]},$M$6,{F_["A"]},{ult}),"—")', '0.0'),
            ('Mejor 1RM estimado (kg)', f'=IFERROR(1/(1/MAXIFS({F_["J"]},{F_["B"]},$M$5,{F_["D"]},$M$6)),"—")', '0.0')]):
        ws_f.write(7 + i, 11, et, L.fmt(border=1, border_color=LINE))
        ws_f.write_formula(7 + i, 12, formula, L.fmt(border=1, border_color=LINE, bold=True, align='center', num_format=nf))

    # ── AJUSTES ──
    aj = wb.add_worksheet('AJUSTES')
    aj.hide_gridlines(2)
    cab = L.fmt(bold=True, font_color='#FFFFFF', bg_color=NAVY, align='center')
    for c, (titulo, valores) in enumerate([('PORTEROS', listas['porteros']), ('MICROCICLOS', listas['microciclos']),
                                           ('TIPOS DE SESIÓN', listas['tipos']), ('EJERCICIOS', listas['ejercicios'])]):
        aj.write(0, c * 2, titulo, cab)
        aj.set_column(c * 2, c * 2, 20)
        aj.set_column(c * 2 + 1, c * 2 + 1, 2)
        for r, v in enumerate(valores):
            aj.write(r + 1, c * 2, v, L.fmt(border=1, border_color=LINE))
    params = [('Readiness · z ámbar', -0.5, 'Por debajo de este z (frente a su propia media), aviso ámbar.'),
              ('Readiness · z rojo', -1.0, 'Por debajo de este z, aviso rojo.'),
              ('Readiness · días de referencia', 28, 'Días anteriores con los que se calcula su media y su DE.'),
              ('Saltos · registros de la línea base', 3, 'La línea base es la media de sus primeros N tests de la temporada.'),
              ('Saltos · factor SWC (× DE)', 0.2, 'Cambio mínimo relevante = factor × DE de sus tests. Pon otro valor si prefieres el CV de tu protocolo.')]
    aj.write(0, 8, 'PARÁMETRO', cab)
    aj.write(0, 9, 'VALOR', cab)
    aj.write(0, 10, 'QUÉ SIGNIFICA', cab)
    aj.set_column(8, 8, 32)
    aj.set_column(9, 9, 9)
    aj.set_column(10, 10, 70)
    for r, (p, v, d) in enumerate(params):
        aj.write(r + 1, 8, p, L.fmt(border=1, border_color=LINE))
        aj.write(r + 1, 9, v, L.fmt(border=1, border_color=LINE, bold=True, align='center', bg_color='#FFF8E1'))
        aj.write(r + 1, 10, d, L.fmt(font_color=MUTED, text_wrap=True))
    aj.write(8, 8, 'Para añadir un portero, escríbelo en la columna PORTEROS: aparece en el PANEL, en EQUIPO y en los desplegables.',
             L.fmt(italic=True, font_color=MUTED))
    for nombre, letra in [('Porteros', 'A'), ('Microciclos', 'C'), ('Tipos', 'E'), ('Ejercicios', 'G')]:
        wb.define_name(nombre, f'=OFFSET(AJUSTES!${letra}$2,0,0,MAX(1,COUNTA(AJUSTES!${letra}$2:${letra}$40)),1)')
    for nombre, celda in [('zAmbar', 'J2'), ('zRojo', 'J3'), ('DiasRef', 'J4'), ('NBase', 'J5'), ('FactorSWC', 'J6')]:
        wb.define_name(nombre, f'=AJUSTES!${celda[0]}${celda[1:]}')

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
    def bloque_salto(r0, rango_f, rango_p, rango_v):
        b = r0  # fila (1-based) donde empieza el bloque
        return [
            ('Fecha último', nz(f'MAXIFS({rango_f},{rango_p},Sel,{rango_f},"<="&FechaRef,{rango_v},">0")'), False),
            ('Último', f'IF(B{b}="","",AVERAGEIFS({rango_v},{rango_p},Sel,{rango_f},B{b}))', False),
            ('Nº de tests', f'COUNTIFS({rango_p},Sel,{rango_v},">0")', False),
            ('Fecha fin línea base', f'IF(B{b + 2}<NBase,"",SMALL(IF(({rango_p}=Sel)*({rango_v}>0),{rango_f}),NBase))', True),
            ('Línea base', f'IF(B{b + 3}="","",AVERAGEIFS({rango_v},{rango_p},Sel,{rango_f},"<="&B{b + 3},{rango_v},">0"))', False),
            ('SWC', f'IF(B{b + 2}<NBase+1,"",FactorSWC*STDEV.S(IF(({rango_p}=Sel)*({rango_v}>0),{rango_v})))', True),
            ('Cambio vs base', f'IF(OR(B{b + 1}="",B{b + 4}=""),"",B{b + 1}-B{b + 4})', False),
            ('Mejor de la temporada', nz(f'MAXIFS({rango_v},{rango_p},Sel)'), False),
        ]
    filas_calc += bloque_salto(16, J['A'], J['B'], J['D'])         # 16-23 CMJ altura
    filas_calc += bloque_salto(24, J['A'], J['B'], J['E'])         # 24-31 RSI-mod
    filas_calc += [
        ('DJ fecha último', nz(f'MAXIFS({DJ["A"]},{DJ["B"]},Sel,{DJ["A"]},"<="&FechaRef,{DJ["E"]},">0")'), False),          # 32
        ('DJ RSI último', f'IF(B32="","",AVERAGEIFS({DJ["E"]},{DJ["B"]},Sel,{DJ["A"]},B32))', False),                       # 33
        ('DJ cajón', f'IF(B32="","",AVERAGEIFS({DJ["D"]},{DJ["B"]},Sel,{DJ["A"]},B32))', False),                           # 34
        ('DJ mejor RSI', nz(f'MAXIFS({DJ["E"]},{DJ["B"]},Sel)'), False),                                                    # 35
        ('Abalakov fecha último', nz(f'MAXIFS({AB["A"]},{AB["B"]},Sel,{AB["A"]},"<="&FechaRef,{AB["D"]},">0")'), False),   # 36
        ('Abalakov último', f'IF(B36="","",AVERAGEIFS({AB["D"]},{AB["B"]},Sel,{AB["A"]},B36))', False),                    # 37
        ('Abalakov mejor', nz(f'MAXIFS({AB["D"]},{AB["B"]},Sel)'), False),                                                  # 38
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
    calc.write_row(0, 13, ['Test', 'Altura CMJ', 'RSI-mod'])
    for k in range(25):
        r = 1 + k
        calc.write_array_formula(r, 13, r, 13,
                                 f'{{=IF(MAX(0,$B$18-25)+{k + 1}>$B$18,NA(),SMALL(IF(({J["B"]}=Sel)*({J["D"]}>0),{J["A"]}),MAX(0,$B$18-25)+{k + 1}))}}',
                                 L.fmt(num_format='dd/mm'))
        calc.write_formula(r, 14, f'=IF(ISNA(N{r + 1}),NA(),AVERAGEIFS({J["D"]},{J["B"]},Sel,{J["A"]},N{r + 1}))')
        calc.write_formula(r, 15, f'=IF(ISNA(N{r + 1}),NA(),IFERROR(AVERAGEIFS({J["E"]},{J["B"]},Sel,{J["A"]},N{r + 1},{J["E"]},">0"),NA()))')

    construir_panel(L, panel, listas, hoy)
    construir_equipo(L, equipo, hoy)
    panel.activate()
    wb.close()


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
    ws.data_validation('C4', {'validate': 'list', 'source': '=Porteros'})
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
    tarjeta(L, ws, 4, 'MOLESTIAS', '=IF(CALC!B8="","Sin molestias",CALC!B8)', {'text_wrap': True},
            ['=IF(CALC!B8="","en los últimos 7 días","Anotada el "&TEXT(CALC!B9,"dd/mm"))',
             '=IF(CALC!B7="","","Dolor muscular (último wellness): "&CALC!B7&"/5")', '=""'],
            [('=CALC!$B$8<>""', *ambar)])
    tarjeta(L, ws, 7, 'CARGA 7 DÍAS (sRPE)', '=CALC!B10', {'num_format': '#,##0" UA"'},
            ['="7 días anteriores: "&FIXED(CALC!B11,0)&" UA"',
             '=IF(CALC!B12="","Monotonía: —","Monotonía "&FIXED(CALC!B12,1)&" · Strain "&FIXED(CALC!B13,0))',
             '=IF(CALC!B14="","Sin RPE registrado","Último RPE: "&CALC!B15&" ("&TEXT(CALC!B14,"dd/mm")&")")'], [])
    for c0, titulo, b, unidad, nd in [(10, 'CMJ · ALTURA', 16, ' cm', 1), (13, 'CMJ · RSI-MOD', 24, '', 2)]:
        tarjeta(L, ws, c0, titulo, f'=IF(CALC!B{b + 1}="","—",CALC!B{b + 1})', {'num_format': '0.0' if nd == 1 else '0.00'},
                [f'=IF(CALC!B{b}="","Sin tests","Test del "&TEXT(CALC!B{b},"dd/mm"))',
                 f'=IF(CALC!B{b + 4}="","Pocos tests para la línea base","Base "&FIXED(CALC!B{b + 4},{nd})&"{unidad} · Δ "&IF(CALC!B{b + 6}>0,"+","")&FIXED(CALC!B{b + 6},{nd})&"{unidad}")',
                 f'=IF(OR(CALC!B{b + 5}="",CALC!B{b + 6}=""),"",IF(ABS(CALC!B{b + 6})>CALC!B{b + 5},IF(CALC!B{b + 6}>0,"▲ Por encima del SWC (","▼ Por debajo del SWC ("),"Dentro del SWC (±")&FIXED(CALC!B{b + 5},{nd})&"{unidad})")'],
                [(f'=IF(AND(ISNUMBER(CALC!$B${b + 6}),ISNUMBER(CALC!$B${b + 5})),CALC!$B${b + 6}<-CALC!$B${b + 5},FALSE)', *rojo),
                 (f'=IF(AND(ISNUMBER(CALC!$B${b + 6}),ISNUMBER(CALC!$B${b + 5})),CALC!$B${b + 6}>CALC!$B${b + 5},FALSE)', *verde)])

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
    ws.merge_range(r0, 13, r0 + 4, 15, 'Línea base: media de sus primeros tests de la temporada. SWC: cambio mínimo relevante. '
                   'Se ajustan en AJUSTES.', L.fmt(italic=True, font_size=9, font_color=MUTED, text_wrap=True, valign='top'))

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
    anchos = [18, 11, 10, 11, 30, 14, 11, 10, 11, 10, 11]
    for i, a in enumerate(anchos):
        ws.set_column(1 + i, 1 + i, a)
    ws.set_column(12, 12, None, None, {'hidden': True})
    ws.set_row(0, 34)
    ws.merge_range(0, 1, 0, 11, "EQUIPO DE PORTEROS · ESTADO A FECHA", L.fmt(bold=True, font_size=20, font_color='#FFFFFF',
                                                                           bg_color=NAVY, indent=1))
    ws.write(2, 1, 'Fecha', L.fmt(bold=True, font_color=MUTED, align='right'))
    ws.write_formula(2, 2, f'={hoy}', L.fmt(bold=True, font_size=11, font_color=NAVY, bg_color='#FFF8E1', border=2,
                                           border_color=NAVY, num_format='dd/mm/yyyy', align='center'))
    ws.merge_range(2, 3, 2, 11, '← por defecto, hoy. Para el cuerpo técnico: imprime esta hoja (A4 apaisado).',
                   L.fmt(italic=True, font_size=9, font_color=MUTED))
    cabs = ['Portero', 'Último wellness', 'Readiness', 'vs su media (z)', 'Molestias (7 días)', 'Último RPE', 'Carga 7 días',
            'CMJ (cm)', 'Δ CMJ vs base', 'RSI-mod', 'Estado']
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
        ws.write_formula(r, 1, f'=IF(AJUSTES!$A{2 + k}="","",AJUSTES!$A{2 + k})', L.fmt(border=1, border_color=LINE, bold=True))
        ws.write_formula(r, 2, f'=IF({p}="","",IFERROR(1/(1/MAXIFS({W["A"]},{W["B"]},{p},{W["A"]},"<="&{F},{W["K"]},">=6")),"—"))',
                         L.fmt(border=1, border_color=LINE, align='center', num_format='dd/mm'))
        ws.write_formula(r, 3, f'=IF(OR({p}="",$C{R}="—"),"",AVERAGEIFS({W["L"]},{W["B"]},{p},{W["A"]},$C{R}))',
                         L.fmt(border=1, border_color=LINE, align='center', num_format='0%', bold=True))
        z = (f'IF(OR($D{R}="",COUNTIFS({W["B"]},{p},{W["A"]},">="&($C{R}-DiasRef),{W["A"]},"<"&$C{R},{W["K"]},">=6")<5),"",'
             f'IFERROR(($D{R}-AVERAGEIFS({W["L"]},{W["B"]},{p},{W["A"]},">="&($C{R}-DiasRef),{W["A"]},"<"&$C{R},{W["K"]},">=6"))/'
             f'STDEV.S(IF(({W["B"]}={p})*({W["A"]}>=$C{R}-DiasRef)*({W["A"]}<$C{R})*ISNUMBER({W["K"]}),{W["L"]})),""))')
        ws.write_array_formula(r, 4, r, 4, '{=IFERROR(' + z + ',"")}', L.fmt(border=1, border_color=LINE, align='center', num_format='+0.0;-0.0;0.0'))
        ws.write_formula(r, 5, f'=IF({p}="","",IFERROR(LOOKUP(2,1/(({W["B"]}={p})*({W["A"]}<={F})*({W["A"]}>={F}-6)*({W["J"]}<>"")),{W["J"]}),"—"))',
                         L.fmt(border=1, border_color=LINE, text_wrap=True, font_size=9))
        fr = f'MAXIFS({C["B"]},{C["C"]},{p},{C["B"]},"<="&{F},{C["G"]},">=0")'
        ws.write_formula(r, 6, f'=IF({p}="","",IFERROR(AVERAGEIFS({C["G"]},{C["C"]},{p},{C["B"]},1/(1/{fr}))&" ("&TEXT({fr},"dd/mm")&")","—"))', base)
        ws.write_formula(r, 7, f'=IF({p}="","",SUMIFS({C["I"]},{C["C"]},{p},{C["B"]},">="&({F}-6),{C["B"]},"<="&{F}))',
                         L.fmt(border=1, border_color=LINE, align='center', num_format='#,##0'))
        ultimo = lambda v: f'IFERROR(AVERAGEIFS({v},{J["B"]},{p},{J["A"]},1/(1/MAXIFS({J["A"]},{J["B"]},{p},{J["A"]},"<="&{F},{v},">0"))),"")'
        ws.write_formula(r, 8, f'=IF({p}="","",{ultimo(J["D"])})', L.fmt(border=1, border_color=LINE, align='center', num_format='0.0'))
        delta = (f'IF(OR({p}="",$I{R}="",COUNTIFS({J["B"]},{p},{J["D"]},">0")<NBase+1),"",'
                 f'$I{R}-AVERAGEIFS({J["D"]},{J["B"]},{p},{J["A"]},"<="&SMALL(IF(({J["B"]}={p})*({J["D"]}>0),{J["A"]}),NBase),{J["D"]},">0"))')
        ws.write_array_formula(r, 9, r, 9, '{=IFERROR(' + delta + ',"")}', L.fmt(border=1, border_color=LINE, align='center', num_format='+0.0;-0.0;0.0'))
        ws.write_formula(r, 10, f'=IF({p}="","",{ultimo(J["E"])})', L.fmt(border=1, border_color=LINE, align='center', num_format='0.00'))
        ws.write_formula(r, 11, f'=IF({p}="","",IF($C{R}="—","SIN DATOS",IF(IF(ISNUMBER($E{R}),$E{R}<=zRojo,FALSE),"ALERTA",'
                                f'IF(OR(IF(ISNUMBER($E{R}),$E{R}<=zAmbar,FALSE),IF(AND(ISNUMBER($J{R}),ISNUMBER($M{R})),$J{R}<-$M{R},FALSE),$F{R}<>"—"),"VIGILAR","OK"))))',
                         L.fmt(border=1, border_color=LINE, align='center', bold=True))
        swc = (f'IF(OR({p}="",COUNTIFS({J["B"]},{p},{J["D"]},">0")<NBase+1),"",FactorSWC*STDEV.S(IF(({J["B"]}={p})*({J["D"]}>0),{J["D"]})))')
        ws.write_array_formula(r, 12, r, 12, '{=IFERROR(' + swc + ',"")}')
    wbf = L.wb.add_format
    reglas = [('L6:L11', '=$L6="ALERTA"', ROJO_BG, '#8E1B1B'), ('L6:L11', '=$L6="VIGILAR"', AMBAR_BG, '#7A4A00'),
              ('L6:L11', '=$L6="OK"', VERDE_BG, '#1B5E20'),
              ('D6:E11', '=IF(ISNUMBER($E6),$E6<=zRojo,FALSE)', ROJO_BG, '#8E1B1B'), ('D6:E11', '=IF(ISNUMBER($E6),$E6<=zAmbar,FALSE)', AMBAR_BG, '#7A4A00'),
              ('J6:J11', '=IF(AND(ISNUMBER($J6),ISNUMBER($M6)),$J6<-$M6,FALSE)', ROJO_BG, '#8E1B1B'),
              ('J6:J11', '=IF(AND(ISNUMBER($J6),ISNUMBER($M6)),$J6>$M6,FALSE)', VERDE_BG, '#1B5E20'),
              ('F6:F11', '=AND($F6<>"",$F6<>"—")', AMBAR_BG, '#7A4A00')]
    for rango, f, fondo, color in reglas:
        ws.conditional_format(rango, {'type': 'formula', 'criteria': f, 'format': wbf({'bg_color': fondo, 'font_color': color})})
    ws.merge_range(12, 1, 14, 11,
                   'Estado: ALERTA si el readiness está muy por debajo de su propia media (z ≤ z rojo de AJUSTES). '
                   'VIGILAR si está algo por debajo (z ≤ z ámbar), si el CMJ ha bajado más que el SWC o si hay una molestia anotada en los últimos 7 días. '
                   'Δ CMJ en verde/rojo: cambio mayor que el SWC. Son ayudas para decidir, no diagnósticos.',
                   L.fmt(italic=True, font_size=9, font_color=MUTED, text_wrap=True, valign='top'))
    ws.set_landscape()
    ws.set_paper(9)
    ws.fit_to_pages(1, 1)
    ws.print_area('A1:L15')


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
          f"Abalakov {len(datos['ab'])} · Fuerza {len(datos['fuerza'])} · Porteros {datos['listas']['porteros']}")
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
