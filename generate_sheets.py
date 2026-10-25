import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.formatting.rule import CellIsRule

wb = openpyxl.Workbook()

# Colors
COLOR_NAVY = "1E293B"      # Dark Slate for headers
COLOR_WHITE = "FFFFFF"
COLOR_ACCENT = "0D9488"    # Teal accent
COLOR_BORDER = "CBD5E1"
COLOR_GRAY_LIGHT = "F8FAFC"
COLOR_CARD_BG = "F1F5F9"

font_header = Font(name="Segoe UI", size=11, bold=True, color=COLOR_WHITE)
font_title = Font(name="Segoe UI", size=15, bold=True, color=COLOR_NAVY)
font_subtitle = Font(name="Segoe UI", size=10, italic=True, color="64748B")
font_bold = Font(name="Segoe UI", size=10, bold=True, color=COLOR_NAVY)
font_regular = Font(name="Segoe UI", size=10, color="0F172A")
font_kpi_label = Font(name="Segoe UI", size=9, bold=True, color="475569")
font_kpi_value = Font(name="Segoe UI", size=15, bold=True, color="0F172A")

fill_header = PatternFill(start_color=COLOR_NAVY, end_color=COLOR_NAVY, fill_type="solid")
fill_subtotal = PatternFill(start_color="E2E8F0", end_color="E2E8F0", fill_type="solid")

thin_border = Border(
    left=Side(style='thin', color=COLOR_BORDER),
    right=Side(style='thin', color=COLOR_BORDER),
    top=Side(style='thin', color=COLOR_BORDER),
    bottom=Side(style='thin', color=COLOR_BORDER)
)

# -------------------------------------------------------------
# 1. HOJA: DASHBOARD
# -------------------------------------------------------------
ws_dash = wb.active
ws_dash.title = "Dashboard"
ws_dash.views.sheetView[0].showGridLines = True

ws_dash["B2"] = "SISTEMA DE CONTROL: CERVEZAS & LICORES"
ws_dash["B2"].font = font_title
ws_dash["B3"] = "Tablero Financiero y Resumen Operativo en Tiempo Real"
ws_dash["B3"].font = font_subtitle

# KPI Cards
kpi_configs = [
    # (Label, Formula, Format, TopLeft, BottomRight, is_highlight)
    ("VENTAS TOTALES", "=SUM(Ventas!H4:H500)", "$#,##0.00", "B5", "C6", False),
    ("COSTO DE MERCANCÍA (COGS)", "=SUM(Ventas!I4:I500)", "$#,##0.00", "D5", "E6", False),
    ("GANANCIA BRUTA VENTAS", "=SUM(Ventas!J4:J500)", "$#,##0.00", "F5", "G6", False),
    ("MARGEN BRUTO PROMEDIO", '=IF(C6>0, G6/C6, 0)', "0.0%", "B8", "C9", False),
    ("GASTOS OPERATIVOS", "=SUM(Gastos!D4:D500)", "$#,##0.00", "D8", "E9", False),
    ("GANANCIA NETA DEL NEGOCIO", "=G6-E9", "$#,##0.00", "F8", "G9", True),
    ("VALOR INVENTARIO (COSTO)", "=SUM(Inventario!O4:O150)", "$#,##0.00", "B11", "C12", False),
    ("ITEMS AGOTADOS / POR REORDENAR", '=COUNTIF(Inventario!J4:J150, "AGOTADO") + COUNTIF(Inventario!J4:J150, "REORDENAR")', '#,##0', "D11", "E12", False),
    ("UNIDADES VENDIDAS TOTALES", "=SUM(Ventas!F4:F500)", '#,##0', "F11", "G12", False),
]

for label, formula, nformat, top_left, bot_right, highlight in kpi_configs:
    c1, r1 = top_left[0], int(top_left[1:])
    c2, r2 = bot_right[0], int(bot_right[1:])
    
    # Title Row
    ws_dash.merge_cells(f"{c1}{r1}:{c2}{r1}")
    title_cell = ws_dash[f"{c1}{r1}"]
    title_cell.value = label
    title_cell.font = font_kpi_label
    title_cell.alignment = Alignment(horizontal="center", vertical="center")
    title_cell.fill = PatternFill(start_color="E2E8F0", end_color="E2E8F0", fill_type="solid")
    
    # Value Row
    ws_dash.merge_cells(f"{c1}{r2}:{c2}{r2}")
    val_cell = ws_dash[f"{c1}{r2}"]
    val_cell.value = formula
    val_cell.font = Font(name="Segoe UI", size=15, bold=True, color="059669" if highlight else "0F172A")
    val_cell.alignment = Alignment(horizontal="center", vertical="center")
    val_cell.number_format = nformat
    val_cell.fill = PatternFill(start_color="ECFDF5" if highlight else "F8FAFC", end_color="ECFDF5" if highlight else "F8FAFC", fill_type="solid")
    
    for r in range(r1, r2 + 1):
        ws_dash[f"{c1}{r}"].border = thin_border
        ws_dash[f"{c2}{r}"].border = thin_border

# Tabla Ventas por Categoría
ws_dash["B14"] = "VENTAS POR CATEGORÍA DE BEBIDA"
ws_dash["B14"].font = font_bold
ws_dash.merge_cells("B14:D14")
ws_dash["B14"].fill = PatternFill(start_color="CBD5E1", end_color="CBD5E1", fill_type="solid")

cat_hdrs = [("B", "Categoría"), ("C", "Ventas Acumuladas ($)"), ("D", "% Total")]
for col_l, name in cat_hdrs:
    ws_dash[f"{col_l}15"] = name
    ws_dash[f"{col_l}15"].font = Font(name="Segoe UI", size=9, bold=True, color=COLOR_WHITE)
    ws_dash[f"{col_l}15"].fill = fill_header
    ws_dash[f"{col_l}15"].alignment = Alignment(horizontal="center")

cats = [
    "Cervezas Nacionales", "Cervezas Importadas", "Whiskies",
    "Rones & Aguardientes", "Tequilas & Mezcales", "Vodkas & Ginebras",
    "Vinos", "Mezcladores & Extras"
]

for idx, cat_name in enumerate(cats, start=16):
    ws_dash[f"B{idx}"] = cat_name
    ws_dash[f"B{idx}"].font = font_regular
    ws_dash[f"B{idx}"].border = thin_border
    
    # Formula sumif from Ventas (Categoría está en columna D de Ventas, Total Venta en H)
    ws_dash[f"C{idx}"] = f'=SUMIF(Ventas!$D$4:$D$500, B{idx}, Ventas!$H$4:$H$500)'
    ws_dash[f"C{idx}"].font = font_regular
    ws_dash[f"C{idx}"].number_format = "$#,##0.00"
    ws_dash[f"C{idx}"].border = thin_border
    
    ws_dash[f"D{idx}"] = f'=IF($C$6>0, C{idx}/$C$6, 0)'
    ws_dash[f"D{idx}"].font = font_regular
    ws_dash[f"D{idx}"].number_format = "0.0%"
    ws_dash[f"D{idx}"].alignment = Alignment(horizontal="right")
    ws_dash[f"D{idx}"].border = thin_border

# Tabla Medios de Pago
ws_dash["F14"] = "DISTRIBUCIÓN POR MÉTODO DE PAGO"
ws_dash["F14"].font = font_bold
ws_dash.merge_cells("F14:G14")
ws_dash["F14"].fill = PatternFill(start_color="CBD5E1", end_color="CBD5E1", fill_type="solid")

ws_dash["F15"] = "Método de Pago"
ws_dash["F15"].font = Font(name="Segoe UI", size=9, bold=True, color=COLOR_WHITE)
ws_dash["F15"].fill = fill_header
ws_dash["F15"].alignment = Alignment(horizontal="center")

ws_dash["G15"] = "Total Recaudado ($)"
ws_dash["G15"].font = Font(name="Segoe UI", size=9, bold=True, color=COLOR_WHITE)
ws_dash["G15"].fill = fill_header
ws_dash["G15"].alignment = Alignment(horizontal="center")

metodos = ["Efectivo", "Tarjeta de Débito", "Tarjeta de Crédito", "Transferencia", "Nequi / Daviplata", "Zelle / Móvil"]
for idx, m_name in enumerate(metodos, start=16):
    ws_dash[f"F{idx}"] = m_name
    ws_dash[f"F{idx}"].font = font_regular
    ws_dash[f"F{idx}"].border = thin_border
    
    # En Ventas, Método de Pago está en la columna K, Total Venta en H
    ws_dash[f"G{idx}"] = f'=SUMIF(Ventas!$K$4:$K$500, F{idx}, Ventas!$H$4:$H$500)'
    ws_dash[f"G{idx}"].font = font_regular
    ws_dash[f"G{idx}"].number_format = "$#,##0.00"
    ws_dash[f"G{idx}"].border = thin_border

# Guía de Inicio Rápido
ws_dash["B26"] = "🚀 GUÍA DE INICIO RÁPIDO PARA HOJAS DE CÁLCULO DE GOOGLE"
ws_dash["B26"].font = font_bold
ws_dash.merge_cells("B26:G26")
ws_dash["B26"].fill = PatternFill(start_color="DBEAFE", end_color="DBEAFE", fill_type="solid")

quick_steps = [
    "1. Subir a Google Drive: Entra a drive.google.com -> botón '+ Nuevo' -> 'Subir archivo' -> selecciona este .xlsx.",
    "2. Abrir en Google Sheets: Haz clic en el archivo subido y selecciona 'Abrir con Hoja de cálculo de Google'.",
    "3. Catálogo (Hoja 'Inventario'): Modifica o agrega tus licores y cervezas con su Stock Inicial, Costo de compra y Precio de venta.",
    "4. Registrar Ventas (Hoja 'Ventas'): Selecciona el Código del producto y la cantidad; los precios, totales y ganancias se llenan solos.",
    "5. Registrar Compras (Hoja 'Compras'): Cuando te llegue pedido de cervecería o licorera, anótalo aquí para sumar stock automáticamente.",
    "6. Gastos (Hoja 'Gastos'): Anota tus facturas de luz, hielo, vasos, salarios para ver tu Ganancia Neta Real en este Dashboard."
]

for idx, step in enumerate(quick_steps, start=27):
    ws_dash[f"B{idx}"] = step
    ws_dash[f"B{idx}"].font = font_regular
    ws_dash.merge_cells(f"B{idx}:G{idx}")

ws_dash.column_dimensions["A"].width = 4
ws_dash.column_dimensions["B"].width = 24
ws_dash.column_dimensions["C"].width = 20
ws_dash.column_dimensions["D"].width = 24
ws_dash.column_dimensions["E"].width = 20
ws_dash.column_dimensions["F"].width = 24
ws_dash.column_dimensions["G"].width = 20


# -------------------------------------------------------------
# 2. HOJA: INVENTARIO
# -------------------------------------------------------------
ws_inv = wb.create_sheet(title="Inventario")
ws_inv.views.sheetView[0].showGridLines = True

ws_inv["A1"] = "CONTROL DE INVENTARIO Y CATÁLOGO DE PRODUCTOS"
ws_inv["A1"].font = font_title
ws_inv["A2"] = "El Stock Actual, las Alertas y las Ganancias Unitarias se calculan de forma automática"
ws_inv["A2"].font = font_subtitle

inv_columns = [
    ("A", "Código", 12),
    ("B", "Nombre del Producto", 32),
    ("C", "Categoría", 22),
    ("D", "Presentación", 14),
    ("E", "Stock Inicial", 13),
    ("F", "Entradas (Compras)", 17),
    ("G", "Salidas (Ventas)", 16),
    ("H", "Stock Actual", 14),
    ("I", "Stock Mínimo", 14),
    ("J", "Estado Stock", 16),
    ("K", "Costo Unit. Compra", 18),
    ("L", "Precio Venta (PVP)", 18),
    ("M", "Ganancia Unit. ($)", 18),
    ("N", "Margen (%)", 14),
    ("O", "Valor Total Stock", 18),
]

for col, name, width in inv_columns:
    cell = f"{col}3"
    ws_inv[cell] = name
    ws_inv[cell].font = font_header
    ws_inv[cell].fill = fill_header
    ws_inv[cell].alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws_inv.column_dimensions[col].width = width

sample_inventory = [
    ("CER-001", "Cerveza Corona Extra 355ml", "Cervezas Importadas", "Botella", 48, 12, 1.10, 2.00),
    ("CER-002", "Cerveza Heineken 330ml", "Cervezas Importadas", "Lata", 72, 18, 0.95, 1.75),
    ("CER-003", "Cerveza Stella Artois 330ml", "Cervezas Importadas", "Botella", 36, 12, 1.20, 2.25),
    ("CER-004", "Cerveza Modelo Especial 355ml", "Cervezas Importadas", "Lata", 12, 12, 1.05, 1.90),
    ("CER-005", "Cerveza Águila / Cristal 330ml", "Cervezas Nacionales", "Botella", 96, 24, 0.70, 1.25),
    ("CER-006", "Cerveza Club Colombia Dorada 330ml", "Cervezas Nacionales", "Lata", 60, 18, 0.80, 1.50),
    ("CER-007", "Cerveza Artesanal IPA 330ml", "Cervezas Nacionales", "Botella", 24, 6, 1.60, 3.00),
    ("WHI-001", "Johnnie Walker Black Label 750ml", "Whiskies", "Botella", 12, 3, 26.00, 38.00),
    ("WHI-002", "Buchanan's 12 Años 750ml", "Whiskies", "Botella", 10, 2, 28.50, 42.00),
    ("WHI-003", "Old Parr 12 Años 750ml", "Whiskies", "Botella", 8, 2, 25.00, 37.00),
    ("RON-001", "Ron Zacapa 23 Solera 750ml", "Rones & Aguardientes", "Botella", 5, 2, 42.00, 60.00),
    ("RON-002", "Ron Flor de Caña 12 Años 750ml", "Rones & Aguardientes", "Botella", 9, 2, 22.00, 33.00),
    ("RON-003", "Aguardiente Antioqueño 750ml", "Rones & Aguardientes", "Botella", 20, 6, 8.50, 14.00),
    ("TEQ-001", "Tequila Don Julio Blanco 750ml", "Tequilas & Mezcales", "Botella", 6, 2, 38.00, 55.00),
    ("TEQ-002", "Tequila José Cuervo Especial 750ml", "Tequilas & Mezcales", "Botella", 14, 3, 13.50, 22.00),
    ("VOD-001", "Vodka Absolut Regular 750ml", "Vodkas & Ginebras", "Botella", 15, 3, 12.00, 20.00),
    ("VOD-002", "Vodka Smirnoff Red 750ml", "Vodkas & Ginebras", "Botella", 18, 4, 9.50, 16.00),
    ("GIN-001", "Ginebra Tanqueray London Dry 750ml", "Vodkas & Ginebras", "Botella", 8, 2, 19.00, 30.00),
    ("VIN-001", "Vino Tinto Casillero del Diablo Cabernet", "Vinos", "Botella", 18, 4, 7.50, 13.00),
    ("MEZ-001", "Agua Tónica Canada Dry 300ml", "Mezcladores & Extras", "Lata", 48, 12, 0.50, 1.20),
    ("MEZ-002", "Red Bull Energy Drink 250ml", "Mezcladores & Extras", "Lata", 36, 10, 1.40, 2.75)
]

for row_idx, item in enumerate(sample_inventory, start=4):
    code, name, cat, pres, stock_ini, stock_min, cost, price = item
    
    ws_inv[f"A{row_idx}"] = code
    ws_inv[f"B{row_idx}"] = name
    ws_inv[f"C{row_idx}"] = cat
    ws_inv[f"D{row_idx}"] = pres
    ws_inv[f"E{row_idx}"] = stock_ini
    
    # Formulas Entradas y Salidas
    # Compras: Cód Producto está en Col D, Cantidad en Col F
    ws_inv[f"F{row_idx}"] = f'=SUMIF(Compras!$D$4:$D$500, A{row_idx}, Compras!$F$4:$F$500)'
    # Ventas: Cód Producto está en Col C, Cantidad en Col F
    ws_inv[f"G{row_idx}"] = f'=SUMIF(Ventas!$C$4:$C$500, A{row_idx}, Ventas!$F$4:$F$500)'
    
    # Stock Actual = Stock Inicial + Compras - Ventas
    ws_inv[f"H{row_idx}"] = f'=E{row_idx}+F{row_idx}-G{row_idx}'
    ws_inv[f"I{row_idx}"] = stock_min
    
    # Estado Stock
    ws_inv[f"J{row_idx}"] = f'=IF(H{row_idx}<=0, "AGOTADO", IF(H{row_idx}<=I{row_idx}, "REORDENAR", "DISPONIBLE"))'
    
    ws_inv[f"K{row_idx}"] = cost
    ws_inv[f"L{row_idx}"] = price
    ws_inv[f"M{row_idx}"] = f'=L{row_idx}-K{row_idx}'
    ws_inv[f"N{row_idx}"] = f'=IF(L{row_idx}>0, (L{row_idx}-K{row_idx})/L{row_idx}, 0)'
    ws_inv[f"O{row_idx}"] = f'=H{row_idx}*K{row_idx}'
    
    for c_letter in ["A","B","C","D","E","F","G","H","I","J","K","L","M","N","O"]:
        cell_ref = f"{c_letter}{row_idx}"
        ws_inv[cell_ref].font = font_regular
        ws_inv[cell_ref].border = thin_border
        
    ws_inv[f"A{row_idx}"].alignment = Alignment(horizontal="center")
    ws_inv[f"D{row_idx}"].alignment = Alignment(horizontal="center")
    ws_inv[f"E{row_idx}"].alignment = Alignment(horizontal="center")
    ws_inv[f"F{row_idx}"].alignment = Alignment(horizontal="center")
    ws_inv[f"G{row_idx}"].alignment = Alignment(horizontal="center")
    ws_inv[f"H{row_idx}"].alignment = Alignment(horizontal="center")
    ws_inv[f"H{row_idx}"].font = font_bold
    ws_inv[f"I{row_idx}"].alignment = Alignment(horizontal="center")
    ws_inv[f"J{row_idx}"].alignment = Alignment(horizontal="center")
    ws_inv[f"J{row_idx}"].font = font_bold
    
    ws_inv[f"K{row_idx}"].number_format = "$#,##0.00"
    ws_inv[f"L{row_idx}"].number_format = "$#,##0.00"
    ws_inv[f"M{row_idx}"].number_format = "$#,##0.00"
    ws_inv[f"N{row_idx}"].number_format = "0.0%"
    ws_inv[f"O{row_idx}"].number_format = "$#,##0.00"

tot_inv_row = len(sample_inventory) + 4
ws_inv[f"A{tot_inv_row}"] = "TOTALES"
ws_inv[f"E{tot_inv_row}"] = f'=SUM(E4:E{tot_inv_row-1})'
ws_inv[f"F{tot_inv_row}"] = f'=SUM(F4:F{tot_inv_row-1})'
ws_inv[f"G{tot_inv_row}"] = f'=SUM(G4:G{tot_inv_row-1})'
ws_inv[f"H{tot_inv_row}"] = f'=SUM(H4:H{tot_inv_row-1})'
ws_inv[f"O{tot_inv_row}"] = f'=SUM(O4:O{tot_inv_row-1})'

for c_letter in ["A","B","C","D","E","F","G","H","I","J","K","L","M","N","O"]:
    cell_ref = f"{c_letter}{tot_inv_row}"
    ws_inv[cell_ref].font = font_bold
    ws_inv[cell_ref].fill = fill_subtotal
    ws_inv[cell_ref].border = thin_border
    if c_letter in ["E","F","G","H"]:
        ws_inv[cell_ref].alignment = Alignment(horizontal="center")
    if c_letter == "O":
        ws_inv[cell_ref].number_format = "$#,##0.00"

# Formato Condicional para Estado Stock
fill_agotado = PatternFill(start_color="FEE2E2", end_color="FEE2E2", fill_type="solid")
font_agotado = Font(color="991B1B", bold=True)
fill_reordenar = PatternFill(start_color="FEF3C7", end_color="FEF3C7", fill_type="solid")
font_reordenar = Font(color="92400E", bold=True)
fill_disponible = PatternFill(start_color="DCFCE7", end_color="DCFCE7", fill_type="solid")
font_disponible = Font(color="166534", bold=True)

ws_inv.conditional_formatting.add("J4:J150", CellIsRule(operator='equal', formula=['"AGOTADO"'], fill=fill_agotado, font=font_agotado))
ws_inv.conditional_formatting.add("J4:J150", CellIsRule(operator='equal', formula=['"REORDENAR"'], fill=fill_reordenar, font=font_reordenar))
ws_inv.conditional_formatting.add("J4:J150", CellIsRule(operator='equal', formula=['"DISPONIBLE"'], fill=fill_disponible, font=font_disponible))


# -------------------------------------------------------------
# 3. HOJA: VENTAS
# -------------------------------------------------------------
ws_ventas = wb.create_sheet(title="Ventas")
ws_ventas.views.sheetView[0].showGridLines = True

ws_ventas["A1"] = "REGISTRO DE VENTAS DIARIAS"
ws_ventas["A1"].font = font_title
ws_ventas["A2"] = "Selecciona el Código de Producto y la cantidad; los precios, totales y costos se completan automáticamente"
ws_ventas["A2"].font = font_subtitle

ventas_columns = [
    ("A", "Ticket #", 12),
    ("B", "Fecha", 14),
    ("C", "Cód. Producto", 15),
    ("D", "Categoría", 22),
    ("E", "Nombre Producto", 32),
    ("F", "Cantidad", 12),
    ("G", "Precio Unitario", 16),
    ("H", "Total Venta ($)", 18),
    ("I", "Costo Total ($)", 16),
    ("J", "Ganancia Venta ($)", 18),
    ("K", "Método de Pago", 18),
    ("L", "Notas / Cliente", 22)
]

for col, name, width in ventas_columns:
    cell = f"{col}3"
    ws_ventas[cell] = name
    ws_ventas[cell].font = font_header
    ws_ventas[cell].fill = fill_header
    ws_ventas[cell].alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws_ventas.column_dimensions[col].width = width

sample_sales = [
    ("T-1001", "2026-10-20", "CER-001", 6, "Efectivo", "Mesa 1"),
    ("T-1001", "2026-10-20", "MEZ-001", 2, "Efectivo", "Mesa 1"),
    ("T-1002", "2026-10-20", "WHI-001", 1, "Tarjeta de Débito", "Cliente Barra"),
    ("T-1002", "2026-10-20", "MEZ-002", 4, "Tarjeta de Débito", "Cliente Barra"),
    ("T-1003", "2026-10-21", "CER-005", 12, "Transferencia", "Pedido a domicilio"),
    ("T-1004", "2026-10-21", "RON-003", 2, "Efectivo", "Mesa 4"),
    ("T-1005", "2026-10-22", "TEQ-001", 1, "Tarjeta de Crédito", "VIP Terraza"),
    ("T-1006", "2026-10-22", "CER-002", 8, "Efectivo", "Barra Principal"),
    ("T-1007", "2026-10-23", "VIN-001", 3, "Transferencia", "Cena Reservada"),
    ("T-1008", "2026-10-23", "CER-007", 6, "Efectivo", "Mesa 2"),
    ("T-1009", "2026-10-24", "VOD-001", 1, "Tarjeta de Crédito", "Mesa 5"),
    ("T-1009", "2026-10-24", "MEZ-002", 3, "Tarjeta de Crédito", "Mesa 5"),
    ("T-1010", "2026-10-24", "CER-001", 12, "Efectivo", "Grupo Cerveceros"),
    ("T-1011", "2026-10-25", "WHI-002", 1, "Nequi / Daviplata", "Cumpleaños")
]

for row_idx, sale in enumerate(sample_sales, start=4):
    ticket, fecha, cod, cant, metodo, notas = sale
    
    ws_ventas[f"A{row_idx}"] = ticket
    ws_ventas[f"B{row_idx}"] = fecha
    ws_ventas[f"C{row_idx}"] = cod
    
    # Categoría (Columna C es la 3 de Inventario)
    ws_ventas[f"D{row_idx}"] = f'=IFERROR(VLOOKUP(C{row_idx}, Inventario!$A$4:$O$150, 3, FALSE), "")'
    
    # Nombre del Producto (Columna B es la 2 de Inventario)
    ws_ventas[f"E{row_idx}"] = f'=IFERROR(VLOOKUP(C{row_idx}, Inventario!$A$4:$O$150, 2, FALSE), "")'
    
    ws_ventas[f"F{row_idx}"] = cant
    
    # Precio Unitario de Venta (Columna L es la 12 de Inventario)
    ws_ventas[f"G{row_idx}"] = f'=IFERROR(VLOOKUP(C{row_idx}, Inventario!$A$4:$O$150, 12, FALSE), 0)'
    
    # Total Venta = Cantidad * Precio Unitario
    ws_ventas[f"H{row_idx}"] = f'=F{row_idx}*G{row_idx}'
    
    # Costo Total = Cantidad * Costo Unitario (Columna K es la 11 de Inventario)
    ws_ventas[f"I{row_idx}"] = f'=F{row_idx}*IFERROR(VLOOKUP(C{row_idx}, Inventario!$A$4:$O$150, 11, FALSE), 0)'
    
    # Ganancia Venta = Total Venta - Costo Total
    ws_ventas[f"J{row_idx}"] = f'=H{row_idx}-I{row_idx}'
    
    ws_ventas[f"K{row_idx}"] = metodo
    ws_ventas[f"L{row_idx}"] = notas
    
    for c_letter in ["A","B","C","D","E","F","G","H","I","J","K","L"]:
        cell_ref = f"{c_letter}{row_idx}"
        ws_ventas[cell_ref].font = font_regular
        ws_ventas[cell_ref].border = thin_border
        
    ws_ventas[f"A{row_idx}"].alignment = Alignment(horizontal="center")
    ws_ventas[f"B{row_idx}"].alignment = Alignment(horizontal="center")
    ws_ventas[f"C{row_idx}"].alignment = Alignment(horizontal="center")
    ws_ventas[f"F{row_idx}"].alignment = Alignment(horizontal="center")
    ws_ventas[f"K{row_idx}"].alignment = Alignment(horizontal="center")
    
    ws_ventas[f"G{row_idx}"].number_format = "$#,##0.00"
    ws_ventas[f"H{row_idx}"].number_format = "$#,##0.00"
    ws_ventas[f"I{row_idx}"].number_format = "$#,##0.00"
    ws_ventas[f"J{row_idx}"].number_format = "$#,##0.00"

tot_ventas_row = len(sample_sales) + 4
ws_ventas[f"A{tot_ventas_row}"] = "TOTALES"
ws_ventas[f"F{tot_ventas_row}"] = f'=SUM(F4:F{tot_ventas_row-1})'
ws_ventas[f"H{tot_ventas_row}"] = f'=SUM(H4:H{tot_ventas_row-1})'
ws_ventas[f"I{tot_ventas_row}"] = f'=SUM(I4:I{tot_ventas_row-1})'
ws_ventas[f"J{tot_ventas_row}"] = f'=SUM(J4:J{tot_ventas_row-1})'

for c_letter in ["A","B","C","D","E","F","G","H","I","J","K","L"]:
    cell_ref = f"{c_letter}{tot_ventas_row}"
    ws_ventas[cell_ref].font = font_bold
    ws_ventas[cell_ref].fill = fill_subtotal
    ws_ventas[cell_ref].border = thin_border
    if c_letter in ["H","I","J"]:
        ws_ventas[cell_ref].number_format = "$#,##0.00"
    if c_letter == "F":
        ws_ventas[cell_ref].alignment = Alignment(horizontal="center")


# -------------------------------------------------------------
# 4. HOJA: COMPRAS
# -------------------------------------------------------------
ws_compras = wb.create_sheet(title="Compras")
ws_compras.views.sheetView[0].showGridLines = True

ws_compras["A1"] = "REGISTRO DE COMPRAS A PROVEEDORES (ENTRADAS)"
ws_compras["A1"].font = font_title
ws_compras["A2"] = "Cada registro suma automáticamente las existencias en la hoja de Inventario"
ws_compras["A2"].font = font_subtitle

compras_columns = [
    ("A", "No. Factura", 14),
    ("B", "Fecha", 14),
    ("C", "Proveedor", 26),
    ("D", "Cód. Producto", 15),
    ("E", "Nombre Producto", 32),
    ("F", "Cant. Comprada", 16),
    ("G", "Costo Unitario ($)", 18),
    ("H", "Total Compra ($)", 18),
    ("I", "Forma de Pago", 18),
    ("J", "Estado Pago", 14)
]

for col, name, width in compras_columns:
    cell = f"{col}3"
    ws_compras[cell] = name
    ws_compras[cell].font = font_header
    ws_compras[cell].fill = fill_header
    ws_compras[cell].alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws_compras.column_dimensions[col].width = width

sample_purchases = [
    ("FAC-8812", "2026-10-18", "Distribuidora Corona/Modelo", "CER-001", 24, 1.10, "Transferencia", "Pagado"),
    ("FAC-8812", "2026-10-18", "Distribuidora Corona/Modelo", "CER-004", 12, 1.05, "Transferencia", "Pagado"),
    ("FAC-3490", "2026-10-19", "Diageo Bebidas Globales", "WHI-001", 6, 26.00, "Crédito 15 días", "Pendiente"),
    ("FAC-3490", "2026-10-19", "Diageo Bebidas Globales", "RON-001", 3, 42.00, "Crédito 15 días", "Pendiente"),
    ("FAC-9011", "2026-10-21", "Cervecería Nacional / Bavaria", "CER-005", 48, 0.70, "Efectivo", "Pagado"),
    ("FAC-9011", "2026-10-21", "Cervecería Nacional / Bavaria", "CER-006", 24, 0.80, "Efectivo", "Pagado"),
    ("FAC-5521", "2026-10-22", "Distribuidora La Favorita", "TEQ-001", 3, 38.00, "Transferencia", "Pagado"),
    ("FAC-5521", "2026-10-22", "Distribuidora La Favorita", "VOD-001", 6, 12.00, "Transferencia", "Pagado"),
    ("FAC-7102", "2026-10-23", "Bodegas & Vinos Finos", "VIN-001", 12, 7.50, "Transferencia", "Pagado"),
    ("FAC-1044", "2026-10-24", "Bebidas & Mezcladores S.A.", "MEZ-002", 24, 1.40, "Efectivo", "Pagado")
]

for row_idx, pur in enumerate(sample_purchases, start=4):
    fac, fecha, prov, cod, cant, cost, forma, est = pur
    
    ws_compras[f"A{row_idx}"] = fac
    ws_compras[f"B{row_idx}"] = fecha
    ws_compras[f"C{row_idx}"] = prov
    ws_compras[f"D{row_idx}"] = cod
    ws_compras[f"E{row_idx}"] = f'=IFERROR(VLOOKUP(D{row_idx}, Inventario!$A$4:$B$150, 2, FALSE), "")'
    ws_compras[f"F{row_idx}"] = cant
    ws_compras[f"G{row_idx}"] = cost
    ws_compras[f"H{row_idx}"] = f'=F{row_idx}*G{row_idx}'
    ws_compras[f"I{row_idx}"] = forma
    ws_compras[f"J{row_idx}"] = est
    
    for c_letter in ["A","B","C","D","E","F","G","H","I","J"]:
        cell_ref = f"{c_letter}{row_idx}"
        ws_compras[cell_ref].font = font_regular
        ws_compras[cell_ref].border = thin_border
        
    ws_compras[f"A{row_idx}"].alignment = Alignment(horizontal="center")
    ws_compras[f"B{row_idx}"].alignment = Alignment(horizontal="center")
    ws_compras[f"D{row_idx}"].alignment = Alignment(horizontal="center")
    ws_compras[f"F{row_idx}"].alignment = Alignment(horizontal="center")
    ws_compras[f"I{row_idx}"].alignment = Alignment(horizontal="center")
    ws_compras[f"J{row_idx}"].alignment = Alignment(horizontal="center")
    
    ws_compras[f"G{row_idx}"].number_format = "$#,##0.00"
    ws_compras[f"H{row_idx}"].number_format = "$#,##0.00"

tot_compras_row = len(sample_purchases) + 4
ws_compras[f"A{tot_compras_row}"] = "TOTALES"
ws_compras[f"F{tot_compras_row}"] = f'=SUM(F4:F{tot_compras_row-1})'
ws_compras[f"H{tot_compras_row}"] = f'=SUM(H4:H{tot_compras_row-1})'

for c_letter in ["A","B","C","D","E","F","G","H","I","J"]:
    cell_ref = f"{c_letter}{tot_compras_row}"
    ws_compras[cell_ref].font = font_bold
    ws_compras[cell_ref].fill = fill_subtotal
    ws_compras[cell_ref].border = thin_border
    if c_letter == "H":
        ws_compras[cell_ref].number_format = "$#,##0.00"
    if c_letter == "F":
        ws_compras[cell_ref].alignment = Alignment(horizontal="center")


# -------------------------------------------------------------
# 5. HOJA: GASTOS
# -------------------------------------------------------------
ws_gastos = wb.create_sheet(title="Gastos")
ws_gastos.views.sheetView[0].showGridLines = True

ws_gastos["A1"] = "CONTROL DE GASTOS OPERATIVOS"
ws_gastos["A1"].font = font_title
ws_gastos["A2"] = "Registra los gastos del negocio (luz/enfriadores, hielo, alquiler, transporte, nómina)"
ws_gastos["A2"].font = font_subtitle

gastos_columns = [
    ("A", "Fecha", 14),
    ("B", "Categoría de Gasto", 24),
    ("C", "Descripción / Concepto", 34),
    ("D", "Monto ($)", 18),
    ("E", "Método de Pago", 18),
    ("F", "Comprobante / Responsable", 26)
]

for col, name, width in gastos_columns:
    cell = f"{col}3"
    ws_gastos[cell] = name
    ws_gastos[cell].font = font_header
    ws_gastos[cell].fill = fill_header
    ws_gastos[cell].alignment = Alignment(horizontal="center", vertical="center")
    ws_gastos.column_dimensions[col].width = width

sample_expenses = [
    ("2026-10-19", "Servicios (Energía/Luz)", "Factura energía - Neveras y vitrinas cerveceras", 85.00, "Transferencia", "Enel / CFE"),
    ("2026-10-20", "Insumos (Hielo/Vasos)", "Compra de 10 bolsas de hielo gourmet", 25.00, "Efectivo", "Hielo Polar"),
    ("2026-10-21", "Transporte & Fletes", "Flete pedido cervecería", 15.00, "Efectivo", "Transportes Rápidos"),
    ("2026-10-22", "Insumos (Hielo/Vasos)", "Vasos desechables cerveceros y servilletas", 18.50, "Efectivo", "Distribuidora Desechables"),
    ("2026-10-23", "Mantenimiento & Limpieza", "Mantenimiento y recarga gas refrigerador", 45.00, "Transferencia", "Técnico Frío"),
    ("2026-10-24", "Personal", "Turno de apoyo viernes y sábado", 50.00, "Efectivo", "Cajero / Bartender"),
    ("2026-10-25", "Insumos (Hielo/Vasos)", "Compra de 8 bolsas de hielo domingo", 20.00, "Efectivo", "Hielo Polar")
]

for row_idx, exp in enumerate(sample_expenses, start=4):
    fecha, cat, desc, monto, metodo, resp = exp
    
    ws_gastos[f"A{row_idx}"] = fecha
    ws_gastos[f"B{row_idx}"] = cat
    ws_gastos[f"C{row_idx}"] = desc
    ws_gastos[f"D{row_idx}"] = monto
    ws_gastos[f"E{row_idx}"] = metodo
    ws_gastos[f"F{row_idx}"] = resp
    
    for c_letter in ["A","B","C","D","E","F"]:
        cell_ref = f"{c_letter}{row_idx}"
        ws_gastos[cell_ref].font = font_regular
        ws_gastos[cell_ref].border = thin_border
        
    ws_gastos[f"A{row_idx}"].alignment = Alignment(horizontal="center")
    ws_gastos[f"E{row_idx}"].alignment = Alignment(horizontal="center")
    ws_gastos[f"D{row_idx}"].number_format = "$#,##0.00"

tot_gastos_row = len(sample_expenses) + 4
ws_gastos[f"A{tot_gastos_row}"] = "TOTAL GASTOS"
ws_gastos[f"D{tot_gastos_row}"] = f'=SUM(D4:D{tot_gastos_row-1})'
ws_gastos[f"D{tot_gastos_row}"].number_format = "$#,##0.00"

for c_letter in ["A","B","C","D","E","F"]:
    cell_ref = f"{c_letter}{tot_gastos_row}"
    ws_gastos[cell_ref].font = font_bold
    ws_gastos[cell_ref].fill = fill_subtotal
    ws_gastos[cell_ref].border = thin_border


# -------------------------------------------------------------
# 6. HOJA: CONFIG (Listas de Validación)
# -------------------------------------------------------------
ws_cfg = wb.create_sheet(title="Config")
ws_cfg.views.sheetView[0].showGridLines = True

ws_cfg["A1"] = "PARÁMETROS Y LISTAS MAESTRAS"
ws_cfg["A1"].font = font_title
ws_cfg["A2"] = "Puedes agregar más categorías o métodos de pago aquí para usarlos en los menús desplegables"
ws_cfg["A2"].font = font_subtitle

cfg_sections = [
    ("A", "Categorías de Productos", [
        "Cervezas Nacionales", "Cervezas Importadas", "Whiskies",
        "Rones & Aguardientes", "Tequilas & Mezcales", "Vodkas & Ginebras",
        "Vinos", "Mezcladores & Extras", "Snacks"
    ]),
    ("C", "Presentaciones", [
        "Botella", "Lata", "Six-pack", "Caja x 24", "Caja x 12", "Litro", "Media Botella", "Trago / Copa"
    ]),
    ("E", "Métodos de Pago", [
        "Efectivo", "Tarjeta de Débito", "Tarjeta de Crédito", "Transferencia", "Nequi / Daviplata", "Zelle / Móvil"
    ]),
    ("G", "Categorías de Gastos", [
        "Servicios (Energía/Luz)", "Insumos (Hielo/Vasos)", "Transporte & Fletes",
        "Mantenimiento & Limpieza", "Personal", "Alquiler de Local", "Marketing / Publicidad", "Otros"
    ])
]

for col, title, items in cfg_sections:
    ws_cfg[f"{col}3"] = title
    ws_cfg[f"{col}3"].font = font_header
    ws_cfg[f"{col}3"].fill = fill_header
    ws_cfg.column_dimensions[col].width = 28
    
    for r_idx, val in enumerate(items, start=4):
        ws_cfg[f"{col}{r_idx}"] = val
        ws_cfg[f"{col}{r_idx}"].font = font_regular
        ws_cfg[f"{col}{r_idx}"].border = thin_border

# Añadir validaciones desplegables compatibles con Google Sheets
dv_cat = DataValidation(type="list", formula1='=Config!$A$4:$A$15', allow_blank=True)
ws_inv.add_data_validation(dv_cat)
dv_cat.add("C4:C150")

dv_pres = DataValidation(type="list", formula1='=Config!$C$4:$C$15', allow_blank=True)
ws_inv.add_data_validation(dv_pres)
dv_pres.add("D4:D150")

dv_metodo_ventas = DataValidation(type="list", formula1='=Config!$E$4:$E$15', allow_blank=True)
ws_ventas.add_data_validation(dv_metodo_ventas)
dv_metodo_ventas.add("K4:K500")

dv_gasto_cat = DataValidation(type="list", formula1='=Config!$G$4:$G$15', allow_blank=True)
ws_gastos.add_data_validation(dv_gasto_cat)
dv_gasto_cat.add("B4:B500")

dv_gasto_metodo = DataValidation(type="list", formula1='=Config!$E$4:$E$15', allow_blank=True)
ws_gastos.add_data_validation(dv_gasto_metodo)
dv_gasto_metodo.add("E4:E500")

output_path = r"C:\Users\PC\.gemini\antigravity\scratch\control-cervezas-licores\Control_Inventario_Finanzas_Licores.xlsx"
wb.save(output_path)
print(f"Plantilla final creada con éxito en: {output_path}")
