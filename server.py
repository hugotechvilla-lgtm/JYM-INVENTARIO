# ==============================================================================
# 🚀 SERVER.PY - SERVIDOR WEB MULTIHILO PARA JYM STORE & INVENTARIO
# Conexión instantánea para PC, Tablet y Celular en red local Wi-Fi
# ==============================================================================

from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
import urllib.parse
import mimetypes
import socket
import json
import os
import sys
import threading
import webbrowser
import time
from datetime import datetime

# Asegurar codificación UTF-8 en consola de Windows
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

import database
import agente_jym
import backup_export

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(BASE_DIR, "static")

# Asegurar mimetypes
mimetypes.add_type("application/javascript", ".js")
mimetypes.add_type("text/css", ".css")
mimetypes.add_type("image/png", ".png")
mimetypes.add_type("image/svg+xml", ".svg")

def get_local_ip():
    """Detecta la IP local de la máquina en el Wi-Fi para conectar la tablet"""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except:
        return "127.0.0.1"

class JYMHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=STATIC_DIR, **kwargs)

    def send_json(self, data, status=200):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        super().end_headers()
        self.wfile.write(body)

    def end_headers(self):
        self.send_header("Cache-Control", "no-cache, no-store, must-revalidate")
        self.send_header("Pragma", "no-cache")
        self.send_header("Expires", "0")
        super().end_headers()

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        qs = urllib.parse.parse_qs(parsed.query)

        # Rutas de API
        if path == "/api/productos":
            prods = database.listar_productos()
            return self.send_json({"ok": True, "productos": prods})

        elif path == "/api/producto":
            codigo = qs.get("codigo", [""])[0]
            prod = database.obtener_producto_por_codigo(codigo)
            if prod:
                return self.send_json({"ok": True, "producto": prod})
            return self.send_json({"ok": False, "error": "Producto no encontrado"}, status=404)

        elif path == "/api/siguiente-codigo":
            codigo = database.obtener_siguiente_codigo()
            return self.send_json({"ok": True, "codigo": codigo})

        elif path == "/api/remisiones":
            limite = int(qs.get("limite", [50])[0])
            rems = database.listar_remisiones(limite)
            return self.send_json({"ok": True, "remisiones": rems})

        elif path == "/api/remision":
            rem_id = int(qs.get("id", [0])[0])
            rem = database.obtener_remision_por_id(rem_id)
            if rem:
                return self.send_json({"ok": True, "remision": rem})
            return self.send_json({"ok": False, "error": "Remisión no encontrada"}, status=404)

        elif path == "/api/cuentas-locales":
            cuentas = database.listar_cuentas_locales()
            return self.send_json({"ok": True, "cuentas": cuentas})

        elif path == "/api/proveedores":
            provs = database.listar_proveedores_china()
            return self.send_json({"ok": True, "proveedores": provs})

        elif path == "/api/proveedor/articulos":
            fid = qs.get("factura_id", [None])[0]
            prov = qs.get("proveedor", [""])[0]
            fac = qs.get("factura", [""])[0]
            articulos = database.obtener_articulos_factura_proveedor(prov, fac, factura_id=fid)
            return self.send_json({"ok": True, "articulos": articulos})

        elif path == "/api/dashboard":
            resumen = database.obtener_resumen_dashboard()
            return self.send_json({"ok": True, "dashboard": resumen})

        elif path == "/api/entradas-mercancia":
            limite = int(qs.get("limite", [50])[0])
            entradas = database.listar_entradas_mercancia(limite)
            return self.send_json({"ok": True, "entradas": entradas})

        elif path == "/api/entrada-mercancia/detalle":
            eid = int(qs.get("id", [0])[0])
            entrada = database.obtener_entrada_por_id(eid)
            if entrada:
                return self.send_json({"ok": True, "entrada": entrada})
            return self.send_json({"ok": False, "error": "Entrada no encontrada"}, status=404)

        elif path == "/api/backup/db":
            try:
                data_bytes, filename = backup_export.generar_backup_db_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "application/octet-stream")
                self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
                self.send_header("Content-Length", str(len(data_bytes)))
                self.send_header("Access-Control-Allow-Origin", "*")
                super().end_headers()
                self.wfile.write(data_bytes)
                return
            except Exception as e:
                return self.send_json({"ok": False, "error": str(e)}, status=500)

        elif path == "/api/export/excel":
            try:
                data_bytes, filename = backup_export.generar_excel_xlsx_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
                self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
                self.send_header("Content-Length", str(len(data_bytes)))
                self.send_header("Access-Control-Allow-Origin", "*")
                super().end_headers()
                self.wfile.write(data_bytes)
                return
            except Exception as e:
                return self.send_json({"ok": False, "error": str(e)}, status=500)

        elif path == "/api/info":
            return self.send_json({
                "ok": True,
                "nombre": "JYM STORE & INVENTARIO",
                "ubicaciones": database.UBICACIONES,
                "categorias": database.CATEGORIAS,
                "ip_local": get_local_ip(),
                "puerto": 5000
            })

        # Servir index.html por defecto para la raíz
        if path == "/" or path == "":
            self.path = "/index.html"

        return super().do_GET()

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        # Leer cuerpo JSON
        try:
            content_length = int(self.headers.get("Content-Length", 0))
            post_data = self.rfile.read(content_length).decode("utf-8")
            data = json.loads(post_data) if post_data else {}
        except Exception as e:
            return self.send_json({"ok": False, "error": f"Error al procesar JSON: {str(e)}"}, status=400)

        if path == "/api/producto":
            try:
                pid = database.crear_o_actualizar_producto(data)
                return self.send_json({"ok": True, "id": pid, "mensaje": "Producto guardado con éxito"})
            except Exception as e:
                return self.send_json({"ok": False, "error": str(e)}, status=500)

        elif path == "/api/traslado":
            try:
                resultado = database.registrar_traslado_remision(data)
                return self.send_json({"ok": True, "resultado": resultado, "mensaje": "Remisión y traslado generados con éxito"})
            except Exception as e:
                return self.send_json({"ok": False, "error": str(e)}, status=500)

        elif path == "/api/entrada-mercancia":
            try:
                resultado = database.registrar_entrada_mercancia(data)
                return self.send_json({"ok": True, "resultado": resultado, "mensaje": "Mercancía ingresada y stock actualizado con éxito"})
            except Exception as e:
                return self.send_json({"ok": False, "error": str(e)}, status=500)

        elif path == "/api/entrada-mercancia/editar":
            try:
                res = database.editar_entrada_mercancia(data)
                return self.send_json({"ok": True, "mensaje": res.get("mensaje", "Entrada actualizada con éxito")})
            except Exception as e:
                return self.send_json({"ok": False, "error": str(e)}, status=500)

        elif path == "/api/entrada-mercancia/eliminar":
            try:
                eid = int(data.get("id", 0))
                res = database.eliminar_entrada_mercancia(eid)
                return self.send_json({"ok": True, "mensaje": res.get("mensaje", "Entrada eliminada con éxito")})
            except Exception as e:
                return self.send_json({"ok": False, "error": str(e)}, status=500)

        elif path == "/api/abono-local":
            try:
                database.registrar_abono_local(data)
                return self.send_json({"ok": True, "mensaje": "Abono registrado con éxito"})
            except Exception as e:
                return self.send_json({"ok": False, "error": str(e)}, status=500)

        elif path == "/api/abono-proveedor":
            try:
                res = database.registrar_abono_proveedor(data)
                return self.send_json({"ok": True, "resultado": res, "mensaje": "Abono a proveedor registrado con éxito"})
            except Exception as e:
                return self.send_json({"ok": False, "error": str(e)}, status=500)

        elif path == "/api/producto/eliminar":
            try:
                codigo = data.get("codigo", "").strip()
                if not codigo:
                    return self.send_json({"ok": False, "error": "Código de producto requerido"}, status=400)
                ok, msg = database.eliminar_producto(codigo)
                if ok:
                    return self.send_json({"ok": True, "mensaje": msg})
                else:
                    return self.send_json({"ok": False, "error": msg}, status=404)
            except Exception as e:
                return self.send_json({"ok": False, "error": str(e)}, status=500)

        elif path == "/api/reset":
            try:
                database.resetear_base_de_datos()
                return self.send_json({"ok": True, "mensaje": "Base de datos reiniciada a cero con éxito"})
            except Exception as e:
                return self.send_json({"ok": False, "error": str(e)}, status=500)

        elif path == "/api/agente/chat":
            try:
                mensaje = data.get("mensaje", "")
                respuesta = agente_jym.procesar_mensaje(mensaje)
                return self.send_json({"ok": True, "respuesta": respuesta})
            except Exception as e:
                return self.send_json({"ok": False, "error": str(e)}, status=500)

        else:
            return self.send_json({"ok": False, "error": "Ruta no encontrada"}, status=404)

    def do_DELETE(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        qs = urllib.parse.parse_qs(parsed.query)

        if path == "/api/producto":
            try:
                codigo = qs.get("codigo", [""])[0].strip()
                if not codigo:
                    return self.send_json({"ok": False, "error": "Código de producto requerido"}, status=400)
                ok, msg = database.eliminar_producto(codigo)
                if ok:
                    return self.send_json({"ok": True, "mensaje": msg})
                else:
                    return self.send_json({"ok": False, "error": msg}, status=404)
            except Exception as e:
                return self.send_json({"ok": False, "error": str(e)}, status=500)
        else:
            return self.send_json({"ok": False, "error": "Ruta no encontrada"}, status=404)

def abrir_navegador_auto(url):
    def _worker():
        time.sleep(1.0)
        try:
            chrome_paths = [
                r"C:\Program Files\Google\Chrome\Application\chrome.exe",
                r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
                os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe")
            ]
            for cp in chrome_paths:
                if os.path.exists(cp):
                    import subprocess
                    subprocess.Popen([cp, f"--app={url}"])
                    return
            webbrowser.open(url)
        except Exception:
            webbrowser.open(url)
    t = threading.Thread(target=_worker, daemon=True)
    t.start()

def run_server(port=5000):
    database.init_db()
    ip = get_local_ip()
    server_address = ("0.0.0.0", port)
    url_local = f"http://localhost:{port}"

    try:
        httpd = ThreadingHTTPServer(server_address, JYMHandler)
    except OSError as e:
        if getattr(e, "winerror", None) == 10048 or "10048" in str(e):
            print("\n" + "=" * 65)
            print("⚡ EL SISTEMA YA ESTÁ ACTIVO Y FUNCIONANDO EN SEGUNDO PLANO")
            print("=" * 65)
            print(f"💻 Abriendo en pantalla (PC):  {url_local}")
            print(f"📱 En tu Celular / Tablet:     http://{ip}:{port}")
            print("=" * 65 + "\n")
            abrir_navegador_auto(url_local)
            time.sleep(2)
            return
        raise e

    print("\n" + "=" * 65)
    print("🔥 JYM STORE & INVENTARIO — SISTEMA MULTI-BODEGA ACTIVO")
    print("=" * 65)
    print(f"💻 En este computador (PC):    {url_local}")
    print(f"📱 En tu Celular / Tablet:     http://{ip}:{port}")
    print("=" * 65)
    print("⚡ Módulo de Código de Barras y Pistola: LISTO")
    print("📦 Inventario (Bodega Principal + 3 Locales): LISTO")
    print("🚚 Remisiones con Firma Digital:         LISTO")
    print("💰 Cuentas Corrientes y Abonos:          LISTO")
    print("=" * 65 + "\n")

    # Abrir el navegador automáticamente
    abrir_navegador_auto(url_local)

    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n🛑 Servidor detenido.")
        httpd.server_close()

if __name__ == "__main__":
    puerto = 5000
    if len(sys.argv) > 1:
        try:
            puerto = int(sys.argv[1])
        except:
            pass
    run_server(puerto)
