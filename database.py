# ==============================================================================
# 🗄️ DATABASE.PY - BASE DE DATOS SQLITE PARA JYM STORE & INVENTARIO
# Multi-bodega, remisiones con firma, códigos de barras y cuentas de locales
# ==============================================================================

import sqlite3
import os
import json
from datetime import datetime, timedelta

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATOS_DIR = os.path.join(BASE_DIR, "datos")
os.makedirs(DATOS_DIR, exist_ok=True)
DB_PATH = os.path.join(DATOS_DIR, "jym.db")

UBICACIONES = [
    "Bodega Principal",
    "Local 1",
    "Local 2",
    "Local 3"
]

CATEGORIAS = [
    "Cargadores & Adaptadores",
    "Cables de Datos",
    "Vidrios & Protectores",
    "Estuches & Fundas",
    "Audio & Auriculares",
    "Soportes & Varios"
]

def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_conn()
    c = conn.cursor()

    # 1. Tabla de Productos
    c.execute("""
        CREATE TABLE IF NOT EXISTS productos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            codigo TEXT UNIQUE NOT NULL,
            nombre TEXT NOT NULL,
            categoria TEXT NOT NULL,
            modelo_compatibilidad TEXT DEFAULT '',
            calidad TEXT DEFAULT 'Original',
            costo_importacion INTEGER DEFAULT 0,
            precio_mayorista INTEGER DEFAULT 0,
            precio_detal INTEGER DEFAULT 0,
            stock_minimo INTEGER DEFAULT 20,
            fecha_creacion TEXT NOT NULL
        )
    """)

    try:
        c.execute("ALTER TABLE productos ADD COLUMN calidad TEXT DEFAULT 'Original'")
    except sqlite3.OperationalError:
        pass

    try:
        c.execute("ALTER TABLE productos ADD COLUMN letras_clave TEXT DEFAULT ''")
    except sqlite3.OperationalError:
        pass

    try:
        c.execute("ALTER TABLE entradas_mercancia ADD COLUMN letras_clave TEXT DEFAULT ''")
    except sqlite3.OperationalError:
        pass

    # 2. Tabla de Stock por Ubicación (Bodegas y Locales)
    c.execute("""
        CREATE TABLE IF NOT EXISTS stock_ubicaciones (
            producto_id INTEGER NOT NULL,
            ubicacion TEXT NOT NULL,
            cantidad INTEGER DEFAULT 0,
            PRIMARY KEY (producto_id, ubicacion),
            FOREIGN KEY (producto_id) REFERENCES productos (id) ON DELETE CASCADE
        )
    """)

    # 3. Tabla de Remisiones (Traslados y Despachos)
    c.execute("""
        CREATE TABLE IF NOT EXISTS remisiones (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            numero_remision TEXT UNIQUE NOT NULL,
            origen TEXT NOT NULL,
            destino TEXT NOT NULL,
            fecha TEXT NOT NULL,
            responsable_despacho TEXT DEFAULT '',
            recibe_nombre TEXT DEFAULT '',
            recibe_cedula TEXT DEFAULT '',
            firma_digital TEXT DEFAULT '',
            total_articulos INTEGER DEFAULT 0,
            total_valor INTEGER DEFAULT 0,
            estado TEXT DEFAULT 'ENTREGADO',
            observaciones TEXT DEFAULT ''
        )
    """)

    # 4. Detalle de Items por Remisión
    c.execute("""
        CREATE TABLE IF NOT EXISTS remision_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            remision_id INTEGER NOT NULL,
            producto_id INTEGER NOT NULL,
            codigo TEXT NOT NULL,
            nombre TEXT NOT NULL,
            cantidad INTEGER NOT NULL,
            precio_unitario INTEGER NOT NULL,
            subtotal INTEGER NOT NULL,
            FOREIGN KEY (remision_id) REFERENCES remisiones (id) ON DELETE CASCADE
        )
    """)

    # 5. Cuentas Corrientes de Locales (Deudas acumuladas)
    c.execute("""
        CREATE TABLE IF NOT EXISTS cuentas_locales (
            local TEXT PRIMARY KEY,
            saldo_deuda INTEGER DEFAULT 0,
            total_despachado INTEGER DEFAULT 0,
            total_abonado INTEGER DEFAULT 0,
            ultima_actualizacion TEXT NOT NULL
        )
    """)

    # 6. Historial de Abonos / Pagos de Locales
    c.execute("""
        CREATE TABLE IF NOT EXISTS abonos_pagos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            local TEXT NOT NULL,
            monto INTEGER NOT NULL,
            metodo TEXT NOT NULL,
            comprobante TEXT DEFAULT '',
            fecha TEXT NOT NULL,
            nota TEXT DEFAULT ''
        )
    """)

    # 7. Facturas de Proveedores (China y Cuentas por Pagar)
    c.execute("""
        CREATE TABLE IF NOT EXISTS proveedores_china (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            proveedor TEXT NOT NULL,
            numero_factura TEXT NOT NULL,
            fecha_compra TEXT NOT NULL,
            fecha_vencimiento TEXT NOT NULL,
            total_cop INTEGER DEFAULT 0,
            abonado_cop INTEGER DEFAULT 0,
            estado TEXT DEFAULT 'PENDIENTE',
            dias_alerta INTEGER DEFAULT 5,
            observaciones TEXT DEFAULT ''
        )
    """)

    # 7b. Historial de Pagos / Abonos a Proveedores
    c.execute("""
        CREATE TABLE IF NOT EXISTS abonos_proveedores (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            proveedor_id INTEGER NOT NULL,
            proveedor TEXT NOT NULL,
            numero_factura TEXT NOT NULL,
            monto INTEGER NOT NULL,
            metodo TEXT DEFAULT 'Transferencia Bancaria',
            comprobante TEXT DEFAULT '',
            fecha TEXT NOT NULL,
            nota TEXT DEFAULT '',
            FOREIGN KEY (proveedor_id) REFERENCES proveedores_china (id) ON DELETE CASCADE
        )
    """)

    # 8. Kardex / Auditoría de Movimientos
    c.execute("""
        CREATE TABLE IF NOT EXISTS movimientos_kardex (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            producto_id INTEGER NOT NULL,
            codigo TEXT NOT NULL,
            tipo TEXT NOT NULL,
            origen TEXT NOT NULL,
            destino TEXT NOT NULL,
            cantidad INTEGER NOT NULL,
            fecha TEXT NOT NULL,
            referencia TEXT DEFAULT ''
        )
    """)

    # 9. Registro de Entradas de Mercancía
    c.execute("""
        CREATE TABLE IF NOT EXISTS entradas_mercancia (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            fecha TEXT NOT NULL,
            producto_id INTEGER NOT NULL,
            codigo TEXT NOT NULL,
            nombre TEXT NOT NULL,
            categoria TEXT NOT NULL,
            calidad TEXT NOT NULL,
            cantidad INTEGER NOT NULL,
            ubicacion TEXT NOT NULL,
            proveedor TEXT DEFAULT '',
            numero_factura TEXT DEFAULT '',
            costo_unitario INTEGER DEFAULT 0,
            costo_total INTEGER DEFAULT 0,
            observaciones TEXT DEFAULT ''
        )
    """)

    conn.commit()

    # Inicializar cuentas de locales si no existen
    for loc in ["Local 1", "Local 2", "Local 3"]:
        c.execute("""
            INSERT OR IGNORE INTO cuentas_locales (local, saldo_deuda, total_despachado, total_abonado, ultima_actualizacion)
            VALUES (?, 0, 0, 0, ?)
        """, (loc, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
    conn.commit()

    # Migrar automáticamente bodegas antiguas (Bodega 1/2/3) a "Bodega Principal"
    bodegas_antiguas = ("Bodega 1 (Principal)", "Bodega 2 (Reserva)", "Bodega 3 (Accesorios)")
    c.execute("""
        SELECT DISTINCT producto_id FROM stock_ubicaciones
        WHERE ubicacion IN (?, ?, ?)
    """, bodegas_antiguas)
    pids_migrar = [r["producto_id"] for r in c.fetchall()]
    for pid_m in pids_migrar:
        c.execute("""
            SELECT COALESCE(SUM(cantidad), 0) FROM stock_ubicaciones
            WHERE producto_id = ? AND ubicacion IN (?, ?, ?, 'Bodega Principal')
        """, (pid_m, *bodegas_antiguas))
        total_bodega = int(c.fetchone()[0] or 0)
        c.execute("""
            DELETE FROM stock_ubicaciones
            WHERE producto_id = ? AND ubicacion IN (?, ?, ?)
        """, (pid_m, *bodegas_antiguas))
        c.execute("""
            INSERT OR REPLACE INTO stock_ubicaciones (producto_id, ubicacion, cantidad)
            VALUES (?, 'Bodega Principal', ?)
        """, (pid_m, total_bodega))

    c.execute("UPDATE entradas_mercancia SET ubicacion = 'Bodega Principal' WHERE ubicacion IN (?, ?, ?)", bodegas_antiguas)
    c.execute("UPDATE remisiones SET origen = 'Bodega Principal' WHERE origen IN (?, ?, ?)", bodegas_antiguas)
    c.execute("UPDATE remisiones SET destino = 'Bodega Principal' WHERE destino IN (?, ?, ?)", bodegas_antiguas)
    c.execute("UPDATE movimientos_kardex SET origen = 'Bodega Principal' WHERE origen IN (?, ?, ?)", bodegas_antiguas)
    c.execute("UPDATE movimientos_kardex SET destino = 'Bodega Principal' WHERE destino IN (?, ?, ?)", bodegas_antiguas)
    conn.commit()

    # Sincronizar automáticamente cualquier entrada previa a la tabla de facturas de proveedores
    sincronizar_facturas_desde_entradas(conn)

    conn.close()

def resetear_base_de_datos():
    """Limpia completamente todas las tablas para iniciar desde cero sin datos demo"""
    conn = get_conn()
    c = conn.cursor()
    c.execute("DELETE FROM productos")
    c.execute("DELETE FROM stock_ubicaciones")
    c.execute("DELETE FROM remisiones")
    c.execute("DELETE FROM remision_items")
    c.execute("DELETE FROM abonos_pagos")
    c.execute("DELETE FROM proveedores_china")
    c.execute("DELETE FROM abonos_proveedores")
    c.execute("DELETE FROM movimientos_kardex")
    c.execute("DELETE FROM entradas_mercancia")
    
    # Reiniciar contadores autoincrementables
    c.execute("DELETE FROM sqlite_sequence")

    # Reiniciar cuentas de locales a $0
    fecha_hoy = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    c.execute("DELETE FROM cuentas_locales")
    for loc in ["Local 1", "Local 2", "Local 3"]:
        c.execute("""
            INSERT INTO cuentas_locales (local, saldo_deuda, total_despachado, total_abonado, ultima_actualizacion)
            VALUES (?, 0, 0, 0, ?)
        """, (loc, fecha_hoy))

    conn.commit()
    conn.close()

def _cargar_datos_demo(conn):
    c = conn.cursor()
    fecha_hoy = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    productos_demo = [
        {
            "codigo": "JYM-1001",
            "nombre": "Cargador Carga Rápida 20W Tipo C",
            "categoria": "Cargadores & Adaptadores",
            "modelo": "iPhone 11 al 15 / Universal",
            "costo": 11000,
            "mayor": 17000,
            "detal": 25000,
            "minimo": 40,
            "stock": {
                "Bodega 1 (Principal)": 450,
                "Bodega 2 (Reserva)": 0,
                "Bodega 3 (Accesorios)": 120,
                "Local 1": 15,
                "Local 2": 30,
                "Local 3": 12
            }
        },
        {
            "codigo": "JYM-1002",
            "nombre": "Cargador 35W Doble Puerto Tipo C",
            "categoria": "Cargadores & Adaptadores",
            "modelo": "Apple / Samsung / Xiaomi",
            "costo": 16000,
            "mayor": 25000,
            "detal": 38000,
            "minimo": 25,
            "stock": {
                "Bodega 1 (Principal)": 280,
                "Bodega 2 (Reserva)": 0,
                "Bodega 3 (Accesorios)": 80,
                "Local 1": 10,
                "Local 2": 20,
                "Local 3": 8
            }
        },
        {
            "codigo": "JYM-1003",
            "nombre": "Cable Tipo C a Lightning 1M Reforzado",
            "categoria": "Cables de Datos",
            "modelo": "iPhone 7 al 14",
            "costo": 3500,
            "mayor": 6500,
            "detal": 12000,
            "minimo": 50,
            "stock": {
                "Bodega 1 (Principal)": 800,
                "Bodega 2 (Reserva)": 0,
                "Bodega 3 (Accesorios)": 250,
                "Local 1": 40,
                "Local 2": 60,
                "Local 3": 35
            }
        },
        {
            "codigo": "JYM-1004",
            "nombre": "Cable Tipo C a Tipo C 60W 1M",
            "categoria": "Cables de Datos",
            "modelo": "iPhone 15 / Samsung / Xiaomi",
            "costo": 4000,
            "mayor": 7500,
            "detal": 14000,
            "minimo": 50,
            "stock": {
                "Bodega 1 (Principal)": 950,
                "Bodega 2 (Reserva)": 0,
                "Bodega 3 (Accesorios)": 300,
                "Local 1": 50,
                "Local 2": 80,
                "Local 3": 45
            }
        },
        {
            "codigo": "JYM-1005",
            "nombre": "Vidrio Cerámico 9D Mate Antihuellas",
            "categoria": "Vidrios & Protectores",
            "modelo": "iPhone 13 / 14 / 15",
            "costo": 1800,
            "mayor": 3500,
            "detal": 8000,
            "minimo": 80,
            "stock": {
                "Bodega 1 (Principal)": 1500,
                "Bodega 2 (Reserva)": 600,
                "Bodega 3 (Accesorios)": 0,
                "Local 1": 80,
                "Local 2": 150,
                "Local 3": 90
            }
        },
        {
            "codigo": "JYM-1006",
            "nombre": "Vidrio Cerámico HD Transparente",
            "categoria": "Vidrios & Protectores",
            "modelo": "Samsung A14 / A24 / A34 / A54",
            "costo": 1600,
            "mayor": 3000,
            "detal": 7000,
            "minimo": 80,
            "stock": {
                "Bodega 1 (Principal)": 1800,
                "Bodega 2 (Reserva)": 800,
                "Bodega 3 (Accesorios)": 0,
                "Local 1": 100,
                "Local 2": 200,
                "Local 3": 110
            }
        },
        {
            "codigo": "JYM-1007",
            "nombre": "Estuche MagSafe Transparente Antiamarilleo",
            "categoria": "Estuches & Fundas",
            "modelo": "iPhone 13 Pro / 14 Pro / 15 Pro",
            "costo": 8500,
            "mayor": 14000,
            "detal": 25000,
            "minimo": 30,
            "stock": {
                "Bodega 1 (Principal)": 600,
                "Bodega 2 (Reserva)": 250,
                "Bodega 3 (Accesorios)": 0,
                "Local 1": 25,
                "Local 2": 50,
                "Local 3": 30
            }
        },
        {
            "codigo": "JYM-1008",
            "nombre": "Auriculares Inalámbricos TWS Pro Bass",
            "categoria": "Audio & Auriculares",
            "modelo": "Bluetooth 5.3 Universal",
            "costo": 22000,
            "mayor": 34000,
            "detal": 55000,
            "minimo": 20,
            "stock": {
                "Bodega 1 (Principal)": 320,
                "Bodega 2 (Reserva)": 0,
                "Bodega 3 (Accesorios)": 90,
                "Local 1": 12,
                "Local 2": 25,
                "Local 3": 15
            }
        }
    ]

    for p in productos_demo:
        c.execute("""
            INSERT INTO productos (codigo, nombre, categoria, modelo_compatibilidad, costo_importacion, precio_mayorista, precio_detal, stock_minimo, fecha_creacion)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (p["codigo"], p["nombre"], p["categoria"], p["modelo"], p["costo"], p["mayor"], p["detal"], p["minimo"], fecha_hoy))
        p_id = c.lastrowid

        for u in UBICACIONES:
            cant = p["stock"].get(u, 0)
            c.execute("""
                INSERT INTO stock_ubicaciones (producto_id, ubicacion, cantidad)
                VALUES (?, ?, ?)
            """, (p_id, u, cant))

    # Cargar facturas de proveedores China demo
    c.execute("""
        INSERT INTO proveedores_china (proveedor, numero_factura, fecha_compra, fecha_vencimiento, total_cop, abonado_cop, estado, dias_alerta, observaciones)
        VALUES 
        ('Shenzhen Electronic Co.', 'INV-CH-9921', '2026-09-15', '2026-10-15', 38500000, 15000000, 'PENDIENTE', 5, 'Lote 1 Contenedor 40ft Cargadores y Cables'),
        ('Guangzhou Case Factory', 'GZ-2026-88', '2026-09-20', '2026-10-25', 24200000, 0, 'PENDIENTE', 5, 'Estuches MagSafe y Vidrios Cerámicos')
    """)

    conn.commit()

# --- FUNCIONES DE CONSULTA Y NEGOCIO ---

def obtener_siguiente_codigo():
    """Genera automáticamente el siguiente código consecutivo JYM-xxxx"""
    conn = get_conn()
    c = conn.cursor()
    c.execute("SELECT codigo FROM productos WHERE codigo LIKE 'JYM-%' ORDER BY id DESC LIMIT 1")
    row = c.fetchone()
    conn.close()
    if not row:
        return "JYM-1001"
    try:
        num = int(row["codigo"].replace("JYM-", ""))
        return f"JYM-{num + 1}"
    except:
        return f"JYM-{int(datetime.now().timestamp()) % 10000:04d}"

def obtener_siguiente_remision():
    """Genera consecutivo de remisión único #REM-AAAA-XXXX"""
    conn = get_conn()
    c = conn.cursor()
    year = datetime.now().year
    prefix = f"REM-{year}-"
    c.execute("SELECT numero_remision FROM remisiones WHERE numero_remision LIKE ? ORDER BY id DESC LIMIT 1", (f"{prefix}%",))
    row = c.fetchone()
    conn.close()
    if not row:
        return f"{prefix}0001"
    try:
        parts = row["numero_remision"].split("-")
        num = int(parts[-1])
        return f"{prefix}{num + 1:04d}"
    except:
        return f"{prefix}0001"

def listar_productos():
    conn = get_conn()
    c = conn.cursor()
    c.execute("SELECT * FROM productos ORDER BY id DESC")
    prods = [dict(r) for r in c.fetchall()]

    for p in prods:
        c.execute("SELECT ubicacion, cantidad FROM stock_ubicaciones WHERE producto_id = ?", (p["id"],))
        stocks = {r["ubicacion"]: r["cantidad"] for r in c.fetchall()}
        p["stocks"] = stocks
        p["stock_total"] = sum(stocks.values())

    conn.close()
    return prods

def obtener_producto_por_codigo(codigo):
    conn = get_conn()
    c = conn.cursor()
    c.execute("SELECT * FROM productos WHERE codigo = ?", (codigo.strip(),))
    row = c.fetchone()
    if not row:
        conn.close()
        return None
    p = dict(row)
    c.execute("SELECT ubicacion, cantidad FROM stock_ubicaciones WHERE producto_id = ?", (p["id"],))
    stocks = {r["ubicacion"]: r["cantidad"] for r in c.fetchall()}
    p["stocks"] = stocks
    p["stock_total"] = sum(stocks.values())
    conn.close()
    return p

def crear_o_actualizar_producto(data):
    conn = get_conn()
    c = conn.cursor()
    codigo = data.get("codigo", "").strip() or obtener_siguiente_codigo()
    nombre = data.get("nombre", "").strip()
    categoria = data.get("categoria", "Varios")
    modelo = data.get("modelo_compatibilidad", "")
    calidad = data.get("calidad", "Original") or "Original"
    letras_clave = data.get("letras_clave", "").strip().upper()
    costo = int(data.get("costo", 0) or data.get("costo_importacion", 0))
    mayor = int(data.get("precio_mayorista", 0)) or costo
    detal = int(data.get("precio_detal", 0)) or costo
    minimo = int(data.get("stock_minimo", 20))
    pid = data.get("id")

    if pid:
        c.execute("""
            UPDATE productos 
            SET codigo=?, nombre=?, categoria=?, modelo_compatibilidad=?, calidad=?, letras_clave=?, costo_importacion=?, precio_mayorista=?, precio_detal=?, stock_minimo=?
            WHERE id=?
        """, (codigo, nombre, categoria, modelo, calidad, letras_clave, costo, mayor, detal, minimo, pid))

        # Si el costo es mayor a 0, actualizar las entradas de este producto que hayan quedado en 0 y refrescar facturas
        if costo > 0:
            c.execute("""
                UPDATE entradas_mercancia 
                SET costo_unitario = ?, costo_total = cantidad * ? 
                WHERE producto_id = ? AND costo_unitario = 0
            """, (costo, costo, pid))
            refrescar_facturas_proveedores(conn)
    else:
        fecha_hoy = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        c.execute("""
            INSERT INTO productos (codigo, nombre, categoria, modelo_compatibilidad, calidad, letras_clave, costo_importacion, precio_mayorista, precio_detal, stock_minimo, fecha_creacion)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (codigo, nombre, categoria, modelo, calidad, letras_clave, costo, mayor, detal, minimo, fecha_hoy))
        pid = c.lastrowid

        # Iniciar stock en 0 para todas las ubicaciones si es nuevo
        for u in UBICACIONES:
            cant = int(data.get("stocks", {}).get(u, 0))
            c.execute("""
                INSERT OR REPLACE INTO stock_ubicaciones (producto_id, ubicacion, cantidad)
                VALUES (?, ?, ?)
            """, (pid, u, cant))

    conn.commit()
    conn.close()
    return pid

def eliminar_producto(codigo):
    """
    Elimina un producto del catálogo por su código o ID,
    limpiando sus existencias en stock_ubicaciones, 
    movimientos y entradas asociadas.
    """
    conn = get_conn()
    c = conn.cursor()
    
    # Buscar producto por código o por ID
    c.execute("SELECT id, nombre, codigo FROM productos WHERE codigo = ? OR id = ?", (str(codigo).strip(), str(codigo).strip()))
    row = c.fetchone()
    if not row:
        conn.close()
        return False, f"El producto con código '{codigo}' no fue encontrado."
    
    prod_id = row["id"]
    nombre = row["nombre"]
    cod = row["codigo"]
    
    # 1. Eliminar existencias en todas las ubicaciones
    c.execute("DELETE FROM stock_ubicaciones WHERE producto_id = ?", (prod_id,))
    
    # 2. Eliminar de entradas_mercancia
    c.execute("DELETE FROM entradas_mercancia WHERE codigo = ?", (cod,))
    
    # 3. Eliminar de movimientos_kardex
    c.execute("DELETE FROM movimientos_kardex WHERE producto_id = ? OR codigo = ?", (prod_id, cod))
    
    # 4. Eliminar de remision_items si existe
    c.execute("DELETE FROM remision_items WHERE producto_id = ? OR codigo = ?", (prod_id, cod))
    
    # 5. Eliminar de la tabla productos
    c.execute("DELETE FROM productos WHERE id = ?", (prod_id,))
    
    conn.commit()
    conn.close()
    return True, f"Producto '{nombre}' ({cod}) eliminado con éxito del inventario."

def registrar_traslado_remision(data):
    """
    Ejecuta un traslado de mercancía:
    1. Descuenta del origen
    2. Suma al destino
    3. Genera la remisión #REM-...
    4. Carga la deuda a la cuenta del local
    5. Registra el Kardex
    """
    conn = get_conn()
    c = conn.cursor()

    origen = data.get("origen")
    destino = data.get("destino")
    items = data.get("items", []) # [{producto_id, codigo, nombre, cantidad, precio_unitario}]
    responsable = data.get("responsable_despacho", "Bodeguero")
    recibe_nom = data.get("recibe_nombre", "")
    recibe_cc = data.get("recibe_cedula", "")
    firma = data.get("firma_digital", "")
    observaciones = data.get("observaciones", "")
    fecha_hoy = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    num_rem = obtener_siguiente_remision()

    total_arts = sum(item["cantidad"] for item in items)
    total_val = sum(item["cantidad"] * item["precio_unitario"] for item in items)

    # 1. Crear Remisión
    c.execute("""
        INSERT INTO remisiones (numero_remision, origen, destino, fecha, responsable_despacho, recibe_nombre, recibe_cedula, firma_digital, total_articulos, total_valor, estado, observaciones)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'ENTREGADO', ?)
    """, (num_rem, origen, destino, fecha_hoy, responsable, recibe_nom, recibe_cc, firma, total_arts, total_val, observaciones))
    rem_id = c.lastrowid

    # 2. Insertar Items y Descontar/Sumar Stock
    for it in items:
        p_id = it["producto_id"]
        cant = int(it["cantidad"])
        precio = int(it["precio_unitario"])
        subtot = cant * precio

        c.execute("""
            INSERT INTO remision_items (remision_id, producto_id, codigo, nombre, cantidad, precio_unitario, subtotal)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (rem_id, p_id, it["codigo"], it["nombre"], cant, precio, subtot))

        # Descontar de origen
        c.execute("""
            INSERT OR IGNORE INTO stock_ubicaciones (producto_id, ubicacion, cantidad) VALUES (?, ?, 0)
        """, (p_id, origen))
        c.execute("""
            UPDATE stock_ubicaciones SET cantidad = MAX(0, cantidad - ?) WHERE producto_id = ? AND ubicacion = ?
        """, (cant, p_id, origen))

        # Sumar a destino
        c.execute("""
            INSERT OR IGNORE INTO stock_ubicaciones (producto_id, ubicacion, cantidad) VALUES (?, ?, 0)
        """, (p_id, destino))
        c.execute("""
            UPDATE stock_ubicaciones SET cantidad = cantidad + ? WHERE producto_id = ? AND ubicacion = ?
        """, (cant, p_id, destino))

        # Kardex
        c.execute("""
            INSERT INTO movimientos_kardex (producto_id, codigo, tipo, origen, destino, cantidad, fecha, referencia)
            VALUES (?, ?, 'TRASLADO_REMISION', ?, ?, ?, ?, ?)
        """, (p_id, it["codigo"], origen, destino, cant, fecha_hoy, num_rem))

    # 3. Si el destino es un Local, sumar al saldo de su cuenta corriente
    if "Local" in destino:
        c.execute("""
            UPDATE cuentas_locales 
            SET saldo_deuda = saldo_deuda + ?,
                total_despachado = total_despachado + ?,
                ultima_actualizacion = ?
            WHERE local = ?
        """, (total_val, total_val, fecha_hoy, destino))

    conn.commit()
    conn.close()

    return {
        "id": rem_id,
        "numero_remision": num_rem,
        "total_articulos": total_arts,
        "total_valor": total_val
    }

def registrar_abono_local(data):
    conn = get_conn()
    c = conn.cursor()
    local = data.get("local")
    monto = int(data.get("monto", 0))
    metodo = data.get("metodo", "Efectivo")
    comprobante = data.get("comprobante", "")
    nota = data.get("nota", "")
    fecha_hoy = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    c.execute("""
        INSERT INTO abonos_pagos (local, monto, metodo, comprobante, fecha, nota)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (local, monto, metodo, comprobante, fecha_hoy, nota))

    c.execute("""
        UPDATE cuentas_locales
        SET saldo_deuda = MAX(0, saldo_deuda - ?),
            total_abonado = total_abonado + ?,
            ultima_actualizacion = ?
        WHERE local = ?
    """, (monto, monto, fecha_hoy, local))

    conn.commit()
    conn.close()

def listar_remisiones(limite=50):
    conn = get_conn()
    c = conn.cursor()
    c.execute("SELECT * FROM remisiones ORDER BY id DESC LIMIT ?", (limite,))
    rems = [dict(r) for r in c.fetchall()]
    for r in rems:
        c.execute("SELECT * FROM remision_items WHERE remision_id = ?", (r["id"],))
        r["items"] = [dict(it) for it in c.fetchall()]
    conn.close()
    return rems

def obtener_remision_por_id(rem_id):
    conn = get_conn()
    c = conn.cursor()
    c.execute("SELECT * FROM remisiones WHERE id = ?", (rem_id,))
    row = c.fetchone()
    if not row:
        conn.close()
        return None
    rem = dict(row)
    c.execute("SELECT * FROM remision_items WHERE remision_id = ?", (rem["id"],))
    rem["items"] = [dict(it) for it in c.fetchall()]
    conn.close()
    return rem

def listar_cuentas_locales():
    conn = get_conn()
    c = conn.cursor()
    c.execute("SELECT * FROM cuentas_locales ORDER BY local")
    cuentas = [dict(r) for r in c.fetchall()]
    for cu in cuentas:
        c.execute("SELECT * FROM abonos_pagos WHERE local = ? ORDER BY id DESC LIMIT 5", (cu["local"],))
        cu["ultimos_abonos"] = [dict(r) for r in c.fetchall()]
    conn.close()
    return cuentas

def sincronizar_facturas_desde_entradas(conn=None):
    """Sincroniza o reconstruye las facturas de proveedores basadas en las entradas registradas."""
    should_close = False
    if conn is None:
        conn = get_conn()
        should_close = True
    c = conn.cursor()

    c.execute("""
        SELECT id, fecha, codigo, nombre, cantidad, ubicacion, proveedor, numero_factura, costo_unitario, costo_total, observaciones
        FROM entradas_mercancia
        ORDER BY id ASC
    """)
    entradas = c.fetchall()

    for e in entradas:
        prov = (e["proveedor"] or "").strip() or "PROVEEDOR GENERAL"
        fac = (e["numero_factura"] or "").strip() or f"FAC-{e['id']}"
        fecha_compra = (e["fecha"] or "").split()[0] if e["fecha"] else datetime.now().strftime("%Y-%m-%d")

        c.execute("""
            SELECT id, total_cop, abonado_cop, observaciones FROM proveedores_china
            WHERE UPPER(TRIM(proveedor)) = UPPER(TRIM(?)) AND UPPER(TRIM(numero_factura)) = UPPER(TRIM(?))
        """, (prov, fac))
        fac_existente = c.fetchone()

        if not fac_existente:
            # Calcular la suma de costo_total para esta factura y resumen de articulos
            c.execute("""
                SELECT SUM(costo_total) as suma_factura, GROUP_CONCAT(nombre || ' (' || cantidad || ' und)', ', ') as items
                FROM entradas_mercancia
                WHERE UPPER(TRIM(proveedor)) = UPPER(TRIM(?)) AND UPPER(TRIM(numero_factura)) = UPPER(TRIM(?))
            """, (prov, fac))
            res_suma = c.fetchone()
            total_factura = int(res_suma["suma_factura"] or e["costo_total"] or 0)
            obs_factura = res_suma["items"] or f"{e['nombre']} ({e['cantidad']} und)"

            try:
                f_compra = datetime.strptime(fecha_compra, "%Y-%m-%d")
                f_venc = (f_compra + timedelta(days=30)).strftime("%Y-%m-%d")
            except Exception:
                f_venc = fecha_compra

            c.execute("""
                INSERT INTO proveedores_china 
                (proveedor, numero_factura, fecha_compra, fecha_vencimiento, total_cop, abonado_cop, estado, dias_alerta, observaciones)
                VALUES (?, ?, ?, ?, ?, 0, 'PENDIENTE', 15, ?)
            """, (prov, fac, fecha_compra, f_venc, total_factura, obs_factura))

    conn.commit()
    if should_close:
        conn.close()

def listar_proveedores_china():
    conn = get_conn()
    c = conn.cursor()
    c.execute("""
        SELECT id, proveedor, numero_factura, fecha_compra, fecha_vencimiento, 
               total_cop, abonado_cop, (total_cop - abonado_cop) as saldo_cop, 
               estado, dias_alerta, observaciones 
        FROM proveedores_china 
        ORDER BY id DESC
    """)
    provs = [dict(r) for r in c.fetchall()]
    conn.close()
    return provs

def registrar_abono_proveedor(data):
    conn = get_conn()
    c = conn.cursor()
    factura_id = int(data.get("factura_id", 0))
    monto = int(data.get("monto", 0))
    metodo = data.get("metodo", "Transferencia Bancaria").strip()
    comprobante = data.get("comprobante", "").strip()
    nota = data.get("nota", "").strip()
    fecha_hoy = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    if factura_id <= 0 or monto <= 0:
        conn.close()
        raise ValueError("Factura y monto válido son requeridos")

    c.execute("SELECT * FROM proveedores_china WHERE id = ?", (factura_id,))
    fac = c.fetchone()
    if not fac:
        conn.close()
        raise ValueError("Factura no encontrada")

    nuevo_abonado = fac["abonado_cop"] + monto
    nuevo_estado = "PAGADO" if nuevo_abonado >= fac["total_cop"] else "PENDIENTE"

    c.execute("""
        UPDATE proveedores_china 
        SET abonado_cop = ?, estado = ?
        WHERE id = ?
    """, (nuevo_abonado, nuevo_estado, factura_id))

    c.execute("""
        INSERT INTO abonos_proveedores 
        (proveedor_id, proveedor, numero_factura, monto, metodo, comprobante, fecha, nota)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (factura_id, fac["proveedor"], fac["numero_factura"], monto, metodo, comprobante, fecha_hoy, nota))

    conn.commit()
    conn.close()
    return {"ok": True, "saldo_restante": max(0, fac["total_cop"] - nuevo_abonado)}

def obtener_articulos_factura_proveedor(proveedor="", numero_factura="", factura_id=None):
    conn = get_conn()
    c = conn.cursor()
    if factura_id:
        c.execute("SELECT proveedor, numero_factura FROM proveedores_china WHERE id = ?", (factura_id,))
        fac = c.fetchone()
        if fac:
            proveedor = fac["proveedor"]
            numero_factura = fac["numero_factura"]

    c.execute("""
        SELECT e.id, e.fecha, e.codigo, e.nombre, e.categoria, e.calidad, e.letras_clave, 
               e.cantidad, e.ubicacion, e.costo_unitario, e.costo_total, e.observaciones
        FROM entradas_mercancia e
        WHERE UPPER(TRIM(e.proveedor)) = UPPER(TRIM(?)) 
          AND UPPER(TRIM(e.numero_factura)) = UPPER(TRIM(?))
        ORDER BY e.id ASC
    """, (proveedor, numero_factura))
    articulos = [dict(r) for r in c.fetchall()]
    conn.close()
    return articulos

def obtener_resumen_dashboard():
    conn = get_conn()
    c = conn.cursor()

    # Total artículos y valorización de inventario
    c.execute("""
        SELECT s.ubicacion, SUM(s.cantidad) as total_unidades,
               SUM(s.cantidad * p.costo_importacion) as valor_costo,
               SUM(s.cantidad * p.precio_mayorista) as valor_mayorista
        FROM stock_ubicaciones s
        JOIN productos p ON s.producto_id = p.id
        GROUP BY s.ubicacion
    """)
    resumen_ubicaciones = [dict(r) for r in c.fetchall()]

    # Deuda total de locales
    c.execute("SELECT SUM(saldo_deuda) as deuda_total FROM cuentas_locales")
    deuda_total = c.fetchone()["deuda_total"] or 0

    # Total deuda a proveedores China
    c.execute("SELECT SUM(total_cop - abonado_cop) as deuda_china FROM proveedores_china WHERE estado != 'PAGADO'")
    deuda_china = c.fetchone()["deuda_china"] or 0

    # Productos con stock bajo
    c.execute("""
        SELECT p.codigo, p.nombre, p.stock_minimo, SUM(s.cantidad) as stock_actual
        FROM productos p
        JOIN stock_ubicaciones s ON p.id = s.producto_id
        GROUP BY p.id
        HAVING stock_actual <= p.stock_minimo
    """)
    alertas_stock = [dict(r) for r in c.fetchall()]

    conn.close()

    total_piezas = sum(u["total_unidades"] or 0 for u in resumen_ubicaciones)
    valor_total_costo = sum(u["valor_costo"] or 0 for u in resumen_ubicaciones)
    valor_total_mayorista = sum(u["valor_mayorista"] or 0 for u in resumen_ubicaciones)

    return {
        "total_piezas": total_piezas,
        "valor_total_costo": valor_total_costo,
        "valor_total_mayorista": valor_total_mayorista,
        "deuda_locales": deuda_total,
        "deuda_china": deuda_china,
        "ubicaciones": resumen_ubicaciones,
        "alertas_stock": alertas_stock
    }

def registrar_entrada_mercancia(data):
    """
    Registra el ingreso de mercancía a una bodega o local:
    - Si el producto existe: actualiza sus datos y costo.
    - Si es nuevo: lo crea en la tabla productos.
    - Suma la cantidad al stock de la ubicación seleccionada.
    - Registra el Kardex y la tabla entradas_mercancia.
    """
    conn = get_conn()
    c = conn.cursor()

    codigo = data.get("codigo", "").strip() or obtener_siguiente_codigo()
    nombre = data.get("nombre", "").strip()
    categoria = data.get("categoria", "Varios")
    modelo = data.get("modelo_compatibilidad", "").strip()
    calidad = data.get("calidad", "Original") or "Original"
    letras_clave = data.get("letras_clave", "").strip().upper()
    costo = int(data.get("costo", 0) or data.get("costo_unitario", 0))
    cantidad = int(data.get("cantidad", 1))
    ubicacion = data.get("ubicacion", "Bodega Principal")
    if ubicacion in ("Bodega 1 (Principal)", "Bodega 2 (Reserva)", "Bodega 3 (Accesorios)"):
        ubicacion = "Bodega Principal"
    proveedor = data.get("proveedor", "").strip()
    numero_factura = data.get("numero_factura", "").strip()
    observaciones = data.get("observaciones", "").strip()
    minimo = int(data.get("stock_minimo", 20))
    fecha_hoy = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # 1. Verificar si el producto ya existe por código
    c.execute("SELECT id FROM productos WHERE codigo = ?", (codigo,))
    row = c.fetchone()
    if row:
        p_id = row["id"]
        c.execute("""
            UPDATE productos 
            SET nombre=?, categoria=?, modelo_compatibilidad=?, calidad=?, letras_clave=?, costo_importacion=?, precio_mayorista=?, precio_detal=?, stock_minimo=?
            WHERE id=?
        """, (nombre, categoria, modelo, calidad, letras_clave, costo, costo, costo, minimo, p_id))
    else:
        c.execute("""
            INSERT INTO productos (codigo, nombre, categoria, modelo_compatibilidad, calidad, letras_clave, costo_importacion, precio_mayorista, precio_detal, stock_minimo, fecha_creacion)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (codigo, nombre, categoria, modelo, calidad, letras_clave, costo, costo, costo, minimo, fecha_hoy))
        p_id = c.lastrowid
        # Iniciar stock en 0 para las demás ubicaciones
        for u in UBICACIONES:
            c.execute("INSERT OR IGNORE INTO stock_ubicaciones (producto_id, ubicacion, cantidad) VALUES (?, ?, 0)", (p_id, u))

    # 2. Sumar stock a la ubicación elegida
    c.execute("INSERT OR IGNORE INTO stock_ubicaciones (producto_id, ubicacion, cantidad) VALUES (?, ?, 0)", (p_id, ubicacion))
    c.execute("UPDATE stock_ubicaciones SET cantidad = cantidad + ? WHERE producto_id = ? AND ubicacion = ?", (cantidad, p_id, ubicacion))

    # 3. Guardar en entradas_mercancia
    costo_total = cantidad * costo
    c.execute("""
        INSERT INTO entradas_mercancia 
        (fecha, producto_id, codigo, nombre, categoria, calidad, letras_clave, cantidad, ubicacion, proveedor, numero_factura, costo_unitario, costo_total, observaciones)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (fecha_hoy, p_id, codigo, nombre, categoria, calidad, letras_clave, cantidad, ubicacion, proveedor, numero_factura, costo, costo_total, observaciones))
    entrada_id = c.lastrowid

    # 4. Registrar en Kardex
    c.execute("""
        INSERT INTO movimientos_kardex (producto_id, codigo, tipo, origen, destino, cantidad, fecha, referencia)
        VALUES (?, ?, 'ENTRADA_MERCANCIA', ?, ?, ?, ?, ?)
    """, (p_id, codigo, proveedor or 'PROVEEDOR', ubicacion, cantidad, fecha_hoy, numero_factura or f'ENTRADA-{entrada_id}'))

    # 5. Sincronizar o crear factura de proveedor en proveedores_china
    prov_nombre = proveedor if proveedor else "PROVEEDOR GENERAL"
    fac_num = numero_factura if numero_factura else f"FAC-{entrada_id}"

    c.execute("""
        SELECT id, total_cop, abonado_cop, observaciones FROM proveedores_china
        WHERE UPPER(TRIM(proveedor)) = UPPER(TRIM(?)) AND UPPER(TRIM(numero_factura)) = UPPER(TRIM(?))
    """, (prov_nombre, fac_num))
    fac_existente = c.fetchone()

    detalle_item = f"{nombre} ({cantidad} und)"

    if fac_existente:
        nuevo_total = fac_existente["total_cop"] + costo_total
        obs_actual = (fac_existente["observaciones"] or "").strip()
        nueva_obs = f"{obs_actual}, {detalle_item}" if obs_actual and detalle_item not in obs_actual else (obs_actual or detalle_item)
        nuevo_estado = "PAGADO" if fac_existente["abonado_cop"] >= nuevo_total else "PENDIENTE"
        c.execute("""
            UPDATE proveedores_china 
            SET total_cop = ?, observaciones = ?, estado = ?
            WHERE id = ?
        """, (nuevo_total, nueva_obs, nuevo_estado, fac_existente["id"]))
    else:
        fecha_compra_str = fecha_hoy.split()[0]
        try:
            f_compra = datetime.strptime(fecha_compra_str, "%Y-%m-%d")
            f_venc = (f_compra + timedelta(days=30)).strftime("%Y-%m-%d")
        except Exception:
            f_venc = fecha_compra_str

        c.execute("""
            INSERT INTO proveedores_china 
            (proveedor, numero_factura, fecha_compra, fecha_vencimiento, total_cop, abonado_cop, estado, dias_alerta, observaciones)
            VALUES (?, ?, ?, ?, ?, 0, 'PENDIENTE', 15, ?)
        """, (prov_nombre, fac_num, fecha_compra_str, f_venc, costo_total, detalle_item))

    conn.commit()

    # Obtener stock resultante
    c.execute("SELECT cantidad FROM stock_ubicaciones WHERE producto_id = ? AND ubicacion = ?", (p_id, ubicacion))
    stock_actual = c.fetchone()["cantidad"]

    conn.close()

    return {
        "id": entrada_id,
        "producto_id": p_id,
        "codigo": codigo,
        "nombre": nombre,
        "calidad": calidad,
        "letras_clave": letras_clave,
        "cantidad_ingresada": cantidad,
        "ubicacion": ubicacion,
        "stock_actual_ubicacion": stock_actual,
        "costo_total": costo_total
    }

def listar_entradas_mercancia(limite=50):
    conn = get_conn()
    c = conn.cursor()
    c.execute("SELECT * FROM entradas_mercancia ORDER BY id DESC LIMIT ?", (limite,))
    entradas = [dict(r) for r in c.fetchall()]
    conn.close()
    return entradas

def obtener_entrada_por_id(entrada_id):
    conn = get_conn()
    c = conn.cursor()
    c.execute("SELECT * FROM entradas_mercancia WHERE id = ?", (entrada_id,))
    row = c.fetchone()
    conn.close()
    return dict(row) if row else None

def refrescar_facturas_proveedores(conn=None):
    """Recalcula los totales de facturas de proveedores basado en entradas_mercancia preservando abonos."""
    should_close = False
    if conn is None:
        conn = get_conn()
        should_close = True
    c = conn.cursor()

    c.execute("""
        SELECT DISTINCT 
            COALESCE(NULLIF(TRIM(proveedor), ''), 'PROVEEDOR GENERAL') as prov,
            COALESCE(NULLIF(TRIM(numero_factura), ''), 'FAC-' || id) as fac
        FROM entradas_mercancia
    """)
    combos_entradas = c.fetchall()

    for row in combos_entradas:
        prov = row["prov"]
        fac = row["fac"]

        c.execute("""
            SELECT SUM(costo_total) as total_factura, 
                   MIN(fecha) as fecha_min,
                   GROUP_CONCAT(nombre || ' (' || cantidad || ' und)', ', ') as items
            FROM entradas_mercancia
            WHERE COALESCE(NULLIF(TRIM(proveedor), ''), 'PROVEEDOR GENERAL') = ?
              AND (numero_factura = ? OR (numero_factura = '' AND 'FAC-' || id = ?))
        """, (prov, fac, fac))
        info = c.fetchone()
        tot_fac = int(info["total_factura"] or 0)
        items_desc = info["items"] or ""
        f_compra = (info["fecha_min"] or datetime.now().strftime("%Y-%m-%d")).split()[0]
        try:
            f_venc = (datetime.strptime(f_compra, "%Y-%m-%d") + timedelta(days=30)).strftime("%Y-%m-%d")
        except Exception:
            f_venc = f_compra

        c.execute("""
            SELECT id, total_cop, abonado_cop FROM proveedores_china
            WHERE UPPER(TRIM(proveedor)) = UPPER(TRIM(?)) AND UPPER(TRIM(numero_factura)) = UPPER(TRIM(?))
        """, (prov, fac))
        fac_db = c.fetchone()

        if fac_db:
            c.execute("SELECT COALESCE(SUM(monto), 0) FROM abonos_proveedores WHERE proveedor_id = ?", (fac_db["id"],))
            abonos_reales = int(c.fetchone()[0] or 0)
            nuevo_estado = "PAGADO" if (abonos_reales >= tot_fac and tot_fac > 0) or (tot_fac == 0 and abonos_reales == 0) else "PENDIENTE"
            if tot_fac > 0 and abonos_reales < tot_fac:
                nuevo_estado = "PENDIENTE"

            c.execute("""
                UPDATE proveedores_china
                SET total_cop = ?, abonado_cop = ?, observaciones = ?, estado = ?
                WHERE id = ?
            """, (tot_fac, abonos_reales, items_desc, nuevo_estado, fac_db["id"]))
        else:
            nuevo_estado = "PENDIENTE" if tot_fac > 0 else "PAGADO"
            c.execute("""
                INSERT INTO proveedores_china
                (proveedor, numero_factura, fecha_compra, fecha_vencimiento, total_cop, abonado_cop, estado, dias_alerta, observaciones)
                VALUES (?, ?, ?, ?, ?, 0, ?, 15, ?)
            """, (prov, fac, f_compra, f_venc, tot_fac, nuevo_estado, items_desc))

    conn.commit()
    if should_close:
        conn.close()

def editar_entrada_mercancia(data):
    conn = get_conn()
    c = conn.cursor()
    entrada_id = int(data.get("id", 0))
    if entrada_id <= 0:
        conn.close()
        raise ValueError("ID de entrada inválido")

    c.execute("SELECT * FROM entradas_mercancia WHERE id = ?", (entrada_id,))
    row = c.fetchone()
    if not row:
        conn.close()
        raise ValueError("Entrada no encontrada")

    old_cant = int(row["cantidad"])
    old_costo_unit = int(row["costo_unitario"])
    p_id = row["producto_id"]
    ubicacion = row["ubicacion"]

    new_cant = int(data.get("cantidad", old_cant))
    new_costo_unit = int(data.get("costo_unitario", old_costo_unit))
    new_prov = (data.get("proveedor", row["proveedor"]) or "").strip()
    new_fac = (data.get("numero_factura", row["numero_factura"]) or "").strip()
    new_obs = (data.get("observaciones", row["observaciones"]) or "").strip()
    new_costo_total = new_cant * new_costo_unit
    diff_cant = new_cant - old_cant

    # 1. Actualizar entradas_mercancia
    c.execute("""
        UPDATE entradas_mercancia
        SET cantidad = ?, costo_unitario = ?, costo_total = ?, proveedor = ?, numero_factura = ?, observaciones = ?
        WHERE id = ?
    """, (new_cant, new_costo_unit, new_costo_total, new_prov, new_fac, new_obs, entrada_id))

    # 2. Si la cantidad cambió, ajustar el stock de la ubicación
    if diff_cant != 0:
        c.execute("""
            UPDATE stock_ubicaciones
            SET cantidad = MAX(0, cantidad + ?)
            WHERE producto_id = ? AND ubicacion = ?
        """, (diff_cant, p_id, ubicacion))

    # 3. Actualizar costo en productos si es mayor a 0
    if new_costo_unit > 0:
        c.execute("""
            UPDATE productos
            SET costo_importacion = ?
            WHERE id = ?
        """, (new_costo_unit, p_id))

    # 4. Refrescar facturas de proveedores
    refrescar_facturas_proveedores(conn)

    conn.commit()
    conn.close()
    return {"ok": True, "mensaje": "Entrada de mercancía actualizada con éxito"}

def eliminar_entrada_mercancia(entrada_id):
    conn = get_conn()
    c = conn.cursor()
    c.execute("SELECT * FROM entradas_mercancia WHERE id = ?", (entrada_id,))
    row = c.fetchone()
    if not row:
        conn.close()
        raise ValueError("Entrada no encontrada")

    cant = int(row["cantidad"])
    p_id = row["producto_id"]
    ubicacion = row["ubicacion"]
    prov = (row["proveedor"] or "").strip() or "PROVEEDOR GENERAL"
    fac = (row["numero_factura"] or "").strip() or f"FAC-{entrada_id}"

    # 1. Restar el stock de la bodega
    c.execute("""
        UPDATE stock_ubicaciones
        SET cantidad = MAX(0, cantidad - ?)
        WHERE producto_id = ? AND ubicacion = ?
    """, (cant, p_id, ubicacion))

    # 2. Eliminar la entrada
    c.execute("DELETE FROM entradas_mercancia WHERE id = ?", (entrada_id,))

    # 3. Si no quedan más entradas con ese proveedor y factura, borrar la factura si no tiene abonos
    c.execute("""
        SELECT COUNT(*) FROM entradas_mercancia
        WHERE UPPER(TRIM(proveedor)) = UPPER(TRIM(?))
          AND (numero_factura = ? OR (numero_factura = '' AND 'FAC-' || id = ?))
    """, (prov, fac, fac))
    restantes = c.fetchone()[0]

    if restantes == 0:
        c.execute("SELECT id FROM proveedores_china WHERE UPPER(TRIM(proveedor)) = UPPER(TRIM(?)) AND UPPER(TRIM(numero_factura)) = UPPER(TRIM(?))", (prov, fac))
        fac_row = c.fetchone()
        if fac_row:
            c.execute("SELECT COUNT(*) FROM abonos_proveedores WHERE proveedor_id = ?", (fac_row["id"],))
            abonos_cnt = c.fetchone()[0]
            if abonos_cnt == 0:
                c.execute("DELETE FROM proveedores_china WHERE id = ?", (fac_row["id"],))
            else:
                refrescar_facturas_proveedores(conn)
    else:
        refrescar_facturas_proveedores(conn)

    conn.commit()
    conn.close()
    return {"ok": True, "mensaje": "Entrada de mercancía eliminada y stock revertido"}

