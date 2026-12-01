import sys
import os
import json
import mimetypes
import urllib.parse
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

import database
import agente_jym
import backup_export

# Asegurar inicialización de la base de datos
database.init_db()

STATIC_DIR = os.path.join(BASE_DIR, "static")

# Asegurar tipos mime
mimetypes.add_type("application/javascript", ".js")
mimetypes.add_type("text/css", ".css")
mimetypes.add_type("image/png", ".png")
mimetypes.add_type("image/svg+xml", ".svg")
mimetypes.add_type("application/json", ".json")

def application(environ, start_response):
    path = environ.get("PATH_INFO", "/")
    method = environ.get("REQUEST_METHOD", "GET").upper()
    query_string = environ.get("QUERY_STRING", "")
    qs = urllib.parse.parse_qs(query_string)

    # 1. Manejo de CORS preflight (OPTIONS)
    if method == "OPTIONS":
        start_response("200 OK", [
            ("Content-Type", "text/plain"),
            ("Access-Control-Allow-Origin", "*"),
            ("Access-Control-Allow-Methods", "GET, POST, DELETE, OPTIONS"),
            ("Access-Control-Allow-Headers", "Content-Type"),
        ])
        return [b""]

    # Helpers de respuesta
    def respond_json(data, status="200 OK"):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        start_response(status, [
            ("Content-Type", "application/json; charset=utf-8"),
            ("Content-Length", str(len(body))),
            ("Access-Control-Allow-Origin", "*"),
            ("Cache-Control", "no-cache, no-store, must-revalidate"),
            ("Pragma", "no-cache"),
            ("Expires", "0")
        ])
        return [body]

    def respond_file(filepath):
        if not os.path.isfile(filepath):
            start_response("404 Not Found", [("Content-Type", "text/plain; charset=utf-8")])
            return [b"Archivo no encontrado"]
        mime, _ = mimetypes.guess_type(filepath)
        content_type = mime or "application/octet-stream"
        if content_type.startswith("text/") or content_type == "application/javascript":
            content_type += "; charset=utf-8"

        with open(filepath, "rb") as f:
            content = f.read()

        start_response("200 OK", [
            ("Content-Type", content_type),
            ("Content-Length", str(len(content))),
            ("Access-Control-Allow-Origin", "*"),
            ("Cache-Control", "no-cache, no-store, must-revalidate")
        ])
        return [content]

    # 2. RUTAS GET
    if method == "GET":
        if path == "/api/productos":
            prods = database.listar_productos()
            return respond_json({"ok": True, "productos": prods})

        elif path == "/api/producto":
            codigo = qs.get("codigo", [""])[0]
            prod = database.obtener_producto_por_codigo(codigo)
            if prod:
                return respond_json({"ok": True, "producto": prod})
            return respond_json({"ok": False, "error": "Producto no encontrado"}, "404 Not Found")

        elif path == "/api/siguiente-codigo":
            codigo = database.obtener_siguiente_codigo()
            return respond_json({"ok": True, "codigo": codigo})

        elif path == "/api/remisiones":
            limite = int(qs.get("limite", [50])[0])
            rems = database.listar_remisiones(limite)
            return respond_json({"ok": True, "remisiones": rems})

        elif path == "/api/remision":
            rem_id = int(qs.get("id", [0])[0])
            rem = database.obtener_remision_por_id(rem_id)
            if rem:
                return respond_json({"ok": True, "remision": rem})
            return respond_json({"ok": False, "error": "Remisión no encontrada"}, "404 Not Found")

        elif path == "/api/cuentas-locales":
            cuentas = database.listar_cuentas_locales()
            return respond_json({"ok": True, "cuentas": cuentas})

        elif path == "/api/proveedores":
            provs = database.listar_proveedores_china()
            return respond_json({"ok": True, "proveedores": provs})

        elif path == "/api/proveedor/articulos":
            fid = qs.get("factura_id", [None])[0]
            prov = qs.get("proveedor", [""])[0]
            fac = qs.get("factura", [""])[0]
            articulos = database.obtener_articulos_factura_proveedor(prov, fac, factura_id=fid)
            return respond_json({"ok": True, "articulos": articulos})

        elif path == "/api/dashboard":
            resumen = database.obtener_resumen_dashboard()
            return respond_json({"ok": True, "dashboard": resumen})

        elif path == "/api/entradas-mercancia":
            limite = int(qs.get("limite", [50])[0])
            entradas = database.listar_entradas_mercancia(limite)
            return respond_json({"ok": True, "entradas": entradas})

        elif path == "/api/entrada-mercancia/detalle":
            eid = int(qs.get("id", [0])[0])
            entrada = database.obtener_entrada_por_id(eid)
            if entrada:
                return respond_json({"ok": True, "entrada": entrada})
            return respond_json({"ok": False, "error": "Entrada no encontrada"}, "404 Not Found")

        elif path == "/api/backup/db":
            try:
                data_bytes, filename = backup_export.generar_backup_db_bytes()
                start_response("200 OK", [
                    ("Content-Type", "application/octet-stream"),
                    ("Content-Disposition", f'attachment; filename="{filename}"'),
                    ("Content-Length", str(len(data_bytes))),
                    ("Access-Control-Allow-Origin", "*"),
                    ("Cache-Control", "no-cache, no-store, must-revalidate"),
                ])
                return [data_bytes]
            except Exception as e:
                return respond_json({"ok": False, "error": str(e)}, "500 Internal Server Error")

        elif path == "/api/export/excel":
            try:
                data_bytes, filename = backup_export.generar_excel_xlsx_bytes()
                start_response("200 OK", [
                    ("Content-Type", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
                    ("Content-Disposition", f'attachment; filename="{filename}"'),
                    ("Content-Length", str(len(data_bytes))),
                    ("Access-Control-Allow-Origin", "*"),
                    ("Cache-Control", "no-cache, no-store, must-revalidate"),
                ])
                return [data_bytes]
            except Exception as e:
                return respond_json({"ok": False, "error": str(e)}, "500 Internal Server Error")

        elif path == "/api/info":
            return respond_json({
                "ok": True,
                "nombre": "JYM STORE & INVENTARIO",
                "ubicaciones": database.UBICACIONES,
                "categorias": database.CATEGORIAS,
                "ip_local": "En la nube (PythonAnywhere)",
                "puerto": 80
            })

        # Servir archivos estáticos (HTML, CSS, JS, imágenes)
        rel_path = path.lstrip("/")
        if not rel_path or rel_path == "index.html":
            target = os.path.join(STATIC_DIR, "index.html")
        else:
            target = os.path.join(STATIC_DIR, rel_path)

        if os.path.isfile(target):
            return respond_file(target)

        # Fallback a index.html
        default_index = os.path.join(STATIC_DIR, "index.html")
        if os.path.isfile(default_index):
            return respond_file(default_index)

        return respond_json({"ok": False, "error": "Ruta no encontrada"}, "404 Not Found")

    # 3. RUTAS POST
    elif method == "POST":
        try:
            content_length = int(environ.get("CONTENT_LENGTH", 0) or 0)
        except (ValueError, TypeError):
            content_length = 0

        post_body = b""
        if content_length > 0:
            post_body = environ["wsgi.input"].read(content_length)

        data = {}
        if post_body:
            try:
                data = json.loads(post_body.decode("utf-8"))
            except Exception as e:
                return respond_json({"ok": False, "error": f"JSON inválido: {str(e)}"}, "400 Bad Request")

        if path == "/api/producto":
            try:
                pid = database.crear_o_actualizar_producto(data)
                return respond_json({"ok": True, "id": pid, "mensaje": "Producto guardado con éxito"})
            except Exception as e:
                return respond_json({"ok": False, "error": str(e)}, "500 Internal Server Error")

        elif path == "/api/traslado":
            try:
                resultado = database.registrar_traslado_remision(data)
                return respond_json({"ok": True, "resultado": resultado, "mensaje": "Remisión y traslado generados con éxito"})
            except Exception as e:
                return respond_json({"ok": False, "error": str(e)}, "500 Internal Server Error")

        elif path == "/api/entrada-mercancia":
            try:
                resultado = database.registrar_entrada_mercancia(data)
                return respond_json({"ok": True, "resultado": resultado, "mensaje": "Mercancía ingresada y stock actualizado con éxito"})
            except Exception as e:
                return respond_json({"ok": False, "error": str(e)}, "500 Internal Server Error")

        elif path == "/api/entrada-mercancia/editar":
            try:
                res = database.editar_entrada_mercancia(data)
                return respond_json({"ok": True, "mensaje": res.get("mensaje", "Entrada actualizada con éxito")})
            except Exception as e:
                return respond_json({"ok": False, "error": str(e)}, "500 Internal Server Error")

        elif path == "/api/entrada-mercancia/eliminar":
            try:
                eid = int(data.get("id", 0))
                res = database.eliminar_entrada_mercancia(eid)
                return respond_json({"ok": True, "mensaje": res.get("mensaje", "Entrada eliminada con éxito")})
            except Exception as e:
                return respond_json({"ok": False, "error": str(e)}, "500 Internal Server Error")

        elif path == "/api/abono-local":
            try:
                database.registrar_abono_local(data)
                return respond_json({"ok": True, "mensaje": "Abono registrado con éxito"})
            except Exception as e:
                return respond_json({"ok": False, "error": str(e)}, "500 Internal Server Error")

        elif path == "/api/abono-proveedor":
            try:
                res = database.registrar_abono_proveedor(data)
                return respond_json({"ok": True, "resultado": res, "mensaje": "Abono a proveedor registrado con éxito"})
            except Exception as e:
                return respond_json({"ok": False, "error": str(e)}, "500 Internal Server Error")

        elif path == "/api/producto/eliminar":
            try:
                codigo = data.get("codigo", "").strip()
                if not codigo:
                    return respond_json({"ok": False, "error": "Código de producto requerido"}, "400 Bad Request")
                ok, msg = database.eliminar_producto(codigo)
                if ok:
                    return respond_json({"ok": True, "mensaje": msg})
                else:
                    return respond_json({"ok": False, "error": msg}, "404 Not Found")
            except Exception as e:
                return respond_json({"ok": False, "error": str(e)}, "500 Internal Server Error")

        elif path == "/api/reset":
            try:
                database.resetear_base_de_datos()
                return respond_json({"ok": True, "mensaje": "Base de datos reiniciada a cero con éxito"})
            except Exception as e:
                return respond_json({"ok": False, "error": str(e)}, "500 Internal Server Error")

        elif path == "/api/agente/chat":
            try:
                mensaje = data.get("mensaje", "")
                respuesta = agente_jym.procesar_mensaje(mensaje)
                return respond_json({"ok": True, "respuesta": respuesta})
            except Exception as e:
                return respond_json({"ok": False, "error": str(e)}, "500 Internal Server Error")

        else:
            return respond_json({"ok": False, "error": "Ruta no encontrada"}, "404 Not Found")

    # 4. RUTAS DELETE
    elif method == "DELETE":
        if path == "/api/producto":
            try:
                codigo = qs.get("codigo", [""])[0].strip()
                if not codigo:
                    return respond_json({"ok": False, "error": "Código de producto requerido"}, "400 Bad Request")
                ok, msg = database.eliminar_producto(codigo)
                if ok:
                    return respond_json({"ok": True, "mensaje": msg})
                else:
                    return respond_json({"ok": False, "error": msg}, "404 Not Found")
            except Exception as e:
                return respond_json({"ok": False, "error": str(e)}, "500 Internal Server Error")
        else:
            return respond_json({"ok": False, "error": "Ruta no encontrada"}, "404 Not Found")

    return respond_json({"ok": False, "error": "Método no soportado"}, "405 Method Not Allowed")

