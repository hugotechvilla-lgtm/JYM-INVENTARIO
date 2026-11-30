"""
==============================================================================
🤖 AGENTE_JYM.PY - AGENTE DE INTELIGENCIA ARTIFICIAL PARA JYM STORE
Mapeo 100% exacto con la base de datos de JYM (SQLite):
- Stocks por Bodega y Local desde dict 'stocks'
- Dashboard con total_piezas, valor_total_costo, valor_total_mayorista
- Cuentas de locales con saldo_deuda, total_despachado, total_abonado
- Proveedores con saldo_cop, total_cop, abonado_cop
==============================================================================
"""

import os
import sys
import json
import re
import urllib.request
import urllib.parse
from datetime import datetime

# Importar la base de datos de JYM
import database

CONFIG_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "datos", "agente_config.json")

def _cargar_config():
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {"gemini_api_key": os.environ.get("GEMINI_API_KEY", "")}

def _guardar_config(cfg):
    try:
        os.makedirs(os.path.dirname(CONFIG_FILE), exist_ok=True)
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2, ensure_ascii=False)
        return True
    except Exception:
        return False

# ==============================================================================
# HERRAMIENTAS DE DATOS (CONSULTAS AL INVENTARIO JYM)
# ==============================================================================

def consultar_resumen_general():
    """Retorna un resumen ejecutivo del inventario y del dashboard con datos 100% reales."""
    try:
        dash = database.obtener_resumen_dashboard()
        prods = database.listar_productos()
        
        total_refs = len(prods)
        total_piezas = dash.get("total_piezas", 0)
        valor_costo = dash.get("valor_total_costo", 0)
        valor_mayor = dash.get("valor_total_mayorista", 0)
        deuda_locales = dash.get("deuda_locales", 0)
        deuda_china = dash.get("deuda_china", 0)
        
        texto = (
            "📊 **ESTADO GENERAL DE JYM STORE**\n"
            f"• **Referencias en Sistema:** {total_refs} productos.\n"
            f"• **Total Unidades Físicas:** {total_piezas:,} unidades.\n"
            f"• **Inversión Mercancía (Costo):** ${valor_costo:,.0f} COP.\n"
            f"• **Valor Proyectado al Mayor:** ${valor_mayor:,.0f} COP.\n"
            f"• **Cuentas por Cobrar (Locales):** ${deuda_locales:,.0f} COP.\n"
            f"• **Cuentas por Pagar (Proveedores):** ${deuda_china:,.0f} COP.\n\n"
            "📍 **DISTRIBUCIÓN POR SEDE:**\n"
        )
        
        for ub in dash.get("ubicaciones", []):
            uds = ub.get("total_unidades", 0)
            if uds > 0:
                texto += f"• **{ub.get('ubicacion')}:** {uds:,} unidades (${ub.get('valor_mayorista', 0):,.0f} COP)\n"
                
        return texto
    except Exception as e:
        return f"Error al consultar el resumen: {str(e)}"

def consultar_stock_producto(termino_busqueda):
    """Busca productos por nombre o código y detalla su stock exacto por bodega y local."""
    try:
        termino = termino_busqueda.strip().lower()
        prods = database.listar_productos()
        
        coincidencias = []
        for p in prods:
            nom = (p.get("nombre") or "").lower()
            cod = (p.get("codigo") or "").lower()
            cat = (p.get("categoria") or "").lower()
            mod = (p.get("modelo_compatibilidad") or "").lower()
            if termino in nom or termino in cod or termino in cat or termino in mod:
                coincidencias.append(p)
                
        if not coincidencias:
            return f"❌ No encontré ningún producto que coincida con **'{termino_busqueda}'**. Intenta con otra palabra clave."
            
        if len(coincidencias) == 1:
            return _formatear_detalle_producto(coincidencias[0])
            
        texto = f"🔍 Encontré **{len(coincidencias)} productos** para **'{termino_busqueda}'**:\n\n"
        for i, p in enumerate(coincidencias[:5]):
            texto += _formatear_detalle_producto(p) + "\n" + ("─" * 32) + "\n"
            
        if len(coincidencias) > 5:
            texto += f"\n*(Hay {len(coincidencias) - 5} productos más. Sé más específico para filtrar)*"
            
        return texto
    except Exception as e:
        return f"Error al buscar producto: {str(e)}"

def _formatear_detalle_producto(p):
    total = p.get("stock_total", 0) or 0
    stocks = p.get("stocks", {})
    
    b1 = stocks.get("Bodega 1 (Principal)", 0)
    b2 = stocks.get("Bodega 2 (Reserva)", 0)
    b3 = stocks.get("Bodega 3 (Accesorios)", 0)
    l1 = stocks.get("Local 1", 0)
    l2 = stocks.get("Local 2", 0)
    l3 = stocks.get("Local 3", 0)
    
    precio_mayor = p.get("precio_mayorista", 0) or 0
    precio_detal = p.get("precio_detal", 0) or 0
    costo = p.get("costo_importacion", 0) or 0
    calidad = p.get("calidad", "N/A")
    
    estado = "🟢 En Stock" if total > 15 else ("🟡 Stock Bajo" if total > 0 else "🔴 Agotado")
    
    return (
        f"📦 **{p.get('nombre', 'Sin Nombre')}** `[{p.get('codigo', 'S/C')}]`\n"
        f"• Estado: **{estado}** | Total físico: **{total:,} unidades**\n"
        f"• 🏢 **Bodegas:** B1 (Principal): **{b1}** | B2: **{b2}** | B3: **{b3}**\n"
        f"• 🏬 **Locales:** Local 1: **{l1}** | Local 2: **{l2}** | Local 3: **{l3}**\n"
        f"• 💵 **Precios:** Mayorista: **${precio_mayor:,.0f}** | Detal: **${precio_detal:,.0f}** (Costo: ${costo:,.0f})\n"
        f"• Calidad: {calidad} | Modelo: {p.get('modelo_compatibilidad', 'Universal')}"
    )

def consultar_cuentas_locales():
    """Retorna el estado real de deudas y saldos de los locales."""
    try:
        cuentas = database.listar_cuentas_locales()
        if not cuentas:
            return "✅ Todos los locales están al día con sus pagos."
            
        total_deuda = 0
        texto = "💰 **ESTADO DE CUENTAS DE LOCALES**\n\n"
        
        for c in cuentas:
            saldo = c.get("saldo_deuda", 0) or 0
            total_deuda += saldo
            despachado = c.get("total_despachado", 0) or 0
            abonado = c.get("total_abonado", 0) or 0
            
            if saldo > 0:
                icono = "🔴"
                estado_txt = f"DEBE: **${saldo:,.0f} COP**"
            else:
                icono = "🟢"
                estado_txt = "AL DÍA (Sin deuda)"
                
            texto += (
                f"{icono} **{c.get('local', 'Local')}:** {estado_txt}\n"
                f"   • Total Despachado: ${despachado:,.0f} | Total Abonado: ${abonado:,.0f}\n"
            )
            
        texto += f"\n💵 **DEUDA TOTAL POR COBRAR: ${total_deuda:,.0f} COP**"
        return texto
    except Exception as e:
        return f"Error al consultar cuentas: {str(e)}"

def consultar_proveedores():
    """Retorna las facturas y saldos pendientes con proveedores."""
    try:
        provs = database.listar_proveedores_china()
        if not provs:
            return "✅ No hay facturas pendientes registradas con proveedores."
            
        total_deuda = 0
        texto = "🚢 **FACTURAS Y CUENTAS CON PROVEEDORES**\n\n"
        for pr in provs:
            saldo = pr.get("saldo_cop", 0) or 0
            total_deuda += saldo
            total_fac = pr.get("total_cop", 0) or 0
            abonado = pr.get("abonado_cop", 0) or 0
            fac = pr.get("numero_factura", "S/F")
            obs = pr.get("observaciones", "")
            
            texto += (
                f"🏭 **{pr.get('proveedor', 'Proveedor')}** (Factura `{fac}`):\n"
                f"   • Saldo Pendiente: **${saldo:,.0f} COP**\n"
                f"   • Total Compra: ${total_fac:,.0f} | Abonado: ${abonado:,.0f}\n"
                f"   • Mercancía: {obs}\n"
            )
            
        texto += f"\n💸 **TOTAL PENDIENTE POR PAGAR A PROVEEDORES: ${total_deuda:,.0f} COP**"
        return texto
    except Exception as e:
        return f"Error al consultar proveedores: {str(e)}"

def consultar_ultimas_remisiones():
    """Muestra las remisiones y traslados más recientes."""
    try:
        rems = database.listar_remisiones(limite=5)
        if not rems:
            return "📋 No hay remisiones de traslado registradas recientemente."
            
        texto = "🚚 **ÚLTIMAS REMISIONES Y TRASLADOS:**\n\n"
        for r in rems:
            articulos = r.get("total_articulos", 0) or 0
            valor = r.get("total_valor", 0) or 0
            texto += (
                f"• **{r.get('numero_remision', 'S/N')}** ({r.get('fecha', '')}):\n"
                f"   {r.get('origen', '')} ➡️ **{r.get('destino', '')}**\n"
                f"   Cantidad: **{articulos:,} unidades** | Valor: **${valor:,.0f} COP**\n"
            )
        return texto
    except Exception as e:
        return f"Error al consultar remisiones: {str(e)}"

def consultar_productos_criticos():
    """Retorna los productos que se están agotando."""
    try:
        prods = database.listar_productos()
        agotados = [p for p in prods if (p.get("stock_total") or 0) <= 0]
        bajos = [p for p in prods if 0 < (p.get("stock_total") or 0) <= (p.get("stock_minimo") or 20)]
        
        texto = "⚠️ **ALERTAS DE INVENTARIO Y REPOSICIÓN:**\n\n"
        if agotados:
            texto += f"🔴 **TOTALMENTE AGOTADOS ({len(agotados)}):**\n"
            for p in agotados[:8]:
                texto += f"  • {p.get('nombre')} `[{p.get('codigo')}]`\n"
            if len(agotados) > 8:
                texto += f"  *(y {len(agotados)-8} más...)*\n"
                
        if bajos:
            texto += f"\n🟡 **POR DEBAJO DEL MÍNIMO ({len(bajos)}):**\n"
            for p in bajos[:8]:
                minimo = p.get("stock_minimo", 20)
                texto += f"  • {p.get('nombre')} — Quedan: **{p.get('stock_total')}** uds (Mínimo sugerido: {minimo})\n"
                
        if not agotados and not bajos:
            texto += "🎉 ¡Excelente! Todos los productos cuentan con niveles de stock por encima del mínimo sugerido."
            
        return texto
    except Exception as e:
        return f"Error al consultar alertas: {str(e)}"

# ==============================================================================
# PROCESAMIENTO DE MENSAJES
# ==============================================================================

def procesar_mensaje(mensaje_usuario):
    msg = (mensaje_usuario or "").strip()
    if not msg:
        return "¡Hola Hugo! Soy tu Agente IA de **JYM STORE**. ¿En qué te puedo ayudar hoy? Puedes preguntarme por existencias de productos, saldos de cuentas, remisiones o alertas de stock."

    # Configuración de API Key si el usuario la envía
    if msg.lower().startswith("configurar api key:") or msg.lower().startswith("api key:"):
        nueva_key = msg.split(":", 1)[1].strip()
        cfg = _cargar_config()
        cfg["gemini_api_key"] = nueva_key
        _guardar_config(cfg)
        return "✅ **¡Clave de Gemini guardada con éxito!** Ahora cuento con el cerebro de Google Gemini activado para responderte con máxima inteligencia."

    # Si hay API key de Gemini configurada
    cfg = _cargar_config()
    api_key = cfg.get("gemini_api_key", "").strip()
    if api_key:
        try:
            resp_gemini = _consultar_gemini(msg, api_key)
            if resp_gemini:
                return resp_gemini
        except Exception:
            pass

    # MOTOR LOCAL CON MAPEADO EXACTO
    msg_low = msg.lower()
    
    # Saludos
    if msg_low in ["hola", "buenas", "buenos dias", "buenas tardes", "buenas noches", "hey", "saludos", "hi"]:
        return (
            "👋 ¡Hola! Soy tu **Asistente Inteligente de JYM STORE**.\n\n"
            "Puedo ayudarte con:\n"
            "• 📦 **Stock:** Pregúntame por cualquier producto (ej: *'Stock de cargador'* o *'pacha'*)\n"
            "• 📊 **Resumen:** Escribe *'resumen'* para ver unidades, bodegas y dinero.\n"
            "• 💰 **Cuentas:** Escribe *'cuentas locales'* para ver quién debe dinero.\n"
            "• ⚠️ **Alertas:** Escribe *'agotados'* para ver qué productos faltan por surtir.\n"
            "• 🚚 **Traslados:** Escribe *'remisiones'* para ver los últimos movimientos."
        )

    # Resumen
    if any(k in msg_low for k in ["resumen", "dashboard", "estado general", "como va el negocio", "inversion", "ganancia", "cuanto dinero"]):
        return consultar_resumen_general()

    # Cuentas locales
    if any(k in msg_low for k in ["cuenta", "deuda", "deben", "cobrar", "locales", "local", "saldo local", "abono"]):
        return consultar_cuentas_locales()

    # Proveedores
    if any(k in msg_low for k in ["proveedor", "proveedores", "china", "facturas proveedor", "pagar proveedor", "importacion"]):
        return consultar_proveedores()

    # Remisiones
    if any(k in msg_low for k in ["remision", "remisiones", "traslado", "traslados", "ultimos movimientos"]):
        return consultar_ultimas_remisiones()

    # Agotados
    if any(k in msg_low for k in ["agotado", "agotados", "critico", "criticos", "stock bajo", "acabar", "falta", "reponer"]):
        return consultar_productos_criticos()

    # Buscar producto
    termino = msg_low
    frases_a_limpiar = [
        "cuanto stock hay de", "cuanto stock de", "cuanto queda de", "cuantos quedan de",
        "tienes stock de", "hay stock de", "stock de", "stock", "cuanto hay de",
        "cuantos hay de", "busca", "buscar", "precio de", "dime el stock de",
        "existencias de", "existencia de", "consultar", "cuanto vale", "cuanto cuesta"
    ]
    for frase in frases_a_limpiar:
        if frase in termino:
            termino = termino.replace(frase, "")
            
    termino = re.sub(r"[¿?¡!.,]", "", termino).strip()
    
    if len(termino) >= 2:
        return consultar_stock_producto(termino)

    return (
        f"🤔 No encontré información para: *\"{msg}\"*.\n\n"
        "💡 **Puedes preguntarme:**\n"
        "• *'Stock cargador'* o *'pacha'* o *'cables'*\n"
        "• *'Cuentas locales'* (te dirá qué local debe y cuánto)\n"
        "• *'Proveedores'* (te dirá facturas pendientes)\n"
        "• *'Resumen'* (resumen total del inventario)"
    )

def _consultar_gemini(mensaje_usuario, api_key):
    dash = database.obtener_resumen_dashboard()
    prods = database.listar_productos()
    cuentas = database.listar_cuentas_locales()
    provs = database.listar_proveedores_china()
    
    resumen_prods = []
    for p in prods[:60]:
        stocks = p.get("stocks", {})
        resumen_prods.append(
            f"Cod:{p.get('codigo')} | {p.get('nombre')} | Total:{p.get('stock_total')} (B1:{stocks.get('Bodega 1 (Principal)', 0)}, L1:{stocks.get('Local 1', 0)}, L2:{stocks.get('Local 2', 0)}) | Precios Mayor:${p.get('precio_mayorista', 0):,.0f} Detal:${p.get('precio_detal', 0):,.0f}"
        )
        
    contexto = (
        "Eres el Asistente Inteligente de 'JYM STORE', sistema de inventarios en Colombia.\n"
        "DATOS REALES DEL NEGOCIO:\n"
        f"- Total piezas: {dash.get('total_piezas', 0)}\n"
        f"- Inversión costo: ${dash.get('valor_total_costo', 0):,.0f} COP\n"
        f"- Valor mayorista: ${dash.get('valor_total_mayorista', 0):,.0f} COP\n"
        f"- Deuda de locales: ${dash.get('deuda_locales', 0):,.0f} COP\n"
        f"- Deuda a proveedores: ${dash.get('deuda_china', 0):,.0f} COP\n"
        f"- Cuentas locales: {json.dumps(cuentas, ensure_ascii=False)}\n"
        f"- Proveedores: {json.dumps(provs, ensure_ascii=False)}\n"
        f"- Productos:\n" + "\n".join(resumen_prods) + "\n"
        "Responde siempre directo al grano, en español, con números exactos en COP."
    )
    
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={api_key}"
    headers = {"Content-Type": "application/json"}
    payload = {
        "contents": [{"parts": [{"text": f"{contexto}\n\nPREGUNTA DE HUGO: {mensaje_usuario}"}]}],
        "generationConfig": {"temperature": 0.2, "maxOutputTokens": 600}
    }
    
    req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=12) as response:
        res_data = json.loads(response.read().decode("utf-8"))
        candidates = res_data.get("candidates", [])
        if candidates:
            parts = candidates[0].get("content", {}).get("parts", [])
            if parts:
                return parts[0].get("text", "")
                
    return None
