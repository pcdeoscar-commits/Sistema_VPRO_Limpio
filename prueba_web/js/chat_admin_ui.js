
function limpiarVentanaConversacion() {
    const elFolio = document.getElementById("chat-header-folio");
    const elTit = document.getElementById("chat-header-titulo");
    const elDet = document.getElementById("chat-header-detalles");
    const elLlam = document.getElementById("chat-header-llamado");
    const area = document.getElementById("chat-area-mensajes");
    if (elFolio) { elFolio.innerText = "OP-00"; elFolio.style.background = "#00a884"; }
    if (elTit) elTit.innerText = "Selecciona una Orden de Producción";
    if (elDet) elDet.innerText = "Canal de comunicación técnica";
    if (elLlam) elLlam.innerHTML = "";
    if (area) {
        area.innerHTML = `
            <div class="chat-empty-state">
                <i class="ph ph-chats-teardrop"></i>
                <h2>VPRO Chat Operativo</h2>
                <p>Selecciona una Orden de Producción de la lista para ver la conversación técnica, compartir notas y fotos del evento.</p>
            </div>
        `;
    }
}
// ==============================================================================
// MÓDULO: chat_admin_ui.js
// Arista de Chat Administrativo & Recursos Humanos (Canal 1 a 1 Empleado <-> Admon)
// VPRO Workspace - ISO 9001:2015
// ==============================================================================

const CHAT_API_URL_RESOLVED = (typeof CHAT_API_URL !== 'undefined' && CHAT_API_URL) || (typeof API_URL !== 'undefined' && API_URL) || '';

const adminChatState = {
    activo: false,
    conversaciones: [],
    chatActual: null,
    mensajes: [],
    filtroBusqueda: '',
    ws: null,
    esAdmin: false
};

// Determina si el usuario logueado en el chat tiene rol administrativo
function esUsuarioAdminChat() {
    const u = chatState.usuario || {};
    const id = String(u.id_empleado || '').trim();
    const nom = (u.nombre_completo || u.nombre || '').toUpperCase()
        .normalize("NFD").replace(/[̀-ͯ]/g, "");

    // ÚNICAMENTE Ana Lilia Villarreal Uribe (ID 101) gestiona la bandeja general de RRHH.
    // Todos los demás colaboradores (incluyendo directores y sistemas) chatean 1 a 1 con ella.
    const esAnaLilia = id === "101" || nom.includes("ANA LILIA");
    return esAnaLilia;
}

// Filtra la lista de conversaciones administrativas
function filtrarAdminChat(termino) {
    adminChatState.filtroBusqueda = (termino || '').toLowerCase().trim();
    renderizarListaAdmin();
}

// ==============================================================================
// CAMBIO DE ARISTA (OPs de Producción vs. Administración & RH)
// ==============================================================================
function cambiarAristaChat(arista) {
    chatState.arista = arista;
    adminChatState.activo = (arista === 'admin');

    const btnOps = document.getElementById("btn-arista-ops");
    const btnAdmin = document.getElementById("btn-arista-admin");
    const btnSoporte = document.getElementById("btn-arista-soporte");
    const btnDirecto = document.getElementById("btn-arista-directo");

    const listOps = document.getElementById("chat-lista-ops");
    const listAdmin = document.getElementById("chat-lista-admin");
    const listSoporte = document.getElementById("chat-lista-soporte");
    const listDirecto = document.getElementById("chat-lista-directo");

    const tabsBar = document.getElementById("chat-tabs-bar");
    const searchBar = document.querySelector(".chat-search-bar");
    const searchInput = document.getElementById("chat-input-busqueda");
    const inputMsg = document.getElementById("chat-input-mensaje");

    const panelLat = document.getElementById("chat-panel-lateral");
    const panelConv = document.getElementById("chat-panel-conversacion");

    // En pantallas móviles, al cambiar de arista siempre mostrar la lista lateral
    if (window.innerWidth <= 768 && panelLat && panelConv) {
        panelLat.style.display = "flex";
        panelConv.style.display = "none";
    }

    // Limpiar banners/buscadores auxiliares al cambiar de pestaña
    const bannerFijados = document.getElementById("chat-banner-fijados");
    if (bannerFijados) { bannerFijados.style.display = "none"; bannerFijados.innerHTML = ""; }
    const busqDirecto = document.getElementById("directo-buscador-msjs");
    if (busqDirecto) busqDirecto.remove();

    // Resetear estilos de todos los botones
    [btnOps, btnAdmin, btnSoporte, btnDirecto].forEach(b => {
        if (b) {
            b.style.background = "#111b21";
            b.style.color = "#8696a0";
            b.classList.remove("active");
        }
    });

    // Ocultar todas las listas por defecto
    [listOps, listAdmin, listSoporte, listDirecto].forEach(l => {
        if (l) l.style.display = "none";
    });

    // Cerrar WebSockets previos de otras salas si estaban abiertos
    if (chatState.ws) { try { chatState.ws.close(); } catch(e){} chatState.ws = null; }
    if (adminChatState.ws) { try { adminChatState.ws.close(); } catch(e){} adminChatState.ws = null; }
    if (typeof soporteChatState !== 'undefined' && soporteChatState.ws) { try { soporteChatState.ws.close(); } catch(e){} soporteChatState.ws = null; }
    if (typeof directoChatState !== 'undefined' && directoChatState.ws) { try { directoChatState.ws.close(); } catch(e){} directoChatState.ws = null; }

    if (arista === 'directo') {
        if (btnDirecto) {
            btnDirecto.style.background = "#8b5cf6";
            btnDirecto.style.color = "#ffffff";
            btnDirecto.classList.add("active");
        }
        if (tabsBar) tabsBar.style.display = "none";
        if (searchBar) {
            searchBar.style.display = "block";
            if (searchInput) {
                searchInput.value = "";
                searchInput.placeholder = "Buscar compañero por nombre...";
                searchInput.oninput = (e) => {
                    if (typeof filtrarDirectoChat === 'function') {
                        filtrarDirectoChat(e.target.value);
                    }
                };
            }
        }
        if (listDirecto) listDirecto.style.display = "block";
        if (inputMsg) inputMsg.placeholder = "Escribe un mensaje directo privado...";

        if (typeof cargarCanalDirecto === 'function') {
            cargarCanalDirecto();
        }

    } else if (arista === 'soporte') {
        if (btnSoporte) {
            btnSoporte.style.background = "#0284c7";
            btnSoporte.style.color = "#ffffff";
            btnSoporte.classList.add("active");
        }
        if (tabsBar) tabsBar.style.display = "none";
        const esTI = (typeof esPersonalSistemasOAdmin === 'function') ? esPersonalSistemasOAdmin() : false;
        if (searchBar) {
            searchBar.style.display = esTI ? "block" : "none";
            if (searchInput) {
                searchInput.value = "";
                searchInput.placeholder = "Buscar consulta en Soporte TI...";
                searchInput.oninput = (e) => {
                    if (typeof filtrarSoporteChat === 'function') {
                        filtrarSoporteChat(e.target.value);
                    }
                };
            }
        }
        if (listSoporte) listSoporte.style.display = "block";
        if (inputMsg) inputMsg.placeholder = "¿Dudas de internet, redes o sistemas? Escribe aquí...";

        if (typeof cargarCanalSoporte === 'function') {
            cargarCanalSoporte();
        }

    } else if (arista === 'admin') {
        if (btnAdmin) {
            btnAdmin.style.background = "#6366f1";
            btnAdmin.style.color = "#ffffff";
            btnAdmin.classList.add("active");
        }
        if (tabsBar) tabsBar.style.display = "none";
        const esAdmin = (typeof esUsuarioAdminChat === 'function') ? esUsuarioAdminChat() : false;
        adminChatState.esAdmin = esAdmin;

        if (searchBar) {
            searchBar.style.display = esAdmin ? "block" : "none";
            if (searchInput) {
                searchInput.value = "";
                searchInput.placeholder = "Buscar colaborador en RRHH...";
                searchInput.oninput = (e) => filtrarAdminChat(e.target.value);
            }
        }
        if (listAdmin) listAdmin.style.display = "block";
        if (inputMsg) {
            inputMsg.placeholder = esAdmin 
                ? "Escribe un mensaje oficial o resolución..." 
                : "Escribe tu duda o mensaje para la Sra. Ana Lilia (RRHH)...";
        }

        if (typeof cargarListaAdminChat === 'function') {
            cargarListaAdminChat();
        }

    } else {
        // Por defecto: OPs de producción
        chatState.arista = 'ops';
        if (btnOps) {
            btnOps.style.background = "#00a884";
            btnOps.style.color = "#ffffff";
            btnOps.classList.add("active");
        }
        if (tabsBar) tabsBar.style.display = "flex";
        if (searchBar) {
            searchBar.style.display = "block";
            if (searchInput) {
                searchInput.value = "";
                searchInput.placeholder = "Buscar por OP, evento o locación...";
                searchInput.oninput = (e) => filtrarOPsChat(e.target.value);
            }
        }
        if (listOps) listOps.style.display = "block";
        if (inputMsg) inputMsg.placeholder = "Escribe un mensaje técnico de la OP...";

        if (typeof cargarListaOPsChat === 'function') {
            cargarListaOPsChat();
        }

        if (chatState.opActual && window.innerWidth > 768) {
            actualizarCabeceraChat(chatState.opActual);
            renderizarMensajes();
            conectarWebSocketChat(chatState.opActual.id_evento);
        } else {
            limpiarVentanaConversacion();
        }
    }
}

// ==============================================================================
// CARGAR BANDEJA DE CONVERSACIONES ADMINISTRATIVAS
// ==============================================================================
async function cargarListaAdminChat() {
    const contenedor = document.getElementById("chat-lista-admin");
    if (!contenedor) return;

    contenedor.innerHTML = `
        <div style="text-align: center; padding: 30px 16px; color: #8696a0;">
            <i class="ph ph-spinner ph-spin" style="font-size: 28px; color: #6366f1;"></i>
            <p style="margin-top: 10px; font-size: 13px;">Cargando canal administrativo...</p>
        </div>`;

    const u = chatState.usuario || {};
    const idEmp = String(u.id_empleado || "000").trim();
    const esAdmin = esUsuarioAdminChat();
    adminChatState.esAdmin = esAdmin;

    try {
        const resp = await fetch(`${CHAT_API_URL}/api/chat-admin/conversaciones?usuario_id=${idEmp}&es_admin=${esAdmin ? 'true' : 'false'}`);
        if (!resp.ok) throw new Error(`HTTP ${resp.status}`);

        const data = await resp.json();
        adminChatState.conversaciones = data || [];
        renderizarListaAdmin();

        // Atajo directo desde notificación URL (?id=...)
        const urlParams = new URLSearchParams(window.location.search);
        const targetAdminId = urlParams.get('id');
        if (esAdmin && targetAdminId) {
            const matchAdmin = adminChatState.conversaciones.find(c => String(c.id_empleado) === String(targetAdminId));
            if (matchAdmin && typeof seleccionarAdminChat === 'function') {
                seleccionarAdminChat(matchAdmin);
            }
        }

        // Actualizar badge de notificaciones de Admon & RH
        const totalAlertas = adminChatState.conversaciones.reduce((acc, c) => acc + (c.no_leidos || 0) + (c.permisos_pendientes || 0), 0);
        const badgeEl = document.getElementById("badge-admin-no-leidos");
        if (badgeEl) {
            if (totalAlertas > 0) {
                badgeEl.textContent = totalAlertas;
                badgeEl.style.display = "inline-block";
            } else {
                badgeEl.style.display = "none";
            }
        }

        // Si es un colaborador, auto-seleccionar su conversación con Ana Lilia siempre
        if (!esAdmin) {
            const miConv = (adminChatState.conversaciones && adminChatState.conversaciones.length > 0)
                ? adminChatState.conversaciones[0]
                : {
                    id_empleado: idEmp,
                    nombre: "Ana Lilia Villarreal (RRHH)",
                    puesto: "Administradora General & RRHH",
                    depto: "Administración / RH",
                    foto_url: "fotos/101.jpg",
                    no_leidos: 0,
                    permisos_pendientes: 0
                };
            seleccionarAdminChat(miConv);
        }
    } catch (err) {
        console.error("Error al cargar lista admin chat:", err);
        contenedor.innerHTML = `
            <div style="text-align: center; padding: 24px 16px; color: #f87171;">
                <i class="ph ph-warning-circle" style="font-size: 32px; margin-bottom: 8px;"></i>
                <p style="font-size: 13px;">No se pudo conectar con el canal de Administración.</p>
                <button onclick="cargarListaAdminChat()" style="margin-top: 10px; padding: 6px 14px; background: #6366f1; color: white; border: none; border-radius: 6px; cursor: pointer; font-size: 12px; font-weight: 700;">Reintentar</button>
            </div>`;
    }
}

function renderizarListaAdmin() {
    const contenedor = document.getElementById("chat-lista-admin");
    if (!contenedor) return;

    // --- MODO 1: EMPLEADO REGULAR (Canal 1 a 1 único y privado con Admon & RH) ---
    if (!adminChatState.esAdmin) {
        const miConv = (adminChatState.conversaciones && adminChatState.conversaciones.length > 0)
            ? adminChatState.conversaciones[0]
            : {
                id_empleado: (chatState.usuario && chatState.usuario.id_empleado) || "000",
                nombre: "Ana Lilia Villarreal (RRHH)",
                puesto: "Atención Oficial y Permisos Laborales",
                depto: "Dirección General / RH",
                no_leidos: 0,
                permisos_pendientes: 0
            };
        const noLeidos = miConv.no_leidos || 0;
        const permisosPend = miConv.permisos_pendientes || 0;

        contenedor.innerHTML = `
            <div onclick="seleccionarAdminChat(miConv)" 
                 style="background: linear-gradient(135deg, #312e81 0%, #4338ca 100%); border-radius: 12px; padding: 14px 16px; margin: 10px; color: white; cursor: pointer; box-shadow: 0 4px 14px rgba(99, 102, 241, 0.3); border: 1px solid #818cf8; transition: transform 0.15s;">
                <div style="display: flex; align-items: center; gap: 12px;">
                    <div style="width: 44px; height: 44px; border-radius: 10px; background: rgba(255,255,255,0.18); display: flex; align-items: center; justify-content: center; font-size: 24px; flex-shrink: 0; box-shadow: 0 2px 6px rgba(0,0,0,0.2);">
                        <i class="ph ph-buildings"></i>
                    </div>
                    <div style="flex: 1; min-width: 0;">
                        <div style="display: flex; align-items: center; justify-content: space-between; gap: 6px;">
                            <h4 style="margin: 0; font-size: 14px; font-weight: 700; color: #ffffff; white-space: nowrap; overflow: hidden; text-overflow: ellipsis;">
                                Ana Lilia Villarreal (RRHH)
                            </h4>
                            <span style="background: #22c55e; color: #052e16; font-size: 10px; font-weight: 800; padding: 2px 7px; border-radius: 10px;">OFICIAL</span>
                        </div>
                        <p style="margin: 3px 0 0 0; font-size: 11.5px; color: #c7d2fe; white-space: nowrap; overflow: hidden; text-overflow: ellipsis;">
                            Atención Directa y Permisos (1 a 1)
                        </p>
                    </div>
                </div>

                <div style="margin-top: 10px; display: flex; justify-content: space-between; align-items: center; font-size: 11px; color: #a5b4fc; border-top: 1px solid rgba(255,255,255,0.15); padding-top: 8px;">
                    <span><i class="ph ph-lock-key"></i> Chat Privado y Confidencial</span>
                    ${noLeidos > 0 ? `
                        <span style="background: #818cf8; color: #1e1b4b; font-weight: 800; padding: 2px 8px; border-radius: 10px;">
                            ${noLeidos} nuevo${noLeidos > 1 ? 's' : ''}
                        </span>
                    ` : (permisosPend > 0 ? `
                        <span style="background: #f59e0b; color: #78350f; font-weight: 800; padding: 2px 8px; border-radius: 10px;">
                            Permiso en revisión
                        </span>
                    ` : `
                        <span style="color: #ffffff; font-weight: 600;">Ver Chat ➔</span>
                    `)}
                </div>
            </div>

            <div style="padding: 12px 16px; color: #8696a0; font-size: 12px; line-height: 1.4;">
                <div style="background: #182229; border: 1px solid #222e35; border-radius: 10px; padding: 12px;">
                    <b style="color: #e9edef; display: flex; align-items: center; gap: 6px; margin-bottom: 6px;">
                        <i class="ph ph-shield-check" style="color: #818cf8; font-size: 15px;"></i> Canal Confidencial 1 a 1
                    </b>
                    Chat personal/privado entre tú y Administración / RRHH:
                    <ul style="margin: 6px 0 0 0; padding-left: 18px; color: #aebac1; font-size: 11.5px;">
                        <li>Solicitudes de permisos y ausencias laborales.</li>
                        <li>Envío de justificantes médicos y recetas.</li>
                        <li>Consultas de vacaciones y préstamos.</li>
                        <li>Aclaraciones salariales o de asistencia.</li>
                    </ul>
                </div>
            </div>
        `;
        return;
    }

    // --- MODO 2: RECURSOS HUMANOS / ADMINISTRACIÓN (Bandeja de colaboradores) ---
    let lista = adminChatState.conversaciones || [];
    if (adminChatState.filtroBusqueda) {
        const q = adminChatState.filtroBusqueda;
        lista = lista.filter(c => 
            (c.nombre || '').toLowerCase().includes(q) ||
            String(c.id_empleado || '').toLowerCase().includes(q) ||
            (c.puesto || '').toLowerCase().includes(q) ||
            (c.depto || '').toLowerCase().includes(q)
        );
    }

    if (lista.length === 0) {
        contenedor.innerHTML = `
            <div style="text-align: center; padding: 40px 16px; color: #8696a0;">
                <i class="ph ph-buildings" style="font-size: 40px; color: #6366f1; opacity: 0.6; margin-bottom: 8px;"></i>
                <h4 style="color: #e9edef; font-size: 14px; margin-bottom: 4px;">Sin solicitudes activas</h4>
                <p style="font-size: 12px; line-height: 1.4;">No hay colaboradores con mensajes o permisos pendientes en este momento.</p>
            </div>`;
        return;
    }

    const totalPend = lista.filter(c => (c.estado_atencion || 'PENDIENTE') === 'PENDIENTE').length;
    const totalAtend = lista.length - totalPend;

    const encabezado = `
        <div style="padding: 9px 14px; border-bottom: 1px solid #1f2c34; display: flex; flex-direction: column; gap: 5px;">
            <div style="font-size: 11px; font-weight: 700; color: #a5b4fc; text-transform: uppercase; letter-spacing: 0.5px; display: flex; align-items: center; justify-content: space-between;">
                <span><i class="ph ph-buildings"></i> Bandeja RRHH (${lista.length})</span>
                <button onclick="verMetricasRRHH()" style="background: rgba(99, 102, 241, 0.16); color: #a5b4fc; border: 1px solid rgba(129, 140, 248, 0.4); border-radius: 6px; padding: 2px 8px; font-size: 10px; font-weight: 700; cursor: pointer; text-transform: none;">
                    📊 Métricas
                </button>
            </div>
            <div style="display: flex; gap: 8px; font-size: 10.5px; font-weight: 700;">
                <span style="color: #fbbf24;">🟡 ${totalPend} por atender</span>
                <span style="color: #475569;">•</span>
                <span style="color: #34d399;">🟢 ${totalAtend} atendido${totalAtend === 1 ? '' : 's'}</span>
            </div>
        </div>
    `;

    const html = encabezado + lista.map(conv => {
        const esSeleccionado = adminChatState.chatActual && (adminChatState.chatActual.id_empleado === conv.id_empleado);
        const foto = conv.foto_url ? conv.foto_url : `${CHAT_API_URL}/fotos/${conv.id_empleado}.jpg`;
        const tienePermiso = conv.permisos_pendientes > 0;
        const noLeidos = conv.no_leidos || 0;
        const esPendiente = (conv.estado_atencion || 'PENDIENTE') === 'PENDIENTE';

        let badgeHtml = "";
        if (tienePermiso) {
            badgeHtml += `<span style="background: #f59e0b; color: #ffffff; padding: 1.5px 6px; border-radius: 8px; font-size: 10px; font-weight: 800; display: inline-flex; align-items: center; gap: 3px;"><i class="ph ph-hourglass"></i> Permiso</span>`;
        }
        if (noLeidos > 0) {
            badgeHtml += `<span style="background: #6366f1; color: #ffffff; padding: 1.5px 6px; border-radius: 10px; font-size: 10px; font-weight: 800; margin-left: 4px;">${noLeidos}</span>`;
        }

        return `
            <div class="chat-op-item ${esSeleccionado ? 'active' : ''}" 
                 onclick="seleccionarAdminChatPorId('${conv.id_empleado}')"
                 style="display: flex; align-items: center; gap: 12px; padding: 12px 14px; cursor: pointer; border-bottom: 1px solid #1f2c34; transition: background .15s; background: ${esSeleccionado ? '#2a3942' : 'transparent'};">
                <div style="position: relative; flex-shrink: 0;">
                    <img src="${foto}" 
                         onerror="this.src='vendor/img/avatar_default.png'" 
                         style="width: 44px; height: 44px; border-radius: 50%; object-fit: cover; border: 2px solid ${tienePermiso || esPendiente ? '#f59e0b' : '#10b981'};">
                    ${tienePermiso ? '<span style="position: absolute; bottom: -2px; right: -2px; width: 14px; height: 14px; background: #f59e0b; border-radius: 50%; border: 2px solid #111b21;"></span>' : ''}
                </div>
                <div style="flex: 1; min-width: 0;">
                    <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 3px; gap: 6px;">
                        <h4 style="margin: 0; font-size: 13.5px; font-weight: 700; color: #e9edef; white-space: nowrap; overflow: hidden; text-overflow: ellipsis;">
                            ${conv.nombre}
                        </h4>
                        <span style="font-size: 9.5px; font-weight: 800; padding: 1.5px 6px; border-radius: 8px; flex-shrink: 0; background: ${esPendiente ? 'rgba(245, 158, 11, 0.18)' : 'rgba(16, 185, 129, 0.16)'}; color: ${esPendiente ? '#fbbf24' : '#34d399'}; border: 1px solid ${esPendiente ? 'rgba(245, 158, 11, 0.4)' : 'rgba(16, 185, 129, 0.4)'};">
                            ${esPendiente ? '🟡 Pendiente' : '🟢 Atendido'}
                        </span>
                    </div>
                    <div style="font-size: 11.5px; color: #8696a0; margin-bottom: 3px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis;">
                        ${conv.puesto || ''} • ${conv.depto || ''}
                    </div>
                    <div style="display: flex; justify-content: space-between; align-items: center; font-size: 12px; color: ${tienePermiso ? '#fde68a' : '#a0aec0'}; white-space: nowrap; overflow: hidden; text-overflow: ellipsis;">
                        <span style="overflow: hidden; text-overflow: ellipsis;">${conv.ultimo_mensaje || 'Canal abierto'}</span>
                        <div style="flex-shrink: 0; display: flex; align-items: center; margin-left: 6px;">
                            ${badgeHtml}
                        </div>
                    </div>
                </div>
            </div>
        `;
    }).join("");

    contenedor.innerHTML = html;
}

function seleccionarAdminChatPorId(idEmpleado) {
    const conv = adminChatState.conversaciones.find(c => String(c.id_empleado) === String(idEmpleado));
    if (conv) seleccionarAdminChat(conv);
}

// ==============================================================================
// SELECCIÓN DE CONVERSACIÓN ADMINISTRATIVA
// ==============================================================================
async function seleccionarAdminChat(conv) {
    adminChatState.chatActual = conv;
    renderizarListaAdmin();

    // En móviles, mostrar el panel de chat y ocultar la lista
    const panelLat = document.getElementById("chat-panel-lateral");
    const panelConv = document.getElementById("chat-panel-conversacion");
    if (window.innerWidth <= 768) {
        if (panelLat) panelLat.style.display = "none";
        if (panelConv) panelConv.style.display = "flex";
    }

    // Actualizar Cabecera
    const elFolio = document.getElementById("chat-header-folio");
    const elTit = document.getElementById("chat-header-titulo");
    const elDet = document.getElementById("chat-header-detalles");
    const elLlam = document.getElementById("chat-header-llamado");
    const elAcc = document.getElementById("chat-header-acciones");

    if (elFolio) {
        elFolio.innerText = "ADMON-RH";
        elFolio.style.background = "#6366f1";
    }
    if (elTit) elTit.innerText = conv.nombre;
    if (elDet) elDet.innerText = `${conv.puesto || 'Colaborador'} • ${conv.depto || 'General'}`;
    if (elLlam) elLlam.innerHTML = `<i class="ph ph-shield-check"></i> Canal Oficial Confidencial 1 a 1`;

    if (elAcc) {
        if (adminChatState.esAdmin) {
            elAcc.innerHTML = `
                <button onclick="sellarSolicitudAdminActual()" 
                        title="Sellar solicitud o acuerdo con folio oficial RH"
                        style="background: #10b981; color: #052e16; border: none; padding: 5px 11px; border-radius: 7px; font-size: 11.5px; font-weight: 800; cursor: pointer; display: inline-flex; align-items: center; gap: 5px; white-space: nowrap;">
                    <i class="ph-bold ph-seal-check"></i> Sellar Solicitud
                </button>
                <button onclick="verMetricasRRHH()" 
                        title="Ver métricas y folios sellados de RRHH"
                        style="background: rgba(99, 102, 241, 0.16); color: #a5b4fc; border: 1px solid rgba(129, 140, 248, 0.4); border-radius: 7px; padding: 5px 10px; font-size: 11.5px; font-weight: 700; cursor: pointer; display: inline-flex; align-items: center; gap: 4px; white-space: nowrap;">
                    📊 Métricas
                </button>
                <button onclick="window.open('index.html?vista=rh', '_blank')" 
                        title="Abrir Expediente en Recursos Humanos"
                        style="background: #202c33; color: #e9edef; border: 1px solid #374045; padding: 6px 12px; border-radius: 6px; font-size: 12px; font-weight: 600; cursor: pointer; display: inline-flex; align-items: center; gap: 5px;">
                    <i class="ph ph-folder-user" style="font-size: 15px; color: #818cf8;"></i> Ir a RH
                </button>
            `;
        } else {
            elAcc.innerHTML = `
                <span style="font-size: 11px; color: #10b981; background: rgba(16, 185, 129, 0.12); border: 1px solid rgba(16, 185, 129, 0.25); padding: 5px 12px; border-radius: 6px; font-weight: 700; display: inline-flex; align-items: center; gap: 5px;">
                    <i class="ph ph-lock-key"></i> Chat 1 a 1 Confidencial
                </span>
            `;
        }
    }

    // Cargar mensajes
    await cargarMensajesAdmin(conv.id_empleado);

    // Conectar WebSocket en tiempo real
    conectarWebSocketAdmin(conv.id_empleado);
}

// ==============================================================================
// CARGA Y RENDERIZADO DE MENSAJES ADMINISTRATIVOS
// ==============================================================================
async function cargarMensajesAdmin(idEmpleado, esSilencioso = false) {
    const area = document.getElementById("chat-area-mensajes");
    if (!area) return;

    if (!esSilencioso) {
        area.innerHTML = `
            <div style="display:flex; justify-content:center; align-items:center; height:100%; color:#8696a0;">
                <i class="ph ph-spinner ph-spin" style="font-size:32px; color:#6366f1;"></i>
            </div>`;
    }

    const u = chatState.usuario || {};
    const idEmpLector = String(u.id_empleado || "000").trim();
    const esAdmin = adminChatState.esAdmin;

    try {
        const resp = await fetch(`${CHAT_API_URL}/api/chat-admin/mensajes/${idEmpleado}?es_admin=${esAdmin ? 'true' : 'false'}&lector_id=${idEmpLector}`);
        if (!resp.ok) throw new Error(`HTTP ${resp.status}`);

        adminChatState.mensajes = await resp.json() || [];
        renderizarMensajesAdmin();
    } catch(err) {
        console.error("Error al cargar mensajes admin:", err);
        if (!esSilencioso) {
            area.innerHTML = `<div style="text-align:center; padding:20px; color:#f87171;">Error al cargar mensajes del canal.</div>`;
        }
    }
}

function renderizarMensajesAdmin(mantenerScroll = false) {
    const area = document.getElementById("chat-area-mensajes");
    if (!area) return;

    const u = chatState.usuario || {};
    const miId = String(u.id_empleado || "").trim();
    const esAdmin = adminChatState.esAdmin;

    if (adminChatState.mensajes.length === 0) {
        if (adminChatState.esAdmin) {
            area.innerHTML = `
                <div style="text-align: center; margin: auto; padding: 24px; color: #8696a0; background: rgba(32,44,51,0.85); backdrop-filter: blur(4px); border-radius: 12px; max-width: 400px; border: 1px solid #2a3942;">
                    <i class="ph ph-buildings" style="font-size: 40px; color: #6366f1; margin-bottom: 8px; display: block;"></i>
                    <h4 style="margin: 0 0 6px; color: #e9edef;">Expediente de ${adminChatState.chatActual ? adminChatState.chatActual.nombre : 'Colaborador'}</h4>
                    <p style="margin: 0; font-size: 12.5px; line-height: 1.4;">
                        No hay mensajes registrados en este momento. Puedes escribirle un mensaje directo o esperar su solicitud de permiso.
                    </p>
                </div>`;
        } else {
            area.innerHTML = `
                <div style="text-align: center; margin: auto; padding: 24px; color: #8696a0; background: rgba(32,44,51,0.85); backdrop-filter: blur(4px); border-radius: 12px; max-width: 400px; border: 1px solid #2a3942;">
                    <i class="ph ph-shield-check" style="font-size: 40px; color: #818cf8; margin-bottom: 8px; display: block;"></i>
                    <h4 style="margin: 0 0 6px; color: #e9edef;">Canal Confidencial con Admon & RH</h4>
                    <p style="margin: 0; font-size: 12.5px; line-height: 1.4;">
                        Este es tu canal oficial y privado para solicitar permisos, enviar justificantes médicos y recibir resoluciones directamente de Administración.
                    </p>
                </div>`;
        }
        return;
    }

    const html = adminChatState.mensajes.map(m => {
        const esMio = (String(m.autor_id).trim() === miId);
        const hora = m.fecha_hora_str ? m.fecha_hora_str.split(' ')[1]?.substring(0,5) || '' : '';

        // Tarjetas interactivas de Solicitud de Permiso
        if (m.tipo_mensaje === 'SOLICITUD_PERMISO') {
            const meta = m.metadata_extra || {};
            const idPer = meta.id_permiso || 0;
            const tieneArch = !!m.archivo_url;

            return `
                <div id="admin-folio-${m.id}" class="chat-msg-row ${esMio ? 'me' : 'other'}" style="display:flex; justify-content:${esMio ? 'flex-end' : 'flex-start'}; margin-bottom:10px; transition: box-shadow 0.3s;">
                    <div style="max-width: 85%; width: 440px; background: #1e1b4b; border: 1.5px solid #818cf8; border-radius: 12px; padding: 14px; box-shadow: 0 4px 12px rgba(99,102,241,0.25); color: #e0e7ff;">
                        <div style="display:flex; align-items:center; justify-content:space-between; border-bottom:1px solid #3730a3; padding-bottom:8px; margin-bottom:10px;">
                            <div style="display:flex; align-items:center; gap:8px; font-weight:800; font-size:13.5px; color:#c7d2fe;">
                                <i class="ph ph-clipboard-text" style="font-size:20px; color:#818cf8;"></i>
                                <span>SOLICITUD DE PERMISO LABORAL</span>
                            </div>
                            <span style="background:#fef3c7; color:#92400e; font-size:10.5px; font-weight:800; padding:2px 8px; border-radius:10px;">PENDIENTE</span>
                        </div>
                        <div style="font-size:12.5px; line-height:1.55; white-space:pre-line; color:#f1f5f9;">
                            ${m.mensaje}
                        </div>
                        ${tieneArch ? `
                            <div style="margin-top:10px;">
                                <a href="${m.archivo_url}" target="_blank" style="display:inline-flex; align-items:center; gap:6px; background:#312e81; color:#a5b4fc; border:1px solid #4338ca; padding:6px 12px; border-radius:6px; font-size:12px; font-weight:700; text-decoration:none;">
                                    <i class="ph ph-file-text"></i> Ver Justificante / Receta Adjunta
                                </a>
                            </div>` : ''}
                        ${esAdmin ? `
                            <div style="margin-top:12px; padding-top:10px; border-top:1px dashed #4338ca; display:flex; justify-content:flex-end;">
                                <button onclick="irARHParaDictaminar('${m.id_empleado}', ${idPer})" 
                                        style="background:#6366f1; color:white; border:none; padding:8px 16px; border-radius:6px; font-size:12.5px; font-weight:700; cursor:pointer; display:inline-flex; align-items:center; gap:6px; box-shadow:0 2px 6px rgba(99,102,241,0.4); transition:all .15s;"
                                        onmouseover="this.style.background='#4f46e5'" onmouseout="this.style.background='#6366f1'">
                                    <i class="ph ph-scales" style="font-size:16px;"></i> Revisar y Dictaminar en RH
                                </button>
                            </div>` : ''}
                        <div style="text-align:right; font-size:10px; color:#a5b4fc; margin-top:6px;">${hora}</div>
                    </div>
                </div>
            `;
        }

        // Tarjetas interactivas de Resolución de Permiso
        if (m.tipo_mensaje === 'RESOLUCION_PERMISO') {
            const esAprobado = (m.mensaje || '').includes('APROBADA');
            const bgCard = esAprobado ? '#064e3b' : '#7f1d1d';
            const borderCard = esAprobado ? '#10b981' : '#ef4444';
            const titleColor = esAprobado ? '#6ee7b7' : '#fca5a5';

            return `
                <div id="admin-folio-${m.id}" class="chat-msg-row ${esMio ? 'me' : 'other'}" style="display:flex; justify-content:${esMio ? 'flex-end' : 'flex-start'}; margin-bottom:10px; transition: box-shadow 0.3s;">
                    <div style="max-width: 85%; width: 420px; background: ${bgCard}; border: 1.5px solid ${borderCard}; border-radius: 12px; padding: 14px; box-shadow: 0 4px 12px rgba(0,0,0,0.25); color: #ffffff;">
                        <div style="display:flex; align-items:center; gap:8px; font-weight:800; font-size:13.5px; color:${titleColor}; border-bottom:1px solid rgba(255,255,255,0.15); padding-bottom:8px; margin-bottom:8px;">
                            <i class="ph ${esAprobado ? 'ph-check-circle' : 'ph-x-circle'}" style="font-size:20px;"></i>
                            <span>DICTAMEN DE PERMISO LABORAL</span>
                        </div>
                        <div style="font-size:12.5px; line-height:1.55; white-space:pre-line; color:#f8fafc;">
                            ${m.mensaje}
                        </div>
                        <div style="text-align:right; font-size:10px; color:rgba(255,255,255,0.7); margin-top:6px;">${hora}</div>
                    </div>
                </div>
            `;
        }

        if (m.tipo_mensaje === 'CIERRE_SOLICITUD') {
            const esRechazo = (m.mensaje || '').includes('(RECHAZADO)');
            const bgC = esRechazo ? 'rgba(127, 29, 29, 0.85)' : 'rgba(6, 78, 59, 0.88)';
            const bdC = esRechazo ? '#ef4444' : '#10b981';
            const txC = esRechazo ? '#fecaca' : '#a7f3d0';
            return `
                <div id="admin-folio-${m.id}" style="margin: 10px auto; max-width: 92%; background: ${bgC}; border: 1px solid ${bdC}; border-radius: 10px; padding: 10px 14px; color: #ffffff; box-shadow: 0 3px 10px rgba(0,0,0,0.2); transition: box-shadow 0.3s;">
                    <div style="font-size: 11px; font-weight: 800; color: ${txC}; margin-bottom: 3px; display: flex; justify-content: space-between;">
                        <span>${esRechazo ? '❌ RESOLUCIÓN RRHH' : '✅ RESOLUCIÓN OFICIAL RRHH'}</span>
                        <span>${hora}</span>
                    </div>
                    <div style="font-size: 12.5px; line-height: 1.45;">${m.mensaje}</div>
                </div>
            `;
        }

        // Mensajes regulares (Texto, Imágenes, Archivos)
        const bgBubble = esMio ? '#005c4b' : '#202c33';
        let adjuntoHtml = "";
        if (m.tipo_mensaje === 'IMAGEN' && m.archivo_url) {
            adjuntoHtml = `
                <div style="margin-bottom:6px; border-radius:8px; overflow:hidden; cursor:pointer;" onclick="window.open('${m.archivo_url}', '_blank')">
                    <img src="${m.archivo_url}" style="max-width:100%; max-height:260px; object-fit:cover; display:block;">
                </div>`;
        } else if (m.tipo_mensaje === 'VIDEO' && m.archivo_url) {
            adjuntoHtml = `
                <div style="margin-bottom:6px; border-radius:8px; overflow:hidden; background:#000; max-width:320px;">
                    <video src="${m.archivo_url}" controls playsinline preload="metadata" style="width:100%; max-height:260px; display:block;"></video>
                </div>`;
        } else if (m.tipo_mensaje === 'ARCHIVO' && m.archivo_url) {
            adjuntoHtml = `
                <a href="${m.archivo_url}" target="_blank" style="display:flex; align-items:center; gap:8px; background:rgba(0,0,0,0.2); padding:8px 12px; border-radius:6px; color:#38bdf8; text-decoration:none; margin-bottom:6px; font-size:12px; font-weight:600;">
                    <i class="ph ph-file-arrow-down" style="font-size:20px;"></i>
                    <span>Descargar archivo adjunto</span>
                </a>`;
        }

        return `
            <div class="chat-msg-row ${esMio ? 'me' : 'other'}" style="display:flex; justify-content:${esMio ? 'flex-end' : 'flex-start'}; margin-bottom:8px;">
                <div style="max-width:75%; min-width:140px; background:${bgBubble}; padding:8px 12px; border-radius:8px; color:#e9edef; font-size:13px; line-height:1.4; box-shadow:0 1px 3px rgba(0,0,0,0.2);">
                    ${!esMio ? `<div style="font-size:11px; font-weight:700; color:#818cf8; margin-bottom:2px;">${m.autor_nombre}</div>` : ''}
                    ${adjuntoHtml}
                    ${m.mensaje && m.tipo_mensaje !== 'IMAGEN' && m.tipo_mensaje !== 'ARCHIVO' ? `<div style="white-space:pre-wrap; word-break:break-word;">${m.mensaje}</div>` : (m.mensaje ? `<div style="font-size:12px; margin-top:4px;">${m.mensaje}</div>` : '')}
                    <div style="display:flex; justify-content:flex-end; align-items:center; gap:4px; font-size:10px; color:#8696a0; margin-top:4px;">
                        <span>${hora}</span>
                        ${esMio ? '<i class="ph ph-checks" style="color:#53bdeb; font-size:14px;"></i>' : ''}
                    </div>
                </div>
            </div>
        `;
    }).join("");

    area.innerHTML = html;
    if (!mantenerScroll) {
        area.scrollTop = area.scrollHeight;
    }
}

// ==============================================================================
// ENVIAR MENSAJE EN CHAT ADMINISTRATIVO
// ==============================================================================
async function enviarMensajeAdmin() {
    const input = document.getElementById("chat-input-mensaje");
    if (!input || !adminChatState.chatActual) return;

    const texto = input.value.trim();
    if (!texto) return;

    input.value = "";
    input.focus();

    const u = chatState.usuario || {};
    const idEmpLector = String(u.id_empleado || "000").trim();
    const esAdmin = adminChatState.esAdmin;

    const payload = {
        autor_id: idEmpLector,
        autor_nombre: u.nombre_completo || u.nombre || (esAdmin ? "Administración" : "Colaborador"),
        autor_rol: esAdmin ? "ADMIN" : (u.rol || "EMPLEADO"),
        mensaje: texto,
        tipo_mensaje: "TEXTO",
        archivo_url: null,
        metadata_extra: {}
    };

    try {
        const idDest = adminChatState.chatActual.id_empleado;
        const resp = await fetch(`${CHAT_API_URL}/api/chat-admin/mensajes/${idDest}`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload)
        });

        if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
        const resData = await resp.json();

        // Agregar de inmediato si el socket no lo entregó ya
        if (resData.data && !adminChatState.mensajes.some(m => m.id === resData.data.id)) {
            adminChatState.mensajes.push(resData.data);
            renderizarMensajesAdmin();
        }
    } catch(err) {
        console.error("Error al enviar mensaje admin:", err);
        alert("Error al enviar mensaje al canal administrativo.");
    }
}

// ==============================================================================
// SUBIR ARCHIVO O FOTO EN CHAT ADMINISTRATIVO
// ==============================================================================
async function subirArchivoAdmin(file, comentario = "") {
    if (!file || !adminChatState.chatActual) return;

    const btnAdj = document.getElementById("btn-chat-adjunto");
    if (btnAdj) btnAdj.innerHTML = '<i class="ph ph-spinner ph-spin"></i>';

    const idDest = adminChatState.chatActual.id_empleado;
    const formData = new FormData();
    formData.append("archivo", file);

    try {
        const resUp = await fetch(`${CHAT_API_URL}/api/chat-admin/subir-adjunto/${idDest}`, {
            method: "POST",
            body: formData
        });

        if (!resUp.ok) throw new Error("Error al subir archivo");
        const dataUp = await resUp.json();

        const mime = (file.type || "").toLowerCase();
        const esImg = mime.startsWith("image/") || /\.(jpg|jpeg|png|webp|gif)$/i.test(file.name);
        const esVid = mime.startsWith("video/") || /\.(mp4|mov|webm|m4v|avi|mkv)$/i.test(file.name);
        const u = chatState.usuario || {};
        const idEmpLector = String(u.id_empleado || "000").trim();

        const payload = {
            autor_id: idEmpLector,
            autor_nombre: u.nombre_completo || u.nombre || "Usuario",
            autor_rol: adminChatState.esAdmin ? "ADMIN" : (u.rol || "EMPLEADO"),
            mensaje: (comentario && comentario.trim()) ? comentario.trim() : (esImg ? "" : (esVid ? "🎥 Video adjunto" : file.name)),
            tipo_mensaje: esImg ? "IMAGEN" : (esVid ? "VIDEO" : "ARCHIVO"),
            archivo_url: dataUp.archivo_url,
            metadata_extra: { filename: file.name, size: file.size }
        };

        const resp = await fetch(`${CHAT_API_URL}/api/chat-admin/mensajes/${idDest}`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload)
        });

        if (resp.ok) {
            const resData = await resp.json();
            if (resData.data) {
                adminChatState.mensajes.push(resData.data);
                renderizarMensajesAdmin();
            }
        }
    } catch(e) {
        console.error("Error en subirArchivoAdmin:", e);
        alert("No se pudo enviar el archivo adjunto.");
    } finally {
        if (btnAdj) btnAdj.innerHTML = '<i class="ph ph-camera"></i>';
    }
}

// ==============================================================================
// WEBSOCKET DEL CHAT ADMINISTRATIVO
// ==============================================================================
function conectarWebSocketAdmin(idEmpleado) {
    if (adminChatState.ws) {
        try { adminChatState.ws.close(); } catch(e){}
        adminChatState.ws = null;
    }

    try {
        const wsProtocol = window.location.protocol === "https:" ? "wss:" : "ws:";
        const wsHost = window.location.host;
        const esAdmin = adminChatState.esAdmin;
        const wsUrl = `${wsProtocol}//${wsHost}/api/chat-admin/ws/${idEmpleado}?es_admin=${esAdmin ? 'true' : 'false'}`;

        adminChatState.ws = new WebSocket(wsUrl);

        adminChatState.ws.onmessage = (event) => {
            try {
                const data = JSON.parse(event.data);
                if (data.id && adminChatState.chatActual && String(adminChatState.chatActual.id_empleado) === String(data.id_empleado)) {
                    // Evitar duplicados
                    if (!adminChatState.mensajes.some(m => m.id === data.id)) {
                        adminChatState.mensajes.push(data);
                        renderizarMensajesAdmin();
                        if (typeof reproducirTimbreVPRO === 'function') {
                            reproducirTimbreVPRO();
                        }
                    }
                } else if (data.tipo_alerta === "NUEVO_MENSAJE_ADMIN") {
                    // Actualizar contador global y lista de conversaciones
                    cargarListaAdminChat();
                    if (typeof reproducirTimbreVPRO === 'function') {
                        reproducirTimbreVPRO();
                    }
                }
            } catch(e){}
        };
    } catch(e) {
        console.warn("WebSocket admin error:", e);
    }
}

// ==============================================================================
// ENLACE DIRECTO DESDE EL CHAT HACIA EL MÓDULO RH PARA DICTAMINAR
// ==============================================================================
function irARHParaDictaminar(idEmpleado, idPermiso) {
    const urlDest = `/?vista=rh&dictaminar_emp=${idEmpleado}&dictaminar_permiso=${idPermiso}`;
    window.location.href = urlDest;
}



// ==============================================================================
// VERIFICAR NOTIFICACIONES GLOBALES DE ADMINISTRACIÓN & RH
// ==============================================================================
async function actualizarBadgeAdminGlobal() {
    try {
        const u = chatState.usuario || {};
        const idEmp = String(u.id_empleado || "").trim();
        if (!idEmp) return;
        const esAdmin = esUsuarioAdminChat();
        const base = (typeof CHAT_API_URL !== 'undefined' && CHAT_API_URL) || (typeof API_URL !== 'undefined' && API_URL) || '';
        const resp = await fetch(`${base}/api/chat-admin/conversaciones?usuario_id=${idEmp}&es_admin=${esAdmin ? 'true' : 'false'}`);
        if (!resp.ok) return;
        const convs = await resp.json();
        const total = (convs || []).reduce((acc, c) => acc + (c.no_leidos || 0) + (c.permisos_pendientes || 0), 0);
        const badgeEl = document.getElementById("badge-admin-no-leidos");
        if (badgeEl) {
            if (total > 0) {
                badgeEl.textContent = total;
                badgeEl.style.display = "inline-block";
            } else {
                badgeEl.style.display = "none";
            }
        }
    } catch(e) {}
}

// ==============================================================================
// PASO 2: SELLADO DE SOLICITUDES / ACUERDOS EN RRHH
// ==============================================================================
async function sellarSolicitudAdminActual() {
    if (!adminChatState.esAdmin || !adminChatState.chatActual) return;
    const conv = adminChatState.chatActual;
    const u = chatState.usuario || {};
    const miId = String(u.id_empleado || "101").trim();
    const miNombre = u.nombre_completo || u.nombre || "Ana Lilia Villarreal";

    let estatus = "ATENDIDO";
    let nota = "";

    if (typeof Swal !== 'undefined') {
        const res = await Swal.fire({
            title: '✅ Sellar Solicitud RRHH',
            html: `
                <div style="text-align: left;">
                    <p style="font-size: 13px; color: #475569; margin-bottom: 10px;">
                        Colaborador: <b>${conv.nombre}</b>
                    </p>
                    <label style="font-size: 12px; font-weight: 700; color: #334155; display: block; margin-bottom: 4px;">Estatus de resolución:</label>
                    <select id="swal-rh-estatus" style="width: 100%; padding: 8px; border: 1px solid #cbd5e1; border-radius: 8px; margin-bottom: 10px; font-size: 13px;">
                        <option value="AUTORIZADO">✅ Autorizado</option>
                        <option value="ATENDIDO">📋 Atendido / Archivado</option>
                        <option value="RECHAZADO">❌ No Autorizado</option>
                    </select>
                    <label style="font-size: 12px; font-weight: 700; color: #334155; display: block; margin-bottom: 4px;">Nota / Acuerdo oficial:</label>
                    <textarea id="swal-rh-nota" rows="3" placeholder="Ej. Justificante recibido y registrado en asistencia / Permiso autorizado..." style="width: 100%; padding: 8px; border: 1px solid #cbd5e1; border-radius: 8px; font-size: 13px; box-sizing: border-box;"></textarea>
                </div>
            `,
            showCancelButton: true,
            confirmButtonText: 'Sellar y Notificar',
            cancelButtonText: 'Cancelar',
            confirmButtonColor: '#10b981',
            preConfirm: () => {
                const est = document.getElementById("swal-rh-estatus")?.value || "ATENDIDO";
                const txt = (document.getElementById("swal-rh-nota")?.value || "").trim();
                if (!txt) {
                    Swal.showValidationMessage("Por favor escribe la nota o resolución.");
                    return false;
                }
                return { estatus: est, nota: txt };
            }
        });
        if (!res.isConfirmed) return;
        estatus = res.value.estatus;
        nota = res.value.nota;
    } else {
        nota = prompt("Nota o resolución de RRHH:") || "";
        if (!nota.trim()) return;
    }

    try {
        const resp = await fetch(`${CHAT_API_URL}/api/chat-admin/cerrar-solicitud/${encodeURIComponent(conv.id_empleado)}`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                autor_id: miId,
                autor_nombre: miNombre,
                estatus: estatus,
                nota: nota
            })
        });
        if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
        const data = await resp.json();

        if (data.mensaje && !adminChatState.mensajes.some(m => m.id === data.mensaje.id)) {
            adminChatState.mensajes.push(data.mensaje);
            renderizarMensajesAdmin();
        }
        conv.estado_atencion = 'ATENDIDO';
        conv.ultimo_mensaje = data.mensaje?.mensaje || conv.ultimo_mensaje;
        renderizarListaAdmin();
    } catch (e) {
        console.error("Error al sellar solicitud RH:", e);
        alert("No se pudo sellar la solicitud.");
    }
}

async function verMetricasRRHH() {
    try {
        const base = (typeof CHAT_API_URL !== 'undefined' && CHAT_API_URL) || (typeof API_URL !== 'undefined' && API_URL) || '';
        const resp = await fetch(`${base}/api/chat-admin/metricas-mes`);
        if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
        const data = await resp.json();

        const filasHtml = (data.registros && data.registros.length > 0)
            ? data.registros.map(r => `
                <tr onclick="irAChatDesdeFolioRH('${String(r.id_empleado || '').replace(/'/g, '')}', ${Number(r.id_mensaje || 0)})"
                    title="Clic para abrir el chat completo con ${r.colaborador}"
                    style="border-bottom: 1px solid #e2e8f0; text-align: left; font-size: 12px; cursor: pointer; transition: background 0.15s;"
                    onmouseover="this.style.background='#eef2ff'" onmouseout="this.style.background='transparent'">
                    <td style="padding: 7px 8px; font-weight: 800; color: #4f46e5; white-space: nowrap; text-decoration: underline;">${r.folio}</td>
                    <td style="padding: 7px 8px; color: #1e293b;">${r.colaborador}</td>
                    <td style="padding: 7px 8px; color: #334155;">${r.detalle}</td>
                    <td style="padding: 7px 8px; color: #64748b; white-space: nowrap;">${r.fecha}</td>
                </tr>
            `).join("")
            : `<tr><td colspan="4" style="padding: 16px; text-align: center; color: #64748b; font-size: 12.5px;">Aún no hay solicitudes selladas en este mes.</td></tr>`;

        const html = `
            <div style="text-align: left;">
                <p style="font-size: 12px; color: #64748b; margin: 0 0 10px 0;">
                    💡 Haz clic en cualquier <b>Folio</b> para abrir el chat completo de ese colaborador y revisar los antecedentes.
                </p>
                <div style="display: flex; gap: 10px; margin-bottom: 14px;">
                    <div style="flex: 1; background: #ecfdf5; border: 1px solid #a7f3d0; border-radius: 10px; padding: 10px; text-align: center;">
                        <div style="font-size: 22px; font-weight: 800; color: #059669;">${data.atendidos_mes}</div>
                        <div style="font-size: 11px; font-weight: 700; color: #065f46;">Atendidos / Sellados (${data.mes})</div>
                    </div>
                    <div style="flex: 1; background: #fffbeb; border: 1px solid #fde68a; border-radius: 10px; padding: 10px; text-align: center;">
                        <div style="font-size: 22px; font-weight: 800; color: #d97706;">${data.pendientes_hoy}</div>
                        <div style="font-size: 11px; font-weight: 700; color: #92400e;">Pendientes por atender</div>
                    </div>
                </div>
                <div style="max-height: 280px; overflow-y: auto; border: 1px solid #e2e8f0; border-radius: 8px;">
                    <table style="width: 100%; border-collapse: collapse;">
                        <thead style="background: #f8fafc; position: sticky; top: 0;">
                            <tr style="font-size: 11px; color: #475569; text-align: left; border-bottom: 1px solid #cbd5e1;">
                                <th style="padding: 7px 8px;">Folio</th>
                                <th style="padding: 7px 8px;">Colaborador</th>
                                <th style="padding: 7px 8px;">Resolución / Nota</th>
                                <th style="padding: 7px 8px;">Fecha</th>
                            </tr>
                        </thead>
                        <tbody>${filasHtml}</tbody>
                    </table>
                </div>
            </div>
        `;

        if (typeof Swal !== 'undefined') {
            Swal.fire({
                title: '📊 Métricas de RRHH',
                html: html,
                width: 680,
                confirmButtonText: 'Cerrar',
                confirmButtonColor: '#6366f1'
            });
        }
    } catch (e) {
        console.error("Error cargando métricas RRHH:", e);
        alert("No se pudieron cargar las métricas de RRHH.");
    }
}

async function irAChatDesdeFolioRH(idEmpleado, idMensaje) {
    if (typeof Swal !== 'undefined') Swal.close();
    if (!idEmpleado) return;

    const conv = (adminChatState.conversaciones || []).find(
        c => String(c.id_empleado) === String(idEmpleado)
    );
    if (conv) {
        await seleccionarAdminChat(conv);
        if (idMensaje) {
            setTimeout(() => {
                const el = document.getElementById(`admin-folio-${idMensaje}`);
                if (el) {
                    el.scrollIntoView({ behavior: 'smooth', block: 'center' });
                    el.style.boxShadow = '0 0 0 3px #818cf8, 0 4px 20px rgba(99, 102, 241, 0.5)';
                    setTimeout(() => {
                        el.style.boxShadow = '0 3px 10px rgba(0,0,0,0.2)';
                    }, 2200);
                }
            }, 150);
        }
    }
}
