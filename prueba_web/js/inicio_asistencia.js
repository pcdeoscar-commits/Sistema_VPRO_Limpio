// ==============================================================================
// MÓDULO: inicio_asistencia.js
// 4-5. Módulo Inicio, notificaciones, reloj, kiosco, asistencia
// Líneas originales: 572–1252 de script.js
// ==============================================================================

// ==========================================
// 4. MÓDULO INICIO (NOTIFICACIONES Y ASISTENCIA)
// ==========================================
function formatearFechaLocal(d) {
    const year = d.getFullYear();
    const month = String(d.getMonth() + 1).padStart(2, '0');
    const day = String(d.getDate()).padStart(2, '0');
    return `${year}-${month}-${day}`;
}

function obtenerRangoSemanaActual() {
    const ahora = new Date();
    const dias = [];
    const diasNombres = ["Domingo", "Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado"];

    // 🗓️ Ventana móvil de los últimos 7 días con HOY arriba (orden descendente: hoy -> hace 6 días)
    for (let i = 0; i < 7; i++) {
        const d = new Date(ahora.getFullYear(), ahora.getMonth(), ahora.getDate() - i);
        dias.push({
            dateObj: d,
            iso: formatearFechaLocal(d),
            diaSemanaIdx: d.getDay(),
            nombreDia: diasNombres[d.getDay()],
            esHoy: (i === 0),
            display: `${String(d.getDate()).padStart(2, '0')}/${String(d.getMonth() + 1).padStart(2, '0')}/${d.getFullYear()}`
        });
    }
    return {
        inicio: dias[6],  // fecha más antigua (hace 6 días)
        fin: dias[0],     // fecha más reciente (hoy)
        lunes: dias[6],   // retrocompatibilidad para fecha_inicio
        domingo: dias[0], // retrocompatibilidad para fecha_fin
        dias
    };
}

function obtenerEstiloNotifOP(estado) {
    const est = (estado || 'PENDIENTE').toUpperCase();
    
    // 1. 🟥 Reporte de Incidencias Pendiente (Rojo Alerta)
    if (est.includes('INCIDENCIA')) {
        return {
            colorTexto: '#b91c1c',
            colorFondo: '#fff5f5',
            colorBorde: '#fecaca',
            bordeIzq: '#dc2626',
            badgeBg: '#fee2e2',
            badgeColor: '#991b1b',
            badgeBorder: '#f87171',
            icono: 'ph-warning-circle',
            etiqueta: '⚠️ Reporte de Incidencias Pendiente',
            descripcion: 'Hardware recibido en bodega. Falta capturar tu bitácora operativa.'
        };
    }
    
    // 2. 🟦 En Tránsito / Despachado (Azul Operativo)
    if (est.includes('DESPACHADO') || est.includes('TRANSITO')) {
        return {
            colorTexto: '#1d4ed8',
            colorFondo: '#eff6ff',
            colorBorde: '#bfdbfe',
            bordeIzq: '#2563eb',
            badgeBg: '#dbeafe',
            badgeColor: '#1e40af',
            badgeBorder: '#60a5fa',
            icono: 'ph-truck',
            etiqueta: '🚚 En Evento / Retorno Pendiente',
            descripcion: 'Equipo despachado en campo. Pendiente de entrega en Bodega (Check-in).'
        };
    }

    // 3. 🟪 Pendiente de Equipo / Crew para el Productor o Coordinador (Púrpura / Morado)
    if (est.includes('CREW') || est.includes('EQUIPO')) {
        return {
            colorTexto: '#6d28d9',
            colorFondo: '#f5f3ff',
            colorBorde: '#ddd6fe',
            bordeIzq: '#7c3aed',
            badgeBg: '#ede9fe',
            badgeColor: '#5b21b6',
            badgeBorder: '#a78bfa',
            icono: 'ph-users-three',
            etiqueta: '👥 Incidencias Pendientes en Crew',
            descripcion: 'Check-in concluido en bodega. Hay colaboradores con reporte de incidencias pendiente.'
        };
    }

    // 4. 🩵 OP Rehabilitada (Teal / Cian)
    if (est.includes('REHABILITADA')) {
        return {
            colorTexto: '#0f766e',
            colorFondo: '#f0fdfa',
            colorBorde: '#99f6e4',
            bordeIzq: '#0d9488',
            badgeBg: '#ccfbf1',
            badgeColor: '#115e59',
            badgeBorder: '#5eead4',
            icono: 'ph-lock-key-open',
            etiqueta: '🔓 OP Rehabilitada (Edición Activa)',
            descripcion: 'Coordinación abrió la OP para modificaciones de último minuto.'
        };
    }

    // 5. 🟩 Completada / Liberada (Verde)
    if (est.includes('RECIBIDO') || est.includes('LIBERAD') || est.includes('COMPLETA')) {
        return {
            colorTexto: '#15803d',
            colorFondo: '#f0fdf4',
            colorBorde: '#bbf7d0',
            bordeIzq: '#16a34a',
            badgeBg: '#dcfce7',
            badgeColor: '#166534',
            badgeBorder: '#4ade80',
            icono: 'ph-check-circle',
            etiqueta: '✅ Todo al Día / Liberada',
            descripcion: 'Hardware entregado e incidencias reportadas correctamente.'
        };
    }

    // 6. 🟧 Salida Pendiente en Bodega (Ámbar / Naranja)
    return {
        colorTexto: '#b45309',
        colorFondo: '#fffbeb',
        colorBorde: '#fde68a',
        bordeIzq: '#d97706',
        badgeBg: '#fef3c7',
        badgeColor: '#92400e',
        badgeBorder: '#f59e0b',
        icono: 'ph-box-arrow-up',
        etiqueta: '📦 Salida Pendiente en Bodega',
        descripcion: 'Aún no acudes a Bodega a retirar el hardware asignado.'
    };
}

async function cargarDatosInicio() {
    if (!usuarioLogueado) return;

    // Auto-apertura si se proviene de una alerta del Chat de Administración
    try {
        const urlP = new URLSearchParams(window.location.search);
        const urlEmp = urlP.get('dictaminar_emp');
        const urlPer = urlP.get('dictaminar_permiso');
        if (urlEmp && urlPer && !window._dictamenUrlProcesado) {
            window._dictamenUrlProcesado = true;
            setTimeout(() => {
                if (typeof abrirDictamenPermisoDesdeNotif === 'function') {
                    abrirDictamenPermisoDesdeNotif(urlEmp, parseInt(urlPer));
                }
            }, 600);
        }
    } catch(e) {}
    actualizarVisibilidadAgendaDrive();
    actualizarMonitorAccesosCEO();

    // Foto de perfil del empleado en banner de inicio
    const elFotoInicio = document.getElementById("inicio-foto-empleado");
    if (elFotoInicio) {
        const idEmp = String(usuarioLogueado.id_empleado || '000').trim();
        elFotoInicio.src = usuarioLogueado.foto_url || `${API_URL}/fotos/${idEmp}.jpg`;
    }

    // ══════════════════════════════════════════════════════════════════
    // CENTRO DE NOTIFICACIONES — Sistema de Dropdowns por Categoría
    // Categorías: Transfer, OPs/Checkout, Licencia, Docs oficiales,
    //             Vacaciones disponibles, Gastos sin comprobar
    // ══════════════════════════════════════════════════════════════════
    const contenedorNotif = document.getElementById("inicio-notificaciones");
    if (contenedorNotif) {
        contenedorNotif.innerHTML = `<div style="text-align:center;color:#94a3b8;padding:12px;font-size:13px;">⏳ Cargando notificaciones...</div>`;

        try {
            const idEmp = usuarioLogueado.id_empleado;

            // Identificar rol y puesto del colaborador
            const rolUser = (usuarioLogueado?.rol || '').toUpperCase().trim();
            const puestoUser = (usuarioLogueado?.puesto || '').toUpperCase().trim();
            const idUser = String(idEmp || '').trim();

            // Determinar si el usuario tiene rol administrativo o directivo
            const esAdminRH = (typeof esUsuarioAutorizadoDireccion === 'function' && esUsuarioAutorizadoDireccion()) || 
                              ((usuarioLogueado?.rol || '').toUpperCase().includes('ADMIN')) ||
                              ((usuarioLogueado?.puesto || '').toUpperCase().includes('ADMIN'));

            // Identificar roles de Coordinador y Productor
            const esCoordinador = rolUser === 'COORDINADOR' || rolUser.includes('COORDINADOR') || rolUser.includes('COORDINACION') ||
                                  puestoUser.includes('COORDINADOR') || puestoUser.includes('COORDINACION') ||
                                  idUser === '124' || idUser === '000';

            const esProductor = rolUser === 'PRODUCTOR' || rolUser.includes('PRODUCTOR') ||
                                puestoUser.includes('PRODUCTOR') ||
                                idUser === '107' || idUser === '119';

            const esCoordOProductor = esCoordinador || esProductor;

            const esJefeDanos = esAdminRH || esProductor || ['203'].includes(idUser);
            const esSupervisionTaller = esAdminRH || esCoordOProductor || ['203'].includes(idUser);
            const esSeguimientoMantenimiento = true;

            // Lanzar todas las peticiones en paralelo
            const [resTrans, resCheck, resAlertas, resVac, resGastos, resPermisosPend, resDanosTodos, resOpsSinConv, resMisPermisos, resAclaracionesPend, resSoporteTI, resResumenTaller] = await Promise.allSettled([
            fetch(`${API_URL}/api/transferencias/pendientes_notificacion/${idEmp}`),
            fetch(`${API_URL}/api/checkout/pendientes/${idEmp}/${encodeURIComponent(usuarioLogueado.nombre_completo || usuarioLogueado.nombre || '')}?rol=${encodeURIComponent(rolUser)}`),
            fetch(`${API_URL}/api/rh/alertas?id_empleado=${idEmp}`),
            fetch(`${API_URL}/api/rh/vacaciones/${idEmp}`),
            fetch(`${API_URL}/api/gastos/pendientes-auditoria`),
            esAdminRH ? fetch(`${API_URL}/api/rh/permisos/pendientes`) : Promise.resolve({ ok: false }),
            esSeguimientoMantenimiento ? fetch(`${API_URL}/api/inventario/radar-danos?id_empleado=${encodeURIComponent(idEmp)}&rol=${encodeURIComponent(rolUser)}&solo_asignados=true`) : Promise.resolve({ ok: false }),
            esCoordOProductor ? fetch(`${API_URL}/api/eventos/pendientes-convocados`) : Promise.resolve({ ok: false }),
            fetch(`${API_URL}/api/rh/permisos?id_empleado=${idEmp}`),
            esAdminRH ? fetch(`${API_URL}/api/asistencia/aclaraciones?estatus=PENDIENTE`) : Promise.resolve({ ok: false }),
            idUser === '202' ? fetch(`${API_URL}/api/inventario/soporte-ti/pendientes?id_empleado=${encodeURIComponent(idUser)}`) : Promise.resolve({ ok: false }),
            esSupervisionTaller ? fetch(`${API_URL}/api/inventario/mantenimiento/resumen-supervision`) : Promise.resolve({ ok: false })
        ]);

        let soporteTIData = { total: 0, total_preventivos: 0, total_reparaciones: 0, preventivos: [], reparaciones: [] };
        try {
            if (idUser === '202' && resSoporteTI?.status === 'fulfilled' && resSoporteTI.value.ok) {
                soporteTIData = await resSoporteTI.value.json();
            }
        } catch (e) { console.error("Error Soporte TI pendientes:", e); }
        window._soporteTIPendientes202 = soporteTIData;

        // ── Helper: construir tarjeta-grupo tipo accordion/dropdown ──────
        let _notifUID = 0;
        function buildDropdownCard({ icon, color, bg, border, titulo, badge, badgeColor, items, renderItem, defaultOpen = false }) {
            if (!items || items.length === 0) return '';
            const uid = `notif-drop-${++_notifUID}`;
            const itemsHtml = items.map((it, idx) => renderItem(it, idx)).join('');
            return `
            <div class="notif-dropdown-card" style="background:${bg}; border-left:4px solid ${border}; border-radius:10px; margin-bottom:10px; box-shadow:0 2px 6px rgba(0,0,0,0.06); overflow:hidden;">
                <div onclick="toggleNotifDropdown('${uid}')" style="display:flex; align-items:center; gap:14px; padding:14px 18px; cursor:pointer; user-select:none;">
                    <div style="width:42px;height:42px;border-radius:8px;background:${color};color:white;display:flex;align-items:center;justify-content:center;font-size:22px;flex-shrink:0;">
                        <i class="ph ${icon}"></i>
                    </div>
                    <div style="flex:1;">
                        <div style="font-size:14px;font-weight:700;color:#1e293b;">${titulo}</div>
                    </div>
                    <span style="background:${badgeColor||border};color:white;border-radius:20px;padding:3px 11px;font-size:12px;font-weight:700;margin-right:6px;">${badge}</span>
                    <i class="ph ph-caret-down" id="${uid}-caret" style="font-size:18px;color:${color};transition:transform .25s;${defaultOpen ? 'transform:rotate(180deg);' : ''}"></i>
                </div>
                <div id="${uid}" style="display:${defaultOpen ? 'block' : 'none'}; border-top:1px solid rgba(0,0,0,0.07); padding:8px 14px 12px;">
                    ${itemsHtml}
                </div>
            </div>`;
        }

        let gruposHtml = [];
        // ── 🚨 ALERTA EXCLUSIVA: OPs nuevas sin personal convocado (COORDINADOR / PRODUCTOR) ──
        if (esCoordOProductor && resOpsSinConv && resOpsSinConv.status === 'fulfilled' && resOpsSinConv.value.ok) {
            try {
                const opsSinConv = await resOpsSinConv.value.json();
                if (Array.isArray(opsSinConv) && opsSinConv.length > 0) {
                    gruposHtml.push(buildDropdownCard({
                        icon: 'ph-users-three',
                        color: '#dc2626', bg: '#fef2f2', border: '#ef4444',
                        titulo: '🚨 OPs Nuevas pendientes de Convocatoria de Personal',
                        badge: `${opsSinConv.length} por convocar`,
                        badgeColor: '#dc2626',
                        items: opsSinConv,
                        renderItem: (op) => `
                            <div style="display:flex; align-items:center; justify-content:space-between; gap:12px; padding:11px 13px; border-radius:8px; margin-bottom:6px; background:#ffffff; border:1px solid #fee2e2; box-shadow:0 1px 3px rgba(0,0,0,0.04); flex-wrap:wrap;">
                                <div style="flex:1; min-width:240px;">
                                    <div style="font-size:13.5px; font-weight:700; color:#991b1b; display:flex; align-items:center; gap:6px;">
                                        <i class="ph ph-warning-circle" style="color:#ef4444; font-size:17px;"></i> OP-${op.folio || op.id_evento} | ${op.cliente || 'Sin Cliente'}
                                    </div>
                                    <div style="font-size:12.5px; font-weight:600; color:#1e293b; margin-top:2px;">
                                        ${op.nombre_evento || 'Evento sin nombre'}
                                    </div>
                                    <div style="font-size:11.5px; color:#64748b; margin-top:3px; display:flex; gap:14px; flex-wrap:wrap;">
                                        <span>✍️ <b>Elaboró:</b> ${op.elabora || 'Administración'}</span>
                                        <span>🎬 <b>Productor:</b> ${op.resp_de_produccion || 'Por asignar'}</span>
                                        <span>📅 <b>Fecha Evento:</b> ${op.fec_del_evento || 'Por definir'}</span>
                                    </div>
                                </div>
                                <div>
                                    <button type="button" onclick="abrirOPEspecifica(${op.id_evento})" 
                                            style="background:#dc2626; color:white; border:none; padding:8px 14px; border-radius:6px; font-size:12px; font-weight:700; cursor:pointer; display:inline-flex; align-items:center; gap:6px; box-shadow:0 2px 5px rgba(220,38,38,0.25); transition:background .15s;"
                                            onmouseover="this.style.background='#b91c1c'" onmouseout="this.style.background='#dc2626'">
                                        <i class="ph ph-user-plus" style="font-size:16px;"></i> Asignar Personal
                                    </button>
                                </div>
                            </div>`
                    }));
                }
            } catch (e) {
                console.error("Error al procesar OPs pendientes de convocados:", e);
            }
        }

        // ── ⭐ ACCESO DESTACADO: Chat Operativo de OPs (WhatsApp) ─────────────
        gruposHtml.push(`
            <div class="notif-card-chat-op" style="background: linear-gradient(135deg, #064e3b 0%, #0f766e 100%); border-left: 5px solid #10b981; border-radius: 12px; margin-bottom: 14px; box-shadow: 0 4px 14px rgba(16, 185, 129, 0.25); padding: 14px 18px; color: white;">
                <div style="display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap;">
                    <div style="display: flex; align-items: center; gap: 14px; flex: 1; min-width: 220px;">
                        <div style="width: 44px; height: 44px; border-radius: 10px; background: rgba(255, 255, 255, 0.18); backdrop-filter: blur(4px); color: white; display: flex; align-items: center; justify-content: center; font-size: 24px; flex-shrink: 0; box-shadow: 0 2px 6px rgba(0,0,0,0.15);">
                            <i class="ph ph-chat-teardrop-dots"></i>
                        </div>
                        <div>
                            <div style="font-size: 15px; font-weight: 700; color: #ffffff; display: flex; align-items: center; gap: 8px;">
                                💬 Chat Operativo de OPs
                                <span style="background: #10b981; color: #064e3b; font-size: 10px; font-weight: 800; padding: 2px 8px; border-radius: 10px; letter-spacing: 0.5px;">WHATSAPP OP</span>
                            </div>
                            <div style="font-size: 12px; color: #a7f3d0; margin-top: 3px; line-height: 1.3;">
                                Indicaciones técnicas, enlaces vMix y bitácora de tus eventos asignados
                            </div>
                        </div>
                    </div>
                    <div style="display: flex; gap: 8px; flex-wrap: wrap; align-items: center;">
                        <button onclick="abrirModalSolicitarPermisoInicio()" 
                                title="Solicitar permiso de ausencia, médico o vacaciones a Administración"
                                style="background: rgba(255,255,255,0.22); border: 1.5px solid rgba(255,255,255,0.45); color: #ffffff; padding: 9px 15px; border-radius: 8px; cursor: pointer; font-weight: 700; font-size: 13px; display: inline-flex; align-items: center; gap: 7px; backdrop-filter: blur(6px); box-shadow: 0 2px 6px rgba(0,0,0,0.12); transition: all 0.2s ease;"
                                onmouseover="this.style.background='rgba(255,255,255,0.32)'" onmouseout="this.style.background='rgba(255,255,255,0.22)'">
                            <i class="ph ph-calendar-plus" style="font-size: 17px; color: #fde047;"></i> 📝 Solicitar Permiso / Ausencia
                        </button>
                        ${idUser === '202' ? `
                        <button onclick="abrirModalSoporteTI202()" 
                                title="Equipos para mantenimiento programado (<= 3 días) y reparaciones asignadas a TI"
                                style="background: rgba(255,255,255,0.20); border: 1px solid rgba(255,255,255,0.38); color: #ffffff; padding: 9px 13px; border-radius: 8px; cursor: pointer; font-weight: 700; font-size: 12.5px; display: inline-flex; align-items: center; gap: 6px; backdrop-filter: blur(4px); transition: all 0.2s ease;">
                            <i class="ph ph-laptop" style="font-size: 16px; color: #67e8f9;"></i> 💻 Soporte TI
                            <span id="badge-soporte-ti-202" style="background: ${soporteTIData.total > 0 ? '#ef4444' : 'rgba(255,255,255,0.28)'}; color: #ffffff; font-size: 11px; font-weight: 800; padding: 1px 7px; border-radius: 999px; margin-left: 2px; box-shadow: 0 1px 3px rgba(0,0,0,0.2);">${soporteTIData.total || 0}</span>
                        </button>
                        ` : `
                        <button onclick="window.open('chat.html?arista=soporte', '_blank')" 
                                title="Consultas directas a Sistemas e Internet"
                                style="background: rgba(255,255,255,0.16); border: 1px solid rgba(255,255,255,0.28); color: #ffffff; padding: 9px 13px; border-radius: 8px; cursor: pointer; font-weight: 700; font-size: 12.5px; display: inline-flex; align-items: center; gap: 6px; backdrop-filter: blur(4px); transition: all 0.2s ease;">
                            <i class="ph ph-laptop" style="font-size: 16px; color: #67e8f9;"></i> 💻 Soporte TI
                        </button>
                        `}
                        <button onclick="window.open('chat.html', '_blank')" 
                                style="background: #ffffff; color: #065f46; border: none; padding: 9px 16px; border-radius: 8px; cursor: pointer; font-weight: 700; font-size: 13px; display: inline-flex; align-items: center; gap: 8px; box-shadow: 0 2px 8px rgba(0,0,0,0.15); transition: all 0.2s ease;">
                            <i class="ph ph-chats-circle" style="font-size: 17px; color: #059669;"></i> Entrar a mis Chats <i class="ph ph-arrow-right" style="font-size: 14px;"></i>
                        </button>
                    </div>
                </div>
            </div>
        `);


        // ── A. VPRO Transfer — Archivos pendientes de bajar ──────────────
        try {
            if (resTrans.status === 'fulfilled' && resTrans.value.ok) {
                const dataTrans = await resTrans.value.json();
                const pendientes = dataTrans?.pendientes || [];
                if (pendientes.length > 0) {
                    const cant = pendientes.length;
                    gruposHtml.push(`
                        <div class="notif-card-transfer" style="background:#eff6ff; border-left:4px solid #3b82f6; border-radius:10px; margin-bottom:12px; box-shadow:0 2px 6px rgba(0,0,0,0.06); padding:14px 18px; display:flex; align-items:center; justify-content:space-between; gap:16px; flex-wrap:wrap;">
                            <div style="display:flex; align-items:center; gap:14px; flex:1; min-width:280px;">
                                <div style="width:44px; height:44px; border-radius:8px; background:#2563eb; color:white; display:flex; align-items:center; justify-content:center; font-size:24px; flex-shrink:0; box-shadow:0 2px 6px rgba(37,99,235,0.3);">
                                    <i class="ph ph-cloud-arrow-down"></i>
                                </div>
                                <div>
                                    <div style="font-size:15px; font-weight:700; color:#1e3a8a;">
                                        En buzón hay <span style="background:#2563eb; color:white; padding:2px 8px; border-radius:12px; font-size:13px; font-weight:800;">${cant}</span> archivo${cant !== 1 ? 's' : ''} por descargar
                                    </div>
                                    <div style="font-size:12px; color:#b45309; background:#fffbeb; border:1px solid #fde68a; padding:3px 8px; border-radius:6px; display:inline-flex; align-items:center; gap:6px; margin-top:6px; font-weight:600;">
                                        ⚠️ <b>RECUERDA:</b> Los archivos permanecerán por solo 24 hrs. después que los has bajado
                                    </div>
                                </div>
                            </div>
                            <div>
                                <button onclick="cambiarVista('vista-transferencias'); cambiarPestanaTransferencias('recibidos');" 
                                        style="background:#2563eb; color:white; border:none; padding:10px 18px; border-radius:8px; cursor:pointer; font-weight:700; font-size:13.5px; display:inline-flex; align-items:center; gap:8px; box-shadow:0 3px 8px rgba(37,99,235,0.35); transition:all 0.2s ease;">
                                    <i class="ph ph-tray" style="font-size:18px;"></i> Ir a buzón <i class="ph ph-arrow-right" style="font-size:15px;"></i>
                                </button>
                            </div>
                        </div>
                    `);
                }
            }
        } catch(e) { console.error('Transfer notif:', e); }

        // ── 🛠️ SEGUIMIENTO DE EQUIPOS DAÑADOS Y MANTENIMIENTOS PREVENTIVOS ──────
        try {
            if (esSeguimientoMantenimiento && resDanosTodos.status === 'fulfilled' && resDanosTodos.value.ok) {
                const danosActivos = await resDanosTodos.value.json();
                if (Array.isArray(danosActivos) && danosActivos.length > 0) {
                    const esTicketPreventivo = (d) => {
                        const tipo = String(d?.TIPO_MANTENIMIENTO || '').toUpperCase().trim();
                        const folio = String(d?.FOLIO || '').toUpperCase().trim();
                        const numServ = String(d?.NUM_SERVICIO || '').toUpperCase().trim();
                        return tipo === 'PREVENTIVO' || folio === 'RUTINA_PREVENTIVA' || numServ.startsWith('REP-PRV-');
                    };

                    const fallasCorrectivas = danosActivos.filter(d => !esTicketPreventivo(d));
                    const serviciosPreventivos = danosActivos.filter(d => esTicketPreventivo(d));

                    if (fallasCorrectivas.length > 0) {
                        gruposHtml.push(buildDropdownCard({
                            icon: 'ph-wrench',
                            color: '#dc2626',
                            bg: '#fef2f2',
                            border: '#ef4444',
                            titulo: esJefeDanos ? '🛠️ Reportes de Equipos Dañados y Taller (Seguimiento Global)' : '🛠️ Mis Equipos Dañados Reportados (Seguimiento)', 
                            badge: `${fallasCorrectivas.length} equipo${fallasCorrectivas.length !== 1 ? 's' : ''}`,
                            badgeColor: '#dc2626',
                            items: fallasCorrectivas,
                            renderItem: (d) => `
                                <div style="display:flex; align-items:center; justify-content:space-between; gap:12px; padding:12px 14px; border-bottom:1px solid #fee2e2; background:white; border-radius:8px; margin-bottom:8px; box-shadow:0 1px 3px rgba(0,0,0,0.05); flex-wrap:wrap;">
                                    <div style="display:flex; align-items:center; gap:12px; flex:1; min-width:240px;">
                                        <div style="width:38px; height:38px; border-radius:8px; background:#fee2e2; color:#b91c1c; display:flex; align-items:center; justify-content:center; font-size:20px; flex-shrink:0;">
                                            <i class="ph ph-warning-octagon"></i>
                                        </div>
                                        <div>
                                            <div style="font-size:13.5px; font-weight:700; color:#0f172a;">
                                                ${d.EQUIPO || d.ID} 
                                                <span style="font-size:11px; font-family:monospace; font-weight:700; color:#2563eb; background:#eff6ff; padding:2px 6px; border-radius:4px; margin-left:4px;">${d.ID}</span>
                                                <span style="font-size:10.5px; font-weight:700; color:#b91c1c; background:#fee2e2; padding:2px 6px; border-radius:4px; margin-left:4px;">${d.ESTADO || 'EN REVISIÓN'}</span>
                                            </div>
                                            <div style="font-size:12px; color:#475569; margin-top:3px; line-height:1.3;">
                                                <b>Falla detectada:</b> "${d.FALLA || 'Sin detalle registrado'}"
                                            </div>
                                            <div style="font-size:11.5px; color:#64748b; margin-top:2px;">
                                                Reportó: <b>${d['REPORTÓ'] || 'Personal'}</b> (${d.DEPARTAMENTO || 'General'}) • Fecha: <b>${d.FECHA_REPORTE ? String(d.FECHA_REPORTE).substring(0, 10) : 'N/A'}</b>
                                                ${d.ENCARGADO && d.ENCARGADO !== 'Sin Asignar' ? `<span style="background:#eff6ff; color:#1d4ed8; border:1px solid #bfdbfe; padding:1px 6px; border-radius:4px; font-weight:700; margin-left:6px;">🎯 Atiende: ${d.ENCARGADO}</span>` : ''}
                                            </div>
                                        </div>
                                    </div>
                                    <div style="display:flex; align-items:center; gap:8px;">
                                        <button type="button" onclick="irASeguimientoTaller('${d.ID}', '${d.NUM_SERVICIO}')" 
                                                style="background:#dc2626; color:white; border:none; padding:8px 14px; border-radius:6px; cursor:pointer; font-weight:700; font-size:12px; display:inline-flex; align-items:center; gap:6px; box-shadow:0 2px 4px rgba(220,38,38,0.25); transition:all .15s;"
                                                onmouseover="this.style.background='#b91c1c'" onmouseout="this.style.background='#dc2626'">
                                            <i class="ph ph-wrench" style="font-size:14px;"></i> Dar Seguimiento en Taller ➔
                                        </button>
                                    </div>
                                </div>
                            `
                        }));
                    }

                    if (serviciosPreventivos.length > 0) {
                        gruposHtml.push(buildDropdownCard({
                            icon: 'ph-calendar-check',
                            color: '#4f46e5',
                            bg: '#eef2ff',
                            border: '#6366f1',
                            titulo: esJefeDanos ? '🗓️ Mantenimiento Preventivo Programado (Seguimiento Global)' : '🗓️ Mis Equipos en Mantenimiento Preventivo Programado',
                            badge: `${serviciosPreventivos.length} servicio${serviciosPreventivos.length !== 1 ? 's' : ''}`,
                            badgeColor: '#4f46e5',
                            items: serviciosPreventivos,
                            renderItem: (d) => `
                                <div style="display:flex; align-items:center; justify-content:space-between; gap:12px; padding:12px 14px; border-bottom:1px solid #e0e7ff; background:white; border-radius:8px; margin-bottom:8px; box-shadow:0 1px 3px rgba(0,0,0,0.05); flex-wrap:wrap;">
                                    <div style="display:flex; align-items:center; gap:12px; flex:1; min-width:240px;">
                                        <div style="width:38px; height:38px; border-radius:8px; background:#e0e7ff; color:#4338ca; display:flex; align-items:center; justify-content:center; font-size:20px; flex-shrink:0;">
                                            <i class="ph ph-calendar-check"></i>
                                        </div>
                                        <div>
                                            <div style="font-size:13.5px; font-weight:700; color:#0f172a;">
                                                ${d.EQUIPO || d.ID}
                                                <span style="font-size:11px; font-family:monospace; font-weight:700; color:#2563eb; background:#eff6ff; padding:2px 6px; border-radius:4px; margin-left:4px;">${d.ID}</span>
                                                <span style="font-size:10.5px; font-weight:700; color:#4338ca; background:#e0e7ff; padding:2px 6px; border-radius:4px; margin-left:4px;">${d.ESTADO || 'EN MANTENIMIENTO'}</span>
                                                <span style="font-size:10px; font-weight:700; color:#6d28d9; background:#f3e8ff; padding:2px 6px; border-radius:4px; margin-left:4px;">PREVENTIVO</span>
                                            </div>
                                            <div style="font-size:12px; color:#475569; margin-top:3px; line-height:1.3;">
                                                <b>Servicio programado:</b> "${d.FALLA || 'Mantenimiento preventivo programado'}"
                                            </div>
                                            <div style="font-size:11.5px; color:#64748b; margin-top:2px;">
                                                Programó: <b>${d['REPORTÓ'] || 'Personal'}</b> (${d.DEPARTAMENTO || 'General'}) • Fecha: <b>${d.FECHA_REPORTE ? String(d.FECHA_REPORTE).substring(0, 10) : 'N/A'}</b>
                                                ${d.ENCARGADO && d.ENCARGADO !== 'Sin Asignar' ? `<span style="background:#eef2ff; color:#4338ca; border:1px solid #c7d2fe; padding:1px 6px; border-radius:4px; font-weight:700; margin-left:6px;">🎯 Atiende: ${d.ENCARGADO}</span>` : ''}
                                            </div>
                                        </div>
                                    </div>
                                    <div style="display:flex; align-items:center; gap:8px;">
                                        <button type="button" onclick="irASeguimientoTaller('${d.ID}', '${d.NUM_SERVICIO}')" 
                                                style="background:#4f46e5; color:white; border:none; padding:8px 14px; border-radius:6px; cursor:pointer; font-weight:700; font-size:12px; display:inline-flex; align-items:center; gap:6px; box-shadow:0 2px 4px rgba(79,70,229,0.25); transition:all .15s;"
                                                onmouseover="this.style.background='#4338ca'" onmouseout="this.style.background='#4f46e5'">
                                            <i class="ph ph-calendar-check" style="font-size:14px;"></i> Dar Seguimiento en Taller ➔
                                        </button>
                                    </div>
                                </div>
                            `
                        }));
                    }
                }
            }
        } catch(e) { console.error('Danos seguimiento notif:', e); }

        // ── 📡 AVISO COMPACTO DE SUPERVISIÓN (Dirección / Productores / Coordinador) ──
        try {
            if (esSupervisionTaller && resResumenTaller?.status === 'fulfilled' && resResumenTaller.value.ok) {
                const resumen = await resResumenTaller.value.json();
                const enTaller = Array.isArray(resumen.en_taller) ? resumen.en_taller : [];
                const liberados = Array.isArray(resumen.recien_liberados) ? resumen.recien_liberados : [];
                const itemsSupervision = [
                    ...enTaller.map(x => ({ ...x, _tipoResumen: 'EN_TALLER' })),
                    ...liberados.map(x => ({ ...x, _tipoResumen: 'LIBERADO' }))
                ];

                if (itemsSupervision.length > 0) {
                    const partesBadge = [];
                    if (enTaller.length > 0) partesBadge.push(`🔴 ${enTaller.length} en taller`);
                    if (liberados.length > 0) partesBadge.push(`✅ ${liberados.length} liberado${liberados.length > 1 ? 's' : ''}`);

                    const etiquetasEtapa = {
                        'DIAGNOSTICO': 'Diagnóstico',
                        'ESPERA_REFACCION': 'Espera Refacción',
                        'EN_REPARACION': 'En Reparación',
                        'CONTROL_CALIDAD': 'Control de Calidad'
                    };

                    gruposHtml.push(buildDropdownCard({
                        icon: 'ph-traffic-signal',
                        color: enTaller.length > 0 ? '#b45309' : '#15803d',
                        bg: '#f8fafc',
                        border: enTaller.length > 0 ? '#f59e0b' : '#22c55e',
                        titulo: '📋 Estatus de Activos en Taller y Liberaciones (Solo Consulta)',
                        badge: partesBadge.join(' • '),
                        badgeColor: enTaller.length > 0 ? '#d97706' : '#16a34a',
                        defaultOpen: false,
                        items: itemsSupervision,
                        renderItem: (it) => {
                            if (it._tipoResumen === 'LIBERADO') {
                                return `
                                    <div style="display:flex; align-items:center; justify-content:space-between; gap:10px; padding:8px 12px; background:#f0fdf4; border:1px solid #bbf7d0; border-radius:7px; margin-bottom:6px; font-size:12px; flex-wrap:wrap;">
                                        <div>
                                            <span style="font-weight:800; color:#15803d;">✅ LIBERADO (OK)</span>
                                            <b style="color:#0f172a; margin-left:6px;">${it.nombre_equipo || it.id_equipo}</b>
                                            <span style="font-family:monospace; font-size:11px; color:#2563eb; margin-left:4px;">[${it.id_equipo}]</span>
                                            <span style="color:#475569; margin-left:6px;">• Disponible para OPs (Liberó: <b>${it.tecnico || 'Taller'}</b> • ${it.fecha_entrega || 'Hoy'})</span>
                                        </div>
                                    </div>
                                `;
                            }
                            const etapaLbl = etiquetasEtapa[it.etapa] || it.etapa;
                            const notaTxt = it.ultima_nota ? ` • 📝 ${it.ultima_nota}` : '';
                            const fechaTxt = it.fecha_prometida ? ` • 📅 Entrega est.: <b>${it.fecha_prometida}</b>` : '';
                            return `
                                <div style="display:flex; align-items:center; justify-content:space-between; gap:10px; padding:8px 12px; background:white; border:1px solid #e2e8f0; border-radius:7px; margin-bottom:6px; font-size:12px; flex-wrap:wrap;">
                                    <div style="flex:1; min-width:220px;">
                                        <span style="font-weight:800; color:#b91c1c;">🔴 FUERA DE SERVICIO</span>
                                        <b style="color:#0f172a; margin-left:6px;">${it.nombre_equipo || it.id_equipo}</b>
                                        <span style="font-family:monospace; font-size:11px; color:#2563eb; margin-left:4px;">[${it.id_equipo}]</span>
                                        <div style="color:#475569; font-size:11.5px; margin-top:2px;">
                                            Etapa: <b>${etapaLbl}</b> • En manos de: <b style="color:#1e40af;">${it.encargado || 'Sin Asignar'}</b> (${it.dias_en_taller || 0}d)${fechaTxt}${notaTxt}
                                        </div>
                                    </div>
                                    <button type="button" onclick="irASeguimientoTaller('${it.id_equipo}', '${it.ticket}')" style="background:#f1f5f9; color:#334155; border:1px solid #cbd5e1; padding:5px 10px; border-radius:6px; font-size:11px; font-weight:700; cursor:pointer;">
                                        Ver Expediente
                                    </button>
                                </div>
                            `;
                        }
                    }));
                }
            }
        } catch(e) { console.error('Resumen supervision taller:', e); }

        // ── B. OPs convocadas (Checkout e Incidencias por Color) ─────────
        try {
            if (resCheck.status === 'fulfilled' && resCheck.value.ok) {
                const ops = await resCheck.value.json();
                if (ops && ops.length > 0) {
                    const conIncidencias = ops.filter(o => (o.estado || '').includes('INCIDENCIA')).length;
                    
                    let badgeTxt = `${ops.length} OP${ops.length !== 1 ? 's' : ''}`;
                    let badgeCol = '#b45309';
                    if (conIncidencias > 0) {
                        badgeTxt = `${ops.length} OP${ops.length !== 1 ? 's' : ''} (${conIncidencias} con incidencias pendientes)`;
                        badgeCol = '#dc2626';
                    }

                    gruposHtml.push(buildDropdownCard({
                        icon: 'ph-clipboard-text',
                        color: conIncidencias > 0 ? '#dc2626' : '#b45309', 
                        bg: conIncidencias > 0 ? '#fff5f5' : '#fffbeb', 
                        border: conIncidencias > 0 ? '#f87171' : '#d97706',
                        titulo: '📋 Órdenes de Producción asignadas',
                        badge: badgeTxt,
                        badgeColor: badgeCol,
                        items: ops,
                        renderItem: (op) => {
                            const cfg = obtenerEstiloNotifOP(op.estado);
                            const folioTexto = op.folio || op.id_evento || '';
                            const labelTexto = op.label || `OP-${String(folioTexto).padStart(3, '0')}`;
                            return `
                                <div style="display:flex;align-items:center;gap:12px;padding:9px 12px;border-radius:8px;margin-bottom:6px;background:${cfg.colorFondo};border:1px solid ${cfg.colorBorde};border-left:5px solid ${cfg.bordeIzq};box-shadow:0 1px 3px rgba(0,0,0,0.03);transition:all .15s ease;">
                                    <div onclick="abrirCheckoutConOP(${op.id_evento||0}, '${labelTexto.replace(/'/g, "\\'")}')" style="flex:1;cursor:pointer;">
                                        <div style="font-size:13.5px;font-weight:700;color:${cfg.colorTexto};display:flex;align-items:center;gap:7px;flex-wrap:wrap;">
                                            <i class="ph ${cfg.icono}" style="font-size:16px;color:${cfg.bordeIzq};"></i> 
                                            <span>${labelTexto}</span>
                                        </div>
                                        <div style="display:flex;align-items:center;gap:8px;margin-top:4px;flex-wrap:wrap;">
                                            <span style="background:${cfg.badgeBg};color:${cfg.badgeColor};border:1px solid ${cfg.badgeBorder};font-size:11px;font-weight:800;padding:2px 8px;border-radius:12px;display:inline-flex;align-items:center;gap:4px;">
                                                ${cfg.etiqueta}
                                            </span>
                                            <span style="font-size:11.5px;color:#64748b;font-weight:500;">
                                                ${op.descripcion || cfg.descripcion}
                                            </span>
                                        </div>
                                        ${op.faltantes && op.faltantes.length > 0 ? `
                                            <div style="margin-top:6px;font-size:12px;color:#991b1b;background:#fee2e2;border:1px solid #fca5a5;padding:3px 9px;border-radius:6px;display:inline-flex;align-items:center;gap:6px;font-weight:600;">
                                                <i class="ph ph-warning-circle" style="font-size:15px;color:#dc2626;"></i>
                                                <span>⚠️ Falta reporte de incidencias: <b>${op.faltantes.join(', ')}</b></span>
                                            </div>
                                        ` : ''}
                                    </div>
                                    <button type="button" onclick="event.stopPropagation(); window.open('chat.html?folio=${op.folio||op.id_evento}', '_blank');" 
                                            title="Abrir Chat Operativo de esta OP"
                                            style="background:#059669;color:white;border:none;padding:7px 12px;border-radius:6px;font-size:12px;font-weight:700;cursor:pointer;display:inline-flex;align-items:center;gap:5px;flex-shrink:0;box-shadow:0 2px 4px rgba(5,150,105,0.25);transition:background .15s;"
                                            onmouseover="this.style.background='#047857'" onmouseout="this.style.background='#059669'">
                                        <i class="ph ph-chat-teardrop-dots" style="font-size:15px;"></i> Chat OP
                                    </button>
                                </div>
                            `;
                        }
                    }));
                }
            }
        } catch(e) { console.error('Checkout notif:', e); }

        // ── C. Alertas RH: Licencia de manejo + Documentos oficiales ──────
        try {
            if (resAlertas.status === 'fulfilled' && resAlertas.value.ok) {
                const alertas = await resAlertas.value.json();
                const docsAlerta = (alertas || []).filter(a => a.tipo === 'DOCUMENTO_POR_VENCER');
                const licencias  = docsAlerta.filter(a => (a.mensaje||'').toUpperCase().includes('LICENCIA'));
                const otrosDocs  = docsAlerta.filter(a => !(a.mensaje||'').toUpperCase().includes('LICENCIA'));

                // Licencia de manejo/chofer
                const licUrgente = licencias.some(a => a.urgencia === 'ALTA');
                gruposHtml.push(buildDropdownCard({
                    icon: 'ph-steering-wheel',
                    color: licUrgente ? '#dc2626' : '#d97706',
                    bg: licUrgente ? '#fef2f2' : '#fffbeb',
                    border: licUrgente ? '#ef4444' : '#f59e0b',
                    titulo: '🚗 Licencia de manejo — Aviso',
                    badge: licUrgente ? '⚠️ VENCIDA' : 'Vence pronto',
                    badgeColor: licUrgente ? '#dc2626' : '#d97706',
                    items: licencias,
                    renderItem: (a) => `
                        <div onclick="cambiarVista('vista-rh'); setTimeout(()=>activarPestanaRH('expediente'),300);"
                             style="display:flex;align-items:center;gap:10px;padding:9px 6px;border-radius:8px;cursor:pointer;transition:background .15s;"
                             onmouseover="this.style.background='#fee2e2'" onmouseout="this.style.background='transparent'">
                            <i class="ph ph-identification-card" style="font-size:18px;color:${a.urgencia==='ALTA'?'#dc2626':'#d97706'};flex-shrink:0;"></i>
                            <div style="flex:1;">
                                <div style="font-size:13px;font-weight:600;color:#7f1d1d;">${a.mensaje}</div>
                                <div style="font-size:11.5px;color:#991b1b;">👉 Ir a RH → Expediente Digital para actualizar</div>
                            </div>
                            <i class="ph ph-arrow-right" style="color:#dc2626;font-size:16px;flex-shrink:0;"></i>
                        </div>`
                }));

                // Otros documentos oficiales (INE, NSS, etc.)
                gruposHtml.push(buildDropdownCard({
                    icon: 'ph-files',
                    color: '#7c3aed', bg: '#f5f3ff', border: '#8b5cf6',
                    titulo: '📄 Documentos oficiales por vencer',
                    badge: `${otrosDocs.length} doc${otrosDocs.length !== 1 ? 's' : ''}`,
                    badgeColor: '#7c3aed',
                    items: otrosDocs,
                    renderItem: (a) => `
                        <div onclick="cambiarVista('vista-rh'); setTimeout(()=>activarPestanaRH('expediente'),300);"
                             style="display:flex;align-items:center;gap:10px;padding:9px 6px;border-radius:8px;cursor:pointer;transition:background .15s;"
                             onmouseover="this.style.background='#ede9fe'" onmouseout="this.style.background='transparent'">
                            <i class="ph ph-identification-badge" style="font-size:18px;color:#7c3aed;flex-shrink:0;"></i>
                            <div style="flex:1;">
                                <div style="font-size:13px;font-weight:600;color:#4c1d95;">${a.mensaje}</div>
                                <div style="font-size:11.5px;color:#6d28d9;">👉 Ir a RH → Expediente Digital</div>
                            </div>
                            <i class="ph ph-arrow-right" style="color:#7c3aed;font-size:16px;flex-shrink:0;"></i>
                        </div>`
                }));
            }
        } catch(e) { console.error('Alertas RH notif:', e); }

        // ── D. Vacaciones disponibles ──────────────────────────────────────
        try {
            if (resVac.status === 'fulfilled' && resVac.value.ok) {
                const dataVac = await resVac.value.json();
                const resumen = dataVac?.resumen;
                const diasDisp = resumen?.dias_pendientes || 0;
                if (diasDisp > 0) {
                    gruposHtml.push(buildDropdownCard({
                        icon: 'ph-beach',
                        color: '#059669', bg: '#f0fdf4', border: '#34d399',
                        titulo: '🏖️ Vacaciones disponibles',
                        badge: `${diasDisp} día${diasDisp !== 1 ? 's' : ''}`,
                        badgeColor: '#059669',
                        items: [resumen],
                        renderItem: (r) => `
                            <div style="display:flex;align-items:center;justify-content:space-between;gap:12px;padding:10px 10px;border-radius:8px;flex-wrap:wrap;background:#ffffff;border:1px solid #bbf7d0;">
                                <div style="display:flex;align-items:center;gap:12px;flex:1;min-width:240px;">
                                    <div style="width:38px;height:38px;border-radius:8px;background:#dcfce7;display:flex;align-items:center;justify-content:center;color:#059669;font-size:22px;flex-shrink:0;">
                                        <i class="ph ph-sun-horizon"></i>
                                    </div>
                                    <div>
                                        <div style="font-size:13.5px;font-weight:700;color:#14532d;">
                                            Tienes <b>${r.dias_pendientes}</b> días de vacaciones disponibles (LFT)
                                        </div>
                                        <div style="font-size:11.5px;color:#166534;margin-top:2px;">
                                            Correspondientes: ${r.dias_totales_correspondientes} · Tomados: ${r.dias_tomados}
                                        </div>
                                    </div>
                                </div>
                                <div>
                                    <button onclick="abrirModalSolicitarPermisoInicio('VACACIONES', ${r.dias_pendientes})"
                                            style="background:#059669;color:#ffffff;border:none;padding:8px 16px;border-radius:8px;cursor:pointer;font-weight:700;font-size:12.5px;display:inline-flex;align-items:center;gap:7px;box-shadow:0 2px 6px rgba(5,150,105,0.25);transition:all 0.2s ease;"
                                            onmouseover="this.style.background='#047857'" onmouseout="this.style.background='#059669'">
                                        <i class="ph ph-calendar-plus" style="font-size:16px;"></i> 📝 Solicitar Días de Vacaciones
                                    </button>
                                </div>
                            </div>`
                    }));
                }
            }
        } catch(e) { console.error('Vacaciones notif:', e); }

        // ── E. Gastos: Estado de Informes y Auditoría ──────────────────────────
        try {
            if (typeof esUsuarioAutorizadoGastos === 'function' && esUsuarioAutorizadoGastos() && resGastos.status === 'fulfilled' && resGastos.value.ok) {
                const todosGastos = await resGastos.value.json();
                const misGastos = (todosGastos || []).filter(g =>
                    String(g.id_empleado).trim() === String(idEmp).trim()
                );
                // Si el usuario tiene informes enviados que están en revisión por auditoría:
                if (misGastos.length > 0) {
                    gruposHtml.push(buildDropdownCard({
                        icon: 'ph-receipt',
                        color: '#0891b2', bg: '#f0f9ff', border: '#38bdf8',
                        titulo: '🧾 Informes de Gastos en Revisión',
                        badge: `${misGastos.length} OP${misGastos.length !== 1 ? 's' : ''}`,
                        badgeColor: '#0891b2',
                        items: misGastos,
                        renderItem: (g) => `
                            <div onclick="cambiarVista('vista-gastos');"
                                 style="display:flex;align-items:center;gap:10px;padding:9px 6px;border-radius:8px;cursor:pointer;transition:background .15s;"
                                 onmouseover="this.style.background='#e0f2fe'" onmouseout="this.style.background='transparent'">
                                <i class="ph ph-money" style="font-size:18px;color:#0891b2;flex-shrink:0;"></i>
                                <div style="flex:1;">
                                    <div style="font-size:13px;font-weight:600;color:#0c4a6e;">
                                        OP-${g.folio_op} · ${g.evento||'Evento'}
                                    </div>
                                    <div style="font-size:11.5px;color:#0369a1;">Comprobación enviada · En revisión por Auditoría</div>
                                    <div style="font-size:11px;color:#0284c7;">👉 Ver estado en Gastos</div>
                                </div>
                                <i class="ph ph-arrow-right" style="color:#0891b2;font-size:16px;flex-shrink:0;"></i>
                            </div>`
                    }));
                }

                // Si es Dirección / Auditoría y hay informes pendientes por revisar y aprobar:
                const esDir = typeof esUsuarioAutorizadoDireccion === 'function' && esUsuarioAutorizadoDireccion();
                if (esDir && Array.isArray(todosGastos) && todosGastos.length > 0) {
                    gruposHtml.push(buildDropdownCard({
                        icon: 'ph-scales',
                        color: '#4f46e5', bg: '#eef2ff', border: '#818cf8',
                        titulo: '⚖️ Auditoría de Gastos (Pendientes de Aprobación)',
                        badge: `${todosGastos.length} por revisar`,
                        badgeColor: '#4f46e5',
                        items: todosGastos,
                        renderItem: (g) => `
                            <div onclick="cambiarVista('vista-gastos'); cambiarPestanaGastos('auditoria');"
                                 style="display:flex;align-items:center;gap:10px;padding:9px 6px;border-radius:8px;cursor:pointer;transition:background .15s;"
                                 onmouseover="this.style.background='#e0e7ff'" onmouseout="this.style.background='transparent'">
                                <i class="ph ph-file-text" style="font-size:18px;color:#4f46e5;flex-shrink:0;"></i>
                                <div style="flex:1;">
                                    <div style="font-size:13px;font-weight:600;color:#1e1b4b;">
                                        OP-${g.folio_op} · ${g.evento||'Evento'}
                                    </div>
                                    <div style="font-size:11.5px;color:#4338ca;">Rendido por: Empleado #${g.id_empleado || 'Productor'}</div>
                                    <div style="font-size:11px;color:#4f46e5;">👉 Ir al Panel de Auditoría para aprobar</div>
                                </div>
                                <i class="ph ph-arrow-right" style="color:#4f46e5;font-size:16px;flex-shrink:0;"></i>
                            </div>`
                    }));
                }
            }
        } catch(e) { console.error('Gastos notif:', e); }

        // ── Render final ───────────────────────────────────────────────────
                // ─── F. Permisos Laborales Pendientes de Revisión (Para Administración) ───
        try {
            if (resPermisosPend && resPermisosPend.status === 'fulfilled' && resPermisosPend.value.ok) {
                const rawPendientesPermisos = await resPermisosPend.value.json();
                // Excluir solicitudes propias del usuario actual para evitar redundancia con "Mis Solicitudes en Revisión" y auto-aprobación
                const pendientesPermisos = Array.isArray(rawPendientesPermisos)
                    ? rawPendientesPermisos.filter(p => String(p.id_empleado || '').trim() !== String(idEmp || '').trim())
                    : [];
                if (pendientesPermisos.length > 0) {
                    gruposHtml.push(buildDropdownCard({
                        icon: 'ph-clipboard-text',
                        color: '#6366f1', bg: '#f5f3ff', border: '#818cf8',
                        titulo: '📋 Solicitudes de Permisos Laborales Pendientes',
                        badge: `${pendientesPermisos.length} pendiente${pendientesPermisos.length !== 1 ? 's' : ''}`,
                        badgeColor: '#6366f1',
                        defaultOpen: true,
                        items: pendientesPermisos,
                        renderItem: (p) => `
                            <div style="display:flex; align-items:center; justify-content:space-between; gap:12px; padding:12px; border-bottom:1px solid #e0e7ff; background:white; border-radius:8px; margin-bottom:8px; box-shadow:0 1px 3px rgba(0,0,0,0.05); flex-wrap:wrap;">
                                <div style="display:flex; align-items:center; gap:12px; flex:1; min-width:240px;">
                                    <img src="${p.empleado_foto || 'vendor/img/avatar_default.png'}" 
                                         onerror="this.src='vendor/img/avatar_default.png'" 
                                         style="width:42px; height:42px; border-radius:50%; object-fit:cover; border:2px solid #c7d2fe; flex-shrink:0;">
                                    <div>
                                        <div style="font-size:13.5px; font-weight:700; color:#1e1b4b;">
                                            ${p.empleado_nombre || 'Colaborador'} 
                                            <span style="font-size:11px; font-weight:700; color:#4338ca; background:#e0e7ff; padding:2px 8px; border-radius:10px; margin-left:4px;">${p.folio_permiso}</span>
                                        </div>
                                        <div style="font-size:12px; color:#475569; margin-top:2px;">
                                            <b>${p.tipo_permiso}</b> • ${(p.modalidad || '').toUpperCase() === 'HORAS' || (p.horas_solicitadas && p.horas_solicitadas > 0)
                                                ? `El <b>${p.fecha_inicio}</b> · <b style="color:#0f766e;">${p.horas_solicitadas} hr(s)</b> ${(p.hora_inicio && p.hora_fin ? `(${p.hora_inicio} a ${p.hora_fin})` : '')}`
                                                : `Del <b>${p.fecha_inicio}</b> al <b>${p.fecha_fin}</b> (${p.dias_solicitados} día${p.dias_solicitados !== 1 ? 's' : ''})`}
                                        </div>
                                        <div style="font-size:11.5px; color:#6b7280; font-style:italic; margin-top:2px;">
                                            "${p.justificacion || 'Sin motivo especificado'}"
                                        </div>
                                    </div>
                                </div>
                                <div style="display:flex; align-items:center; gap:8px;">
                                    <button onclick="abrirDictamenPermisoDesdeNotif('${p.id_empleado}', ${p.id_permiso})" 
                                            style="background:#6366f1; color:white; border:none; padding:8px 14px; border-radius:6px; cursor:pointer; font-weight:700; font-size:12px; display:inline-flex; align-items:center; gap:6px; box-shadow:0 2px 4px rgba(99,102,241,0.25); transition:all .15s;"
                                            onmouseover="this.style.background='#4f46e5'" onmouseout="this.style.background='#6366f1'">
                                        <i class="ph ph-magnifying-glass" style="font-size:15px;"></i> Revisar Solicitud en RH
                                    </button>
                                </div>
                            </div>`
                    }));
                }
            }
        } catch(e) { console.error('Error al renderizar permisos pendientes:', e); }

        // ─── F2. Solicitudes de Aclaración de Checada Pendientes (Solo Admin/RRHH) ───
        try {
            if (resAclaracionesPend && resAclaracionesPend.status === 'fulfilled' && resAclaracionesPend.value.ok) {
                const acls = await resAclaracionesPend.value.json();
                if (Array.isArray(acls) && acls.length > 0) {
                    const mapCampo = {
                        hora_entrada: 'Ent. Matutina',
                        hora_salida: 'Sal. Matutina',
                        hora_entrada_v: 'Ent. Vespertina',
                        hora_salida_v: 'Sal. Vespertina'
                    };
                    gruposHtml.push(buildDropdownCard({
                        icon: 'ph-clock-clockwise',
                        color: '#0284c7', bg: '#f0f9ff', border: '#38bdf8',
                        titulo: '🕒 Aclaraciones de Checada Pendientes',
                        badge: `${acls.length} pendiente${acls.length !== 1 ? 's' : ''}`,
                        badgeColor: '#0284c7',
                        items: acls,
                        renderItem: (a) => `
                            <div style="display:flex; align-items:center; justify-content:space-between; gap:10px; padding:10px 12px; background:white; border:1px solid #bae6fd; border-radius:8px; margin-bottom:6px; flex-wrap:wrap;">
                                <div style="flex:1; min-width:220px;">
                                    <div style="font-size:13px; font-weight:700; color:#0f172a;">${a.nombre_empleado || 'Empleado'} · <span style="color:#0369a1;">${a.fecha}</span></div>
                                    <div style="font-size:12px; color:#334155; margin-top:2px;"><b>${mapCampo[a.campo] || a.campo}:</b> ${a.hora_solicitada} hrs</div>
                                    <div style="font-size:11.5px; color:#64748b; font-style:italic; margin-top:2px;">"${a.motivo}"</div>
                                </div>
                                <div style="display:flex; gap:6px;">
                                    <button onclick="dictaminarAclaracionChecada(${a.id_aclaracion}, 'APROBAR')" style="background:#10b981; color:white; border:none; padding:6px 11px; border-radius:6px; cursor:pointer; font-size:11.5px; font-weight:700;">✅ Aprobar</button>
                                    <button onclick="dictaminarAclaracionChecada(${a.id_aclaracion}, 'RECHAZAR')" style="background:#ef4444; color:white; border:none; padding:6px 11px; border-radius:6px; cursor:pointer; font-size:11.5px; font-weight:700;">❌ Rechazar</button>
                                </div>
                            </div>`
                    }));
                }
            }
        } catch(e) { console.error('Error al renderizar aclaraciones pendientes:', e); }

        // ─── G. Mis Solicitudes de Permiso en Revisión (Para el Colaborador) ───
        try {
            if (resMisPermisos && resMisPermisos.status === 'fulfilled' && resMisPermisos.value.ok) {
                const todosMisPermisos = await resMisPermisos.value.json();
                // 🛡️ Solo mostrar solicitudes PENDIENTES de evaluación por RRHH. Una vez evaluadas pertenecen al expediente/archivo de RRHH.
                const misPermisosPendientes = Array.isArray(todosMisPermisos)
                    ? todosMisPermisos.filter(p => (p.estatus || '').toUpperCase() === 'PENDIENTE')
                    : [];

                if (misPermisosPendientes.length > 0) {
                    gruposHtml.push(buildDropdownCard({
                        icon: 'ph-calendar-check',
                        color: '#d97706',
                        bg: '#fffbeb',
                        border: '#f59e0b',
                        titulo: '📋 Mis Solicitudes de Permiso en Revisión',
                        badge: `${misPermisosPendientes.length} en revisión`,
                        badgeColor: '#d97706',
                        items: misPermisosPendientes.slice(0, 5),
                        renderItem: (p) => {
                            const badgeHtml = `<span style="background:#fef3c7;color:#b45309;padding:3px 9px;border-radius:12px;font-size:11px;font-weight:700;display:inline-flex;align-items:center;gap:4px;">⏳ En Revisión RH</span>`;
                            return `
                                <div style="display:flex;align-items:center;justify-content:space-between;gap:10px;padding:9px 12px;border-radius:8px;background:white;border:1px solid #e2e8f0;margin-bottom:6px;flex-wrap:wrap;">
                                    <div style="flex:1;min-width:220px;">
                                        <div style="font-size:13px;font-weight:700;color:#1e293b;display:flex;align-items:center;gap:6px;">
                                            <span>${p.folio_permiso || 'PER-SOL'}</span>
                                            <span style="font-weight:500;color:#64748b;">· ${p.tipo_permiso || 'Permiso'}</span>
                                        </div>
                                        <div style="font-size:11.5px;color:#475569;margin-top:2px;">
                                            ${(p.modalidad || '').toUpperCase() === 'HORAS' || (p.horas_solicitadas && p.horas_solicitadas > 0)
                                                ? `El <b>${p.fecha_inicio}</b> · <b style="color:#0f766e;">${p.horas_solicitadas} hora(s)</b> ${(p.hora_inicio && p.hora_fin ? `(${String(p.hora_inicio).substring(0,5)} a ${String(p.hora_fin).substring(0,5)})` : '')}`
                                                : `Del <b>${p.fecha_inicio}</b> al <b>${p.fecha_fin}</b> (${p.dias_solicitados || 1} día${(p.dias_solicitados || 1) !== 1 ? 's' : ''})`}
                                        </div>
                                        ${p.justificacion ? `<div style="font-size:11px;color:#64748b;font-style:italic;margin-top:2px;">"${p.justificacion}"</div>` : ''}
                                    </div>
                                    <div style="display:flex;align-items:center;gap:8px;">
                                        ${badgeHtml}
                                    </div>
                                </div>
                            `;
                        }
                    }));
                }
            }
        } catch(e) { console.error('Error al cargar mis permisos pendientes:', e); }

        const gruposFiltrados = gruposHtml.filter(Boolean);
        if (gruposFiltrados.length > 0) {
            contenedorNotif.innerHTML = gruposFiltrados.join('');
        } else {
            contenedorNotif.innerHTML = `
                <div style="display:flex;align-items:center;gap:12px;padding:14px 18px;background:#f0fdf4;border-left:4px solid #34d399;border-radius:10px;">
                    <i class="ph ph-check-circle" style="font-size:24px;color:#059669;"></i>
                    <span style="font-size:14px;color:#065f46;font-weight:600;">✅ Todo al día — Sin notificaciones pendientes.</span>
                </div>`;
        }
    } catch (errNotif) {
        console.error("Error al cargar Centro de Notificaciones:", errNotif);
        contenedorNotif.innerHTML = `
            <div style="display:flex;align-items:center;gap:12px;padding:14px 18px;background:#f0fdf4;border-left:4px solid #34d399;border-radius:10px;">
                <i class="ph ph-check-circle" style="font-size:24px;color:#059669;"></i>
                <span style="font-size:14px;color:#065f46;font-weight:600;">✅ Todo al día — Sin notificaciones pendientes.</span>
            </div>`;
    }
}

    // 2. Asistencia Semanal y Detección de Advertencia de Conducta
    const tbody = document.getElementById("inicio-tabla-asistencia");
    const alertaConductaContenedor = document.getElementById("inicio-alerta-conducta");
    if (!tbody) return;

    try {
        const semana = obtenerRangoSemanaActual();
        const resAsist = await fetch(`${API_URL}/api/asistencia/auditoria`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                fecha_inicio: semana.lunes.iso,
                fecha_fin: semana.domingo.iso,
                empleado: usuarioLogueado.nombre_completo || usuarioLogueado.nombre || ''
            })
        });

        const registros = resAsist.ok ? await resAsist.json() : [];
        const hoyIso = formatearFechaLocal(new Date());

        const nombreUpper = String(usuarioLogueado.nombre_completo || usuarioLogueado.nombre || '').toUpperCase();
        const esVillarreal = nombreUpper.includes("VILLARREAL");
        let advertenciaConductaDetectada = false;

        const limpiaHora = (h) => (h && h !== "None" && h !== "null" && h !== "--:--") ? String(h).substring(0, 5) : "--:--";

        let htmlTabla = "";
        for (let i = 0; i < 7; i++) {
            const diaInfo = semana.dias[i];
            const fIso = diaInfo.iso;
            const reg = registros.find(r => r.fecha === fIso);

            let mIn = reg ? limpiaHora(reg.hora_entrada) : "--:--";
            let mOut = reg ? limpiaHora(reg.hora_salida) : "--:--";
            let vIn = reg ? limpiaHora(reg.hora_entrada_v) : "--:--";
            let vOut = reg ? limpiaHora(reg.hora_salida_v) : "--:--";
            let obs = reg ? (reg.observaciones || "") : "";

            const esPasadoOHoy = fIso <= hoyIso;
            const esFinDeSemana = (diaInfo.diaSemanaIdx === 0 || diaInfo.diaSemanaIdx === 6); // Domingo (0) o Sábado (6)

            // Verificar si hubo omisión de comida (excluir jornadas de horario corrido o en evento OP)
            const esHorarioCorrido = obs.toUpperCase().includes("HORARIO CORRIDO") || obs.toUpperCase().includes("[OP-");
            const omitioComida = (!esVillarreal && !esHorarioCorrido) && (
                obs.toUpperCase().includes("OMISIÓN") || 
                obs.toUpperCase().includes("ADVERTENCIA") ||
                (mIn !== "--:--" && mOut === "--:--" && vIn === "--:--" && vOut !== "--:--")
            );

            if (omitioComida) {
                advertenciaConductaDetectada = true;
                obs = "🚨 Práctica indebida: Omisión de registro de comida";
            } else if (esPasadoOHoy && mIn === "--:--" && mOut === "--:--" && vIn === "--:--" && vOut === "--:--") {
                const tieneDescansoEspecial = obs && (
                    obs.toUpperCase().includes("DESCANSO") || 
                    obs.toUpperCase().includes("FESTIVO") || 
                    obs.toUpperCase().includes("REVOLUCIÓN") || 
                    obs.toUpperCase().includes("PERMISO") || 
                    obs.toUpperCase().includes("VACACIONES") || 
                    obs.toUpperCase().includes("INCAPACIDAD")
                );
                if (!tieneDescansoEspecial) {
                    obs = esFinDeSemana ? "Descanso" : "❌ Sin registro";
                }
            } else if (esPasadoOHoy && !obs && (mIn !== "--:--" || vOut !== "--:--")) {
                obs = "✅ Al día";
            }

            // Resaltado de marcas faltantes (no marcar rojo si hubo mañana libre autorizada o día de descanso/festivo/permiso)
            const esJustificado = obs.toUpperCase().includes("MAÑANA LIBRE") || 
                                  obs.toUpperCase().includes("TURNO VESPERTINO") || 
                                  obs.toUpperCase().includes("DESCANSO") || 
                                  obs.toUpperCase().includes("FESTIVO") || 
                                  obs.toUpperCase().includes("REVOLUCIÓN") || 
                                  obs.toUpperCase().includes("PERMISO") || 
                                  obs.toUpperCase().includes("VACACIONES") || 
                                  obs.toUpperCase().includes("INCAPACIDAD");
            const claseIn = (mIn === "--:--" && esPasadoOHoy && !esFinDeSemana && !esJustificado) ? "td-error" : "";
            const claseOut = (mOut === "--:--" && mIn !== "--:--" && !omitioComida && !esHorarioCorrido) ? "td-error" : "";

            const badgeHoy = diaInfo.esHoy ? `<span style="background: #e0f2fe; color: #0369a1; padding: 2px 6px; border-radius: 4px; font-size: 10px; font-weight: 700; margin-left: 6px;">HOY</span>` : "";
            const estiloFila = diaInfo.esHoy ? `style="background: #f8fafc;"` : "";

            htmlTabla += `
                <tr ${estiloFila}>
                    <td style="font-weight: 600; color: #1e293b;">${diaInfo.nombreDia} ${badgeHoy}</td>
                    <td>${diaInfo.display}</td>
                    <td class="${claseIn}">${mIn}</td>
                    <td class="${claseOut}">${mOut}</td>
                    <td>${vIn}</td>
                    <td>${vOut}</td>
                    <td>${obs}</td>
                </tr>
            `;
        }
        tbody.innerHTML = htmlTabla;

        // Renderizar banner de advertencia de conducta si corresponde
        if (alertaConductaContenedor) {
            if (advertenciaConductaDetectada && !esVillarreal) {
                alertaConductaContenedor.innerHTML = `
                    <div style="background-color: #fef2f2; color: #991b1b; border: 1px solid #f87171; margin-bottom: 24px; padding: 18px 24px; border-radius: 12px; display: flex; align-items: flex-start; gap: 16px; box-shadow: 0 4px 6px -1px rgba(239, 68, 68, 0.1);">
                        <i class="ph ph-warning-octagon" style="font-size: 32px; color: #ef4444; flex-shrink: 0; margin-top: 2px;"></i>
                        <div style="flex: 1;">
                            <h4 style="margin: 0 0 6px 0; font-size: 16px; color: #991b1b; font-weight: 700;">🚨 ADVERTENCIA DE CONDUCTA LABORAL</h4>
                            <p style="margin: 0; font-size: 13.5px; line-height: 1.5; color: #7f1d1d;">
                                <b>Atención ${usuarioLogueado.nombre_completo || usuarioLogueado.nombre || ''}:</b> Se ha detectado una práctica incorrecta en tus registros de asistencia al registrar únicamente entrada matutina y salida vespertina omitiendo el registro de comida. El horario corrido continuo no está autorizado. Favor de pasar a Recursos Humanos para regularizar tu estatus.
                            </p>
                        </div>
                    </div>
                `;
            } else {
                alertaConductaContenedor.innerHTML = "";
            }
        }
    } catch (e) {
        console.error("Error al cargar la asistencia semanal:", e);
        tbody.innerHTML = `<tr><td colspan="7" style="color:red; text-align: center; padding: 16px;">Error de red al consultar el registro de asistencia.</td></tr>`;
    }


}

// ==========================================
// 5. MOTOR DEL RELOJ Y KIOSCO
// ==========================================
function iniciarRelojKiosco() {
    const reloj = document.getElementById("reloj-pantalla");
    const fecha = document.getElementById("fecha-pantalla");
    if (!reloj || !fecha) return;

    const actualizar = () => {
        const ahora = new Date();
        reloj.innerText = ahora.toLocaleTimeString('es-MX', { hour12: false });
        fecha.innerText = ahora.toLocaleDateString('es-MX', { weekday: 'long', year: 'numeric', month: 'long', day: 'numeric' });
        verificarHorariosCampana();
    };
    
    actualizar();
    clearInterval(intervaloReloj);
    intervaloReloj = setInterval(actualizar, 1000);
}

// ── HELPERS DE PUNTUALIDAD Y ESTATUS DEL KIOSCO ───────────────────────
function calcularEstatusEntradaKiosco(horaStr, turno, observaciones = "") {
    if (!horaStr || horaStr === "--:--:--" || horaStr === "--:--") return "";
    try {
        const obsUpper = (observaciones || "").toUpperCase();

        // 🩺 Si cuenta con permiso de ausencia justificado (médico, personal, etc.)
        if (turno === "Matutino" && (obsUpper.includes("PERMISO") || obsUpper.includes("CITA MÉDICA") || obsUpper.includes("CITA MEDICA") || obsUpper.includes("DENTISTA"))) {
            let etiquetaPermiso = "PERMISO - MÉDICO";
            if (obsUpper.includes("ASUNTOS PERSONALES") || obsUpper.includes("PERSONAL")) {
                etiquetaPermiso = "PERMISO - PERSONAL";
            } else if (obsUpper.includes("TRÁMITE") || obsUpper.includes("TRAMITE")) {
                etiquetaPermiso = "PERMISO - TRÁMITE";
            } else if (obsUpper.includes("LUTO") || obsUpper.includes("FALLECIMIENTO")) {
                etiquetaPermiso = "PERMISO - LUTO";
            } else if (obsUpper.includes("CITA") || obsUpper.includes("MÉDIC") || obsUpper.includes("MEDIC") || obsUpper.includes("DENTISTA")) {
                etiquetaPermiso = "PERMISO - MÉDICO";
            } else {
                etiquetaPermiso = "PERMISO LABORAL";
            }
            return `<span style="background: #eff6ff; color: #1d4ed8; padding: 3px 8px; border-radius: 6px; font-weight: 700; font-size: 11px; border: 1px solid #bfdbfe; white-space: nowrap; display: inline-block;">🔵 ${etiquetaPermiso}</span>`;
        }

        const parts = horaStr.split(':').map(Number);
        const h = parts[0] || 0;
        const m = parts[1] || 0;
        const s = parts[2] || 0;
        const horaSecs = h * 3600 + m * 60 + s;
        
        let baseSecs = (turno === "Matutino") ? (9 * 3600) : (16 * 3600);
        let tagLlamado = "";

        // Si es turno matutino, detectar si hay llamado u hora de instalación de OP en observaciones
        if (turno === "Matutino" && observaciones) {
            const matchLlam = observaciones.match(/Llamado:\s*(\d{1,2}):(\d{2})/i);
            const matchOp = observaciones.match(/\[OP-([^\]]+)\]/i);
            if (matchLlam) {
                const hLl = parseInt(matchLlam[1], 10);
                const mLl = parseInt(matchLlam[2], 10);
                baseSecs = hLl * 3600 + mLl * 60;
                const folioOp = matchOp ? matchOp[1].trim() : "";
                const hFmt = `${String(hLl).padStart(2, '0')}:${String(mLl).padStart(2, '0')}`;
                tagLlamado = folioOp ? ` (OP-${folioOp} ${hFmt})` : ` (${hFmt})`;
            }
        }

        const limiteSecs = baseSecs + (10 * 60); // 10 minutos exactos de tolerancia oficial VPRO
        
        if (horaSecs > limiteSecs) {
            const retraso = horaSecs - baseSecs;
            const mins = Math.floor(retraso / 60);
            return `<span style="background: #fee2e2; color: #991b1b; padding: 3px 8px; border-radius: 6px; font-weight: 700; font-size: 11px; border: 1px solid #fecaca; white-space: nowrap; display: inline-block;">🔴 TARDE (${mins}m)${tagLlamado}</span>`;
        } else {
            return `<span style="background: #dcfce7; color: #166534; padding: 3px 8px; border-radius: 6px; font-weight: 700; font-size: 11px; border: 1px solid #bbf7d0; white-space: nowrap; display: inline-block;">🟢 A TIEMPO${tagLlamado}</span>`;
        }
    } catch(e) {
        return `<span style="background: #dcfce7; color: #166534; padding: 3px 8px; border-radius: 6px; font-weight: 700; font-size: 11px; border: 1px solid #bbf7d0;">🟢 A TIEMPO</span>`;
    }
}

function calcularEstatusSalidaVespKiosco(horaStr, observaciones = "", estatus = "") {
    if (!horaStr || horaStr === "--:--:--" || horaStr === "--:--") return "";
    const obs = `${observaciones || ""} ${estatus || ""}`.toUpperCase();
    if (obs.includes("OMISI")) {
        return `<span style="background: #fee2e2; color: #b91c1c; padding: 3px 8px; border-radius: 6px; font-weight: 700; font-size: 11px; border: 1px solid #fca5a5; white-space: nowrap; display: inline-block;">🚨 OMISIÓN COMIDA</span>`;
    }
    try {
        const parts = horaStr.split(':').map(Number);
        const h = parts[0] || 0;
        const m = parts[1] || 0;
        if ((h === 19 && m >= 50) || h >= 20) {
            return `<span style="background: #fef3c7; color: #92400e; padding: 3px 8px; border-radius: 6px; font-weight: 700; font-size: 11px; border: 1px solid #fde68a; white-space: nowrap; display: inline-block;">🌙 Revisar T. Extra</span>`;
        }
        return `<span style="background: #f1f5f9; color: #334155; padding: 3px 8px; border-radius: 6px; font-weight: 600; font-size: 11px; border: 1px solid #cbd5e1; white-space: nowrap; display: inline-block;">🏠 Descansa</span>`;
    } catch(e) {
        return `<span style="background: #f1f5f9; color: #334155; padding: 3px 8px; border-radius: 6px; font-weight: 600; font-size: 11px;">🏠 Descansa</span>`;
    }
}

async function cargarMatrizKiosco(idRecienRegistrado = null) {
    const tbody = document.getElementById("tabla-asistencia-body");
    if (!tbody) return;

    try {
        const [resEmps, resAsist] = await Promise.all([
            fetch(`${API_URL}/api/empleados`),
            fetch(`${API_URL}/api/asistencia/reporte`)
        ]);

        const empleados = await resEmps.json();
        const asistencia = await resAsist.json();

        const hoyStr = formatearFechaLocal(new Date());
        const registrosHoy = asistencia.filter(r => r.fecha && r.fecha.startsWith(hoyStr));
        tbody.innerHTML = ""; 

        // 1. Filtrar empleados activos (excluyendo bajas, inactivos, proveedores, externos)
        const esValidoActivo = (e) => {
            if (!e) return false;
            const idE = String(e.id_empleado || '').trim();
            if (idE === "529" || !idE) return false;
            const email = String(e.email || '').trim();
            if (!email.includes("@")) return false;
            const todoTexto = `${e.estatus || ''} ${e.estatus_empleado || ''} ${e.rol || ''} ${e.depto || ''}`.toUpperCase();
            if (todoTexto.includes("BAJA") || todoTexto.includes("INACT") || todoTexto.includes("PROV") || todoTexto.includes("EXTERN")) return false;
            return true;
        };

        const mapEmpleados = new Map();
        empleados.forEach(e => {
            if (esValidoActivo(e)) {
                mapEmpleados.set(String(e.id_empleado).trim(), e);
            }
        });

        // 2. Determinar si un registro tiene checada real o incidencia RH
        const esHoraValida = (h) => (h && h !== "None" && h !== "null" && h !== "--:--" && h !== "--:--:--" && String(h).trim() !== "");
        const tieneRegistroActivoHoy = (r) => {
            if (!r) return false;
            const est = String(r.estatus || '').toUpperCase();
            if (['VACACIONES', 'PERMISO', 'INCAPACIDAD', 'DESCANSO'].includes(est)) return true;
            return esHoraValida(r.hora_entrada) || esHoraValida(r.hora_salida) || esHoraValida(r.hora_entrada_v) || esHoraValida(r.hora_salida_v);
        };

        // 3. Filtrar registros de hoy: SOLO empleados activos que ya registraron asistencia o incidencia
        const registrosFiltrados = registrosHoy.filter(r => {
            const idE = String(r.id_empleado || '').trim();
            return mapEmpleados.has(idE) && tieneRegistroActivoHoy(r);
        });

        // 4. Si aún no hay registros hoy, mostrar estado esperando checadas
        if (registrosFiltrados.length === 0) {
            tbody.innerHTML = `
                <tr>
                    <td colspan="8" style="text-align: center; padding: 36px 20px; color: var(--text-muted); font-size: 13.5px;">
                        <i class="ph ph-clock-countdown" style="font-size: 28px; display: block; margin-bottom: 8px; color: #94a3b8;"></i>
                        <span>Esperando checadas del día de hoy. La lista se irá formando conforme el personal registre su asistencia.</span>
                    </td>
                </tr>
            `;
            return;
        }

        // 5. Ordenar cronológicamente conforme se van registrando (por id_registro ASC o primera hora)
        registrosFiltrados.sort((a, b) => {
            const idA = Number(a.id_registro) || 0;
            const idB = Number(b.id_registro) || 0;
            if (idA > 0 && idB > 0 && idA !== idB) return idA - idB;
            const horaA = String(a.hora_entrada || a.hora_entrada_v || '99:99');
            const horaB = String(b.hora_entrada || b.hora_entrada_v || '99:99');
            return horaA.localeCompare(horaB);
        });

        // 6. Renderizar únicamente a quienes ya checaron hoy
        registrosFiltrados.forEach(reg => {
            const emp = mapEmpleados.get(String(reg.id_empleado).trim());
            if (!emp) return;

            const esReciente = (idRecienRegistrado && String(emp.id_empleado).trim() === String(idRecienRegistrado).trim());
            const estiloFila = esReciente ? 'style="background: #f0fdf4; border-left: 4px solid #10b981; transition: background 0.6s ease;"' : '';

            // 🌴 Si el colaborador se encuentra en periodo de Vacaciones, Permiso, Incapacidad o Descanso (Y no asistió a laborar hoy)
            const noHaChecado = !esHoraValida(reg.hora_entrada) && !esHoraValida(reg.hora_entrada_v);
            if (noHaChecado && ['VACACIONES', 'PERMISO', 'INCAPACIDAD', 'DESCANSO'].includes(String(reg.estatus || '').toUpperCase())) {
                const est = String(reg.estatus).toUpperCase();
                let badgeTxt = '🌴 EN VACACIONES AUTORIZADAS';
                let bgStyle = 'background: #dcfce7; color: #15803d; border: 1px solid #bbf7d0;';
                if (est === 'PERMISO') {
                    badgeTxt = '⏱️ PERMISO LABORAL AUTORIZADO';
                    bgStyle = 'background: #eff6ff; color: #1e40af; border: 1px solid #bfdbfe;';
                } else if (est === 'INCAPACIDAD') {
                    badgeTxt = '🏥 INCAPACIDAD MÉDICA (IMSS)';
                    bgStyle = 'background: #fee2e2; color: #991b1b; border: 1px solid #fecaca;';
                } else if (est === 'DESCANSO') {
                    badgeTxt = '🗓️ DÍA DE DESCANSO AUTORIZADO';
                    bgStyle = 'background: #fef3c7; color: #92400e; border: 1px solid #fde68a;';
                }
                const detalleAusencia = reg.observaciones ? `<div style="font-weight: 500; font-size: 11px; margin-top: 2px; opacity: 0.9;">${reg.observaciones}</div>` : '';

                tbody.innerHTML += `
                    <tr ${estiloFila}>
                        <td style="font-weight: 600; color: var(--text-main); text-align: left;">${emp.nombre}</td>
                        <td colspan="7" style="text-align: center; font-weight: 700; font-size: 12px; padding: 6px; ${bgStyle} border-radius: 6px;">
                            ${badgeTxt}${detalleAusencia}
                        </td>
                    </tr>
                `;
                return;
            }

            const limpiaHora = (h) => esHoraValida(h) ? String(h).substring(0, 8) : "--:--:--";
            const inMat = limpiaHora(reg.hora_entrada);
            const outMat = limpiaHora(reg.hora_salida);
            const inVesp = limpiaHora(reg.hora_entrada_v);
            const outVesp = limpiaHora(reg.hora_salida_v);

            const estInMat = inMat !== "--:--:--" ? calcularEstatusEntradaKiosco(inMat, "Matutino", reg.observaciones) : `<span style="color: #94a3b8; font-size: 11px;">--</span>`;
            const estInVesp = inVesp !== "--:--:--" ? calcularEstatusEntradaKiosco(inVesp, "Vespertino") : `<span style="color: #94a3b8; font-size: 11px;">--</span>`;
            const estOutVesp = outVesp !== "--:--:--" ? calcularEstatusSalidaVespKiosco(outVesp, reg.observaciones, reg.estatus) : `<span style="color: #94a3b8; font-size: 11px;">--</span>`;

            const stError = "color: #9f1239; background: #ffe4e6; font-weight: bold;";
            const tdOutMat = (outMat === "--:--:--" && inMat !== "--:--:--") ? `<td style="${stError}">--:--:--</td>` : `<td>${outMat}</td>`;

            tbody.innerHTML += `
                <tr ${estiloFila}>
                    <td style="font-weight: 600; color: var(--text-main); text-align: left;">${emp.nombre}</td>
                    <td><b>${inMat}</b></td>
                    <td>${estInMat}</td>
                    ${tdOutMat}
                    <td><b>${inVesp}</b></td>
                    <td>${estInVesp}</td>
                    <td><b>${outVesp}</b></td>
                    <td>${estOutVesp}</td>
                </tr>
            `;

            // Si es la persona recién registrada, actualizar detalles en la tarjeta izquierda
            if (esReciente) {
                const detTurno = document.getElementById("scan-detalles-turno");
                const scanMatIn = document.getElementById("scan-mat-in");
                const scanMatOut = document.getElementById("scan-mat-out");
                const scanVespIn = document.getElementById("scan-vesp-in");
                const scanVespOut = document.getElementById("scan-vesp-out");
                if (detTurno && scanMatIn && scanMatOut && scanVespIn && scanVespOut) {
                    scanMatIn.innerText = inMat;
                    scanMatOut.innerText = outMat;
                    scanVespIn.innerText = inVesp;
                    scanVespOut.innerText = outVesp;
                    detTurno.style.display = "block";
                }
            }
        });
    } catch (error) {
        tbody.innerHTML = `<tr><td colspan="8" style="text-align: center; color: #ef4444; padding: 16px;">Error cargando la matriz del kiosco.</td></tr>`;
    }
}

function reproducirBeepKiosco(tipo = 'ok') {
    try {
        const AudioContext = window.AudioContext || window.webkitAudioContext;
        if (!AudioContext) return;
        const audioCtx = new AudioContext();
        const osc = audioCtx.createOscillator();
        const gain = audioCtx.createGain();
        osc.connect(gain);
        gain.connect(audioCtx.destination);
        if (tipo === 'ok') {
            osc.frequency.setValueAtTime(880, audioCtx.currentTime);
            gain.gain.setValueAtTime(0.2, audioCtx.currentTime);
            gain.gain.exponentialRampToValueAtTime(0.001, audioCtx.currentTime + 0.15);
            osc.start();
            osc.stop(audioCtx.currentTime + 0.15);
        } else {
            osc.frequency.setValueAtTime(440, audioCtx.currentTime);
            gain.gain.setValueAtTime(0.25, audioCtx.currentTime);
            gain.gain.exponentialRampToValueAtTime(0.001, audioCtx.currentTime + 0.3);
            osc.start();
            osc.stop(audioCtx.currentTime + 0.3);
        }
    } catch (e) {}
}

function cambiarPestanaChecador(tab) {
    // Protección estricta: Consulta y Auditoría de Asistencia solo permitida para rol ADMIN
    if (tab === 'auditoria') {
        const autorizado = (typeof esUsuarioRolAdmin === 'function') 
            ? esUsuarioRolAdmin() 
            : ((usuarioLogueado?.rol || '').toUpperCase().includes('ADMIN'));
        if (!autorizado) {
            tab = 'kiosco';
        }
    }

    if (typeof actualizarVisibilidadPestanasChecador === 'function') {
        actualizarVisibilidadPestanasChecador();
    }

    const tabs = ['kiosco', 'credencial', 'auditoria'];
    tabs.forEach(t => {
        const btn = document.getElementById(`tab-checador-btn-${t}`);
        const view = document.getElementById(`subvista-checador-${t}`);
        if (btn && view) {
            if (t === tab) {
                btn.style.background = '#0f172a';
                btn.style.color = 'white';
                btn.style.border = 'none';
                view.style.display = 'block';
            } else {
                btn.style.background = '#f1f5f9';
                btn.style.color = '#475569';
                btn.style.border = '1px solid #cbd5e1';
                view.style.display = 'none';
            }
        }
    });

    if (tab === 'kiosco') {
        iniciarRelojKiosco();
        cargarMatrizKiosco();
    } else if (tab === 'credencial') {
        cargarCredencialPersonal();
    } else if (tab === 'auditoria') {
        cargarAuditoriaAsistencia();
    }
}

function filtrarMatrizKiosco(termino) {
    const t = (termino || "").toLowerCase().trim();
    const rows = document.querySelectorAll("#tabla-asistencia-body tr");
    rows.forEach(r => {
        const text = r.innerText.toLowerCase();
        r.style.display = text.includes(t) ? "" : "none";
    });
}

async function cargarCredencialPersonal() {
    if (!usuarioLogueado) return;
    const idEmp = String(usuarioLogueado.id_empleado || '000').trim();
    
    const elNombre = document.getElementById("credencial-nombre");
    const elId = document.getElementById("credencial-id");
    const elDepto = document.getElementById("credencial-depto");
    const elPuesto = document.getElementById("credencial-puesto");
    const elIngreso = document.getElementById("credencial-ingreso");
    const elRolBadge = document.getElementById("credencial-badge-rol");
    const elFoto = document.getElementById("credencial-foto");

    if (elNombre) elNombre.innerText = usuarioLogueado.nombre_completo || 'Colaborador VPRO';
    if (elId) elId.innerText = idEmp;
    if (elDepto) elDepto.innerText = usuarioLogueado.depto || 'General';
    if (elPuesto) elPuesto.innerText = usuarioLogueado.rol || 'Personal';
    if (elRolBadge) elRolBadge.innerText = (usuarioLogueado.rol || 'OPERADOR').toUpperCase();
    if (elFoto) elFoto.src = usuarioLogueado.foto_url || `${API_URL}/fotos/${idEmp}.jpg`;

    try {
        const resQr = await fetch(`${API_URL}/api/empleados/${idEmp}/qr`);
        if (resQr.ok) {
            const dataQr = await resQr.json();
            const qrImg = document.getElementById("credencial-qr-img");
            const btnDescargar = document.getElementById("credencial-btn-descargar-qr");
            if (qrImg && dataQr.qr_base64) {
                qrImg.src = dataQr.qr_base64;
            }
            if (btnDescargar && dataQr.qr_base64) {
                btnDescargar.href = dataQr.qr_base64;
                btnDescargar.download = `QR_VPRO_${idEmp}.png`;
            }
        }
    } catch (e) {
        console.warn("No se pudo cargar el QR:", e);
    }

    try {
        const resAsist = await fetch(`${API_URL}/api/asistencia/reporte`);
        if (resAsist.ok) {
            const registros = await resAsist.json();
            const hoyStr = formatearFechaLocal(new Date());
            const miReg = registros.find(r => String(r.id_empleado).trim() === idEmp && r.fecha && r.fecha.startsWith(hoyStr));
            
            const matIn = document.getElementById("mi-marca-mat-in");
            const matOut = document.getElementById("mi-marca-mat-out");
            const vespIn = document.getElementById("mi-marca-vesp-in");
            const vespOut = document.getElementById("mi-marca-vesp-out");

            const matInEst = document.getElementById("mi-marca-mat-in-est");
            const matOutEst = document.getElementById("mi-marca-mat-out-est");
            const vespInEst = document.getElementById("mi-marca-vesp-in-est");
            const vespOutEst = document.getElementById("mi-marca-vesp-out-est");

            const limpiaHora = (h) => (h && h !== "None" && h !== "null" && h !== "--:--") ? String(h).substring(0, 8) : "--:--:--";
            
            if (miReg) {
                const h1 = limpiaHora(miReg.hora_entrada);
                const h2 = limpiaHora(miReg.hora_salida);
                const h3 = limpiaHora(miReg.hora_entrada_v);
                const h4 = limpiaHora(miReg.hora_salida_v);

                if (matIn) matIn.innerText = h1;
                if (matOut) matOut.innerText = h2;
                if (vespIn) vespIn.innerText = h3;
                if (vespOut) vespOut.innerText = h4;

                if (matInEst) matInEst.innerHTML = h1 !== "--:--:--" ? '<span style="color:#16a34a; font-weight:700;">🟢 Registrada</span>' : '<span style="color:#94a3b8;">Pendiente</span>';
                if (matOutEst) matOutEst.innerHTML = h2 !== "--:--:--" ? '<span style="color:#16a34a; font-weight:700;">🟢 Registrada</span>' : '<span style="color:#94a3b8;">Pendiente</span>';
                if (vespInEst) vespInEst.innerHTML = h3 !== "--:--:--" ? '<span style="color:#16a34a; font-weight:700;">🟢 Registrada</span>' : '<span style="color:#94a3b8;">Pendiente</span>';
                if (vespOutEst) vespOutEst.innerHTML = h4 !== "--:--:--" ? '<span style="color:#16a34a; font-weight:700;">🟢 Registrada</span>' : '<span style="color:#94a3b8;">Pendiente</span>';
            }
        }
    } catch (e) {
        console.warn("No se pudieron consultar marcas de hoy:", e);
    }
}

function inicializarLectorKiosco() {
    const inputGafete = document.getElementById("input-gafete");
    const alertaKiosco = document.getElementById("kiosco-alerta");
    if (!inputGafete || !alertaKiosco) return;

    setInterval(() => {
        const vistaKiosco = document.getElementById("vista-checador");
        if (vistaKiosco && vistaKiosco.style.display !== "none" && document.activeElement !== inputGafete) {
            inputGafete.focus();
        }
    }, 1200);

    // Auto-actualización periódica de la matriz cada 30 segundos
    setInterval(() => {
        const vistaKiosco = document.getElementById("vista-checador");
        if (vistaKiosco && vistaKiosco.style.display !== "none") {
            cargarMatrizKiosco();
        }
    }, 30000);

    inputGafete.addEventListener("keydown", async function(event) {
        if (event.key === "Enter") {
            event.preventDefault();
            const qrCode = inputGafete.value.trim();
            inputGafete.value = ""; 
            if (!qrCode) return;

            const ahoraTS = Date.now();
            if (memoriaKiosco[qrCode] && (ahoraTS - memoriaKiosco[qrCode]) < 60000) {
                mostrarAlerta("⏱️ Asistencia ya registrada recientemente.", "#fef3c7", "#92400e", "#f59e0b");
                reproducirBeepKiosco('warn');
                return;
            }
            memoriaKiosco[qrCode] = ahoraTS;
            
            try {
                const respuesta = await fetch(`${API_URL}/api/asistencia/checar`, {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ id_empleado: qrCode, tipo_movimiento: "CHEQUEO", estatus: "ASISTENCIA", observaciones: "Kiosco HTML" })
                });
                const resultado = await respuesta.json();

                if (respuesta.ok && resultado.status !== "WARNING") {
                    try {
                        // 🗣️ Le pasamos el ID escaneado (qrCode) y el nombre de respaldo
                        decirSaludoKiosco(qrCode, resultado.nombre_empleado || "");
                    } catch (errVoz) { console.warn("Aviso en voz kiosco:", errVoz); }
                }
                
                try {
                    const resEmps = await fetch(`${API_URL}/api/empleados`);
                    const emp = (await resEmps.json()).find(e => String(e.id_empleado).trim() === qrCode);
                    if (emp) {
                        document.getElementById("scan-nombre").innerText = emp.nombre;
                        document.getElementById("scan-id").innerText = `ID: ${emp.id_empleado}`;
                        if (resultado.tipo_rh) {
                            const badge = document.getElementById("scan-badge");
                            badge.innerText = `🌴 ${resultado.tipo_rh}`;
                            badge.style.background = "#dcfce7";
                            badge.style.color = "#166534";
                        } else if (resultado.op_vinculada) {
                            const badge = document.getElementById("scan-badge");
                            const op = resultado.op_vinculada;
                            const esTarde = (op.estatus === "RETARDO");
                            badge.innerText = esTarde ? `🔴 RETARDO OP-${op.folio}` : `🟢 A TIEMPO OP-${op.folio}`;
                            badge.style.background = esTarde ? "#fee2e2" : "#dcfce7";
                            badge.style.color = esTarde ? "#991b1b" : "#166534";
                        } else {
                            document.getElementById("scan-badge").innerText = resultado.status === "WARNING" ? "🚨 RETARDO / OMISIÓN" : "✅ REGISTRADO";
                        }
                        document.getElementById("scan-foto").src = `${API_URL}/fotos/${emp.id_empleado}.jpg`;
                    }
                } catch (e) {}

                if (respuesta.ok && resultado.status !== "WARNING") {
                    reproducirBeepKiosco('ok');
                    mostrarAlerta(`✅ ${resultado.mensaje}`, "#d1fae5", "#065f46", "#10b981");
                } else if (resultado.status === "WARNING") {
                    reproducirBeepKiosco('warn');
                    mostrarAlerta(`⚠️ ${resultado.mensaje}`, "#fef3c7", "#92400e", "#f59e0b");
                } else {
                    reproducirBeepKiosco('warn');
                    mostrarAlerta(`❌ ${resultado.detail || "Error al registrar."}`, "#fee2e2", "#991b1b", "#ef4444");
                }

                cargarMatrizKiosco(qrCode);
            } catch (error) { 
                reproducirBeepKiosco('warn');
                mostrarAlerta("📡 Error de conexión con el servidor.", "#fee2e2", "#991b1b", "#ef4444"); 
            }
        }
    });

    function mostrarAlerta(texto, bg, color, border) {
        alertaKiosco.style.display = "block";
        alertaKiosco.style.backgroundColor = bg;
        alertaKiosco.style.color = color;
        alertaKiosco.style.border = `1px solid ${border}`;
        alertaKiosco.innerText = texto;
        setTimeout(() => alertaKiosco.style.display = "none", 4000);
    }
}


// ══════════════════════════════════════════════════════════════════════
// HELPERS CENTRO DE NOTIFICACIONES
// ══════════════════════════════════════════════════════════════════════

/**
 * Abre/cierra el dropdown de una tarjeta de notificación.
 * Rota el icono caret al abrir.
 */
/**
 * Abre una OP específica en el módulo de Órdenes de Producción y posiciona en Convocados
 */
function abrirOPEspecifica(idEvento) {
    if (typeof cambiarVista === 'function') {
        cambiarVista('vista-ops');
    }
    setTimeout(() => {
        const selectFolios = document.getElementById('select-folios-op');
        if (selectFolios) {
            selectFolios.value = String(idEvento);
        }
        if (typeof cargarDetalleOP === 'function') {
            cargarDetalleOP(String(idEvento));
        }
        setTimeout(() => {
            const seccionConv = document.getElementById('contenedor-multiselect-personal');
            if (seccionConv) {
                seccionConv.scrollIntoView({ behavior: 'smooth', block: 'center' });
            }
        }, 500);
    }, 350);
}

function toggleNotifDropdown(uid) {
    const panel = document.getElementById(uid);
    const caret = document.getElementById(uid + '-caret');
    if (!panel) return;
    const open = panel.style.display === 'none' || panel.style.display === '';
    panel.style.display = open ? 'block' : 'none';
    if (caret) caret.style.transform = open ? 'rotate(180deg)' : 'rotate(0deg)';
}

/**
 * Navega a la vista de RH y activa la pestaña indicada.
 * pestana: 'expediente' | 'vacaciones' | 'contratos' | 'permisos' | 'capacitacion' | 'documentos'
 */
function activarPestanaRH(pestana) {
    // Mapeo de nombre a valor que usa cambiarPestanaRH() en index.html
    const tabMap = {
        'expediente':     'documentos',
        'vacaciones':     'vacaciones',
        'contratos':      'contratos',
        'permisos':       'permisos',
        'capacitacion':   'capacitacion',
        'documentos':     'documentos'
    };
    const tabVal = tabMap[pestana] || pestana;
    if (typeof cambiarPestanaRH === 'function') {
        cambiarPestanaRH(tabVal);
    }
}

// ─── Helper de Enlace Directo: Notificación -> Dictamen de Permiso en RH ────
async function abrirDictamenPermisoDesdeNotif(idEmpleado, idPermiso) {
    try {
        if (typeof cambiarVista === 'function') {
            cambiarVista('vista-rh');
        }
        if (typeof seleccionarEmpleadoRH === 'function') {
            await seleccionarEmpleadoRH(idEmpleado);
        }
        if (typeof cambiarPestanaRH === 'function') {
            cambiarPestanaRH('permisos');
        }
        setTimeout(() => {
            if (typeof abrirModalDictamenPermiso === 'function') {
                abrirModalDictamenPermiso(idPermiso);
            }
        }, 350);
    } catch (e) {
        console.error('Error al abrir dictamen desde notificación:', e);
    }
}

// ==============================================================================
// REDIRECCIÓN A SEGUIMIENTO DE TALLER (EMPLEADOS 201 Y 202)
// ==============================================================================
function irASeguimientoTaller(idEquipo, numServicio) {
    cambiarVista('vista-danados');
    setTimeout(() => {
        if (typeof abrirExpedienteEquipoModal === 'function') {
            abrirExpedienteEquipoModal(idEquipo, idEquipo, numServicio);
        }
    }, 350);
}

window.irARadarPreventivoSoporteTI = function() {
    cambiarVista('vista-danados');
    setTimeout(() => {
        if (typeof cambiarPestanaMantenimiento === 'function') {
            cambiarPestanaMantenimiento('preventivo');
        }
    }, 250);
};

window.abrirModalSoporteTI202 = function() {
    const data = window._soporteTIPendientes202 || { total: 0, preventivos: [], reparaciones: [] };
    const preventivos = Array.isArray(data.preventivos) ? data.preventivos : [];
    const reparaciones = Array.isArray(data.reparaciones) ? data.reparaciones : [];
    const esc = (s) => String(s ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;').replace(/'/g, '&#39;');

    const htmlPreventivos = preventivos.length === 0
        ? `<div style="padding:12px; background:#f8fafc; border:1px dashed #cbd5e1; border-radius:8px; color:#64748b; font-size:12.5px; text-align:center;">Sin mantenimientos preventivos próximos (≤ 3 días) ni en curso.</div>`
        : preventivos.map(p => `
            <div style="display:flex; align-items:center; justify-content:space-between; gap:10px; padding:10px 12px; background:#eef2ff; border:1px solid #c7d2fe; border-radius:8px; margin-bottom:8px; text-align:left; flex-wrap:wrap;">
                <div style="flex:1; min-width:220px;">
                    <div style="font-size:13px; font-weight:700; color:#1e1b4b;">
                        ${esc(p.EQUIPO || p.CODIGO)}
                        <span style="font-size:11px; font-family:monospace; color:#2563eb; background:white; padding:1px 6px; border-radius:4px; margin-left:4px;">${esc(p.CODIGO)}</span>
                        <span style="font-size:10.5px; font-weight:800; color:${p.DIAS_RESTANTES < 0 ? '#b91c1c' : '#4338ca'}; background:${p.DIAS_RESTANTES < 0 ? '#fee2e2' : '#e0e7ff'}; padding:2px 6px; border-radius:4px; margin-left:4px;">${esc(p.ESTADO)}</span>
                    </div>
                    <div style="font-size:11.5px; color:#334155; margin-top:3px;">
                        <b>Servicio programado:</b> ${esc(p.DETALLE)}
                    </div>
                </div>
                <div>
                    ${p.EN_TALLER
                        ? `<button type="button" onclick="Swal.close(); irASeguimientoTaller('${esc(p.CODIGO)}', '${esc(p.NUM_SERVICIO)}');" style="background:#4f46e5; color:white; border:none; padding:7px 11px; border-radius:6px; cursor:pointer; font-size:11.5px; font-weight:700;">Ver en Taller ➔</button>`
                        : `<button type="button" onclick="Swal.close(); irARadarPreventivoSoporteTI();" style="background:#4f46e5; color:white; border:none; padding:7px 11px; border-radius:6px; cursor:pointer; font-size:11.5px; font-weight:700;">Ir a Radar Preventivo ➔</button>`
                    }
                </div>
            </div>
        `).join('');

    const htmlReparaciones = reparaciones.length === 0
        ? `<div style="padding:12px; background:#f8fafc; border:1px dashed #cbd5e1; border-radius:8px; color:#64748b; font-size:12.5px; text-align:center;">Sin equipos asignados a Sistemas / TI para reparación.</div>`
        : reparaciones.map(r => `
            <div style="display:flex; align-items:center; justify-content:space-between; gap:10px; padding:10px 12px; background:#fef2f2; border:1px solid #fecaca; border-radius:8px; margin-bottom:8px; text-align:left; flex-wrap:wrap;">
                <div style="flex:1; min-width:220px;">
                    <div style="font-size:13px; font-weight:700; color:#0f172a;">
                        ${esc(r.EQUIPO || r.CODIGO)}
                        <span style="font-size:11px; font-family:monospace; color:#2563eb; background:white; padding:1px 6px; border-radius:4px; margin-left:4px;">${esc(r.CODIGO)}</span>
                        <span style="font-size:10.5px; font-weight:700; color:#b91c1c; background:#fee2e2; padding:2px 6px; border-radius:4px; margin-left:4px;">${esc(r.ESTADO)}</span>
                    </div>
                    <div style="font-size:11.5px; color:#475569; margin-top:3px;">
                        <b>Falla:</b> "${esc(r.FALLA)}"
                    </div>
                    <div style="font-size:11px; color:#64748b; margin-top:2px;">
                        Reportó: <b>${esc(r['REPORTÓ'] || 'Personal')}</b> • Fecha: <b>${esc(String(r.FECHA || '').substring(0, 10))}</b>
                    </div>
                </div>
                <div>
                    <button type="button" onclick="Swal.close(); irASeguimientoTaller('${esc(r.CODIGO)}', '${esc(r.NUM_SERVICIO)}');" style="background:#dc2626; color:white; border:none; padding:7px 11px; border-radius:6px; cursor:pointer; font-size:11.5px; font-weight:700;">Dar Seguimiento ➔</button>
                </div>
            </div>
        `).join('');

    Swal.fire({
        title: '💻 Soporte TI — Equipos por Revisar',
        width: 760,
        html: `
            <div style="text-align:left; max-height:65vh; overflow-y:auto; padding-right:4px;">
                <div style="margin-bottom:14px;">
                    <div style="font-size:13px; font-weight:800; color:#4338ca; margin-bottom:6px; display:flex; align-items:center; justify-content:space-between;">
                        <span>🗓️ Mantenimiento Preventivo Programado (≤ 3 días / en taller)</span>
                        <span style="background:#e0e7ff; color:#4338ca; padding:2px 8px; border-radius:999px; font-size:11px;">${preventivos.length}</span>
                    </div>
                    ${htmlPreventivos}
                </div>
                <div>
                    <div style="font-size:13px; font-weight:800; color:#b91c1c; margin-bottom:6px; display:flex; align-items:center; justify-content:space-between;">
                        <span>🔧 Equipos Asignados para Reparación (Sistemas / TI)</span>
                        <span style="background:#fee2e2; color:#b91c1c; padding:2px 8px; border-radius:999px; font-size:11px;">${reparaciones.length}</span>
                    </div>
                    ${htmlReparaciones}
                </div>
            </div>
        `,
        showCancelButton: true,
        confirmButtonText: '💬 Abrir Chat Soporte TI',
        confirmButtonColor: '#0f766e',
        cancelButtonText: 'Cerrar'
    }).then((res) => {
        if (res.isConfirmed) {
            window.open('chat.html?arista=soporte', '_blank');
        }
    });
};


// ══════════════════════════════════════════════════════════════════
// 📝 MÓDULO SOLICITUD DE PERMISOS DIRECTO DESDE INICIO (PARA TODO EL PERSONAL)
// Soporta tanto Días Completos como Permisos por Horas (Llegadas tarde, etc.)
// ══════════════════════════════════════════════════════════════════

window.cambiarModalidadPermiso = function(mod) {
    const inputMod = document.getElementById('swal-per-modalidad');
    const btnDias = document.getElementById('swal-btn-mod-dias');
    const btnHoras = document.getElementById('swal-btn-mod-horas');
    const secDias = document.getElementById('sec-per-dias');
    const secHoras = document.getElementById('sec-per-horas');
    if (!inputMod || !btnDias || !btnHoras || !secDias || !secHoras) return;

    inputMod.value = mod;

    if (mod === 'HORAS') {
        btnHoras.style.background = '#ecfdf5';
        btnHoras.style.borderColor = '#059669';
        btnHoras.style.color = '#065f46';
        btnHoras.style.borderWidth = '2px';

        btnDias.style.background = '#f8fafc';
        btnDias.style.borderColor = '#cbd5e1';
        btnDias.style.color = '#64748b';
        btnDias.style.borderWidth = '1.5px';

        secDias.style.display = 'none';
        secHoras.style.display = 'block';

        // Si estaba seleccionado vacaciones, cambiar a ausentismo en horas porque vacaciones no aplican por horas
        const selTipo = document.getElementById('swal-per-tipo');
        if (selTipo && selTipo.value === 'VACACIONES') {
            selTipo.value = 'AUSENTISMO EN HRS. HÁBILES';
        }
        window.recalcularHorasModalPermiso();
    } else {
        btnDias.style.background = '#ecfdf5';
        btnDias.style.borderColor = '#059669';
        btnDias.style.color = '#065f46';
        btnDias.style.borderWidth = '2px';

        btnHoras.style.background = '#f8fafc';
        btnHoras.style.borderColor = '#cbd5e1';
        btnHoras.style.color = '#64748b';
        btnHoras.style.borderWidth = '1.5px';

        secDias.style.display = 'block';
        secHoras.style.display = 'none';
        window.recalcularDiasModalPermiso();
    }
};

window.alCambiarTipoPermiso = function() {
    const selTipo = document.getElementById('swal-per-tipo');
    if (!selTipo) return;
    const val = selTipo.value;

    if (val === 'LACTANCIA') {
        window.cambiarModalidadPermiso('HORAS');
        const elIni = document.getElementById('swal-per-hora-ini');
        const elFin = document.getElementById('swal-per-hora-fin');
        const elNum = document.getElementById('swal-per-num-horas');
        if (elIni && elFin && elNum) {
            elIni.value = '13:00';
            elFin.value = '14:00';
            elNum.value = '1';
        }
        window.recalcularHorasModalPermiso();
    } else if (val === 'AUSENTISMO EN HRS. HÁBILES') {
        window.cambiarModalidadPermiso('HORAS');
    } else if (val === 'VACACIONES' || val === 'POR PATERNIDAD' || val === 'NUPCIAS' || val === 'CUMPLEAÑOS' || val === 'DÍAS ECONÓMICOS' || val === 'DEFUNCIÓN DE FAMILIARES') {
        window.cambiarModalidadPermiso('DIAS');
    }
};

window.alCambiarTipoHorarioPermiso = function() {
    const tipoH = document.getElementById('swal-per-tipo-horario')?.value;
    const elIni = document.getElementById('swal-per-hora-ini');
    const elFin = document.getElementById('swal-per-hora-fin');
    const elNum = document.getElementById('swal-per-num-horas');
    if (!tipoH || !elIni || !elFin || !elNum) return;

    if (tipoH === 'LLEGADA_TARDE') {
        elIni.value = '09:00';
        elFin.value = '11:00';
        elNum.value = '2';
    } else if (tipoH === 'SALIDA_TEMPRANA') {
        elIni.value = '17:00';
        elFin.value = '19:00';
        elNum.value = '2';
    } else if (tipoH === 'INTERMEDIO') {
        elIni.value = '12:00';
        elFin.value = '14:00';
        elNum.value = '2';
    }
    window.recalcularHorasModalPermiso();
};

window.recalcularHorasModalPermiso = function() {
    const elIni = document.getElementById('swal-per-hora-ini');
    const elFin = document.getElementById('swal-per-hora-fin');
    const elNum = document.getElementById('swal-per-num-horas');
    const elBadge = document.getElementById('swal-per-horas-badge');
    const tipoH = document.getElementById('swal-per-tipo-horario')?.value;
    if (!elIni || !elFin || !elNum || !elBadge) return;

    if (elIni.value && elFin.value) {
        const [h1, m1] = elIni.value.split(':').map(Number);
        const [h2, m2] = elFin.value.split(':').map(Number);
        const minTot1 = (h1 * 60) + m1;
        const minTot2 = (h2 * 60) + m2;
        if (minTot2 > minTot1) {
            const diffH = (minTot2 - minTot1) / 60;
            elNum.value = (Math.round(diffH * 10) / 10).toFixed(diffH % 1 === 0 ? 0 : 1);
        }
    }

    const numH = parseFloat(elNum.value || 0);
    let desc = '';
    if (tipoH === 'LLEGADA_TARDE') {
        desc = `Llegará a laborar a las <b>${elFin.value || '11:00'}</b> (${numH} hr${numH !== 1 ? 's' : ''} solicitadas)`;
    } else if (tipoH === 'SALIDA_TEMPRANA') {
        desc = `Saldrá a las <b>${elIni.value || '17:00'}</b> (${numH} hr${numH !== 1 ? 's' : ''} antes)`;
    } else {
        desc = `De <b>${elIni.value || '09:00'}</b> a <b>${elFin.value || '11:00'}</b> (${numH} hr${numH !== 1 ? 's' : ''})`;
    }

    elBadge.innerHTML = `⏱️ Tiempo solicitado: <b style="color:#0f766e;font-size:13.5px;background:#ccfbf1;padding:2px 8px;border-radius:6px;">${numH} hora(s)</b> · ${desc}`;
};

window.recalcularDiasModalPermiso = function() {
    const elIni = document.getElementById('swal-per-inicio');
    const elFin = document.getElementById('swal-per-fin');
    const elBadge = document.getElementById('swal-per-dias-badge');
    const tipo = document.getElementById('swal-per-tipo')?.value || '';
    if (!elIni || !elFin || !elBadge) return;

    if (elIni.value) {
        elFin.min = elIni.value;
        if (elFin.value && elFin.value < elIni.value) {
            elFin.value = elIni.value;
        }
    }

    if (!elIni.value || !elFin.value) return;

    const parts1 = elIni.value.split('-').map(Number);
    const parts2 = elFin.value.split('-').map(Number);
    const cur = new Date(parts1[0], parts1[1] - 1, parts1[2]);
    const fin = new Date(parts2[0], parts2[1] - 1, parts2[2]);
    if (isNaN(cur.getTime()) || isNaN(fin.getTime())) return;

    if (fin < cur) {
        elBadge.innerHTML = `<span style="color:#dc2626;font-weight:700;">⚠️ La fecha de fin no puede ser anterior a la de inicio</span>`;
        return;
    }

    const esVac = tipo === 'VACACIONES';
    if (esVac) {
        let diasLab = 0;
        let domingos = 0;
        let iter = new Date(cur);
        while (iter <= fin) {
            if (iter.getDay() === 0) { // Domingo
                domingos++;
            } else {
                diasLab++;
            }
            iter.setDate(iter.getDate() + 1);
        }
        diasLab = Math.max(1, diasLab);
        elBadge.innerHTML = `📅 Días de vacaciones: <b style="color:#0f766e;font-size:14px;background:#ccfbf1;padding:2px 8px;border-radius:6px;">${diasLab} día(s) laborables</b> ${domingos > 0 ? `<span style="font-size:12px;color:#047857;margin-left:4px;">(⚖️ ${domingos} domingo(s) de descanso legal excluido)</span>` : ''}`;
    } else {
        const diff = Math.round((fin - cur) / (1000 * 60 * 60 * 24)) + 1;
        elBadge.innerHTML = `📅 Días a solicitar: <b style="color:#0f766e;font-size:14px;background:#ccfbf1;padding:2px 8px;border-radius:6px;">${diff} día${diff !== 1 ? 's' : ''}</b>`;
    }
};

window.abrirModalSolicitarPermisoInicio = async function(tipoDefault = '', diasDisponiblesVac = null) {
    let u = window.usuarioLogueado;
    if (!u) {
        try {
            const stored = localStorage.getItem("vpro_chat_usuario");
            if (stored) u = JSON.parse(stored);
        } catch(e) {}
    }

    const idEmp = u?.id_empleado || localStorage.getItem('usuario_id');
    const nomEmp = u?.nombre_completo || u?.nombre || localStorage.getItem('usuario_nombre') || 'Colaborador';
    const fotoEmp = u?.foto_url || `${API_URL}/fotos/${idEmp}.jpg`;

    if (!idEmp) {
        Swal.fire({
            icon: 'warning',
            title: 'Sesión no identificada',
            text: 'Por favor inicia sesión para solicitar un permiso laboral.',
            confirmButtonColor: '#059669'
        });
        return;
    }

    const _nowLocalModal = new Date();
    const hoy = `${_nowLocalModal.getFullYear()}-${String(_nowLocalModal.getMonth() + 1).padStart(2, '0')}-${String(_nowLocalModal.getDate()).padStart(2, '0')}`;
    const esVac = (tipoDefault || '').toUpperCase().includes('VAC');

    const htmlModal = `
        <div style="text-align: left; font-family: inherit; color: #1e293b;">
            <!-- Header colaborador -->
            <div style="display: flex; align-items: center; gap: 12px; background: #f8fafc; border: 1px solid #e2e8f0; padding: 10px 14px; border-radius: 10px; margin-bottom: 14px;">
                <img src="${fotoEmp}" onerror="this.src='vendor/img/avatar_default.png'" style="width: 44px; height: 44px; border-radius: 50%; object-fit: cover; border: 2px solid #10b981;">
                <div>
                    <div style="font-size: 14px; font-weight: 700; color: #0f172a;">${nomEmp}</div>
                    <div style="font-size: 12px; color: #64748b;">ID Empleado: <b>#${idEmp}</b> ${diasDisponiblesVac ? `· Vacaciones disponibles: <b style="color:#059669;">${diasDisponiblesVac} días</b>` : ''}</div>
                </div>
            </div>

            <!-- Selector de Modalidad (Días Completos vs Horas) -->
            <div style="margin-bottom: 14px;">
                <label style="display: block; font-size: 12px; font-weight: 700; color: #334155; margin-bottom: 6px;">
                    ⏱️ Duración / Modalidad del Permiso:
                </label>
                <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 8px;">
                    <button type="button" id="swal-btn-mod-dias" onclick="window.cambiarModalidadPermiso('DIAS')" 
                            style="padding: 9px 12px; border-radius: 8px; border: 2px solid #059669; background: #ecfdf5; color: #065f46; font-weight: 700; font-size: 12.5px; cursor: pointer; display: flex; align-items: center; justify-content: center; gap: 7px; transition: all 0.2s;">
                        <i class="ph ph-calendar-blank" style="font-size: 17px;"></i> 📅 Día(s) Completo(s)
                    </button>
                    <button type="button" id="swal-btn-mod-horas" onclick="window.cambiarModalidadPermiso('HORAS')" 
                            style="padding: 9px 12px; border-radius: 8px; border: 1.5px solid #cbd5e1; background: #f8fafc; color: #64748b; font-weight: 700; font-size: 12.5px; cursor: pointer; display: flex; align-items: center; justify-content: center; gap: 7px; transition: all 0.2s;">
                        <i class="ph ph-clock" style="font-size: 17px;"></i> ⏱️ Por Horas (Parcial)
                    </button>
                </div>
                <input type="hidden" id="swal-per-modalidad" value="DIAS">
            </div>

            <!-- Tipo de Permiso -->
            <div style="margin-bottom: 14px;">
                <label style="display: block; font-size: 12px; font-weight: 700; color: #334155; margin-bottom: 5px;">
                    📌 Motivo / Tipo de Ausencia o Permiso:
                </label>
                <select id="swal-per-tipo" onchange="window.alCambiarTipoPermiso()" style="width: 100%; padding: 9px 12px; border-radius: 8px; border: 1px solid #cbd5e1; font-size: 13px; font-weight: 600; color: #0f172a; background: white; outline: none; box-sizing: border-box;">
                    <option value="DÍAS ECONÓMICOS" ${!esVac && (tipoDefault === 'DÍAS ECONÓMICOS' || !tipoDefault) ? 'selected' : ''}>💵 Días Económicos</option>
                    <option value="DEFUNCIÓN DE FAMILIARES" ${tipoDefault === 'DEFUNCIÓN DE FAMILIARES' ? 'selected' : ''}>🖤 Defunción de Familiares</option>
                    <option value="POR PATERNIDAD" ${tipoDefault === 'POR PATERNIDAD' ? 'selected' : ''}>👶 Por Paternidad (5 días LFT)</option>
                    <option value="NUPCIAS" ${tipoDefault === 'NUPCIAS' ? 'selected' : ''}>💍 Nupcias (Matrimonio)</option>
                    <option value="CUIDADOS MATERNOS" ${tipoDefault === 'CUIDADOS MATERNOS' ? 'selected' : ''}>🤱 Cuidados Maternos</option>
                    <option value="LICENCIA MÉDICA PARTICULAR" ${tipoDefault === 'LICENCIA MÉDICA PARTICULAR' || tipoDefault === 'MEDICO' ? 'selected' : ''}>🩺 Licencia Médica Particular / Consulta</option>
                    <option value="LACTANCIA" ${tipoDefault === 'LACTANCIA' ? 'selected' : ''}>🍼 Lactancia</option>
                    <option value="AUSENTISMO EN HRS. HÁBILES" ${tipoDefault === 'AUSENTISMO EN HRS. HÁBILES' ? 'selected' : ''}>⏱️ Ausentismo en hrs. Hábiles</option>
                    <option value="PERMUTA DE DÍAS" ${tipoDefault === 'PERMUTA DE DÍAS' ? 'selected' : ''}>🔄 Permuta de Días</option>
                    <option value="PERMUTA POR TIEMPO EXTRA" ${tipoDefault === 'PERMUTA POR TIEMPO EXTRA' ? 'selected' : ''}>⏳ Permuta por tiempo Extra</option>
                    <option value="CUMPLEAÑOS" ${tipoDefault === 'CUMPLEAÑOS' ? 'selected' : ''}>🎂 Cumpleaños</option>
                    <option value="PERMISO MENOR SIN GOCE DE SALARIO" ${tipoDefault === 'PERMISO MENOR SIN GOCE DE SALARIO' ? 'selected' : ''}>📋 Permiso menor sin goce de salario</option>
                    <option value="VACACIONES" ${esVac ? 'selected' : ''}>🏖️ Días de Vacaciones (LFT)</option>
                    <option value="OTRO PERMISO ESPECIAL" ${tipoDefault === 'OTRO PERMISO ESPECIAL' || tipoDefault === 'OTRO' ? 'selected' : ''}>📝 Otro Permiso Especial</option>
                </select>
            </div>

            <!-- SECCIÓN 1: Días Completos -->
            <div id="sec-per-dias" style="display: block;">
                <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 12px; margin-bottom: 6px;">
                    <div>
                        <label style="display: block; font-size: 12px; font-weight: 700; color: #334155; margin-bottom: 4px;">
                            📅 Fecha de Inicio:
                        </label>
                        <input type="date" id="swal-per-inicio" value="${hoy}" min="${hoy}" onchange="window.recalcularDiasModalPermiso()" 
                               style="width: 100%; padding: 8px 10px; border-radius: 8px; border: 1px solid #cbd5e1; font-size: 13px; font-weight: 600; color: #0f172a; box-sizing: border-box;">
                    </div>
                    <div>
                        <label style="display: block; font-size: 12px; font-weight: 700; color: #334155; margin-bottom: 4px;">
                            📅 Fecha de Fin:
                        </label>
                        <input type="date" id="swal-per-fin" value="${hoy}" min="${hoy}" onchange="window.recalcularDiasModalPermiso()" 
                               style="width: 100%; padding: 8px 10px; border-radius: 8px; border: 1px solid #cbd5e1; font-size: 13px; font-weight: 600; color: #0f172a; box-sizing: border-box;">
                    </div>
                </div>
                <div id="swal-per-dias-badge" style="font-size: 12px; color: #475569; margin-bottom: 12px; padding-left: 2px;">
                    📅 Días a solicitar: <b style="color:#0f766e;font-size:13.5px;background:#ccfbf1;padding:2px 8px;border-radius:6px;">1 día</b>
                </div>
            </div>

            <!-- SECCIÓN 2: Por Horas (Parcial) -->
            <div id="sec-per-horas" style="display: none; background: #f0fdf4; border: 1.5px solid #bbf7d0; border-radius: 10px; padding: 12px; margin-bottom: 12px;">
                <div style="margin-bottom: 10px;">
                    <label style="display: block; font-size: 12px; font-weight: 700; color: #166534; margin-bottom: 4px;">
                        📅 Día del Permiso por Horas:
                    </label>
                    <input type="date" id="swal-per-fecha-hora" value="${hoy}" min="${hoy}" 
                           style="width: 100%; padding: 8px 10px; border-radius: 8px; border: 1px solid #86efac; font-size: 13px; font-weight: 700; color: #14532d; background: white; box-sizing: border-box;">
                </div>

                <div style="margin-bottom: 10px;">
                    <label style="display: block; font-size: 12px; font-weight: 700; color: #166534; margin-bottom: 4px;">
                        🕒 Tipo de Situación:
                    </label>
                    <select id="swal-per-tipo-horario" onchange="window.alCambiarTipoHorarioPermiso()" 
                            style="width: 100%; padding: 8px 10px; border-radius: 8px; border: 1px solid #86efac; font-size: 12.5px; font-weight: 600; color: #14532d; background: white; outline: none; box-sizing: border-box;">
                        <option value="LLEGADA_TARDE">🚗 Llegada tardía (Llegar más tarde por la mañana)</option>
                        <option value="SALIDA_TEMPRANA">🏃 Salida anticipada (Retirarse antes de finalizar jornada)</option>
                        <option value="INTERMEDIO">🔄 Salida intermedia (Salir y regresar durante el día)</option>
                        <option value="PERSONALIZADO">⏱️ Rango de horas personalizado</option>
                    </select>
                </div>

                <div style="display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 8px; margin-bottom: 6px;">
                    <div>
                        <label style="display: block; font-size: 11.5px; font-weight: 700; color: #166534; margin-bottom: 3px;">
                            Hora Desde:
                        </label>
                        <input type="time" id="swal-per-hora-ini" value="09:00" onchange="window.recalcularHorasModalPermiso()" 
                               style="width: 100%; padding: 7px 8px; border-radius: 6px; border: 1px solid #86efac; font-size: 12.5px; font-weight: 700; color: #14532d; box-sizing: border-box;">
                    </div>
                    <div>
                        <label style="display: block; font-size: 11.5px; font-weight: 700; color: #166534; margin-bottom: 3px;">
                            Hora Hasta:
                        </label>
                        <input type="time" id="swal-per-hora-fin" value="11:00" onchange="window.recalcularHorasModalPermiso()" 
                               style="width: 100%; padding: 7px 8px; border-radius: 6px; border: 1px solid #86efac; font-size: 12.5px; font-weight: 700; color: #14532d; box-sizing: border-box;">
                    </div>
                    <div>
                        <label style="display: block; font-size: 11.5px; font-weight: 700; color: #166534; margin-bottom: 3px;">
                            Total Horas:
                        </label>
                        <input type="number" id="swal-per-num-horas" value="2" step="0.5" min="0.5" max="12" onchange="window.recalcularHorasModalPermiso()" 
                               style="width: 100%; padding: 7px 8px; border-radius: 6px; border: 1px solid #86efac; font-size: 12.5px; font-weight: 800; color: #047857; text-align: center; box-sizing: border-box;">
                    </div>
                </div>

                <div id="swal-per-horas-badge" style="font-size: 11.5px; color: #15803d; margin-top: 6px; line-height: 1.4;">
                    ⏱️ Tiempo solicitado: <b style="color:#0f766e;font-size:13px;background:#ccfbf1;padding:2px 8px;border-radius:6px;">2 hora(s)</b> · Llegará a las <b>11:00</b>
                </div>
            </div>

            <!-- Motivo / Justificación -->
            <div style="margin-bottom: 12px;">
                <label style="display: block; font-size: 12px; font-weight: 700; color: #334155; margin-bottom: 5px;">
                    📝 Motivo o Justificación <span style="color:#dc2626;">*</span>:
                </label>
                <textarea id="swal-per-motivo" rows="2" placeholder="Ej: Mañana llegaré tarde 2 horas por evento escolar de mi hija / Cita médica..." 
                          style="width: 100%; padding: 9px 12px; border-radius: 8px; border: 1px solid #cbd5e1; font-size: 12.5px; font-family: inherit; color: #0f172a; box-sizing: border-box; resize: vertical;"></textarea>
            </div>

            <!-- Adjuntar Comprobante -->
            <div style="margin-bottom: 12px; background: #f8fafc; border: 1px dashed #cbd5e1; border-radius: 8px; padding: 9px 12px;">
                <label style="display: flex; align-items: center; gap: 6px; font-size: 12px; font-weight: 700; color: #334155; margin-bottom: 4px;">
                    <i class="ph ph-paperclip" style="font-size: 15px; color: #059669;"></i> Adjuntar Justificante / Citatorio / Foto (Opcional):
                </label>
                <input type="file" id="swal-per-archivo" accept="image/*,.pdf,.doc,.docx" 
                       style="width: 100%; font-size: 12px; color: #475569; margin-top: 4px;">
            </div>

            <!-- Nota de proceso -->
            <div style="background: #eff6ff; border-left: 4px solid #3b82f6; border-radius: 6px; padding: 8px 12px; font-size: 11px; color: #1e40af; line-height: 1.4;">
                ℹ️ <b>Autorización en Reloj Checador:</b> Tu solicitud quedará en estatus <b>PENDIENTE</b>. Al ser autorizada por <b>Administración (Ana Lilia)</b>, el reloj checador justificará tu horario automáticamente sin generar retardo ni advertencia de conducta.
            </div>
        </div>
    `;

    const { value: formValues } = await Swal.fire({
        title: '<div style="display:flex;align-items:center;gap:8px;font-size:18px;color:#0f172a;"><i class="ph ph-calendar-plus" style="color:#059669;font-size:24px;"></i> Solicitar Permiso / Ausencia</div>',
        html: htmlModal,
        width: 530,
        showCancelButton: true,
        cancelButtonText: 'Cancelar',
        cancelButtonColor: '#94a3b8',
        confirmButtonText: '<i class="ph ph-paper-plane-tilt"></i> Enviar Solicitud a RH',
        confirmButtonColor: '#059669',
        focusConfirm: false,
        preConfirm: () => {
            const modalidad = document.getElementById('swal-per-modalidad')?.value || 'DIAS';
            const tipo = document.getElementById('swal-per-tipo')?.value;
            const motivo = document.getElementById('swal-per-motivo')?.value?.trim();
            const fileInput = document.getElementById('swal-per-archivo');

            if (!motivo) {
                Swal.showValidationMessage('Por favor escribe el motivo o justificación de tu solicitud.');
                return false;
            }

            if (modalidad === 'HORAS') {
                const fecha = document.getElementById('swal-per-fecha-hora')?.value;
                const horaIni = document.getElementById('swal-per-hora-ini')?.value;
                const horaFin = document.getElementById('swal-per-hora-fin')?.value;
                const numHoras = parseFloat(document.getElementById('swal-per-num-horas')?.value || 0);

                if (!fecha) {
                    Swal.showValidationMessage('Por favor selecciona la fecha del permiso por horas.');
                    return false;
                }
                if (!numHoras || numHoras <= 0) {
                    Swal.showValidationMessage('Por favor especifica un número de horas válido.');
                    return false;
                }

                return {
                    modalidad: 'HORAS',
                    inicio: fecha,
                    fin: fecha,
                    dias: 0,
                    horas: numHoras,
                    horaInicio: horaIni,
                    horaFin: horaFin,
                    tipo,
                    motivo,
                    file: fileInput && fileInput.files ? fileInput.files[0] : null
                };
            } else {
                const inicio = document.getElementById('swal-per-inicio')?.value;
                const fin = document.getElementById('swal-per-fin')?.value;

                if (!inicio || !fin) {
                    Swal.showValidationMessage('Por favor especifica las fechas de inicio y fin.');
                    return false;
                }
                if (fin < inicio) {
                    Swal.showValidationMessage('La fecha de fin no puede ser anterior a la de inicio.');
                    return false;
                }

                const parts1 = inicio.split('-').map(Number);
                const parts2 = fin.split('-').map(Number);
                const cur = new Date(parts1[0], parts1[1] - 1, parts1[2]);
                const end = new Date(parts2[0], parts2[1] - 1, parts2[2]);
                let dias = 0;

                if (tipo === 'VACACIONES') {
                    let iter = new Date(cur);
                    while (iter <= end) {
                        if (iter.getDay() !== 0) { // Excluir domingo
                            dias++;
                        }
                        iter.setDate(iter.getDate() + 1);
                    }
                    dias = Math.max(1, dias);
                } else {
                    dias = Math.round((end - cur) / (1000 * 60 * 60 * 24)) + 1;
                }

                return {
                    modalidad: 'DIAS',
                    inicio,
                    fin,
                    dias,
                    horas: null,
                    horaInicio: null,
                    horaFin: null,
                    tipo,
                    motivo,
                    file: fileInput && fileInput.files ? fileInput.files[0] : null
                };
            }
        }
    });

    if (formValues) {
        await window.procesarEnvioPermisoDesdeInicio(idEmp, nomEmp, formValues);
    }
};

window.procesarEnvioPermisoDesdeInicio = async function(idEmp, nomEmp, datos) {
    Swal.fire({
        title: 'Enviando solicitud...',
        html: '<div style="font-size:13px;color:#64748b;margin-top:8px;">Subiendo información y notificando a Recursos Humanos...</div>',
        allowOutsideClick: false,
        didOpen: () => Swal.showLoading()
    });

    try {
        let archivoUrl = null;

        // Subir archivo adjunto si existe
        if (datos.file) {
            try {
                const formData = new FormData();
                formData.append('archivo', datos.file);
                const uploadRes = await fetch(`${API_URL}/api/chat-admin/subir-adjunto/${encodeURIComponent(idEmp)}`, {
                    method: 'POST',
                    body: formData
                });
                if (uploadRes.ok) {
                    const uploadData = await uploadRes.json();
                    archivoUrl = uploadData.archivo_url;
                } else {
                    console.warn('No se pudo subir adjunto, se continúa sin archivo');
                }
            } catch (errUpload) {
                console.error('Error al subir comprobante:', errUpload);
            }
        }

        const _nowLocalEnv = new Date();
        const hoy = `${_nowLocalEnv.getFullYear()}-${String(_nowLocalEnv.getMonth() + 1).padStart(2, '0')}-${String(_nowLocalEnv.getDate()).padStart(2, '0')}`;
        const esVac = (datos.tipo || '').toUpperCase().includes('VAC');
        const payload = {
            id_empleado: String(idEmp),
            tipo_permiso: datos.tipo,
            fecha_solicitud: hoy,
            fecha_inicio: datos.inicio,
            fecha_fin: datos.fin,
            con_goce_de_sueldo: esVac ? true : false, // Vacaciones son siempre con goce por LFT
            justificacion: datos.motivo,
            archivo_justificante: archivoUrl,
            estatus: "PENDIENTE",
            impacta_asistencia: true,
            registrado_por: nomEmp,
            modalidad: datos.modalidad,
            horas_solicitadas: datos.horas,
            hora_inicio: datos.horaInicio,
            hora_fin: datos.horaFin
        };

        const res = await fetch(`${API_URL}/api/rh/permisos`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });

        if (res.ok) {
            const data = await res.json();
            const periodoDesc = datos.modalidad === 'HORAS'
                ? `El <b>${datos.inicio}</b> · <b>${datos.horas} hr(s)</b> (${datos.horaInicio} a ${datos.horaFin})`
                : `Del <b>${datos.inicio}</b> al <b>${datos.fin}</b> (${datos.dias} día${datos.dias !== 1 ? 's' : ''})`;

            await Swal.fire({
                icon: 'success',
                title: '📋 ¡Solicitud Enviada con Éxito!',
                html: `
                    <div style="text-align:left; font-size:13px; color:#334155; line-height:1.5;">
                        <p>Se ha registrado tu solicitud bajo el folio: <b style="color:#059669; font-size:15px;">${data.folio || ''}</b>.</p>
                        <div style="background:#f0fdf4; border:1px solid #bbf7d0; border-radius:8px; padding:10px 14px; margin:12px 0;">
                            <div>• <b>Modalidad:</b> ${datos.modalidad === 'HORAS' ? '⏱️ Por Horas (Permiso Parcial)' : '📅 Día(s) Completo(s)'}</div>
                            <div>• <b>Tipo:</b> ${datos.tipo}</div>
                            <div>• <b>Horario / Periodo:</b> ${periodoDesc}</div>
                            <div>• <b>Estatus:</b> <span style="background:#fef3c7;color:#b45309;padding:2px 8px;border-radius:10px;font-weight:700;font-size:11px;">⏳ PENDIENTE DE REVISIÓN</span></div>
                        </div>
                        <p style="font-size:12px; color:#64748b;">
                            Tu solicitud ha sido notificada en el <b>Chat Administrativo</b> y en el panel de <b>Administración / RRHH (Ana Lilia)</b> para su dictamen y sincronización con el Reloj Checador.
                        </p>
                    </div>
                `,
                confirmButtonText: 'Entendido',
                confirmButtonColor: '#059669'
            });

            // Recargar datos del inicio para reflejar la solicitud en el listado
            if (typeof cargarDatosInicio === 'function') {
                cargarDatosInicio();
            }
        } else {
            const errText = await res.text();
            throw new Error(errText || 'Error en el servidor al registrar permiso');
        }
    } catch (e) {
        console.error('Error al registrar permiso:', e);
        Swal.fire({
            icon: 'error',
            title: 'Error al enviar solicitud',
            text: `No se pudo enviar la solicitud: ${e.message}`,
            confirmButtonColor: '#dc2626'
        });
    }
};

window.abrirModalAclaracionChecada = async function() {
    if (!usuarioLogueado) return;
    const hoyIso = formatearFechaLocal(new Date());
    const { value: formVals } = await Swal.fire({
        title: '🕒 Solicitar Aclaración de Checada',
        html: `
            <div style="text-align:left; font-size:13px; display:flex; flex-direction:column; gap:10px;">
                <div>
                    <label style="font-weight:700; display:block; margin-bottom:4px;">Fecha de la checada:</label>
                    <input type="date" id="acl-fecha" class="swal2-input" style="margin:0; width:100%;" value="${hoyIso}" max="${hoyIso}">
                </div>
                <div>
                    <label style="font-weight:700; display:block; margin-bottom:4px;">Marca a corregir / agregar:</label>
                    <select id="acl-campo" class="swal2-select" style="margin:0; width:100%;">
                        <option value="hora_entrada">☀️ Entrada Matutina</option>
                        <option value="hora_salida">☀️ Salida Matutina (Comida)</option>
                        <option value="hora_entrada_v">🌙 Entrada Vespertina</option>
                        <option value="hora_salida_v">🌙 Salida Vespertina (Fin jornada)</option>
                    </select>
                </div>
                <div>
                    <label style="font-weight:700; display:block; margin-bottom:4px;">Hora real:</label>
                    <input type="time" id="acl-hora" class="swal2-input" style="margin:0; width:100%;" value="09:00">
                </div>
                <div>
                    <label style="font-weight:700; display:block; margin-bottom:4px;">Motivo / Justificación:</label>
                    <textarea id="acl-motivo" class="swal2-textarea" style="margin:0; width:100%;" placeholder="Ej. Se trabó el lector / cita médica autorizada / salida a locación..."></textarea>
                </div>
            </div>
        `,
        showCancelButton: true,
        confirmButtonText: 'Enviar a RRHH',
        cancelButtonText: 'Cancelar',
        confirmButtonColor: '#2563eb',
        preConfirm: () => {
            const fecha = document.getElementById('acl-fecha').value;
            const campo = document.getElementById('acl-campo').value;
            const hora_solicitada = document.getElementById('acl-hora').value;
            const motivo = document.getElementById('acl-motivo').value.trim();
            if (!fecha || !hora_solicitada || !motivo) {
                Swal.showValidationMessage('Completa la fecha, la hora real y el motivo.');
                return false;
            }
            return { fecha, campo, hora_solicitada, motivo };
        }
    });

    if (!formVals) return;
    try {
        const res = await fetch(`${API_URL}/api/asistencia/aclaraciones`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                id_empleado: usuarioLogueado.id_empleado,
                nombre_empleado: usuarioLogueado.nombre_completo || usuarioLogueado.nombre || '',
                ...formVals
            })
        });
        if (!res.ok) throw new Error('Error en servidor');
        Swal.fire('Enviada', 'Tu solicitud de aclaración fue enviada a RRHH para su revisión.', 'success');
    } catch (e) {
        Swal.fire('Error', 'No se pudo enviar la solicitud.', 'error');
    }
};

window.dictaminarAclaracionChecada = async function(idAclaracion, accion) {
    try {
        const res = await fetch(`${API_URL}/api/asistencia/aclaraciones/${idAclaracion}/dictaminar`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                accion,
                dictaminado_por: usuarioLogueado ? (usuarioLogueado.nombre_completo || usuarioLogueado.nombre) : 'ADMIN'
            })
        });
        if (!res.ok) throw new Error('No se pudo dictaminar');
        if (typeof Swal !== 'undefined') {
            Swal.fire('Listo', `Aclaración ${accion === 'APROBAR' ? 'aprobada y aplicada al checador' : 'rechazada'}.`, 'success');
        }
        if (typeof cargarDatosInicio === 'function') cargarDatosInicio();
    } catch (e) {
        alert('Error al dictaminar aclaración.');
    }
};
