import json
import csv
import time
import re
import unicodedata
from typing import Dict, Any, List, Optional
from fastapi import APIRouter, HTTPException
from sqlalchemy import text

from core.database import (
    engine_eventos, engine_personal, engine_inventario
)
from core.utils import safe_decode_hex, reparar_mojibake

router = APIRouter(tags=["📦 Checkout & Logística"])

def normalizar_texto(t: str) -> str:
    """Normaliza texto removiendo tildes, caracteres especiales y convirtiendo a mayúsculas."""
    if not t:
        return ""
    nfkd = unicodedata.normalize('NFKD', str(t))
    sin_tildes = "".join([c for c in nfkd if not unicodedata.combining(c)])
    return re.sub(r'[^a-zA-Z0-9]', '', sin_tildes).upper()

def usuario_pertenece_a_op(usuario_nom: str, resp_prod: str, resp_gastos: str, chofer: str, convocados: Any, choferes_extra: Any = None) -> bool:
    """Verifica si un usuario es responsable o está convocado en una OP."""
    if not usuario_nom or not str(usuario_nom).strip():
        return False
    norm_user = normalizar_texto(usuario_nom)
    if not norm_user:
        return False
    
    # Responsables directos (producción, gastos, choferes designados)
    todos_resp = [resp_prod, resp_gastos, chofer]
    if isinstance(choferes_extra, dict):
        todos_resp.extend(list(choferes_extra.values()))
    elif isinstance(choferes_extra, (list, tuple)):
        todos_resp.extend(choferes_extra)
    elif isinstance(choferes_extra, str):
        try:
            c_p = json.loads(choferes_extra)
            if isinstance(c_p, dict):
                todos_resp.extend(list(c_p.values()))
        except Exception:
            pass

    for resp in todos_resp:
        if resp:
            norm_r = normalizar_texto(resp)
            if norm_user in norm_r or norm_r in norm_user:
                return True
                
    # Convocados lista o string
    conv_list = []
    if isinstance(convocados, list):
        conv_list = [str(c) for c in convocados]
    elif isinstance(convocados, str):
        conv_list = [c.strip() for c in re.split(r'[,;{}\[\]"]+', convocados) if c.strip()]
    
    for conv in conv_list:
        norm_c = normalizar_texto(conv)
        if norm_user in norm_c or norm_c in norm_user:
            return True
            
    # Token matching de 2 o más palabras (por ejemplo nombres compuestos)
    tokens = [w for w in re.split(r'\s+', str(usuario_nom).upper()) if len(w) >= 3]
    for conv in conv_list:
        c_u = conv.upper()
        matches = sum(1 for w in tokens if w in c_u)
        if matches >= 2:
            return True

    return False

def es_coordinador_bodega(id_empleado: str = "", nombre: str = "", rol: str = "", puesto: str = "") -> bool:
    """Verifica estrictamente si el usuario es el Coordinador de Bodega / Logística para supervisar todas las salidas."""
    id_clean = str(id_empleado or "").strip()
    if id_clean in ["124", "000"]:
        return True
    
    r_up = (rol or "").upper().strip()
    p_up = (puesto or "").upper().strip()
    if "COORD" in r_up or "COORD" in p_up:
        return True
            
    norm_n = normalizar_texto(nombre)
    if "MANUELEDUARDOMADRID" in norm_n:
        return True
            
    return False

def empleado_tiene_checkout_bloqueado(id_empleado: str, nombre_empleado: str = "", folio_op_actual: int = None):
    """
    Verifica si un operador tiene algún checkout previo en estado 'RECIBIDO'
    donde NO haya indicado incidencias (quedó en blanco / vacío).
    
    EXCEPCIÓN:
    Si la OP previa fue fuera de la ciudad (es_viaje_foraneo IS TRUE) y el operador
    estuvo registrado en personal_remoto_foraneo (enlace remoto / campo),
    entonces esa OP no lo bloquea.
    """
    if not id_empleado and not nombre_empleado:
        return False, []
        
    try:
        from core.utils import parse_pg_array
        with engine_eventos.connect() as conn:
            query = text("""
                SELECT cm.folio_op, cm.incidencias_generales, ev.nombre_evento, 
                       COALESCE(ev.es_viaje_foraneo, FALSE) AS es_viaje_foraneo,
                       COALESCE(ev.personal_remoto_foraneo, '{}'::text[]) AS personal_remoto_foraneo,
                       ev.folio
                FROM public.checkouts_maestro cm
                LEFT JOIN public.eventos ev ON cm.folio_op = ev.id_evento
                WHERE TRIM(cm.id_empleado) = :emp
                  AND cm.estado_bodega = 'RECIBIDO'
                  AND (
                      cm.incidencias_generales IS NULL 
                      OR TRIM(cm.incidencias_generales) = '' 
                      OR cm.incidencias_generales LIKE '%ES NECESARIO REPORTAR INCIDENCIAS%'
                      OR cm.incidencias_generales ILIKE '%DESPACHO AUTORIZADO%'
                      OR cm.incidencias_generales ILIKE '%OPERACION LIMPIA%'
                  )
            """)
            rows = conn.execute(query, {"emp": str(id_empleado).strip()}).mappings().fetchall()
            
            norm_nombre = normalizar_texto(nombre_empleado)
            
            ops_bloqueantes = []
            for r in rows:
                f_op = r["folio_op"]
                if folio_op_actual and f_op == folio_op_actual:
                    continue
                    
                es_foraneo = bool(r["es_viaje_foraneo"])
                remotos = [reparar_mojibake(p).strip() for p in parse_pg_array(r["personal_remoto_foraneo"]) if reparar_mojibake(p).strip()]
                
                es_exento_remoto = False
                if es_foraneo and remotos:
                    for rem in remotos:
                        norm_rem = normalizar_texto(rem)
                        if (norm_nombre and norm_rem and (norm_nombre in norm_rem or norm_rem in norm_nombre)) or (str(id_empleado).strip() == rem.strip()):
                            es_exento_remoto = True
                            break
                            
                if not es_exento_remoto:
                    nom_ev = reparar_mojibake(safe_decode_hex(r["nombre_evento"])) if r["nombre_evento"] else f"Evento OP-{f_op}"
                    folio_lbl = (r["folio"] or "").strip() or str(f_op)
                    ops_bloqueantes.append({"folio": folio_lbl, "evento": nom_ev})
                    
            return (len(ops_bloqueantes) > 0), ops_bloqueantes
    except Exception as e:
        print(f"Error al verificar bloqueo checkout de empleado: {e}")
        return False, []

@router.get("/api/checkout/init-data/{id_empleado}")
def inicializar_modulo_checkout(id_empleado: str, usuario_nombre: Optional[str] = None, rol: Optional[str] = None):
    """Carga los datos iniciales de órdenes, kits y alertas de checkout. El Coordinador o Admin tiene acceso total a todas las OPs activas."""
    try:
        nom_usuario = (usuario_nombre or "").strip()
        rol_usuario = (rol or "").strip()
        puesto_usuario = ""
        with engine_personal.connect() as conn_p:
            row_u = conn_p.execute(
                text("SELECT encode(nombre::bytea, 'hex'), encode(COALESCE(rol, '')::bytea, 'hex'), encode(COALESCE(puesto, '')::bytea, 'hex') FROM public.empleados WHERE TRIM(id_empleado) = :id"),
                {"id": id_empleado.strip()}
            ).fetchone()
            if row_u:
                if not nom_usuario and row_u[0]:
                    nom_usuario = safe_decode_hex(row_u[0])
                if not rol_usuario and row_u[1]:
                    rol_usuario = safe_decode_hex(row_u[1])
                if row_u[2]:
                    puesto_usuario = safe_decode_hex(row_u[2])

        es_coord = es_coordinador_bodega(id_empleado, nom_usuario, rol_usuario, puesto_usuario)

        with engine_eventos.connect() as conn:
            evs_query = text("""
               SELECT DISTINCT e.id_evento, 
                      encode(e.para_q_cliente::bytea,'hex'), 
                      encode(e.nombre_evento::bytea,'hex'),
                      encode(COALESCE(e.resp_de_produccion, '')::bytea, 'hex'),
                      encode(COALESCE(e.responsable_gastos, '')::bytea, 'hex'),
                      encode(COALESCE(e.chofer, '')::bytea, 'hex'),
                      encode(COALESCE((COALESCE(e.personal_convocado_op, '{}'::text[]) || COALESCE(e.personal_remoto_foraneo, '{}'::text[]))::text, '[]')::bytea, 'hex'),
                      encode(COALESCE(e.choferes_por_vehiculo::text, '{}')::bytea, 'hex'),
                      COALESCE(e.habilitada_para_edicion, FALSE) AS habilitada_para_edicion,
                      encode(COALESCE(e.folio, '')::bytea, 'hex')
               FROM public.eventos e
               WHERE e.habilitada_para_edicion = TRUE
                  OR (
                      UPPER(COALESCE(e.estatus, 'ACTIVA')) != 'CERRADA (HISTÓRICO)'
                      AND NOT EXISTS (
                          SELECT 1 FROM public.informes_gastos_maestro igm 
                          WHERE igm.folio_vpro = e.id_evento OR CAST(igm.folio_vpro AS TEXT) = e.folio
                      )
                  )
               ORDER BY e.id_evento DESC
            """)
            evs = conn.execute(evs_query).fetchall()
            
            kits_rows = conn.execute(
                text("SELECT DISTINCT encode(nombre_kit::bytea,'hex') FROM public.kits_empleados WHERE TRIM(id_empleado) = :id"),
                {"id": id_empleado.strip()}
            ).fetchall()
            
            pendientes_raw = conn.execute(
                text("""SELECT id_empleado, folio_op FROM public.checkouts_maestro 
                        WHERE estado_bodega = 'RECIBIDO' 
                          AND (
                              incidencias_generales IS NULL 
                              OR TRIM(incidencias_generales) = '' 
                              OR incidencias_generales LIKE '%ES NECESARIO REPORTAR INCIDENCIAS%'
                              OR incidencias_generales ILIKE '%DESPACHO AUTORIZADO%'
                              OR incidencias_generales ILIKE '%OPERACION LIMPIA%'
                          )""")
            ).fetchall()
        
        ordenes = []
        for r in evs:
            id_ev = r[0]
            cli = safe_decode_hex(r[1])
            nom = safe_decode_hex(r[2])
            resp_p = safe_decode_hex(r[3])
            resp_g = safe_decode_hex(r[4])
            chof = safe_decode_hex(r[5])
            conv_raw = safe_decode_hex(r[6])
            cpv_raw = safe_decode_hex(r[7]) if len(r) > 7 else "{}"
            es_hab = bool(r[8]) if len(r) > 8 else False
            folio_real = (safe_decode_hex(r[9]) if len(r) > 9 and r[9] else str(id_ev)).strip()
            
            if es_coord or usuario_pertenece_a_op(nom_usuario, resp_p, resp_g, chof, conv_raw, cpv_raw):
                label_hab = " 🔓 [REHABILITADA]" if es_hab else ""
                ordenes.append({
                    "id_evento": id_ev,
                    "folio": folio_real,
                    "label": f"OP-{folio_real} | {cli} - {nom}{label_hab}"
                })

        lista_kits = [safe_decode_hex(k[0]) for k in kits_rows]
        
        alertas_lista = []
        if pendientes_raw:
            ids_p = list(set([str(p[0]).strip() for p in pendientes_raw if p[0]]))
            with engine_personal.connect() as conn_p:
                ids_formateados = "', '".join(ids_p)
                df_emp = conn_p.execute(text(f"SELECT TRIM(id_empleado), encode(nombre::bytea,'hex') FROM public.empleados WHERE id_empleado IN ('{ids_formateados}')")).fetchall()
            dict_nombres = {r[0]: safe_decode_hex(r[1]) for r in df_emp}
            for p in pendientes_raw:
                alertas_lista.append({"folio": p[1], "nombre": dict_nombres.get(str(p[0]).strip(), "Desconocido")})

        return {"ordenes": ordenes, "kits": lista_kits, "alertas_pendientes": alertas_lista}
    except Exception as e: 
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/api/checkout/kits/{id_empleado}")
def obtener_kits_por_empleado(id_empleado: str):
    """Obtiene los nombres de plantillas/kits asignados al empleado."""
    try:
        with engine_eventos.connect() as conn:
            kits_rows = conn.execute(
                text("SELECT DISTINCT encode(nombre_kit::bytea,'hex') FROM public.kits_empleados WHERE TRIM(id_empleado) = :id"), 
                {"id": id_empleado.strip()}
            ).fetchall()
        return {"kits": [reparar_mojibake(safe_decode_hex(k[0])) for k in kits_rows]}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/api/checkout/verificar-salida-coordinador", tags=["📦 Checkout & Checkin"])
def verificar_salida_coordinador(payload: dict):
    """Autoriza la salida de bodega por el coordinador."""
    id_maestro = payload.get("id_maestro")
    incidencias = payload.get("incidencias_generales")
    items = payload.get("items", [])
    try:
        inc_limpio = str(incidencias or "").strip()
        if "despacho autorizado por coordinador" in inc_limpio.lower() or not inc_limpio:
            sql_update = "UPDATE public.checkouts_maestro SET estado_bodega = 'DESPACHADO' WHERE id_maestro = :id"
            params_maestro = {"id": id_maestro}
        else:
            sql_update = "UPDATE public.checkouts_maestro SET estado_bodega = 'DESPACHADO', incidencias_generales = :inc WHERE id_maestro = :id"
            params_maestro = {"inc": inc_limpio, "id": id_maestro}

        with engine_eventos.begin() as conn: 
            conn.execute(text(sql_update), params_maestro)
            for item in items:
                conn.execute(
                    text("UPDATE public.checkouts_detalle SET cantidad = :cant, observaciones = :obs WHERE id_detalle = :id_det"), 
                    {"cant": int(item.get("CANT", 1)), "obs": str(item.get("OBSERVACIONES", "")).strip(), "id_det": item.get("id_detalle")}
                )
        return {"status": "SUCCESS"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/api/eventos/buscar_kit/{nombre_kit}/{id_empleado}")
def buscar_kit_operador(nombre_kit: str, id_empleado: str):
    """Busca el contenido de un kit o plantilla para un operador específico."""
    query = text("SELECT items FROM public.kits_empleados WHERE LOWER(TRIM(nombre_kit)) = LOWER(TRIM(:nom)) AND LOWER(TRIM(id_empleado)) = LOWER(TRIM(:id))")
    try:
        with engine_eventos.connect() as conn: 
            row = conn.execute(query, {"nom": nombre_kit.strip(), "id": id_empleado.strip()}).fetchone()
        if not row:
            return {"items": []}
        
        val = row[0]
        if isinstance(val, str):
            try:
                val = json.loads(val)
                if isinstance(val, str):
                    val = json.loads(val)
            except Exception:
                val = []
        if not isinstance(val, list):
            val = []
        
        for item in val:
            if isinstance(item, dict):
                if "EQUIPO" in item:
                    item["EQUIPO"] = reparar_mojibake(item["EQUIPO"])
                if "OBSERVACIONES" in item:
                    item["OBSERVACIONES"] = reparar_mojibake(item["OBSERVACIONES"])
                
        return {"items": val}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/api/checkout/status/{id_evento}/{id_empleado}")
def extraer_estado_checkout(id_evento: int, id_empleado: str, usuario_nombre: Optional[str] = None, rol: Optional[str] = None):
    """Consulta el estado del checkout de una OP para un empleado específico."""
    try:
        # 🛡️ Soporte bidireccional: si id_evento no existe directamente como clave primaria
        # pero coincide con un folio comercial, traducir al id_evento real
        with engine_eventos.connect() as conn_chk:
            existe_id = conn_chk.execute(text("SELECT 1 FROM public.eventos WHERE id_evento = :id"), {"id": id_evento}).scalar()
            if not existe_id:
                id_traducido = conn_chk.execute(text("SELECT id_evento FROM public.eventos WHERE folio = :f"), {"f": str(id_evento)}).scalar()
                if id_traducido:
                    id_evento = id_traducido
        nom_usuario = (usuario_nombre or "").strip()
        rol_usuario = (rol or "").strip()
        puesto_usuario = ""
        with engine_personal.connect() as conn_p:
            row_u = conn_p.execute(
                text("SELECT encode(nombre::bytea, 'hex'), encode(COALESCE(rol, '')::bytea, 'hex'), encode(COALESCE(puesto, '')::bytea, 'hex') FROM public.empleados WHERE TRIM(id_empleado) = :id"),
                {"id": id_empleado.strip()}
            ).fetchone()
            if row_u:
                if not nom_usuario and row_u[0]:
                    nom_usuario = safe_decode_hex(row_u[0])
                if not rol_usuario and row_u[1]:
                    rol_usuario = safe_decode_hex(row_u[1])
                if row_u[2]:
                    puesto_usuario = safe_decode_hex(row_u[2])

        es_coord = es_coordinador_bodega(id_empleado, nom_usuario, rol_usuario, puesto_usuario)

        with engine_eventos.connect() as conn:
            conv_row = conn.execute(
                text("""
                    SELECT encode(COALESCE((COALESCE(personal_convocado_op, '{}'::text[]) || COALESCE(personal_remoto_foraneo, '{}'::text[]))::text, '[]')::bytea, 'hex'), 
                           encode(COALESCE(proveedor_op::text, '[]')::bytea, 'hex'),
                           encode(COALESCE(resp_de_produccion, '')::bytea, 'hex'),
                           encode(COALESCE(responsable_gastos, '')::bytea, 'hex'),
                           encode(COALESCE(chofer, '')::bytea, 'hex'),
                           encode(COALESCE(choferes_por_vehiculo::text, '{}')::bytea, 'hex'),
                           fec_de_instalacion,
                           fec_del_evento,
                           fec_fin_evento,
                           encode(COALESCE(nombre_evento, '')::bytea, 'hex')
                    FROM public.eventos WHERE id_evento = :id
                """), 
                {"id": id_evento}
            ).fetchone()
            convocados = safe_decode_hex(conv_row[0]) if conv_row and conv_row[0] else "[]"
            proveedores_op = safe_decode_hex(conv_row[1]) if conv_row and len(conv_row) > 1 and conv_row[1] else "[]"
            resp_prod = safe_decode_hex(conv_row[2]) if conv_row and len(conv_row) > 2 and conv_row[2] else ""
            resp_gast = safe_decode_hex(conv_row[3]) if conv_row and len(conv_row) > 3 and conv_row[3] else ""
            chofer = safe_decode_hex(conv_row[4]) if conv_row and len(conv_row) > 4 and conv_row[4] else ""
            choferes_veh = safe_decode_hex(conv_row[5]) if conv_row and len(conv_row) > 5 and conv_row[5] else "{}"

            es_convocado = es_coord or usuario_pertenece_a_op(nom_usuario, resp_prod, resp_gast, chofer, convocados, choferes_veh)
            
            fechas_jornadas = []
            try:
                fechas_jornadas = [str(r[0]) for r in conn.execute(
                    text("SELECT DISTINCT fecha_jornada FROM public.asistencia_locacion WHERE id_evento = :id ORDER BY fecha_jornada ASC"),
                    {"id": id_evento}
                ).fetchall() if r[0]]
            except Exception as e_jorn:
                print(f"⚠️ Aviso cargando fechas_jornadas en checkout: {e_jorn}")
            
            m_row = conn.execute(
                text("SELECT id_maestro, encode(incidencias_generales::text::bytea, 'hex'), estado_bodega, encode(nombre_kit::text::bytea, 'hex') FROM public.checkouts_maestro WHERE folio_op = :id AND TRIM(id_empleado) = :emp"), 
                {"id": id_evento, "emp": id_empleado.strip()}
            ).fetchone()
            
            df_detalle = []
            if m_row:
                id_maestro = m_row[0]
                det_rows = conn.execute(
                    text("SELECT id_detalle, encode(codigo_equipo::text::bytea,'hex') as id_eq, cantidad, encode(observaciones::text::bytea,'hex'), cotejado, encode(notas_regreso::text::bytea,'hex') FROM public.checkouts_detalle WHERE id_maestro = :id_m"), 
                    {"id_m": id_maestro}
                ).fetchall()
                
                df_detalle = [
                    {
                        "id_detalle": r[0],
                        "ID": safe_decode_hex(r[1]),
                        "CANT": r[2],
                        "OBSERVACIONES": reparar_mojibake(safe_decode_hex(r[3])),
                        "COTEJADO": bool(r[4]),
                        "OBS_REGRESO": reparar_mojibake(safe_decode_hex(r[5]))
                    }
                    for r in det_rows
                ]

                if df_detalle:
                    dict_inv = {}
                    
                    def cargar_catalogo(engine_db):
                        try:
                            with engine_db.connect() as c_inv:
                                inv = c_inv.execute(text("SELECT encode(codigo::text::bytea,'hex'), encode(descripcion::text::bytea,'hex') FROM public.inventario")).fetchall()
                                for r in inv:
                                    if r[0]:
                                        dict_inv[safe_decode_hex(r[0]).strip().upper()] = safe_decode_hex(r[1]).strip()
                                
                                kits = c_inv.execute(text("SELECT encode(codigo_inv_kits::text::bytea,'hex'), encode(descripcion_inv_kits::text::bytea,'hex') FROM public.inventario_kits")).fetchall()
                                for r in kits:
                                    if r[0]:
                                        dict_inv[safe_decode_hex(r[0]).strip().upper()] = safe_decode_hex(r[1]).strip()
                        except Exception as e:
                            print(f"⚠️ Aviso cargando inventario: {e}")

                    cargar_catalogo(engine_inventario)

                    for d in df_detalle: 
                        id_limpio = str(d.get("ID", "")).strip().upper()
                        obs_salida = d.get("OBSERVACIONES", "")
                        nombre_eq = dict_inv.get(id_limpio, "Equipo no registrado")
                        
                        if not id_limpio and "[CUST_EQ:" in obs_salida:
                            s_idx = obs_salida.find("[CUST_EQ:") + 9
                            e_idx = obs_salida.find("]", s_idx)
                            if e_idx != -1:
                                nombre_eq = obs_salida[s_idx:e_idx]
                                d["OBSERVACIONES"] = (obs_salida[:obs_salida.find("[CUST_EQ:")].strip() + " " + obs_salida[e_idx+1:].strip()).strip()

                        d["EQUIPO"] = reparar_mojibake(nombre_eq)

        bloqueado, ops_deuda = empleado_tiene_checkout_bloqueado(id_empleado, nom_usuario, id_evento)

        return {
            "convocados": convocados, 
            "proveedores_op": proveedores_op, 
            "resp_de_produccion": resp_prod,
            "es_convocado": es_convocado,
            "es_coordinador": es_coord,
            "checkout_bloqueado": bloqueado,
            "ops_deuda_incidencias": ops_deuda,
            "id_maestro": m_row[0] if m_row else None, 
            "incidencias_generales": reparar_mojibake(safe_decode_hex(m_row[1]).strip()) if m_row and m_row[1] else "", 
            "estado_bodega": m_row[2] if m_row else "NUEVO", 
            "nombre_kit": reparar_mojibake(safe_decode_hex(m_row[3]).strip()) if m_row and m_row[3] else "--- Sin plantilla ---",
            "fec_de_instalacion": str(conv_row[6]) if conv_row and len(conv_row) > 6 and conv_row[6] else "",
            "fec_del_evento": str(conv_row[7]) if conv_row and len(conv_row) > 7 and conv_row[7] else "",
            "fec_fin_evento": str(conv_row[8]) if conv_row and len(conv_row) > 8 and conv_row[8] else "",
            "nombre_evento": safe_decode_hex(conv_row[9]) if conv_row and len(conv_row) > 9 and conv_row[9] else "",
            "fechas_jornadas": fechas_jornadas,
            "detalle": df_detalle
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/api/checkout/grabar-kit")
def guardar_plantilla_kit_operador(payload: dict):
    """Guarda una plantilla o kit personalizada para un operador."""
    try:
        def sanitizar_cadena(val):
            if val is None: 
                return ""
            if isinstance(val, bytes):
                return val.decode('utf-8', errors='ignore')
            return str(val).encode('utf-8', errors='ignore').decode('utf-8')

        id_emp = sanitizar_cadena(payload.get("id_empleado", "")).strip()
        nom_kit = sanitizar_cadena(payload.get("nombre_kit", "")).strip()
        items_raw = payload.get("items", [])
        user_actual = sanitizar_cadena(payload.get("usuario_actual", ""))
        
        items_limpios = []
        for it in items_raw:
            items_limpios.append({
                "ID": sanitizar_cadena(it.get("ID", "")),
                "EQUIPO": sanitizar_cadena(it.get("EQUIPO", "")),
                "OBSERVACIONES": sanitizar_cadena(it.get("OBSERVACIONES", ""))
            })
        
        items_json = json.dumps(items_limpios, ensure_ascii=True)
        
        with engine_eventos.begin() as conn_ev:
            conn_ev.execute(
                text("DELETE FROM public.kits_empleados WHERE LOWER(TRIM(nombre_kit)) = LOWER(TRIM(:nom)) AND LOWER(TRIM(id_empleado)) = LOWER(TRIM(:id))"), 
                {"nom": nom_kit, "id": id_emp}
            )
            conn_ev.execute(
                text("INSERT INTO public.kits_empleados (id_empleado, nombre_kit, items) VALUES (TRIM(:id), TRIM(:nom), :items)"), 
                {"id": id_emp, "nom": nom_kit, "items": items_json}
            )
        
        with engine_inventario.begin() as conn_inv:
            for item in items_limpios:
                conn_inv.execute(text("""
                    INSERT INTO public.inventario_kits (
                        codigo_inv_kits, descripcion_inv_kits, responsable_inv_kits, 
                        id_empleado_ref_inv_kits, estado_inv_kits, ubicacion_inv_kits, 
                        observaciones_inv_kits, fecha_registro_inv_kits
                    )
                    VALUES (:cod, :desc, :resp, :ref, 'Buen Estado', 'BODEGA', :obs, NOW())
                    ON CONFLICT (codigo_inv_kits) 
                    DO UPDATE SET 
                        descripcion_inv_kits = EXCLUDED.descripcion_inv_kits, 
                        responsable_inv_kits = EXCLUDED.responsable_inv_kits;
                """), {
                    "cod": item["ID"], 
                    "desc": item["EQUIPO"], 
                    "resp": user_actual, 
                    "ref": id_emp, 
                    "obs": item["OBSERVACIONES"]
                })
        return {"status": "SUCCESS"}
    except Exception as e:
        err_clean = str(e).encode('utf-8', errors='ignore').decode('utf-8')
        raise HTTPException(status_code=500, detail=err_clean)

@router.post("/api/checkout/finalizar-salida")
def registrar_finalizacion_checkout(payload: dict):
    """Registra la salida física de hardware para una OP previa validación de pertenencia."""
    try:
        items = payload.get("items", [])
        id_op = int(payload["id_evento"])
        id_sujeto = str(payload["id_sujeto_a_revisar"]).strip()
        incidencias_gen = str(payload.get("incidencias_generales", ""))
        nombre_kit = str(payload.get("nombre_kit", "--- Sin plantilla ---")).strip() 
        
        # Validar pertenencia a la OP
        with engine_eventos.connect() as conn_check:
            ev_row = conn_check.execute(
                text("""
                    SELECT encode(COALESCE(resp_de_produccion, '')::bytea, 'hex'), 
                           encode(COALESCE(responsable_gastos, '')::bytea, 'hex'), 
                           encode(COALESCE(chofer, '')::bytea, 'hex'), 
                           encode(COALESCE((COALESCE(personal_convocado_op, '{}'::text[]) || COALESCE(personal_remoto_foraneo, '{}'::text[]))::text, '[]')::bytea, 'hex') 
                    FROM public.eventos WHERE id_evento = :id
                """),
                {"id": id_op}
            ).fetchone()

        if not ev_row:
            raise HTTPException(status_code=404, detail="Orden de Producción no encontrada.")

        resp_prod = safe_decode_hex(ev_row[0])
        resp_gast = safe_decode_hex(ev_row[1])
        chofer = safe_decode_hex(ev_row[2])
        conv_raw = safe_decode_hex(ev_row[3])

        nombre_sujeto = ""
        rol_sujeto = ""
        with engine_personal.connect() as conn_p:
            row_p = conn_p.execute(
                text("SELECT encode(nombre::bytea, 'hex'), encode(COALESCE(rol, '')::bytea, 'hex') FROM public.empleados WHERE TRIM(id_empleado) = :id"),
                {"id": id_sujeto}
            ).fetchone()
            if row_p:
                if row_p[0]:
                    nombre_sujeto = safe_decode_hex(row_p[0])
                if row_p[1]:
                    rol_sujeto = safe_decode_hex(row_p[1])

        if not nombre_sujeto:
            nombre_sujeto = id_sujeto

        user_actual = str(payload.get("usuario_actual", "")).strip()
        es_privilegiado = (
            es_coordinador_bodega(id_sujeto, nombre_sujeto, rol_sujeto) or 
            es_coordinador_bodega(nombre=user_actual)
        )

        if not (es_privilegiado or usuario_pertenece_a_op(nombre_sujeto, resp_prod, resp_gast, chofer, conv_raw)):
            raise HTTPException(
                status_code=403, 
                detail=f"El operador '{nombre_sujeto}' no está convocado en la OP-{id_op}."
            )

        # 🔒 NUEVA POLÍTICA: Verificar si el operador tiene checkouts previos sin incidencias
        bloqueado, ops_deuda = empleado_tiene_checkout_bloqueado(id_sujeto, nombre_sujeto, id_op)
        if bloqueado:
            folios_txt = ", ".join([f"OP-{x['folio']}" for x in ops_deuda])
            raise HTTPException(
                status_code=400,
                detail=f"⛔ CHECKOUT BLOQUEADO: El operador '{nombre_sujeto}' tiene pendiente el reporte de incidencias en {folios_txt}. Por política interna de bodega, es obligatorio rendir cuentas de eventos anteriores para poder retirar nuevo hardware."
            )

        with engine_eventos.begin() as conn:
            m_id = conn.execute(
                text("SELECT id_maestro FROM public.checkouts_maestro WHERE folio_op = :id AND TRIM(id_empleado) = :emp"), 
                {"id": id_op, "emp": id_sujeto}
            ).scalar()
            
            # Regla de Negocio: El coordinador no puede elaborar checkouts nuevos desde cero, solo modificar/alterar/revisar los que el personal ha hecho
            es_coord_actual = es_coordinador_bodega(nombre=user_actual)
            if es_coord_actual and not m_id:
                raise HTTPException(
                    status_code=400,
                    detail=f"El operador '{nombre_sujeto}' aún no ha elaborado su checkout de salida. El Coordinador solo puede revisar o modificar checkouts que el personal ya haya elaborado."
                )

            if m_id:
                conn.execute(text("DELETE FROM public.checkouts_detalle WHERE id_maestro = :id_m"), {"id_m": m_id})
                conn.execute(
                    text("UPDATE public.checkouts_maestro SET fecha=CURRENT_DATE, hora=CURRENT_TIME, incidencias_generales=:obs, nombre_kit=:kit WHERE id_maestro=:id_m"), 
                    {"obs": incidencias_gen, "kit": nombre_kit, "id_m": m_id}
                )
            else:
                m_id = conn.execute(
                    text("INSERT INTO public.checkouts_maestro (folio_op, id_empleado, fecha, hora, estado_bodega, incidencias_generales, nombre_kit) VALUES (:id, :emp, CURRENT_DATE, CURRENT_TIME, 'PENDIENTE', :obs, :kit) RETURNING id_maestro"), 
                    {"id": id_op, "emp": id_sujeto, "obs": incidencias_gen, "kit": nombre_kit}
                ).scalar()
            
            for item in items:
                if str(item.get("EQUIPO","")).strip().lower() not in ["none", "nan", ""]:
                    conn.execute(
                        text("INSERT INTO public.checkouts_detalle (id_maestro, codigo_equipo, cantidad, observaciones, cotejado, notas_regreso) VALUES (:id_m, :cod, :cant, :obs, false, '')"), 
                        {"id_m": int(m_id), "cod": str(item.get("ID","")), "cant": int(item.get("CANT", 1)), "obs": str(item.get("OBSERVACIONES",""))}
                    )
        return {"status": "SUCCESS"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/api/checkout/finalizar-checkin")
def registrar_retorno_checkin(payload: dict):
    """Registra el retorno físico de hardware, auditoría de daños y liberación de OP."""
    try:
        user_actual = str(payload.get("usuario_actual", "")).strip()
        id_usuario = str(payload.get("id_usuario", "")).strip()

        # Regla de Negocio: Solo el coordinador puede hacer checkin (retorno a bodega)
        if not es_coordinador_bodega(id_empleado=id_usuario, nombre=user_actual):
            raise HTTPException(
                status_code=403, 
                detail="Acceso Denegado: Únicamente el personal con rol de Coordinador de Bodega tiene autorización para recibir equipos y registrar el Retorno (Check-in)."
            )

        id_maestro = int(payload["id_maestro"])
        id_op = int(payload["id_evento"])
        folio_vpro_real = f"OP-{id_op}"
        try:
            with engine_eventos.connect() as conn_fol:
                f_encontrado = conn_fol.execute(text("SELECT folio FROM public.eventos WHERE id_evento = :id"), {"id": id_op}).scalar()
                if f_encontrado:
                    folio_vpro_real = f"OP-{str(f_encontrado).strip()}"
        except Exception:
            pass
        incidencias_gen = str(payload["incidencias_generales"])
        items = payload["items"]
        
        with engine_eventos.begin() as conn_ev:
            conn_ev.execute(text("""
                UPDATE public.checkouts_maestro 
                SET estado_bodega = 'RECIBIDO', 
                    incidencias_generales = :obs, 
                    fecha = CURRENT_DATE, 
                    hora = CURRENT_TIME 
                WHERE id_maestro = :id_m
            """), {"obs": incidencias_gen, "id_m": id_maestro})

            # Sincronizar incidencias por día con la OP si contiene bloques fechados
            try:
                import re
                texto_dias = incidencias_gen
                texto_dias = re.sub(r'(?:🛣️\s*)?\[(?:LOG[IÍ]STICA Y TRASLADO|OBSERVACIONES GENERALES)\].*$', '', texto_dias, flags=re.IGNORECASE | re.DOTALL)
                bloques = re.findall(r'📅\s*\[([^\]]+)\]:\s*(.*?)(?=(?:📅\s*\[|$))', texto_dias, re.DOTALL)
                if bloques:
                    for tag_fec, txt_inc in bloques:
                        txt_clean = txt_inc.strip()
                        fec_match = re.search(r'(\d{4}-\d{2}-\d{2})|(\d{2}[-/]\d{2}[-/]\d{4})', tag_fec)
                        if fec_match and txt_clean and txt_clean.lower() not in ("sin incidencias", "sin incidencias este día", "sin incidencias reportadas", "ninguna"):
                            f_raw = fec_match.group(0)
                            p = re.split(r'[-/]', f_raw)
                            fec_norm = f"{p[0]}-{p[1].zfill(2)}-{p[2].zfill(2)}" if len(p[0]) == 4 else f"{p[2]}-{p[1].zfill(2)}-{p[0].zfill(2)}"
                            conn_ev.execute(text("""
                                UPDATE public.eventos 
                                SET incidencias_por_dia = jsonb_set(
                                    COALESCE(incidencias_por_dia, '{}'::jsonb), 
                                    ARRAY[:fec], 
                                    to_jsonb(CAST(:inc AS text))
                                )
                                WHERE id_evento = :id_op
                            """), {"fec": fec_norm, "inc": txt_clean, "id_op": id_op})
            except Exception as e_sync:
                print(f"⚠️ Nota sincronizando incidencias diarias en OP: {e_sync}")

            for item in items:
                valor_cotejo = bool(item.get("COTEJADO", item.get("cotejado", False)))
                conn_ev.execute(text("""
                    UPDATE public.checkouts_detalle 
                    SET cotejado = :cot, notas_regreso = :not_r 
                    WHERE id_detalle = :id_d
                """), {"cot": valor_cotejo, "not_r": str(item.get("OBS_REGRESO", "")), "id_d": int(item["id_detalle"])})
        
        tickets_danos = {}
        with engine_inventario.begin() as conn_inv:
            for item in items:
                cod_eq = str(item["ID"]).strip()
                obs_regreso = str(item.get("OBS_REGRESO", "")).strip()
                valor_cotejo = bool(item.get("COTEJADO", item.get("cotejado", False)))
                
                es_danado = any(p in obs_regreso.lower() for p in ["dañ", "rot", "fall", "quebr", "freg", "mal", "golp", "abiert", "daã"])
                medico_status = "DANADO" if es_danado else "BUEN ESTADO"
                
                if valor_cotejo:
                    if cod_eq.lower().startswith("inv_vpro_alt_"):
                        conn_inv.execute(text("""
                            UPDATE public.inventario_kits 
                            SET ubicacion_inv_kits = 'BODEGA', estado_inv_kits = :est, observaciones_inv_kits = :obs 
                            WHERE codigo_inv_kits = :cod
                        """), {"cod": cod_eq, "est": medico_status, "obs": obs_regreso})
                    else:
                        conn_inv.execute(text("""
                            UPDATE public.inventario 
                            SET ubicacion = 'BODEGA', estado = :est, observaciones = :obs 
                            WHERE codigo = :cod
                        """), {"cod": cod_eq, "est": "DAÑADO" if es_danado else "OK", "obs": obs_regreso})
                
                if obs_regreso:
                    conn_inv.execute(text("""
                        INSERT INTO public.historial_equipo 
                            (codigo_equipo, fecha, folio_vpro, id_empleado, tipo_evento, descripcion, costo_asociado, estado_final, departamento) 
                        VALUES 
                            (:codigo_equipo, CURRENT_DATE, :folio_vpro, :id_empleado, :tipo_evento, :descripcion, :costo_asociado, :estado_final, :departamento)
                    """), {
                        "codigo_equipo": cod_eq.upper(), 
                        "folio_vpro": folio_vpro_real, 
                        "id_empleado": "000", 
                        "tipo_evento": "FALLA_EN_SET" if es_danado else "CHECKIN_REVISIÓN", 
                        "descripcion": obs_regreso, 
                        "costo_asociado": 0.0, 
                        "estado_final": "MANTENIMIENTO" if es_danado else "RESUELTO", 
                        "departamento": "BODEGA"
                    })

                    if es_danado:
                        ticket_ruta = f"REP-RUT-{int(time.time())}-{cod_eq.upper()[:4]}"
                        tickets_danos[cod_eq.upper()] = ticket_ruta
                        conn_inv.execute(text("""
                            INSERT INTO public.reparaciones 
                                (num_d_servicio, equipo_n_reparacion, reportante, descripcion_del_dano, estado_actual, costo_d_reparacion, fecha_d_reporte, area_q_pertenece, folio_vpro) 
                            VALUES 
                                (:num_serv, :eq, 'Operación / Ruta (Check-in)', :desc, '⚙️ EN REPARACIÓN', 0.0, CURRENT_DATE, 'SISTEMAS', :fol)
                        """), {
                            "num_serv": ticket_ruta, 
                            "eq": cod_eq.upper(), 
                            "desc": obs_regreso, 
                            "fol": folio_vpro_real
                        })

            if "[PROVEEDOR_INCIDENTE:" in incidencias_gen:
                try:
                    start_idx = incidencias_gen.find("[PROVEEDOR_INCIDENTE:") + 21
                    end_idx = incidencias_gen.find("]", start_idx)
                    if end_idx != -1:
                        raw_prov = incidencias_gen[start_idx:end_idx].strip()
                        prov_nom, prov_nota = "--- NINGUNO ---", ""
                        if " | NOTA: " in raw_prov:
                            prov_nom, prov_nota = raw_prov.split(" | NOTA: ", 1)
                        else:
                            prov_nom = raw_prov

                        prov_nom = prov_nom.strip().upper()
                        prov_nota = prov_nota.strip()

                        if prov_nom and prov_nom != "--- NINGUNO ---":
                            ticket_prov = f"REP-PRV-{int(time.time())}"
                            conn_inv.execute(text("""
                                INSERT INTO public.reparaciones 
                                    (num_d_servicio, equipo_n_reparacion, reportante, descripcion_del_dano, estado_actual, costo_d_reparacion, fecha_d_reporte, area_q_pertenece, folio_vpro) 
                                VALUES 
                                    (:num_serv, 'INCIDENCIA/FALTA DE SERVICIO', :reportante, :desc, '⚠️ REPORTADO A DIRECCIÓN', 0.0, CURRENT_DATE, 'PROVEEDORES', :fol)
                            """), {
                                "num_serv": ticket_prov,
                                "reportante": prov_nom,
                                "desc": f"Falta/Daño reportado en Check-in de {folio_vpro_real}: {prov_nota}",
                                "fol": folio_vpro_real
                            })
                except Exception as ex_p:
                    print(f"⚠️ Alerta al procesar culpa del proveedor: {ex_p}")

        return {"status": "SUCCESS", "folio_vpro": folio_vpro_real, "tickets_danos": tickets_danos}
    except Exception as e: 
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/api/checkout/pendientes/{id_empleado}/{nombre_usuario}")
def obtener_ops_pendientes_usuario(id_empleado: str, nombre_usuario: str, rol: str = ""):
    """Consulta las OPs que tienen checkouts o bitácoras de incidencias pendientes para el usuario."""
    try:
        target_user = nombre_usuario.strip()
        es_coord = es_coordinador_bodega(id_empleado=id_empleado, nombre=target_user, rol=rol)
        with engine_eventos.connect() as conn:
            query_pendientes = text("""
                SELECT e.id_evento, encode(e.para_q_cliente::bytea, 'hex'), encode(e.nombre_evento::bytea, 'hex'), 
                       (COALESCE(e.personal_convocado_op, '{}'::text[]) || COALESCE(e.personal_remoto_foraneo, '{}'::text[])) AS personal_convocado_op, encode(e.resp_de_produccion::bytea, 'hex'),
                       COALESCE(e.habilitada_para_edicion, FALSE) AS habilitada_para_edicion,
                       encode(COALESCE(e.folio, '')::bytea, 'hex')
                FROM public.eventos e
                WHERE e.habilitada_para_edicion = TRUE
                   OR (
                       UPPER(COALESCE(e.estatus, 'ACTIVA')) != 'CERRADA (HISTÓRICO)'
                       AND NOT EXISTS (
                           SELECT 1 FROM public.informes_gastos_maestro igm 
                           WHERE igm.folio_vpro = e.id_evento OR CAST(igm.folio_vpro AS TEXT) = e.folio
                       )
                   )
                ORDER BY e.id_evento DESC
            """)
            rows = conn.execute(query_pendientes).fetchall()
            ops_pendientes = []
            
            for r in rows:
                id_ev = r[0]
                cliente = reparar_mojibake(safe_decode_hex(r[1]))
                evento = reparar_mojibake(safe_decode_hex(r[2]))
                personal_raw = r[3]
                resp_prod = reparar_mojibake(safe_decode_hex(r[4])).strip() if r[4] else ""
                es_hab = bool(r[5]) if len(r) > 5 else False
                folio_real = (safe_decode_hex(r[6]) if len(r) > 6 and r[6] else str(id_ev)).strip()
                
                convocados = []
                if personal_raw:
                    if isinstance(personal_raw, list):
                        convocados = [str(p).strip() for p in personal_raw if p]
                    elif isinstance(personal_raw, str):
                        s = personal_raw.strip()
                        if s.startswith("{") and s.endswith("}"):
                            s = s[1:-1]
                            try:
                                convocados = [x.strip() for x in next(csv.reader([s])) if x]
                            except Exception:
                                convocados = [x.strip().strip('"').strip() for x in s.split(",") if x]
                        else:
                            convocados = [x.strip().strip('"').strip() for x in s.split(",") if x]
                
                es_productor = (resp_prod.upper() == target_user.upper())
                es_convocado = (target_user in convocados)

                m_row = conn.execute(
                    text("SELECT estado_bodega, incidencias_generales FROM public.checkouts_maestro WHERE folio_op = :id AND TRIM(id_empleado) = :emp"), 
                    {"id": id_ev, "emp": id_empleado.strip()}
                ).mappings().first()
                tiene_checkout = bool(m_row)

                if es_convocado or tiene_checkout:
                    estado_actual_bodega = m_row["estado_bodega"] if m_row else "NUEVO"
                    inc_actual = (m_row["incidencias_generales"] if m_row and m_row["incidencias_generales"] else "").strip()
                    
                    # 1. Si está pendiente de salida o fue rehabilitada expresamente
                    if estado_actual_bodega in ["NUEVO", "PENDIENTE"] or es_hab:
                        tag_hab = " 🔓 [REHABILITADA]" if es_hab else ""
                        ops_pendientes.append({
                            "id_evento": id_ev, 
                            "folio": folio_real,
                            "cliente": cliente,
                            "evento": evento,
                            "label": f"OP-{folio_real} | {cliente} - {evento}{tag_hab}", 
                            "estado": "REHABILITADA" if es_hab else "SALIDA_PENDIENTE"
                        })
                        continue
                    # 2. Si el hardware ya salió a evento y está en tránsito / pendiente de entrega (check-in)
                    elif estado_actual_bodega == 'DESPACHADO':
                        ops_pendientes.append({
                            "id_evento": id_ev, 
                            "folio": folio_real,
                            "cliente": cliente,
                            "evento": evento,
                            "label": f"OP-{folio_real} | {cliente} - {evento}", 
                            "estado": "DESPACHADO"
                        })
                        continue
                    # 3. Si bodega ya recibió el hardware pero el colaborador NO ha redactado su bitácora de incidencias
                    elif estado_actual_bodega == 'RECIBIDO' and (
                        not inc_actual or 
                        'ES NECESARIO REPORTAR INCIDENCIAS' in inc_actual.upper() or
                        'DESPACHO AUTORIZADO' in inc_actual.upper() or
                        'OPERACION LIMPIA' in inc_actual.upper()
                    ):
                        ops_pendientes.append({
                            "id_evento": id_ev, 
                            "folio": folio_real,
                            "cliente": cliente,
                            "evento": evento,
                            "label": f"OP-{folio_real} | {cliente} - {evento}", 
                            "estado": "INCIDENCIAS_PENDIENTES"
                        })
                        continue

                # 4. Si es productor responsable o coordinador de bodega, revisar si miembros del crew tienen pendientes de incidencias tras check-in (RECIBIDO)
                if es_productor or es_coord:
                    checkouts_recibidos_pend = conn.execute(
                        text("""SELECT cm.id_empleado 
                                FROM public.checkouts_maestro cm
                                WHERE cm.folio_op = :id 
                                  AND cm.estado_bodega = 'RECIBIDO'
                                  AND (
                                      cm.incidencias_generales IS NULL OR 
                                      TRIM(cm.incidencias_generales) = '' OR 
                                      cm.incidencias_generales LIKE '%ES NECESARIO REPORTAR INCIDENCIAS%' OR
                                      cm.incidencias_generales ILIKE '%DESPACHO AUTORIZADO%' OR
                                      cm.incidencias_generales ILIKE '%OPERACION LIMPIA%'
                                  )"""),
                        {"id": id_ev}
                    ).mappings().fetchall()

                    if checkouts_recibidos_pend:
                        ids_p = list(set([str(r["id_empleado"]).strip() for r in checkouts_recibidos_pend if r["id_empleado"]]))
                        dict_nombres = {}
                        if ids_p:
                            try:
                                with engine_personal.connect() as conn_p:
                                    ids_fmt = "', '".join(ids_p)
                                    df_emp = conn_p.execute(text(f"SELECT TRIM(id_empleado), encode(nombre::bytea,'hex') FROM public.empleados WHERE id_empleado IN ('{ids_fmt}')")).fetchall()
                                    dict_nombres = {r[0]: safe_decode_hex(r[1]) for r in df_emp}
                            except Exception as e_p:
                                print(f"⚠️ Error cargando nombres personal pendientes: {e_p}")

                        nombres_faltantes = [dict_nombres.get(emp_id, f"Empleado #{emp_id}") for emp_id in ids_p]
                        op_existente = next((op for op in ops_pendientes if op["id_evento"] == id_ev), None)
                        if op_existente:
                            op_existente["faltantes"] = nombres_faltantes
                        else:
                            ops_pendientes.append({
                                "id_evento": id_ev, 
                                "folio": folio_real,
                                "cliente": cliente,
                                "evento": evento,
                                "label": f"OP-{folio_real} | {cliente} - {evento}", 
                                "estado": "PENDIENTE_CREW",
                                "faltantes": nombres_faltantes,
                                "descripcion": f"Check-in concluido en bodega. Falta bitácora de: {', '.join(nombres_faltantes)}"
                            })
            return ops_pendientes
    except Exception as e: 
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/api/checkout/historial-op/{id_evento}")
def obtener_historial_checkouts_op(id_evento: int):
    """Consulta el historial de todos los checkouts y retornos de una OP."""
    try:
        with engine_eventos.connect() as conn:
            existe_id = conn.execute(text("SELECT 1 FROM public.eventos WHERE id_evento = :id"), {"id": id_evento}).scalar()
            if not existe_id:
                id_traducido = conn.execute(text("SELECT id_evento FROM public.eventos WHERE folio = :f"), {"f": str(id_evento)}).scalar()
                if id_traducido:
                    id_evento = id_traducido
        with engine_eventos.connect() as conn:
            q_maestro = text("""
                SELECT id_maestro, id_empleado, fecha, hora, estado_bodega, 
                       encode(incidencias_generales::bytea, 'hex'), 
                       encode(nombre_kit::bytea, 'hex')
                FROM public.checkouts_maestro 
                WHERE folio_op = :id_ev
            """)
            maestros = conn.execute(q_maestro, {"id_ev": id_evento}).fetchall()
            
            if not maestros:
                return {"status": "EMPTY", "checkouts": []}
                
            with engine_personal.connect() as conn_p:
                emp_rows = conn_p.execute(text("SELECT TRIM(id_empleado), encode(nombre::bytea, 'hex') FROM public.empleados")).fetchall()
                dict_emps = {r[0]: safe_decode_hex(r[1]) for r in emp_rows}
            
            with engine_inventario.connect() as conn_i:
                inv_rows = conn_i.execute(text("SELECT codigo, encode(descripcion::bytea, 'hex') FROM public.inventario")).fetchall()
                inv_kits_rows = conn_i.execute(text("SELECT codigo_inv_kits, encode(descripcion_inv_kits::bytea, 'hex') FROM public.inventario_kits")).fetchall()
                dict_eq = {str(r[0]).strip().upper(): safe_decode_hex(r[1]) for r in inv_rows if r[0]}
                dict_eq.update({str(r[0]).strip().upper(): safe_decode_hex(r[1]) for r in inv_kits_rows if r[0]})

            resultados = []
            for m in maestros:
                id_m = m[0]
                nombre_emp = dict_emps.get(str(m[1]).strip(), f"ID: {m[1]}")
                
                q_detalle = text("""
                    SELECT encode(codigo_equipo::bytea, 'hex'), cantidad, encode(observaciones::bytea, 'hex'), 
                           cotejado, encode(notas_regreso::bytea, 'hex')
                    FROM public.checkouts_detalle WHERE id_maestro = :id_m
                """)
                detalles = conn.execute(q_detalle, {"id_m": id_m}).fetchall()
                
                items = []
                for d in detalles:
                    cod_eq = safe_decode_hex(d[0]).strip()
                    obs_salida = safe_decode_hex(d[2])
                    nombre_eq = dict_eq.get(cod_eq.upper(), "Equipo No Registrado")
                    
                    if not cod_eq and "[CUST_EQ:" in obs_salida:
                        s_idx = obs_salida.find("[CUST_EQ:") + 9
                        e_idx = obs_salida.find("]", s_idx)
                        if e_idx != -1:
                            nombre_eq = obs_salida[s_idx:e_idx]
                            obs_salida = obs_salida[:obs_salida.find("[CUST_EQ:")].strip() + " " + obs_salida[e_idx+1:].strip()
                            
                    items.append({
                        "CÓDIGO": cod_eq,
                        "EQUIPO": nombre_eq,
                        "CANT": d[1],
                        "OBS. SALIDA": obs_salida,
                        "¿REGRESÓ?": "✅ SÍ" if d[3] else "❌ NO",
                        "INCIDENCIA / DAÑO": safe_decode_hex(d[4])
                    })
                    
                resultados.append({
                    "empleado": nombre_emp,
                    "fecha": str(m[2]) if m[2] else "",
                    "hora": str(m[3]) if m[3] else "",
                    "estado": m[4],
                    "incidencias": safe_decode_hex(m[5]),
                    "plantilla": safe_decode_hex(m[6]),
                    "items": items
                })
            return {"status": "SUCCESS", "checkouts": resultados}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/api/checkout/guardar-incidencia-pendiente", tags=["📦 Checkout & Checkin"])
def guardar_incidencia_pendiente(payload: dict):
    """Permite al operador o coordinador registrar la bitácora de incidencias pendiente de una OP para desbloquear checkouts."""
    id_op = int(payload.get("id_evento", 0))
    id_sujeto = str(payload.get("id_empleado", "")).strip()
    incidencias = str(payload.get("incidencias", "")).strip()
    
    if not id_op or not id_sujeto:
        raise HTTPException(status_code=400, detail="Faltan datos obligatorios (id_evento, id_empleado).")
    if not incidencias or "ES NECESARIO REPORTAR INCIDENCIAS" in incidencias.upper():
        raise HTTPException(status_code=400, detail="⛔ Alerta de Calidad: Debe escribir el reporte de incidencias de cada fecha o indicar 'Sin incidencias'.")
        
    try:
        with engine_eventos.begin() as conn:
            conn.execute(
                text("UPDATE public.checkouts_maestro SET incidencias_generales = :inc WHERE folio_op = :id AND TRIM(id_empleado) = :emp"),
                {"inc": incidencias, "id": id_op, "emp": id_sujeto}
            )
        return {"status": "SUCCESS", "mensaje": "Incidencias registradas y checkout desbloqueado con éxito."}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


