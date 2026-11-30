/**
 * 🤖 AGENTE.JS - CONTROLADOR DEL AGENTE IA DE JYM STORE
 * Maneja la interacción del chat, dictado por voz y conexión a /api/agente/chat
 */

(function () {
  let chatAbierto = false;
  let reconocimientoVoz = null;
  let escuchando = false;

  // Inyectar HTML al cargar la página
  function inicializarAgenteUI() {
    if (document.getElementById("agenteBtnFlotante")) return;

    const html = `
      <!-- Botón Flotante -->
      <button id="agenteBtnFlotante" class="agente-btn-flotante no-print" title="Abrir Asistente IA JYM">
        <span class="agente-icono">🤖</span>
        <span class="agente-pulso"></span>
      </button>

      <!-- Ventana del Chat -->
      <div id="agenteChatWindow" class="agente-chat-window no-print">
        <!-- Header -->
        <div class="agente-chat-header">
          <div class="agente-info-wrapper">
            <div class="agente-avatar">🤖</div>
            <div class="agente-titulos">
              <h4>JYM Agente IA</h4>
              <p>Asistente Activo</p>
            </div>
          </div>
          <button id="agenteBtnCerrar" class="agente-btn-cerrar" title="Minimizar">✕</button>
        </div>

        <!-- Mensajes -->
        <div id="agenteChatBody" class="agente-chat-body">
          <div class="agente-msg agente-msg-bot">
            ¡Hola Hugo! 👋 Soy tu <strong>Asistente Inteligente de JYM STORE</strong>.
            <br><br>
            Pregúntame sobre existencias de productos, traslados o saldos. ¿Qué deseas consultar hoy?
          </div>

          <!-- Chips de acceso rápido -->
          <div class="agente-chips-wrapper">
            <button class="agente-chip" onclick="enviarChip('resumen')">📊 Resumen del Negocio</button>
            <button class="agente-chip" onclick="enviarChip('cuentas locales')">💰 Cuentas de Locales</button>
            <button class="agente-chip" onclick="enviarChip('productos agotados')">⚠️ Stock Agotado</button>
            <button class="agente-chip" onclick="enviarChip('proveedores')">🚢 Proveedores</button>
            <button class="agente-chip" onclick="enviarChip('remisiones')">🚚 Remisiones</button>
          </div>
        </div>

        <!-- Input Footer -->
        <div class="agente-chat-footer">
          <input type="text" id="agenteInput" class="agente-input" placeholder="Pregúntale a tu inventario..." autocomplete="off">
          <button id="agenteBtnVoz" class="agente-btn-voz" title="Dictar por voz">🎙️</button>
          <button id="agenteBtnEnviar" class="agente-btn-enviar" title="Enviar">➤</button>
        </div>
      </div>
    `;

    const div = document.createElement("div");
    div.innerHTML = html;
    document.body.appendChild(div);

    // Eventos
    document.getElementById("agenteBtnFlotante").addEventListener("click", toggleChat);
    document.getElementById("agenteBtnCerrar").addEventListener("click", toggleChat);
    document.getElementById("agenteBtnEnviar").addEventListener("click", enviarMensaje);
    document.getElementById("agenteBtnVoz").addEventListener("click", toggleVoz);

    const input = document.getElementById("agenteInput");
    input.addEventListener("keydown", function (e) {
      if (e.key === "Enter") {
        enviarMensaje();
      }
    });

    configurarReconocimientoVoz();
  }

  function toggleChat() {
    chatAbierto = !chatAbierto;
    const win = document.getElementById("agenteChatWindow");
    if (chatAbierto) {
      win.classList.add("abierto");
      setTimeout(() => document.getElementById("agenteInput").focus(), 150);
    } else {
      win.classList.remove("abierto");
    }
  }

  window.enviarChip = function (texto) {
    const input = document.getElementById("agenteInput");
    input.value = texto;
    enviarMensaje();
  };

  async function enviarMensaje() {
    const input = document.getElementById("agenteInput");
    const texto = input.value.trim();
    if (!texto) return;

    input.value = "";

    // Agregar mensaje del usuario al chat
    agregarMensajeVisual(texto, "user");

    // Mostrar animación de escribiendo
    mostrarIndicadorEscribiendo(true);

    try {
      const resp = await fetch("/api/agente/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ mensaje: texto })
      });

      const data = await resp.json();
      mostrarIndicadorEscribiendo(false);

      if (data.ok && data.respuesta) {
        agregarMensajeVisual(formatearTextoMarkdown(data.respuesta), "bot", true);
      } else {
        agregarMensajeVisual("⚠️ Ocurrió un inconveniente al consultar los datos.", "bot");
      }
    } catch (err) {
      mostrarIndicadorEscribiendo(false);
      agregarMensajeVisual("❌ No se pudo conectar con el servidor de JYM.", "bot");
    }
  }

  function agregarMensajeVisual(contenido, remitente, esHtml = false) {
    const body = document.getElementById("agenteChatBody");
    const msgDiv = document.createElement("div");
    msgDiv.className = `agente-msg agente-msg-${remitente}`;

    if (esHtml) {
      msgDiv.innerHTML = contenido;
    } else {
      msgDiv.textContent = contenido;
    }

    body.appendChild(msgDiv);
    body.scrollTop = body.scrollHeight;
  }

  function mostrarIndicadorEscribiendo(mostrar) {
    const body = document.getElementById("agenteChatBody");
    let typing = document.getElementById("agenteTypingIndicator");

    if (mostrar) {
      if (!typing) {
        typing = document.createElement("div");
        typing.id = "agenteTypingIndicator";
        typing.className = "agente-typing";
        typing.innerHTML = `<span class="agente-dot"></span><span class="agente-dot"></span><span class="agente-dot"></span>`;
        body.appendChild(typing);
        body.scrollTop = body.scrollHeight;
      }
    } else {
      if (typing) {
        typing.remove();
      }
    }
  }

  function formatearTextoMarkdown(texto) {
    if (!texto) return "";
    let res = texto
      // Escapar HTML básico
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      // Negrita **texto**
      .replace(/\*\*(.*?)\*\*/g, "<strong>$1</strong>")
      // Cursiva *texto*
      .replace(/\*(.*?)\*/g, "<em>$1</em>")
      // Código `codigo`
      .replace(/`(.*?)`/g, "<code style='background:rgba(255,255,255,0.1);padding:2px 5px;border-radius:4px;'>$1</code>")
      // Saltos de línea
      .replace(/\n/g, "<br>");

    return res;
  }

  // --- RECONOCIMIENTO DE VOZ (MICROFONO) ---
  function configurarReconocimientoVoz() {
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SpeechRecognition) {
      const btnVoz = document.getElementById("agenteBtnVoz");
      if (btnVoz) btnVoz.style.display = "none";
      return;
    }

    reconocimientoVoz = new SpeechRecognition();
    reconocimientoVoz.lang = "es-CO";
    reconocimientoVoz.continuous = false;
    reconocimientoVoz.interimResults = false;

    reconocimientoVoz.onresult = function (event) {
      const trans = event.results[0][0].transcript;
      const input = document.getElementById("agenteInput");
      input.value = trans;
      detenerVoz();
      enviarMensaje();
    };

    reconocimientoVoz.onerror = function () {
      detenerVoz();
    };

    reconocimientoVoz.onend = function () {
      detenerVoz();
    };
  }

  function toggleVoz() {
    if (!reconocimientoVoz) return;
    if (escuchando) {
      detenerVoz();
    } else {
      iniciarVoz();
    }
  }

  function iniciarVoz() {
    try {
      reconocimientoVoz.start();
      escuchando = true;
      const btn = document.getElementById("agenteBtnVoz");
      if (btn) btn.classList.add("escuchando");
    } catch (e) {
      detenerVoz();
    }
  }

  function detenerVoz() {
    escuchando = false;
    const btn = document.getElementById("agenteBtnVoz");
    if (btn) btn.classList.remove("escuchando");
  }

  // Inicializar cuando el DOM esté listo
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", inicializarAgenteUI);
  } else {
    inicializarAgenteUI();
  }
})();
