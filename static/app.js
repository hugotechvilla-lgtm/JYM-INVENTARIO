// ==============================================================================
// 🧠 APP.JS - CONTROLADOR LÓGICO CLIENTE PARA JYM STORE & INVENTARIO
// Multi-bodega, Modo Pistola, Remisiones con Firma, Generador de Códigos
// ==============================================================================

let productosCache = [];
let categoriasCache = [];
let ubicacionesCache = [];
let itemProductoParaEtiquetas = null;

// Carrito de la remisión actual
let itemsRemisionActual = [];

// Canvas de firma táctil
let firmaCanvas = null;
let firmaCtx = null;
let dibujandoFirma = false;

// 1. INICIALIZACIÓN
document.addEventListener("DOMContentLoaded", async () => {
  inicializarTema();
  await cargarInfoSistema();
  await cargarProductos();
  await cargarDashboard();
  await cargarCuentasLocales();
  await cargarHistorialRemisiones();
  await cargarProveedoresChina();

  inicializarPadFirma();
  inicializarListenersPistola();
  inicializarListenersIngreso();
  await cargarHistorialEntradas();
});

// --- SELECTOR DE TEMA: FONDO NEGRO / FONDO BLANCO ---
function inicializarTema() {
  const temaGuardado = localStorage.getItem("jym_tema") || "dark";
  aplicarTema(temaGuardado);
}

function alternarTema() {
  const esClaro = document.body.classList.contains("theme-light");
  const nuevoTema = esClaro ? "dark" : "light";
  aplicarTema(nuevoTema);
  localStorage.setItem("jym_tema", nuevoTema);
}

function aplicarTema(tema) {
  const icono = document.getElementById("txtIconoTema");
  const label = document.getElementById("txtLabelTema");

  if (tema === "light") {
    document.body.classList.add("theme-light");
    if (icono) icono.textContent = "☀️";
    if (label) label.textContent = "Fondo Blanco";
  } else {
    document.body.classList.remove("theme-light");
    if (icono) icono.textContent = "🌙";
    if (label) label.textContent = "Fondo Negro";
  }
}

// 2. SONIDO 'BIP' PARA LA PISTOLA (Web Audio API)
function emitirBeepPistola(tipo = "exito") {
  const chk = document.getElementById("chkSonido");
  if (chk && !chk.checked) return;

  try {
    const audioCtx = new (window.AudioContext || window.webkitAudioContext)();
    const osc = audioCtx.createOscillator();
    const gain = audioCtx.createGain();

    osc.connect(gain);
    gain.connect(audioCtx.destination);

    if (tipo === "exito") {
      // Beep agudo y rápido de caja registradora / pistola
      osc.type = "sine";
      osc.frequency.setValueAtTime(1850, audioCtx.currentTime);
      gain.gain.setValueAtTime(0.18, audioCtx.currentTime);
      gain.gain.exponentialRampToValueAtTime(0.001, audioCtx.currentTime + 0.08);
      osc.start();
      osc.stop(audioCtx.currentTime + 0.08);
    } else {
      // Beep grave de error / no encontrado
      osc.type = "sawtooth";
      osc.frequency.setValueAtTime(350, audioCtx.currentTime);
      gain.gain.setValueAtTime(0.2, audioCtx.currentTime);
      gain.gain.exponentialRampToValueAtTime(0.001, audioCtx.currentTime + 0.25);
      osc.start();
      osc.stop(audioCtx.currentTime + 0.25);
    }
  } catch (e) {
    // Si el navegador bloquea audio sin interacción previa
  }
}

// 3. CAMBIO DE PESTAÑAS
function cambiarPestana(id) {
  document.querySelectorAll(".tab-btn").forEach(b => b.classList.remove("active"));
  document.querySelectorAll(".view-section").forEach(s => s.classList.remove("active"));

  const seccion = document.getElementById(`view-${id}`);
  if (seccion) seccion.classList.add("active");

  const btn = Array.from(document.querySelectorAll(".tab-btn")).find(b => 
    b.getAttribute("onclick")?.includes(id)
  );
  if (btn) btn.classList.add("active");

  // Autofoco para la pistola cuando entra a la pestaña de escáner o ingreso
  if (id === "ingreso") {
    setTimeout(() => {
      const inp = document.getElementById("ingresoCodigo");
      if (inp) inp.focus();
    }, 100);
    actualizarStickerEnVivo();
    calcularTotalIngreso();
    cargarHistorialEntradas();
  } else if (id === "pistola") {
    setTimeout(() => {
      const inp = document.getElementById("inputPistola");
      if (inp) inp.focus();
    }, 100);
  } else if (id === "traslado") {
    setTimeout(() => {
      const inp = document.getElementById("trasladoInputPistola");
      if (inp) inp.focus();
    }, 100);
  } else if (id === "dashboard") {
    cargarDashboard();
  } else if (id === "remisiones") {
    cargarHistorialRemisiones();
  } else if (id === "cuentas") {
    cargarCuentasLocales();
  } else if (id === "proveedores") {
    cargarProveedoresChina();
  }
}

// 4. CARGA DE INFORMACIÓN DEL SISTEMA
async function cargarInfoSistema() {
  try {
    const res = await fetch("/api/info");
    const data = await res.json();
    if (data.ok) {
      ubicacionesCache = data.ubicaciones || [];
      categoriasCache = data.categorias || [];
      const txtIp = document.getElementById("txtIpLocal");
      if (txtIp) txtIp.textContent = `WiFi: ${data.ip_local}:5000`;

      // Llenar select de categorías
      const selCatFiltro = document.getElementById("filtroCategoria");
      const selCatProd = document.getElementById("prodCategoria");
      const selCatIngreso = document.getElementById("ingresoCategoria");

      selCatFiltro.innerHTML = '<option value="TODAS">Todas las Categorías</option>';
      selCatProd.innerHTML = "";
      if (selCatIngreso) selCatIngreso.innerHTML = "";

      categoriasCache.forEach(cat => {
        selCatFiltro.innerHTML += `<option value="${cat}">${cat}</option>`;
        selCatProd.innerHTML += `<option value="${cat}">${cat}</option>`;
        if (selCatIngreso) selCatIngreso.innerHTML += `<option value="${cat}">${cat}</option>`;
      });
    }
  } catch (err) {
    console.error("Error cargando info del sistema:", err);
  }
}

// 5. CARGA Y RENDERIZADO DE INVENTARIO
async function cargarProductos() {
  try {
    const res = await fetch("/api/productos");
    const data = await res.json();
    if (data.ok) {
      productosCache = data.productos || [];
      renderizarTablaInventario(productosCache);
      poblarSelectProductosTraslado(productosCache);
    }
  } catch (err) {
    console.error("Error al cargar productos:", err);
  }
}

function renderizarTablaInventario(lista) {
  const tbody = document.getElementById("tbodyInventario");
  const contador = document.getElementById("contadorProductos");
  tbody.innerHTML = "";
  contador.textContent = `${lista.length} Productos`;

  if (lista.length === 0) {
    if (productosCache.length === 0) {
      tbody.innerHTML = `<tr><td colspan="12" style="text-align: center; padding: 40px 20px;">
        <div style="font-size: 2.2rem; margin-bottom: 8px;">📦</div>
        <div style="font-size: 1.05rem; font-weight: 800; color: var(--text-heading); margin-bottom: 6px;">Inventario sin productos</div>
        <div style="font-size: 0.85rem; color: var(--text-muted);">Ingresa la mercancía a bodega desde la pestaña <strong>📥 Ingreso de Mercancía</strong> escaneando con la pistola o generando el código.</div>
      </td></tr>`;
    } else {
      tbody.innerHTML = `<tr><td colspan="12" style="text-align: center; color: var(--text-muted); padding: 25px;">No se encontraron productos coincidentes con la búsqueda.</td></tr>`;
    }
    return;
  }

  lista.forEach(p => {
    const b1 = p.stocks["Bodega 1 (Principal)"] || 0;
    const b2 = p.stocks["Bodega 2 (Reserva)"] || 0;
    const b3 = p.stocks["Bodega 3 (Accesorios)"] || 0;
    const l1 = p.stocks["Local 1"] || 0;
    const l2 = p.stocks["Local 2"] || 0;
    const l3 = p.stocks["Local 3"] || 0;
    const total = p.stock_total || 0;

    const tr = document.createElement("tr");
    tr.innerHTML = `
      <td><span class="badge badge-code">${p.codigo}</span></td>
      <td>
        <div style="font-weight: 800; font-size: 0.95rem; color: var(--text-heading);">${p.nombre}</div>
        <div style="font-size: 0.75rem; color: var(--text-muted); font-weight: 600;">${p.modelo_compatibilidad || 'Universal'}</div>
      </td>
      <td><span style="font-size: 0.8rem; color: var(--text-secondary);">${p.categoria}</span></td>
      <td>
        ${p.calidad === 'Original' 
          ? '<span class="badge" style="background: rgba(0,255,102,0.15); color: var(--neon-green); border: 1px solid var(--neon-green);">⭐ Original</span>' 
          : '<span class="badge" style="background: rgba(255,190,11,0.15); color: var(--accent-gold); border: 1px solid var(--accent-gold);">⚡ Réplica</span>'}
      </td>
      <td style="font-weight: 700; color: ${b1 > 0 ? 'var(--neon-green)' : 'var(--text-muted)'};">${b1}</td>
      <td style="font-weight: 700; color: ${b2 > 0 ? 'var(--text-heading)' : 'var(--text-muted)'};">${b2}</td>
      <td style="font-weight: 700; color: ${b3 > 0 ? 'var(--accent-cyan)' : 'var(--text-muted)'};">${b3}</td>
      <td>${l1}</td>
      <td>${l2}</td>
      <td>${l3}</td>
      <td><span class="badge badge-stock">${total} u</span></td>
      <td style="font-weight: 700; color: var(--accent-cyan);">$${(p.costo_importacion || 0).toLocaleString()}</td>
      <td class="no-print">
        <div style="display: flex; gap: 6px;">
          <button class="btn btn-secondary btn-sm" onclick="abrirModalEtiquetas('${p.codigo}')" title="Imprimir Etiquetas">🖨️ Etiquetas</button>
          <button class="btn btn-secondary btn-sm" onclick="editarProducto('${p.codigo}')" title="Editar Producto">✏️</button>
          <button class="btn btn-danger btn-sm" onclick="eliminarProducto('${p.codigo}', '${(p.nombre || '').replace(/'/g, "\\'")}')" title="Eliminar Producto de Bodega">🗑️ Borrar</button>
        </div>
      </td>
    `;
    tbody.appendChild(tr);
  });
}

function filtrarInventario() {
  const txt = document.getElementById("filtroInventario").value.toLowerCase().trim();
  const cat = document.getElementById("filtroCategoria").value;

  const filtrados = productosCache.filter(p => {
    const coincideTexto = p.nombre.toLowerCase().includes(txt) ||
                          p.codigo.toLowerCase().includes(txt) ||
                          (p.modelo_compatibilidad && p.modelo_compatibilidad.toLowerCase().includes(txt));
    const coincideCat = (cat === "TODAS" || p.categoria === cat);
    return coincideTexto && coincideCat;
  });

  renderizarTablaInventario(filtrados);
}

// 6. LISTENERS PARA LA PISTOLA LECTORA
function inicializarListenersPistola() {
  // Input en pestaña Modo Pistola
  const inpPistola = document.getElementById("inputPistola");
  if (inpPistola) {
    inpPistola.addEventListener("keydown", async (e) => {
      if (e.key === "Enter") {
        e.preventDefault();
        const codigo = inpPistola.value.trim();
        if (codigo) {
          await procesarEscaneoPistola(codigo);
          inpPistola.value = "";
        }
      }
    });
  }

  // Input en pestaña Nueva Remisión
  const inpTraslado = document.getElementById("trasladoInputPistola");
  if (inpTraslado) {
    inpTraslado.addEventListener("keydown", async (e) => {
      if (e.key === "Enter") {
        e.preventDefault();
        agregarProductoPorInputTraslado();
      }
    });
  }

  // Input en Modal Nuevo Producto
  const inpProdCod = document.getElementById("prodCodigo");
  if (inpProdCod) {
    inpProdCod.addEventListener("input", () => {
      dibujarPreviewBarcode(inpProdCod.value.trim());
    });
  }
}

async function procesarEscaneoPistola(codigo) {
  try {
    const res = await fetch(`/api/producto?codigo=${encodeURIComponent(codigo)}`);
    const data = await res.json();
    if (data.ok && data.producto) {
      emitirBeepPistola("exito");
      mostrarResultadoEscaneo(data.producto);
    } else {
      emitirBeepPistola("error");
      alert(`⚠️ Producto con código '${codigo}' no encontrado en el sistema.`);
    }
  } catch (err) {
    emitirBeepPistola("error");
    console.error("Error al escanear:", err);
  }
}

function mostrarResultadoEscaneo(p) {
  itemProductoParaEtiquetas = p;
  const resBox = document.getElementById("resultadoEscaneo");
  resBox.style.display = "block";

  document.getElementById("scanNombre").textContent = p.nombre;
  document.getElementById("scanCodigoBadge").textContent = p.codigo;
  document.getElementById("scanCategoria").textContent = `Categoría: ${p.categoria}`;
  document.getElementById("scanModelo").textContent = `Compatibilidad: ${p.modelo_compatibilidad || 'Universal'}`;
  const calBadge = (p.calidad === 'Original') ? '⭐ Original' : '⚡ Réplica';
  const elCal = document.getElementById("scanCalidad");
  if (elCal) elCal.textContent = calBadge;
  const elCosto = document.getElementById("scanCosto");
  if (elCosto) elCosto.textContent = `$${(p.costo_importacion || 0).toLocaleString()}`;
  document.getElementById("scanTotal").textContent = `${p.stock_total} u`;

  // Renderizar código de barras con JsBarcode
  try {
    JsBarcode("#scanBarcodeSvg", p.codigo, {
      format: "CODE128",
      width: 2,
      height: 45,
      displayValue: true,
      fontSize: 14,
      background: "#ffffff",
      lineColor: "#000000"
    });
  } catch (e) {
    console.error("Error al renderizar código de barras:", e);
  }

  // Ubicaciones
  const ubiBox = document.getElementById("scanUbicacionesBadges");
  ubiBox.innerHTML = "";
  for (const [ubi, cant] of Object.entries(p.stocks)) {
    const badge = document.createElement("div");
    badge.className = "metric-card";
    badge.style.padding = "10px 14px";
    badge.style.minWidth = "140px";
    badge.innerHTML = `
      <div style="font-size: 0.72rem; color: var(--text-muted);">${ubi}</div>
      <div style="font-size: 1.15rem; font-weight: 800; color: ${cant > 0 ? 'var(--neon-green)' : 'var(--text-muted)'};">${cant} u</div>
    `;
    ubiBox.appendChild(badge);
  }
}

function imprimirEtiquetasDesdeEscaneo() {
  if (itemProductoParaEtiquetas) {
    abrirModalEtiquetas(itemProductoParaEtiquetas.codigo);
  }
}

// --- 6.5 MÓDULO DE INGRESO DE MERCANCÍA (ENTRADAS DE STOCK) ---
function inicializarListenersIngreso() {
  const inpCodigo = document.getElementById("ingresoCodigo");
  if (!inpCodigo) return;

  // Al presionar Enter (pistola o teclado)
  inpCodigo.addEventListener("keydown", async (e) => {
    if (e.key === "Enter") {
      e.preventDefault();
      const cod = inpCodigo.value.trim();
      if (cod) {
        await buscarProductoParaIngreso(cod);
      }
    }
  });

  // Al escribir o cambiar código
  inpCodigo.addEventListener("input", () => {
    actualizarStickerEnVivo();
  });
}

function actualizarStickerEnVivo() {
  const cod = document.getElementById("ingresoCodigo")?.value.trim() || "JYM-1001";
  const nom = document.getElementById("ingresoNombre")?.value.trim() || "";
  const clave = document.getElementById("ingresoLetrasClave")?.value.trim().toUpperCase() || "";

  const elNom = document.getElementById("previewStickerNombre");
  if (elNom) {
    elNom.textContent = nom ? nom.toUpperCase() : "NOMBRE DEL ACCESORIO";
  }

  const elClave = document.getElementById("previewStickerClave");
  if (elClave) {
    if (clave) {
      elClave.textContent = clave;
      elClave.style.display = "inline-block";
    } else {
      elClave.style.display = "none";
    }
  }

  dibujarPreviewBarcodeIngreso(cod);
}

function imprimirStickersDeEstaEntrada() {
  const codigo = document.getElementById("ingresoCodigo").value.trim();
  const nombre = document.getElementById("ingresoNombre").value.trim();
  const cantidad = parseInt(document.getElementById("ingresoCantidad").value) || 1;

  if (!codigo) {
    alert("⚠️ Por favor ingresa o escanea un código de barras primero.");
    document.getElementById("ingresoCodigo").focus();
    return;
  }
  if (!nombre) {
    alert("⚠️ Por favor ingresa el nombre del accesorio antes de imprimir los stickers.");
    document.getElementById("ingresoNombre").focus();
    return;
  }

  abrirModalEtiquetas(codigo, cantidad);
}

async function buscarProductoParaIngreso(codigo) {
  actualizarStickerEnVivo();
  try {
    const res = await fetch(`/api/producto?codigo=${encodeURIComponent(codigo)}`);
    const data = await res.json();
    const hint = document.getElementById("hintIngresoCodigo");

    if (data.ok && data.producto) {
      const p = data.producto;
      emitirBeepPistola("exito");

      // Llenar campos existentes
      document.getElementById("ingresoNombre").value = p.nombre;
      if (p.categoria) document.getElementById("ingresoCategoria").value = p.categoria;
      document.getElementById("ingresoModelo").value = p.modelo_compatibilidad || "";
      document.getElementById("ingresoCalidad").value = p.calidad || "Original";
      document.getElementById("ingresoLetrasClave").value = p.letras_clave || "";
      document.getElementById("ingresoCosto").value = p.costo_importacion || 0;

      actualizarStickerEnVivo();
      calcularTotalIngreso();

      if (hint) {
        hint.textContent = `✅ Accesorio existente encontrado: "${p.nombre}". Rellena la cantidad y confirma entrada.`;
        hint.style.color = "var(--neon-green)";
      }

      // Foco inmediato al campo de cantidad para mayor velocidad en bodega
      setTimeout(() => {
        const inpCant = document.getElementById("ingresoCantidad");
        if (inpCant) {
          inpCant.focus();
          inpCant.select();
        }
      }, 50);
    } else {
      // Producto nuevo en el catálogo
      emitirBeepPistola("exito");
      actualizarStickerEnVivo();
      if (hint) {
        hint.textContent = `✨ Nuevo producto (${codigo}). Completa los datos para registrarlo en el catálogo y sumar stock.`;
        hint.style.color = "var(--accent-cyan)";
      }
      setTimeout(() => {
        const inpNom = document.getElementById("ingresoNombre");
        if (inpNom) inpNom.focus();
      }, 50);
    }
  } catch (e) {
    console.error("Error al buscar producto:", e);
  }
}

async function generarCodigoParaIngreso() {
  try {
    const res = await fetch("/api/siguiente-codigo");
    const data = await res.json();
    const codigo = data.codigo || "JYM-1001";
    document.getElementById("ingresoCodigo").value = codigo;
    actualizarStickerEnVivo();
    const hint = document.getElementById("hintIngresoCodigo");
    if (hint) {
      hint.textContent = `Código generado: ${codigo}. Ingresa los datos del producto.`;
      hint.style.color = "var(--neon-green)";
    }
    document.getElementById("ingresoNombre").focus();
  } catch (e) {
    document.getElementById("ingresoCodigo").value = "JYM-1001";
    actualizarStickerEnVivo();
  }
}

function dibujarPreviewBarcodeIngreso(codigo) {
  if (!codigo) return;
  try {
    JsBarcode("#previewBarcodeIngresoSvg", codigo, {
      format: "CODE128",
      width: 1.8,
      height: 42,
      displayValue: true,
      fontSize: 13,
      background: "#ffffff",
      lineColor: "#000000"
    });
  } catch (e) {}
}

function calcularTotalIngreso() {
  const cant = parseInt(document.getElementById("ingresoCantidad").value) || 0;
  const costo = parseInt(document.getElementById("ingresoCosto").value) || 0;
  const total = cant * costo;
  const preview = document.getElementById("previewTotalIngreso");
  if (preview) {
    preview.textContent = `$${total.toLocaleString()}`;
  }
  const btnTxt = document.getElementById("btnTxtCantStickers");
  if (btnTxt) {
    btnTxt.textContent = `${cant > 0 ? cant : 1}`;
  }
}

async function confirmarIngresoMercancia() {
  const codigo = document.getElementById("ingresoCodigo").value.trim();
  const nombre = document.getElementById("ingresoNombre").value.trim();
  const categoria = document.getElementById("ingresoCategoria").value;
  const modelo = document.getElementById("ingresoModelo").value.trim();
  const calidad = document.getElementById("ingresoCalidad").value;
  const ubicacion = document.getElementById("ingresoUbicacion").value;
  const cantidad = parseInt(document.getElementById("ingresoCantidad").value) || 0;
  const costo = parseInt(document.getElementById("ingresoCosto").value) || 0;
  const proveedor = document.getElementById("ingresoProveedor").value.trim();
  const factura = document.getElementById("ingresoFactura").value.trim();
  const notas = document.getElementById("ingresoNotas").value.trim();

  if (!codigo) {
    alert("⚠️ Por favor escanea o genera el código de barras del producto.");
    document.getElementById("ingresoCodigo").focus();
    return;
  }
  if (!nombre) {
    alert("⚠️ Por favor ingresa el nombre del accesorio / producto.");
    document.getElementById("ingresoNombre").focus();
    return;
  }
  if (cantidad <= 0) {
    alert("⚠️ La cantidad que ingresa debe ser mayor a 0 unidades.");
    document.getElementById("ingresoCantidad").focus();
    return;
  }

  if (costo <= 0) {
    const confCero = confirm("⚠️ El costo unitario está en $0.\n\n¿Estás seguro de que esta mercancía te costó $0?\n(Nota: Si pones $0, la factura del proveedor figurará automáticamente como PAGADA).");
    if (!confCero) {
      document.getElementById("ingresoCosto").focus();
      return;
    }
  }

  const clave = document.getElementById("ingresoLetrasClave")?.value.trim().toUpperCase() || "";

  const payload = {
    codigo,
    nombre,
    categoria,
    modelo_compatibilidad: modelo,
    calidad,
    letras_clave: clave,
    ubicacion,
    cantidad,
    costo,
    costo_unitario: costo,
    proveedor,
    numero_factura: factura,
    observaciones: notas,
    stock_minimo: 20
  };

  try {
    const res = await fetch("/api/entrada-mercancia", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    });
    const resp = await res.json();

    if (resp.ok) {
      emitirBeepPistola("exito");
      const r = resp.resultado;
      const deseaImprimir = confirm(
        `✅ ¡ENTRADA DE MERCANCÍA CONFIRMADA!\n\n` +
        `Accesorio: ${r.nombre} (${r.calidad})\n` +
        `Cantidad Ingresada: ${r.cantidad_ingresada} unidades\n` +
        `Bodega: ${r.ubicacion}\n` +
        `Stock Total en Bodega: ${r.stock_actual_ubicacion} unidades\n` +
        `Inversión Total: $${r.costo_total.toLocaleString()}\n\n` +
        `¿Deseas imprimir los ${r.cantidad_ingresada} stickers con código de barras ahora mismo?`
      );

      // Limpiar formulario para el siguiente disparo
      document.getElementById("ingresoCodigo").value = "";
      document.getElementById("ingresoNombre").value = "";
      document.getElementById("ingresoModelo").value = "";
      document.getElementById("ingresoLetrasClave").value = "";
      document.getElementById("ingresoCantidad").value = "50";
      document.getElementById("ingresoCosto").value = "0";
      document.getElementById("ingresoNotas").value = "";
      calcularTotalIngreso();
      actualizarStickerEnVivo();

      const hint = document.getElementById("hintIngresoCodigo");
      if (hint) {
        hint.textContent = "Dispara a la siguiente caja o ingresa otro accesorio.";
        hint.style.color = "var(--neon-green)";
      }

      // Recargar datos
      await cargarProductos();
      await cargarDashboard();
      await cargarHistorialEntradas();
      await cargarProveedoresChina();

      if (deseaImprimir) {
        abrirModalEtiquetas(r.codigo, r.cantidad_ingresada);
      } else {
        document.getElementById("ingresoCodigo").focus();
      }
    } else {
      emitirBeepPistola("error");
      alert("❌ Error: " + resp.error);
    }
  } catch (err) {
    emitirBeepPistola("error");
    alert("❌ Error de conexión: " + err.message);
  }
}

async function cargarHistorialEntradas() {
  try {
    const res = await fetch("/api/entradas-mercancia");
    const data = await res.json();
    if (data.ok) {
      const tbody = document.getElementById("tbodyHistorialEntradas");
      const badge = document.getElementById("badgeTotalEntradas");
      if (!tbody) return;

      tbody.innerHTML = "";
      if (badge) badge.textContent = `${data.entradas.length} Entradas`;

      if (data.entradas.length === 0) {
        tbody.innerHTML = `<tr><td colspan="11" style="text-align: center; color: var(--text-muted); padding: 25px;">No hay registros de entradas recientes.</td></tr>`;
        return;
      }

      data.entradas.forEach(e => {
        const tr = document.createElement("tr");
        tr.innerHTML = `
          <td style="font-size: 0.8rem; color: var(--text-secondary);">${e.fecha}</td>
          <td><span class="badge badge-code">${e.codigo}</span></td>
          <td style="font-weight: 700;">${e.nombre}</td>
          <td>
            ${e.calidad === 'Original' 
              ? '<span class="badge" style="background: rgba(0,255,102,0.15); color: var(--neon-green); border: 1px solid var(--neon-green);">⭐ Original</span>' 
              : '<span class="badge" style="background: rgba(255,190,11,0.15); color: var(--accent-gold); border: 1px solid var(--accent-gold);">⚡ Réplica</span>'}
          </td>
          <td style="font-weight: 800; color: var(--neon-green);">+${e.cantidad} u</td>
          <td style="font-weight: 600;">${e.ubicacion}</td>
          <td>${e.proveedor || '<span style="color:var(--text-muted)">-</span>'}</td>
          <td><span class="badge badge-code">${e.numero_factura || '-'}</span></td>
          <td>$${(e.costo_unitario || 0).toLocaleString()}</td>
          <td style="font-weight: 800; color: var(--accent-cyan);">$${(e.costo_total || 0).toLocaleString()}</td>
          <td style="text-align: center;">
            <button class="btn btn-secondary btn-sm" onclick="abrirModalEditarEntrada(${e.id})" title="Editar costo, cantidad o factura de esta entrada">
              ✏️ Editar
            </button>
          </td>
        `;
        tbody.appendChild(tr);
      });
    }
  } catch (err) {
    console.error("Error al cargar historial de entradas:", err);
  }
}

// ==========================================
// EDICIÓN Y GESTIÓN DE ENTRADAS DE MERCANCÍA
// ==========================================
let entradaEditandoData = null;

async function abrirModalEditarEntrada(entradaId) {
  try {
    const res = await fetch(`/api/entrada-mercancia/detalle?id=${entradaId}`);
    const data = await res.json();
    if (!data.ok || !data.entrada) {
      alert("No se pudo obtener el detalle de la entrada: " + (data.error || ""));
      return;
    }
    const e = data.entrada;
    entradaEditandoData = e;

    document.getElementById("editEntradaId").value = e.id;
    document.getElementById("editEntradaProductoTxt").textContent = `${e.nombre} (${e.calidad || 'Original'})`;
    document.getElementById("editEntradaCodigoTxt").textContent = e.codigo;
    document.getElementById("editEntradaBodegaTxt").textContent = e.ubicacion;

    document.getElementById("editEntradaCantidad").value = e.cantidad;
    document.getElementById("editEntradaCosto").value = e.costo_unitario;
    document.getElementById("editEntradaProveedor").value = e.proveedor || "";
    document.getElementById("editEntradaFactura").value = e.numero_factura || "";
    document.getElementById("editEntradaNotas").value = e.observaciones || "";

    recalcularTotalEdicionEntrada();
    abrirModal("modalEditarEntrada");
  } catch (err) {
    alert("Error de conexión al cargar la entrada: " + err.message);
  }
}

function recalcularTotalEdicionEntrada() {
  const cant = parseInt(document.getElementById("editEntradaCantidad").value) || 0;
  const costo = parseInt(document.getElementById("editEntradaCosto").value) || 0;
  const total = cant * costo;
  const span = document.getElementById("editEntradaTotalCalculado");
  if (span) {
    span.textContent = `$${total.toLocaleString()}`;
  }
}

async function guardarEdicionEntradaMercancia() {
  const id = parseInt(document.getElementById("editEntradaId").value);
  const cant = parseInt(document.getElementById("editEntradaCantidad").value) || 0;
  const costo = parseInt(document.getElementById("editEntradaCosto").value) || 0;
  const proveedor = document.getElementById("editEntradaProveedor").value.trim();
  const factura = document.getElementById("editEntradaFactura").value.trim();
  const notas = document.getElementById("editEntradaNotas").value.trim();

  if (cant <= 0) {
    alert("⚠️ La cantidad debe ser mayor a 0 unidades.");
    document.getElementById("editEntradaCantidad").focus();
    return;
  }

  try {
    const res = await fetch("/api/entrada-mercancia/editar", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        id,
        cantidad: cant,
        costo_unitario: costo,
        proveedor,
        numero_factura: factura,
        observaciones: notas
      })
    });
    const data = await res.json();
    if (data.ok) {
      emitirBeepPistola("exito");
      alert("✅ ¡Entrada de mercancía y factura actualizadas con éxito!");
      cerrarModal("modalEditarEntrada");
      await cargarHistorialEntradas();
      await cargarProveedoresChina();
      await cargarProductos();
      await cargarDashboard();
    } else {
      emitirBeepPistola("error");
      alert("❌ Error: " + data.error);
    }
  } catch (err) {
    emitirBeepPistola("error");
    alert("❌ Error de conexión: " + err.message);
  }
}

async function eliminarEntradaMercanciaClick() {
  const id = parseInt(document.getElementById("editEntradaId").value);
  if (!id) return;

  const confirmar = confirm(
    "⚠️ ¿Estás seguro de que deseas ELIMINAR esta entrada de mercancía?\n\n" +
    "• Se restarán las unidades ingresadas del stock de la bodega.\n" +
    "• Se actualizará o eliminará la factura del proveedor si no tiene abonos."
  );
  if (!confirmar) return;

  try {
    const res = await fetch("/api/entrada-mercancia/eliminar", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ id })
    });
    const data = await res.json();
    if (data.ok) {
      emitirBeepPistola("exito");
      alert("✅ Entrada eliminada y stock revertido con éxito.");
      cerrarModal("modalEditarEntrada");
      await cargarHistorialEntradas();
      await cargarProveedoresChina();
      await cargarProductos();
      await cargarDashboard();
    } else {
      emitirBeepPistola("error");
      alert("❌ Error: " + data.error);
    }
  } catch (err) {
    emitirBeepPistola("error");
    alert("❌ Error de conexión: " + err.message);
  }
}

// 7. MÓDULO DE REMISIONES & TRASLADOS
function poblarSelectProductosTraslado(lista) {
  const sel = document.getElementById("selectProductoTraslado");
  if (!sel) return;
  sel.innerHTML = '<option value="">-- Selecciona un accesorio --</option>';
  lista.forEach(p => {
    sel.innerHTML += `<option value="${p.codigo}">${p.codigo} — ${p.nombre} [${p.calidad || 'Original'}] (Costo: $${(p.costo_importacion || 0).toLocaleString()})</option>`;
  });
}

function agregarItemManualTraslado() {
  const sel = document.getElementById("selectProductoTraslado");
  const cantInp = document.getElementById("cantProductoTraslado");
  const codigo = sel.value;
  const cant = parseInt(cantInp.value) || 1;

  if (!codigo) {
    alert("Por favor selecciona un accesorio de la lista.");
    return;
  }
  agregarItemARemision(codigo, cant);
}

function agregarProductoPorInputTraslado() {
  const inp = document.getElementById("trasladoInputPistola");
  const codigo = inp.value.trim();
  if (!codigo) return;

  agregarItemARemision(codigo, 1);
  inp.value = "";
  inp.focus();
}

function agregarItemARemision(codigo, cantidadAAgregar = 1) {
  const p = productosCache.find(item => item.codigo.toUpperCase() === codigo.toUpperCase());
  if (!p) {
    emitirBeepPistola("error");
    alert(`⚠️ Código '${codigo}' no encontrado en el catálogo.`);
    return;
  }

  emitirBeepPistola("exito");

  const existente = itemsRemisionActual.find(it => it.producto_id === p.id);
  if (existente) {
    existente.cantidad += cantidadAAgregar;
  } else {
    itemsRemisionActual.push({
      producto_id: p.id,
      codigo: p.codigo,
      nombre: `${p.nombre} [${p.calidad || 'Original'}]`,
      cantidad: cantidadAAgregar,
      precio_unitario: p.costo_importacion || 0
    });
  }

  renderizarItemsRemision();
}

function renderizarItemsRemision() {
  const tbody = document.getElementById("tbodyItemsTraslado");
  const totalPrev = document.getElementById("totalesRemisionPreview");
  tbody.innerHTML = "";

  if (itemsRemisionActual.length === 0) {
    tbody.innerHTML = `<tr><td colspan="6" style="text-align: center; color: var(--text-muted); padding: 24px;">Aún no has agregado productos. Dispara con la pistola o selecciona arriba.</td></tr>`;
    totalPrev.textContent = "0 artículos • $0";
    return;
  }

  let totalArts = 0;
  let totalDinero = 0;

  itemsRemisionActual.forEach((it, idx) => {
    const subtot = it.cantidad * it.precio_unitario;
    totalArts += it.cantidad;
    totalDinero += subtot;

    const tr = document.createElement("tr");
    tr.innerHTML = `
      <td><span class="badge badge-code">${it.codigo}</span></td>
      <td style="font-weight: 600;">${it.nombre}</td>
      <td>
        <input type="number" min="1" value="${it.cantidad}" class="form-control" style="width: 80px; padding: 4px 8px;"
               onchange="actualizarCantidadItemRemision(${idx}, this.value)">
      </td>
      <td>$${it.precio_unitario.toLocaleString()}</td>
      <td style="font-weight: 700; color: var(--neon-green);">$${subtot.toLocaleString()}</td>
      <td>
        <button class="btn btn-secondary btn-sm" onclick="quitarItemRemision(${idx})" style="color: var(--accent-red);">✕</button>
      </td>
    `;
    tbody.appendChild(tr);
  });

  totalPrev.textContent = `${totalArts} artículos • $${totalDinero.toLocaleString()}`;
}

function actualizarCantidadItemRemision(idx, val) {
  const c = parseInt(val) || 1;
  itemsRemisionActual[idx].cantidad = Math.max(1, c);
  renderizarItemsRemision();
}

function quitarItemRemision(idx) {
  itemsRemisionActual.splice(idx, 1);
  renderizarItemsRemision();
}

// 8. PAD DE FIRMA DIGITAL (HTML5 Canvas táctil)
function inicializarPadFirma() {
  firmaCanvas = document.getElementById("firmaCanvas");
  if (!firmaCanvas) return;
  firmaCtx = firmaCanvas.getContext("2d");

  firmaCtx.strokeStyle = "#000000";
  firmaCtx.lineWidth = 2.5;
  firmaCtx.lineCap = "round";
  firmaCtx.lineJoin = "round";

  // Eventos ratón
  firmaCanvas.addEventListener("mousedown", (e) => {
    dibujandoFirma = true;
    const pos = getPosCanvas(e);
    firmaCtx.beginPath();
    firmaCtx.moveTo(pos.x, pos.y);
  });

  firmaCanvas.addEventListener("mousemove", (e) => {
    if (!dibujandoFirma) return;
    const pos = getPosCanvas(e);
    firmaCtx.lineTo(pos.x, pos.y);
    firmaCtx.stroke();
  });

  window.addEventListener("mouseup", () => {
    dibujandoFirma = false;
  });

  // Eventos táctiles para Tablet y Celular
  firmaCanvas.addEventListener("touchstart", (e) => {
    e.preventDefault();
    dibujandoFirma = true;
    const touch = e.touches[0];
    const pos = getPosCanvas(touch);
    firmaCtx.beginPath();
    firmaCtx.moveTo(pos.x, pos.y);
  }, { passive: false });

  firmaCanvas.addEventListener("touchmove", (e) => {
    e.preventDefault();
    if (!dibujandoFirma) return;
    const touch = e.touches[0];
    const pos = getPosCanvas(touch);
    firmaCtx.lineTo(pos.x, pos.y);
    firmaCtx.stroke();
  }, { passive: false });

  firmaCanvas.addEventListener("touchend", () => {
    dibujandoFirma = false;
  });
}

function getPosCanvas(evt) {
  const rect = firmaCanvas.getBoundingClientRect();
  const scaleX = firmaCanvas.width / rect.width;
  const scaleY = firmaCanvas.height / rect.height;
  return {
    x: (evt.clientX - rect.left) * scaleX,
    y: (evt.clientY - rect.top) * scaleY
  };
}

function limpiarFirma() {
  if (firmaCtx && firmaCanvas) {
    firmaCtx.clearRect(0, 0, firmaCanvas.width, firmaCanvas.height);
  }
}

function obtenerFirmaBase64() {
  if (!firmaCanvas) return "";
  return firmaCanvas.toDataURL("image/png");
}

async function actualizarConsecutivoRemisionPreview() {
  try {
    const res = await fetch("/api/remisiones?limite=1");
    const data = await res.json();
    const badge = document.getElementById("remisionConsecutivoProximo");
    if (badge) {
      if (data.ok && data.remisiones && data.remisiones.length > 0) {
        const ult = data.remisiones[0].numero_remision;
        const num = parseInt(ult.split("-").pop()) + 1;
        badge.textContent = `Siguiente: #REM-${new Date().getFullYear()}-${String(num).padStart(4, "0")}`;
      } else {
        badge.textContent = `Siguiente: #REM-${new Date().getFullYear()}-0001`;
      }
    }
  } catch (e) {}
}

async function confirmarYGuardarRemision() {
  if (itemsRemisionActual.length === 0) {
    alert("⚠️ Agrega al menos un accesorio a la remisión antes de guardar.");
    return;
  }

  const origen = document.getElementById("trasladoOrigen").value;
  const destino = document.getElementById("trasladoDestino").value;
  if (origen === destino) {
    alert("⚠️ El origen y el destino no pueden ser la misma bodega/local.");
    return;
  }

  const responsable = document.getElementById("trasladoResponsable").value.trim() || "Hugo";
  const recibeNombre = document.getElementById("recibeNombre").value.trim();
  const recibeCedula = document.getElementById("recibeCedula").value.trim();
  const notas = document.getElementById("trasladoNotas").value.trim();
  const firma = obtenerFirmaBase64();

  if (!recibeNombre) {
    if (!confirm("No has escrito el nombre de quien recibe. ¿Deseas continuar de todas formas?")) {
      return;
    }
  }

  const payload = {
    origen,
    destino,
    responsable_despacho: responsable,
    recibe_nombre: recibeNombre,
    recibe_cedula: recibeCedula,
    firma_digital: firma,
    observaciones: notas,
    items: itemsRemisionActual
  };

  try {
    const res = await fetch("/api/traslado", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    });
    const resp = await res.json();

    if (resp.ok) {
      alert(`✅ ¡REMISIÓN GENERADA CON ÉXITO!\nNúmero: ${resp.resultado.numero_remision}\nTotal: $${resp.resultado.total_valor.toLocaleString()}`);
      
      // Limpiar formulario y canvas
      itemsRemisionActual = [];
      renderizarItemsRemision();
      limpiarFirma();
      document.getElementById("recibeNombre").value = "";
      document.getElementById("recibeCedula").value = "";
      document.getElementById("trasladoNotas").value = "";

      // Recargar datos
      await cargarProductos();
      await cargarHistorialRemisiones();
      await cargarCuentasLocales();
      actualizarConsecutivoRemisionPreview();

      // Abrir comprobante para imprimir
      verRemisionOficial(resp.resultado.id);
    } else {
      alert(`❌ Error al generar remisión: ${resp.error}`);
    }
  } catch (err) {
    alert(`❌ Error de conexión: ${err.message}`);
  }
}

// 9. HISTORIAL DE REMISIONES & COMPROBANTE OFICIAL
async function cargarHistorialRemisiones() {
  try {
    const res = await fetch("/api/remisiones");
    const data = await res.json();
    if (data.ok) {
      const tbody = document.getElementById("tbodyHistorialRemisiones");
      const badge = document.getElementById("totalRemisionesBadge");
      tbody.innerHTML = "";
      badge.textContent = `${data.remisiones.length} Remisiones`;

      if (data.remisiones.length === 0) {
        tbody.innerHTML = `<tr><td colspan="9" style="text-align: center; color: var(--text-muted); padding: 25px;">No se han emitido remisiones aún.</td></tr>`;
        return;
      }

      data.remisiones.forEach(r => {
        const tr = document.createElement("tr");
        tr.innerHTML = `
          <td><span class="badge badge-code">${r.numero_remision}</span></td>
          <td style="font-size: 0.8rem; color: var(--text-secondary);">${r.fecha}</td>
          <td style="font-weight: 600;">${r.origen}</td>
          <td style="font-weight: 700; color: var(--accent-cyan);">${r.destino}</td>
          <td><span class="badge badge-stock">${r.total_articulos} u</span></td>
          <td style="font-weight: 800; color: var(--neon-green);">$${r.total_valor.toLocaleString()}</td>
          <td>${r.recibe_nombre || 'Sin registrar'}<br><small style="color:var(--text-muted)">CC: ${r.recibe_cedula || '-'}</small></td>
          <td>
            ${r.firma_digital ? `<img src="${r.firma_digital}" style="height: 30px; background: #fff; padding: 2px; border-radius: 4px;">` : '<span style="color:var(--text-muted)">-</span>'}
          </td>
          <td>
            <button class="btn btn-primary btn-sm" onclick="verRemisionOficial(${r.id})">🖨️ Ver Remisión</button>
          </td>
        `;
        tbody.appendChild(tr);
      });
    }
  } catch (err) {
    console.error("Error cargando historial de remisiones:", err);
  }
}

async function verRemisionOficial(remId) {
  try {
    const res = await fetch(`/api/remision?id=${remId}`);
    const data = await res.json();
    if (!data.ok || !data.remision) {
      alert("No se pudo cargar la remisión.");
      return;
    }

    const r = data.remision;
    const box = document.getElementById("comprobanteRemisionPrint");

    let filasItemsHtml = "";
    r.items.forEach((it, i) => {
      filasItemsHtml += `
        <tr>
          <td style="text-align: center;">${i + 1}</td>
          <td style="font-family: monospace; font-weight: bold;">${it.codigo}</td>
          <td>${it.nombre}</td>
          <td style="text-align: center; font-weight: bold;">${it.cantidad}</td>
          <td style="text-align: right;">$${it.precio_unitario.toLocaleString()}</td>
          <td style="text-align: right; font-weight: bold;">$${it.subtotal.toLocaleString()}</td>
        </tr>
      `;
    });

    box.innerHTML = `
      <header>
        <div class="rem-brand">
          <h2>JYM STORE — ACCESORIOS & TECNOLOGÍA</h2>
          <div style="font-size: 11px; color: #555;">REMISIÓN OFICIAL DE DESPACHO Y TRASLADO</div>
        </div>
        <div class="rem-meta">
          <div style="font-size: 16px; font-weight: 900; color: #000;">${r.numero_remision}</div>
          <div>Fecha: ${r.fecha}</div>
          <div>Estado: <strong>${r.estado}</strong></div>
        </div>
      </header>

      <div style="display: flex; justify-content: space-between; margin-bottom: 12px; font-size: 12px;">
        <div><strong>Bodega de Origen:</strong> ${r.origen}<br><strong>Despachado por:</strong> ${r.responsable_despacho}</div>
        <div><strong>Punto Destino:</strong> ${r.destino}<br><strong>Observaciones:</strong> ${r.observaciones || 'Ninguna'}</div>
      </div>

      <table class="rem-table">
        <thead>
          <tr>
            <th style="width: 30px;">#</th>
            <th style="width: 100px;">Código</th>
            <th>Descripción del Accesorio</th>
            <th style="width: 60px;">Cant.</th>
            <th style="width: 100px;">Valor Unit.</th>
            <th style="width: 110px;">Subtotal</th>
          </tr>
        </thead>
        <tbody>
          ${filasItemsHtml}
        </tbody>
        <tfoot>
          <tr>
            <td colspan="3" style="text-align: right; font-weight: bold; background: #f1f5f9;">TOTALES:</td>
            <td style="text-align: center; font-weight: bold; background: #f1f5f9;">${r.total_articulos} u</td>
            <td style="background: #f1f5f9;"></td>
            <td style="text-align: right; font-weight: 900; font-size: 14px; background: #f1f5f9;">$${r.total_valor.toLocaleString()}</td>
          </tr>
        </tfoot>
      </table>

      <div style="font-size: 10px; color: #666; margin-top: 10px;">
        * La firma del presente documento confirma la recepción física y a satisfacción del 100% de los artículos relacionados.
      </div>

      <div class="rem-firmas">
        <div class="rem-firma-col">
          <div style="height: 50px;"></div>
          <strong>ENTREGADO POR</strong><br>
          ${r.responsable_despacho}
        </div>
        <div class="rem-firma-col">
          ${r.firma_digital ? `<img src="${r.firma_digital}" class="rem-firma-img">` : '<div style="height: 50px;"></div>'}
          <strong>RECIBIDO CONFORME</strong><br>
          ${r.recibe_nombre || 'Encargado del Local'}<br>
          CC: ${r.recibe_cedula || '_______________'}
        </div>
      </div>
    `;

    abrirModal("modalVerRemision");
  } catch (err) {
    alert("Error al abrir comprobante: " + err.message);
  }
}

// 10. CUENTAS DE LOCALES & ABONOS
async function cargarCuentasLocales() {
  try {
    const res = await fetch("/api/cuentas-locales");
    const data = await res.json();
    if (data.ok) {
      const cont = document.getElementById("contenedorCuentasLocales");
      cont.innerHTML = "";

      data.cuentas.forEach(cu => {
        const alDia = (cu.saldo_deuda === 0);
        const card = document.createElement("div");
        card.className = "local-card";

        let abonosHtml = "";
        if (cu.ultimos_abonos && cu.ultimos_abonos.length > 0) {
          abonosHtml = cu.ultimos_abonos.map(ab => `
            <div style="display: flex; justify-content: space-between; font-size: 0.78rem; border-bottom: 1px dashed rgba(255,255,255,0.08); padding: 4px 0;">
              <span style="color: var(--text-muted);">${ab.fecha.split(" ")[0]} • ${ab.metodo}</span>
              <span style="color: var(--neon-green); font-weight: 700;">+$${ab.monto.toLocaleString()}</span>
            </div>
          `).join("");
        } else {
          abonosHtml = `<div style="font-size: 0.75rem; color: var(--text-muted); padding: 4px 0;">Sin abonos registrados aún.</div>`;
        }

        card.innerHTML = `
          <div class="local-card-header">
            <div class="local-name">🏪 ${cu.local}</div>
            <span class="badge ${alDia ? 'badge-code' : 'badge-alert'}">${alDia ? 'AL DÍA' : 'SALDO PENDIENTE'}</span>
          </div>

          <div style="font-size: 0.8rem; color: var(--text-secondary); margin-bottom: 4px;">DEUDA POR REMISIONES:</div>
          <div class="local-balance ${alDia ? 'al-dia' : ''}">$${cu.saldo_deuda.toLocaleString()}</div>

          <div style="display: flex; justify-content: space-between; font-size: 0.82rem; margin-bottom: 14px;">
            <span style="color: var(--text-muted);">Total Despachado: $${cu.total_despachado.toLocaleString()}</span>
            <span style="color: var(--neon-green);">Abonado: $${cu.total_abonado.toLocaleString()}</span>
          </div>

          <div style="background: rgba(0,0,0,0.3); border-radius: 6px; padding: 10px; margin-bottom: 16px;">
            <div style="font-size: 0.72rem; color: var(--text-muted); font-weight: 700; margin-bottom: 6px;">ÚLTIMOS ABONOS:</div>
            ${abonosHtml}
          </div>

          <div style="display: flex; gap: 8px;">
            <button class="btn btn-primary" style="flex: 1;" onclick="abrirModalAbono('${cu.local}', ${cu.saldo_deuda})">💵 Registrar Abono</button>
            ${!alDia ? `<button class="btn btn-secondary" onclick="pagarTodoLocal('${cu.local}', ${cu.saldo_deuda})">⚡ Pagar Todo</button>` : ''}
          </div>
        `;
        cont.appendChild(card);
      });
    }
  } catch (err) {
    console.error("Error cargando cuentas de locales:", err);
  }
}

function abrirModalAbono(local, saldo) {
  document.getElementById("abonoLocalNombre").value = local;
  document.getElementById("modalAbonoTitulo").textContent = `💵 Registrar Abono — ${local}`;
  document.getElementById("abonoSaldoActual").textContent = `$${saldo.toLocaleString()}`;
  document.getElementById("abonoMonto").value = "";
  document.getElementById("abonoComprobante").value = "";
  document.getElementById("abonoNota").value = "";
  abrirModal("modalAbono");
}

function pagarTodoLocal(local, saldo) {
  if (confirm(`¿Confirmas que '${local}' está cancelando el 100% de su saldo ($${saldo.toLocaleString()})?`)) {
    document.getElementById("abonoLocalNombre").value = local;
    document.getElementById("abonoSaldoActual").textContent = `$${saldo.toLocaleString()}`;
    document.getElementById("abonoMonto").value = saldo;
    document.getElementById("abonoComprobante").value = "PAGO TOTAL";
    document.getElementById("abonoNota").value = "Liquidación total de deuda";
    abrirModal("modalAbono");
  }
}

async function guardarAbono() {
  const local = document.getElementById("abonoLocalNombre").value;
  const monto = parseInt(document.getElementById("abonoMonto").value) || 0;
  const metodo = document.getElementById("abonoMetodo").value;
  const comp = document.getElementById("abonoComprobante").value.trim();
  const nota = document.getElementById("abonoNota").value.trim();

  if (monto <= 0) {
    alert("⚠️ Por favor ingresa un monto mayor a $0.");
    return;
  }

  try {
    const res = await fetch("/api/abono-local", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ local, monto, metodo, comprobante: comp, nota })
    });
    const data = await res.json();
    if (data.ok) {
      alert(`✅ Abono de $${monto.toLocaleString()} para ${local} registrado con éxito.`);
      cerrarModal("modalAbono");
      await cargarCuentasLocales();
      await cargarDashboard();
    } else {
      alert("Error: " + data.error);
    }
  } catch (err) {
    alert("Error de conexión: " + err.message);
  }
}

// 11. PROVEEDORES & FACTURAS DE MERCANCÍA
async function cargarProveedoresChina() {
  try {
    const res = await fetch("/api/proveedores");
    const data = await res.json();
    if (data.ok) {
      const tbody = document.getElementById("tbodyProveedoresChina");
      tbody.innerHTML = "";

      let granTotal = 0;
      let granAbonado = 0;
      let granSaldo = 0;

      if (data.proveedores.length === 0) {
        tbody.innerHTML = `<tr><td colspan="9" style="text-align: center; color: var(--text-muted); padding: 30px;">📦 No hay facturas de proveedores registradas. Se generan automáticamente al realizar un Ingreso de Mercancía.</td></tr>`;
        document.getElementById("provResumenTotal") && (document.getElementById("provResumenTotal").textContent = "$0");
        document.getElementById("provResumenAbonado") && (document.getElementById("provResumenAbonado").textContent = "$0");
        document.getElementById("provResumenSaldo") && (document.getElementById("provResumenSaldo").textContent = "$0");
        return;
      }

      const hoy = new Date();

      data.proveedores.forEach(p => {
        const saldo = Math.max(0, p.total_cop - p.abonado_cop);
        granTotal += p.total_cop;
        granAbonado += p.abonado_cop;
        granSaldo += saldo;

        const vtoDate = new Date(p.fecha_vencimiento);
        const diffDias = Math.ceil((vtoDate - hoy) / (1000 * 60 * 60 * 24));

        let semaforoBadge = "";
        if (p.estado === 'PAGADO' || saldo === 0) {
          semaforoBadge = `<span class="badge" style="background: rgba(16,185,129,0.15); color: var(--neon-green); border: 1px solid var(--neon-green);">✅ PAGADA</span>`;
        } else if (diffDias < 0) {
          semaforoBadge = `<span class="badge badge-alert">🔴 VENCIDO (${Math.abs(diffDias)} días)</span>`;
        } else if (diffDias <= 7) {
          semaforoBadge = `<span class="badge" style="background: rgba(255,190,11,0.15); color: var(--accent-gold); border: 1px solid var(--accent-gold);">🟡 VENCE EN ${diffDias} DÍAS</span>`;
        } else {
          semaforoBadge = `<span class="badge badge-code">🟢 AL DÍA (${diffDias} días)</span>`;
        }

        const tr = document.createElement("tr");
        tr.innerHTML = `
          <td style="font-weight: 800; color: var(--text-heading); font-size: 0.95rem;">${p.proveedor}</td>
          <td><span class="badge badge-code" style="font-weight: 800; font-size: 0.85rem;">${p.numero_factura}</span></td>
          <td style="font-size: 0.82rem; color: var(--text-secondary);">${p.fecha_compra}</td>
          <td style="font-size: 0.82rem; font-weight: 700; color: var(--text-heading);">${p.fecha_vencimiento}</td>
          <td style="font-weight: 800; color: var(--text-heading); font-size: 0.95rem;">$${p.total_cop.toLocaleString()}</td>
          <td style="color: var(--neon-green); font-weight: 700;">$${p.abonado_cop.toLocaleString()}</td>
          <td style="font-weight: 900; color: ${saldo > 0 ? 'var(--accent-red)' : 'var(--neon-green)'}; font-size: 1rem;">$${saldo.toLocaleString()}</td>
          <td>${semaforoBadge}</td>
          <td>
            <div style="display: flex; gap: 6px; align-items: center;">
              <button class="btn btn-secondary btn-sm" onclick="verArticulosFactura(${p.id}, '${p.proveedor.replace(/'/g, "\\'")}', '${p.numero_factura.replace(/'/g, "\\'")}')" title="Ver lista de accesorios que llegaron en esta factura">
                🔍 Artículos
              </button>
              ${saldo > 0 ? `
              <button class="btn btn-primary btn-sm" onclick="abrirModalAbonoProveedor(${p.id}, '${p.proveedor.replace(/'/g, "\\'")}', '${p.numero_factura.replace(/'/g, "\\'")}', ${saldo})" title="Registrar pago o abono">
                💵 Abonar
              </button>` : ''}
            </div>
          </td>
        `;
        tbody.appendChild(tr);
      });

      // Actualizar tarjetas de resumen
      if (document.getElementById("provResumenTotal")) {
        document.getElementById("provResumenTotal").textContent = `$${granTotal.toLocaleString()}`;
      }
      if (document.getElementById("provResumenAbonado")) {
        document.getElementById("provResumenAbonado").textContent = `$${granAbonado.toLocaleString()}`;
      }
      if (document.getElementById("provResumenSaldo")) {
        document.getElementById("provResumenSaldo").textContent = `$${granSaldo.toLocaleString()}`;
      }
    }
  } catch (err) {
    console.error("Error cargando proveedores:", err);
  }
}

// Visualizar los artículos correspondientes a una factura
async function verArticulosFactura(facturaId, proveedor, numeroFactura) {
  try {
    const res = await fetch(`/api/proveedor/articulos?factura_id=${facturaId}&proveedor=${encodeURIComponent(proveedor)}&factura=${encodeURIComponent(numeroFactura)}`);
    const data = await res.json();
    if (data.ok) {
      document.getElementById("modalArticulosProveedorTxt").textContent = `Proveedor: ${proveedor}`;
      document.getElementById("modalArticulosFacturaTxt").textContent = `FACTURA: ${numeroFactura}`;

      const tbody = document.getElementById("tbodyArticulosFactura");
      tbody.innerHTML = "";

      let totalUnds = 0;
      let totalValor = 0;
      let fechaUltima = "-";

      data.articulos.forEach(a => {
        totalUnds += a.cantidad;
        totalValor += a.costo_total;
        if (a.fecha) fechaUltima = a.fecha;

        const tr = document.createElement("tr");
        tr.innerHTML = `
          <td><span class="badge badge-code">${a.codigo}</span></td>
          <td style="font-weight: 700; color: var(--text-heading);">${a.nombre}</td>
          <td><span class="badge" style="background: rgba(14,165,233,0.15); color: var(--accent-cyan); font-weight: 700;">${a.calidad || 'Original'}</span></td>
          <td>${a.letras_clave ? `<span class="badge" style="font-family: monospace; font-weight: 900; background: var(--bg-card); color: var(--text-heading); border: 1px solid var(--border-color);">${a.letras_clave}</span>` : '-'}</td>
          <td style="font-weight: 800; text-align: center;">${a.cantidad}</td>
          <td>$${a.costo_unitario.toLocaleString()}</td>
          <td style="font-weight: 800; color: var(--neon-green);">$${a.costo_total.toLocaleString()}</td>
        `;
        tbody.appendChild(tr);
      });

      document.getElementById("modalArticulosFechaTxt").textContent = `Fecha de Entrada: ${fechaUltima}`;
      document.getElementById("modalArticulosTotalUnidades").textContent = `Total Artículos: ${totalUnds} unidades`;
      document.getElementById("modalArticulosTotalCOP").textContent = `Total Factura: $${totalValor.toLocaleString()}`;

      abrirModal("modalArticulosFacturaProveedor");
    } else {
      alert("Error al cargar los artículos: " + data.error);
    }
  } catch (err) {
    alert("Error de conexión al cargar artículos: " + err.message);
  }
}

// Modal para abonar a una factura de proveedor
function abrirModalAbonoProveedor(facturaId, proveedor, numeroFactura, saldo) {
  document.getElementById("abonoProvFacturaId").value = facturaId;
  document.getElementById("abonoProvNombreTxt").textContent = `Proveedor: ${proveedor}`;
  document.getElementById("abonoProvFacturaNumTxt").textContent = `Factura: ${numeroFactura}`;
  document.getElementById("abonoProvSaldoTxt").textContent = `$${saldo.toLocaleString()}`;
  document.getElementById("abonoProvMonto").value = "";
  document.getElementById("abonoProvComprobante").value = "";
  document.getElementById("abonoProvNota").value = "";

  abrirModal("modalAbonoProveedor");
  setTimeout(() => {
    const inp = document.getElementById("abonoProvMonto");
    if (inp) {
      inp.focus();
    }
  }, 100);
}

// Guardar abono realizado al proveedor
async function guardarAbonoProveedor() {
  const facturaId = parseInt(document.getElementById("abonoProvFacturaId").value);
  const monto = parseInt(document.getElementById("abonoProvMonto").value) || 0;
  const metodo = document.getElementById("abonoProvMetodo").value;
  const comprobante = document.getElementById("abonoProvComprobante").value.trim();
  const nota = document.getElementById("abonoProvNota").value.trim();

  if (monto <= 0) {
    alert("⚠️ El monto a abonar debe ser mayor a $0.");
    document.getElementById("abonoProvMonto").focus();
    return;
  }

  try {
    const res = await fetch("/api/abono-proveedor", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        factura_id: facturaId,
        monto,
        metodo,
        comprobante,
        nota
      })
    });
    const data = await res.json();
    if (data.ok) {
      emitirBeepPistola("exito");
      alert(`✅ ¡Abono registrado con éxito!\nSaldo restante: $${data.resultado.saldo_restante.toLocaleString()}`);
      cerrarModal("modalAbonoProveedor");
      await cargarProveedoresChina();
      await cargarDashboard();
    } else {
      emitirBeepPistola("error");
      alert("❌ Error: " + data.error);
    }
  } catch (err) {
    emitirBeepPistola("error");
    alert("❌ Error de conexión: " + err.message);
  }
}

// 12. DASHBOARD DEL DUEÑO
async function cargarDashboard() {
  try {
    const res = await fetch("/api/dashboard");
    const data = await res.json();
    if (data.ok) {
      const d = data.dashboard;
      document.getElementById("dashTotalCosto").textContent = `$${d.valor_total_costo.toLocaleString()}`;
      document.getElementById("dashTotalMayor").textContent = `$${d.valor_total_mayorista.toLocaleString()}`;
      document.getElementById("dashDeudaLocales").textContent = `$${d.deuda_locales.toLocaleString()}`;
      document.getElementById("dashDeudaChina").textContent = `$${d.deuda_china.toLocaleString()}`;

      // Tabla de Ubicaciones
      const tbodyUbi = document.getElementById("tbodyDashboardUbicaciones");
      tbodyUbi.innerHTML = "";
      d.ubicaciones.forEach(u => {
        const tr = document.createElement("tr");
        tr.innerHTML = `
          <td style="font-weight: 700;">${u.ubicacion}</td>
          <td><span class="badge badge-stock">${(u.total_unidades || 0)} u</span></td>
          <td>$${(u.valor_costo || 0).toLocaleString()}</td>
          <td style="font-weight: 700; color: var(--neon-green);">$${(u.valor_mayorista || 0).toLocaleString()}</td>
        `;
        tbodyUbi.appendChild(tr);
      });

      // Alertas de Stock Bajo
      const tbodyAlt = document.getElementById("tbodyAlertasStock");
      tbodyAlt.innerHTML = "";
      if (d.alertas_stock.length === 0) {
        tbodyAlt.innerHTML = `<tr><td colspan="4" style="text-align: center; color: var(--neon-green); padding: 15px;">✅ Todos los productos tienen buen nivel de stock.</td></tr>`;
      } else {
        d.alertas_stock.forEach(a => {
          const tr = document.createElement("tr");
          tr.innerHTML = `
            <td><span class="badge badge-code">${a.codigo}</span></td>
            <td>${a.nombre}</td>
            <td style="color: var(--text-muted);">${a.stock_minimo} u</td>
            <td><span class="badge badge-alert">${a.stock_actual} u (PEDIR A PROVEEDOR)</span></td>
          `;
          tbodyAlt.appendChild(tr);
        });
      }
    }
  } catch (err) {
    console.error("Error cargando dashboard:", err);
  }
}

// 13. MODAL NUEVO / EDITAR PRODUCTO & CÓDIGO DE BARRAS
let productoEditandoId = null;

async function abrirModalProducto() {
  productoEditandoId = null;
  document.getElementById("modalProductoTitulo").textContent = "✨ Registrar Nuevo Accesorio";
  document.getElementById("prodNombre").value = "";
  document.getElementById("prodModelo").value = "";
  document.getElementById("prodCalidad").value = "Original";
  document.getElementById("prodCosto").value = "0";
  document.getElementById("prodMinimo").value = "20";
  const clv = document.getElementById("prodLetrasClave");
  if (clv) clv.value = "";

  const btnDel = document.getElementById("btnEliminarProductoModal");
  if (btnDel) btnDel.style.display = "none";

  await generarNuevoCodigoAutomatico();
  abrirModal("modalProducto");
}

async function generarNuevoCodigoAutomatico() {
  try {
    const res = await fetch("/api/siguiente-codigo");
    const data = await res.json();
    const codigo = data.codigo || "JYM-1001";
    document.getElementById("prodCodigo").value = codigo;
    dibujarPreviewBarcode(codigo);
  } catch (e) {
    document.getElementById("prodCodigo").value = "JYM-1001";
    dibujarPreviewBarcode("JYM-1001");
  }
}

function dibujarPreviewBarcode(codigo) {
  if (!codigo) return;
  try {
    JsBarcode("#previewBarcodeSvg", codigo, {
      format: "CODE128",
      width: 2,
      height: 40,
      displayValue: true,
      fontSize: 13,
      background: "#ffffff",
      lineColor: "#000000"
    });
  } catch (e) {
    // Código en construcción
  }
}

function editarProducto(codigo) {
  const p = productosCache.find(it => it.codigo === codigo);
  if (!p) return;

  productoEditandoId = p.id;
  document.getElementById("modalProductoTitulo").textContent = "✏️ Editar Accesorio";
  document.getElementById("prodCodigo").value = p.codigo;
  document.getElementById("prodNombre").value = p.nombre;
  document.getElementById("prodCategoria").value = p.categoria;
  document.getElementById("prodModelo").value = p.modelo_compatibilidad || "";
  document.getElementById("prodCalidad").value = p.calidad || "Original";
  document.getElementById("prodCosto").value = p.costo_importacion || 0;
  const elClv = document.getElementById("prodLetrasClave");
  if (elClv) elClv.value = p.letras_clave || "";
  document.getElementById("prodMinimo").value = p.stock_minimo || 20;

  const btnDel = document.getElementById("btnEliminarProductoModal");
  if (btnDel) btnDel.style.display = "inline-block";

  dibujarPreviewBarcode(p.codigo);
  abrirModal("modalProducto");
}

async function eliminarProducto(codigo, nombre) {
  const nombreTexto = nombre ? `"${nombre}" (${codigo})` : `con código ${codigo}`;
  const confirmacion = confirm(`⚠️ ¿Estás seguro de que deseas ELIMINAR el producto ${nombreTexto} de la bodega?\n\nEsta acción borrará sus existencias del inventario y no se puede deshacer.`);
  if (!confirmacion) return;

  try {
    const res = await fetch("/api/producto/eliminar", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ codigo })
    });
    const data = await res.json();
    if (data.ok) {
      emitirBeepPistola("exito");
      alert(`✅ ${data.mensaje}`);
      await cargarProductos();
      await cargarDashboard();
      await cargarHistorialEntradas();
    } else {
      emitirBeepPistola("error");
      alert(`❌ Error al eliminar: ${data.error}`);
    }
  } catch (err) {
    emitirBeepPistola("error");
    alert("❌ Error de conexión al eliminar: " + err.message);
  }
}

async function eliminarProductoDesdeModal() {
  const codigo = document.getElementById("prodCodigo").value.trim();
  const nombre = document.getElementById("prodNombre").value.trim();
  if (!codigo) return;
  cerrarModal("modalProducto");
  await eliminarProducto(codigo, nombre);
}

async function guardarProducto() {
  const codigo = document.getElementById("prodCodigo").value.trim();
  const nombre = document.getElementById("prodNombre").value.trim();
  const categoria = document.getElementById("prodCategoria").value;
  const modelo = document.getElementById("prodModelo").value.trim();
  const calidad = document.getElementById("prodCalidad").value;
  const letrasClave = document.getElementById("prodLetrasClave")?.value.trim().toUpperCase() || "";
  const costo = parseInt(document.getElementById("prodCosto").value) || 0;
  const minimo = parseInt(document.getElementById("prodMinimo").value) || 20;

  if (!codigo || !nombre) {
    alert("⚠️ Por favor ingresa el código y el nombre del producto.");
    return;
  }

  const payload = {
    id: productoEditandoId,
    codigo,
    nombre,
    categoria,
    modelo_compatibilidad: modelo,
    calidad: calidad,
    letras_clave: letrasClave,
    costo_importacion: costo,
    precio_mayorista: costo,
    precio_detal: costo,
    stock_minimo: minimo
  };

  try {
    const res = await fetch("/api/producto", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    });
    const data = await res.json();
    if (data.ok) {
      cerrarModal("modalProducto");
      await cargarProductos();
      await cargarDashboard();
      alert("✅ Producto guardado con éxito.");
    } else {
      alert("Error: " + data.error);
    }
  } catch (err) {
    alert("Error de conexión: " + err.message);
  }
}

// 14. IMPRESIÓN DE ETIQUETAS Y STICKERS
function abrirModalEtiquetas(codigo, cantidadDeseada = null) {
  let p = productosCache.find(it => it.codigo === codigo);
  if (!p) {
    p = {
      codigo: codigo || document.getElementById("ingresoCodigo")?.value.trim() || "JYM-1001",
      nombre: document.getElementById("ingresoNombre")?.value.trim() || "ACCESORIO JYM",
      letras_clave: document.getElementById("ingresoLetrasClave")?.value.trim().toUpperCase() || "",
      costo_importacion: parseInt(document.getElementById("ingresoCosto")?.value) || 0
    };
  } else {
    const claveActual = document.getElementById("ingresoLetrasClave")?.value.trim().toUpperCase();
    if (claveActual) {
      p.letras_clave = claveActual;
    }
  }

  itemProductoParaEtiquetas = p;
  document.getElementById("etiquetaProdNombre").textContent = p.nombre;
  document.getElementById("etiquetaProdCodigo").textContent = `Código: ${p.codigo}${p.letras_clave ? ' • Clave: ' + p.letras_clave : ''}`;

  const inpCant = document.getElementById("cantStickers");
  if (inpCant) {
    if (cantidadDeseada && cantidadDeseada > 0) {
      inpCant.value = cantidadDeseada;
    } else {
      inpCant.value = 12;
    }
  }

  generarVistaPreviaStickers();
  abrirModal("modalEtiquetas");
}

function generarVistaPreviaStickers() {
  if (!itemProductoParaEtiquetas) return;
  const p = itemProductoParaEtiquetas;
  const cant = parseInt(document.getElementById("cantStickers").value) || 12;
  const cont = document.getElementById("contenedorStickersPrint");
  cont.innerHTML = "";

  const claveHtml = (p.letras_clave && p.letras_clave.trim()) 
    ? `<div style="font-weight: 900; font-size: 11px; font-family: monospace; border: 1.5px solid #000; padding: 1px 5px; border-radius: 3px; white-space: nowrap; margin-left: 6px;">${p.letras_clave.trim()}</div>` 
    : '';

  for (let i = 0; i < cant; i++) {
    const sticker = document.createElement("div");
    sticker.className = "barcode-sticker";
    sticker.innerHTML = `
      <div style="display: flex; justify-content: space-between; align-items: flex-start; margin-bottom: 4px; padding: 0 2px;">
        <div class="barcode-sticker-name" style="font-weight: 800; font-size: 11px; text-transform: uppercase; text-align: left; flex: 1; margin: 0; line-height: 1.2;">
          ${p.nombre}
        </div>
        ${claveHtml}
      </div>
      <svg id="sticker-barcode-${i}"></svg>
    `;
    cont.appendChild(sticker);

    try {
      JsBarcode(`#sticker-barcode-${i}`, p.codigo, {
        format: "CODE128",
        width: 1.5,
        height: 38,
        displayValue: true,
        fontSize: 12,
        background: "#ffffff",
        lineColor: "#000000"
      });
    } catch (e) {
      console.error(e);
    }
  }
}

// 15. UTILIDADES MODALES
function abrirModal(id) {
  const m = document.getElementById(id);
  if (m) m.classList.add("active");
}

function cerrarModal(id) {
  const m = document.getElementById(id);
  if (m) m.classList.remove("active");
}

// Cerrar modal al hacer clic en el fondo oscuro
window.addEventListener("click", (e) => {
  if (e.target.classList.contains("modal-overlay")) {
    e.target.classList.remove("active");
  }
});
