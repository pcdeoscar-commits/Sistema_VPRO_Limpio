import datetime
import unicodedata
import re
from datetime import date, time
from typing import List, Optional, Dict, Any
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from sqlalchemy import text

from core.database import engine_personal, engine_eventos
from core.utils import safe_decode_hex, parse_pg_array, reparar_mojibake

router = APIRouter(prefix="/api/asistencia", tags=["⏱️ Asistencia y Kiosco"])

# --- MODELOS PYDANTIC ---
class AsistenciaRegistro(BaseModel):
    fecha_jornada: date
    num_empleado: int
    nombre_empleado: str
    depto: str
    hora_entrada: time
    t_desayuno: float = 0.0
    t_comida: float = 0.0
    t_cena: float = 0.0
    hora_salida: time
    observaciones: Optional[str] = ""

class AsistenciaBatch(BaseModel):
    registros: List[AsistenciaRegistro]

class ChecadaPayload(BaseModel):
    id_empleado: str
    tipo_movimiento: Optional[str] = "CHEQUEO"
    estatus: str
    observaciones: str

class SellarRutaExactaPayload(BaseModel):
    id_evento: int
    folio: str
    fecha: str
    hora_personalizada: str
    tipo_movimiento: str
    personal: List[str]
    estatus_dinamico: str

class FiltroAsistencia(BaseModel):
    fecha_inicio: str
    fecha_fin: str
    empleado: Optional[str] = None

class ComisionLocalPayload(BaseModel):
    id_empleado: str
    fecha: str
    cliente_o_motivo: str
    tipo_jornada: Optional[str] = "TARDE"

class AutorizarHorasExtrasPayload(BaseModel):
    ids_autorizacion: List[int]
    aprobado_por: str
    accion: Optional[str] = "APROBAR"
    observaciones: Optional[str] = ""

# --- RUTAS DE ASISTENCIA LOCACIÓN Y COMISIÓN ---

@router.get("/ops-activas-empleado/{nombre_empleado}", tags=["⏱️ Asistencia y Kiosco"])
def obtener_ops_activas_empleado(nombre_empleado: str):
    """Retorna las Órdenes de Producción activas donde el empleado está convocado oficialmente."""
    query = text("""
        SELECT e.id_evento, e.folio, e.nombre_evento, e.para_q_cliente, 
               (COALESCE(e.personal_convocado_op, '{}'::text[]) || COALESCE(e.personal_remoto_foraneo, '{}'::text[])) AS personal_convocado_op
        FROM public.eventos e
        WHERE UPPER(COALESCE(e.estatus, 'ACTIVA')) != 'CERRADA (HISTÓRICO)'
          AND NOT EXISTS (
              SELECT 1 FROM public.informes_gastos_maestro igm 
              WHERE igm.folio_vpro = e.id_evento OR CAST(igm.folio_vpro AS TEXT) = e.folio
          )
        ORDER BY e.id_evento DESC
    """)
    try:
        with engine_eventos.connect() as conn:
            rows = conn.execute(query).mappings().fetchall()

        nom_buscado = nombre_empleado.strip().upper()
        ops_asignadas = []
        for r in rows:
            convocados = [str(p).strip().upper() for p in parse_pg_array(r.get("personal_convocado_op"))]
            if nom_buscado in convocados:
                folio = r.get("folio") or str(r.get("id_evento"))
                cliente = reparar_mojibake(r.get("para_q_cliente")) or "Cliente General"
                evento = reparar_mojibake(r.get("nombre_evento")) or "Evento"
                etiqueta = f"OP-{str(folio).zfill(3)} | {cliente} - {evento}"
                ops_asignadas.append({
                    "id_evento": r.get("id_evento"),
                    "folio": folio,
                    "etiqueta": etiqueta
                })
        return ops_asignadas
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/locacion/hoy/{nombre_empleado}", tags=["⏱️ Asistencia Locación"])
def asistencia_locacion_hoy_individual(nombre_empleado: str):
    """Busca si el empleado tiene registros de gira/locación el día de hoy."""
    query = text("""
        SELECT encode(e.folio::bytea, 'hex') as folio_hex, 
               encode(e.nombre_evento::bytea, 'hex') as evento_hex, 
               al.hora_entrada, al.hora_salida, 
               al.t_desayuno, al.t_comida, al.t_cena, al.observaciones
        FROM public.asistencia_locacion al
        LEFT JOIN public.eventos e ON al.id_evento = e.id_evento
        WHERE LOWER(TRIM(al.nombre_empleado)) = LOWER(TRIM(:nom))
          AND al.fecha_jornada = CURRENT_DATE
    """)
    try:
        with engine_eventos.connect() as conn:
            rows = conn.execute(query, {"nom": nombre_empleado}).mappings().fetchall()
        
        result = []
        for r in rows:
            row_dict = dict(r)
            row_dict['hora_entrada'] = str(row_dict['hora_entrada'])[:5] if row_dict['hora_entrada'] else "--:--"
            row_dict['hora_salida'] = str(row_dict['hora_salida'])[:5] if row_dict['hora_salida'] else "--:--"
            
            folio = safe_decode_hex(row_dict.get('folio_hex', '')) if row_dict.get('folio_hex') else "S/F"
            evento = safe_decode_hex(row_dict.get('evento_hex', '')) if row_dict.get('evento_hex') else "Evento Locación"
            row_dict['evento_str'] = f"{folio} | {evento}"
            
            result.append(row_dict)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/locacion/todas", tags=["⏱️ Asistencia Locación"])
def obtener_todas_las_locaciones():
    """Obtiene todo el historial de jornadas de TODAS las OPs."""
    query = text("""
        SELECT * FROM public.asistencia_locacion
        ORDER BY fecha_jornada DESC
    """)
    try:
        with engine_eventos.connect() as conn:
            rows = conn.execute(query).mappings().fetchall()
            
        result = []
        for r in rows:
            row_dict = dict(r)
            row_dict['fecha_jornada'] = str(row_dict['fecha_jornada'])
            row_dict['hora_entrada'] = str(row_dict['hora_entrada'])
            row_dict['hora_salida'] = str(row_dict['hora_salida'])
            if row_dict.get('fecha_registro'):
                row_dict['fecha_registro'] = str(row_dict['fecha_registro'])
            result.append(row_dict)
            
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/locacion/{id_evento}", tags=["⏱️ Asistencia Locación"])
def obtener_asistencia_evento(id_evento: int):
    """Obtiene todo el historial de jornadas de una OP en específico."""
    query = text("""
        SELECT * FROM public.asistencia_locacion
        WHERE id_evento = :id_evento
        ORDER BY fecha_jornada ASC, num_empleado ASC
    """)
    try:
        with engine_eventos.connect() as conn:
            rows = conn.execute(query, {"id_evento": id_evento}).mappings().fetchall()
            
        result = []
        for r in rows:
            row_dict = dict(r)
            row_dict['fecha_jornada'] = str(row_dict['fecha_jornada'])
            row_dict['hora_entrada'] = str(row_dict['hora_entrada'])
            row_dict['hora_salida'] = str(row_dict['hora_salida'])
            if row_dict.get('fecha_registro'):
                row_dict['fecha_registro'] = str(row_dict['fecha_registro'])
            result.append(row_dict)
            
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/locacion/{id_evento}", tags=["⏱️ Asistencia Locación"])
def guardar_asistencia_evento(id_evento: int, payload: AsistenciaBatch):
    """Guarda una jornada completa en locación reemplazando fechas existentes.
    🔒 CANDADO DE SEGURIDAD: Valida estrictamente que cada empleado esté convocado en la OP.
    """
    try:
        with engine_eventos.begin() as conn:
            # 1. Consultar la lista oficial de personal convocado para esta OP (local y remoto)
            op_row = conn.execute(
                text("""
                    SELECT folio, nombre_evento, fec_del_evento, fec_fin_evento, fec_de_instalacion,
                           (COALESCE(personal_convocado_op, '{}'::text[]) || COALESCE(personal_remoto_foraneo, '{}'::text[])) as personal_autorizado
                    FROM public.eventos WHERE id_evento = :id
                """),
                {"id": id_evento}
            ).mappings().first()
            
            if not op_row:
                raise HTTPException(status_code=404, detail=f"No se encontró la Orden de Producción #{id_evento}.")
            
            folio_op = op_row.get("folio") or str(id_evento)
            raw_convocados = parse_pg_array(op_row.get("personal_autorizado"))
            personal_autorizado = {str(p).strip().upper() for p in raw_convocados if str(p).strip()}
            
            f_fin_op = op_row.get("fec_fin_evento") or op_row.get("fec_del_evento")
            f_ini_op = op_row.get("fec_de_instalacion") or op_row.get("fec_del_evento")

            # 2. Validar que cada empleado en el payload esté en la lista convocada/remota y fechas en rango
            for reg in payload.registros:
                nom_emp = str(reg.nombre_empleado).strip().upper()
                if personal_autorizado and nom_emp not in personal_autorizado:
                    raise HTTPException(
                        status_code=400,
                        detail=f"⛔ Acceso denegado: El empleado '{reg.nombre_empleado}' NO está seleccionado en el personal convocado ni remoto de la OP-{folio_op}."
                    )
                
                f_reg = reg.fecha_jornada
                if isinstance(f_reg, str):
                    try:
                        f_reg = datetime.date.fromisoformat(f_reg)
                    except Exception:
                        pass
                if f_fin_op and f_reg and f_reg > f_fin_op:
                    raise HTTPException(
                        status_code=400,
                        detail=f"⛔ Fecha inválida: No se pueden registrar jornadas posteriores al fin del evento (🏁 Fecha Fin OP: {f_fin_op})."
                    )
                if f_ini_op and f_reg and f_reg < f_ini_op:
                    raise HTTPException(
                        status_code=400,
                        detail=f"⛔ Fecha inválida: No se pueden registrar jornadas anteriores al inicio de actividades (🛠️ Fecha Inicio OP: {f_ini_op})."
                    )

            fechas_en_batch = list(set([r.fecha_jornada for r in payload.registros]))
            
            if fechas_en_batch:
                del_query = text("""
                    DELETE FROM public.asistencia_locacion 
                    WHERE id_evento = :id_evento AND fecha_jornada = :fecha
                """)
                for f in fechas_en_batch:
                    conn.execute(del_query, {"id_evento": id_evento, "fecha": f})

            insert_query = text("""
                INSERT INTO public.asistencia_locacion (
                    id_evento, fecha_jornada, num_empleado, nombre_empleado, depto, 
                    hora_entrada, t_desayuno, t_comida, t_cena, hora_salida, observaciones
                ) VALUES (
                    :id_evento, :fecha_jornada, :num_empleado, :nombre_empleado, :depto,
                    :hora_entrada, :t_desayuno, :t_comida, :t_cena, :hora_salida, :observaciones
                )
            """)
            
            datos_insert = []
            for reg in payload.registros:
                datos_insert.append({
                    "id_evento": id_evento,
                    "fecha_jornada": reg.fecha_jornada,
                    "num_empleado": reg.num_empleado,
                    "nombre_empleado": reg.nombre_empleado,
                    "depto": reg.depto,
                    "hora_entrada": reg.hora_entrada,
                    "t_desayuno": reg.t_desayuno,
                    "t_comida": reg.t_comida,
                    "t_cena": reg.t_cena,
                    "hora_salida": reg.hora_salida,
                    "observaciones": reg.observaciones
                })
            
            if datos_insert:
                conn.execute(insert_query, datos_insert)
                
        return {"status": "success", "msg": f"Se guardaron {len(datos_insert)} registros correctamente para la OP-{folio_op}."}
    except HTTPException as he:
        raise he
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.delete("/locacion/{id_evento}/{fecha}", tags=["⏱️ Asistencia Locación"])
def eliminar_jornada_locacion(id_evento: int, fecha: str):
    """Elimina una jornada específica de la bitácora de asistencia."""
    try:
        with engine_eventos.begin() as conn:
            conn.execute(text("""
                DELETE FROM public.asistencia_locacion 
                WHERE id_evento = :id_evento AND fecha_jornada = :fecha
            """), {"id_evento": id_evento, "fecha": fecha})
        return {"status": "success", "msg": f"Jornada {fecha} eliminada correctamente"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/auditoria", tags=["⏱️ Asistencia y Kiosco"])
def obtener_auditoria_asistencia(filtro: FiltroAsistencia):
    """Genera el reporte gerencial de asistencias combinando checador físico y giras en un solo renglón por día."""
    try:
        def _norm_nom(n: str) -> str:
            if not n: return ""
            return ''.join(c for c in unicodedata.normalize('NFD', str(n).strip().upper()) if unicodedata.category(c) != 'Mn')

        def _es_valida(h) -> bool:
            if not h: return False
            s = str(h).strip()
            return s not in ["", "None", "null", "00:00:00", "00:00", "0:00", "--:--"]

        def _fmt_h(h) -> str:
            if not _es_valida(h): return ""
            return str(h).strip()[:8]

        query_oficina = """
            SELECT 
                c.fecha, 
                e.nombre, 
                c.hora_entrada, 
                c.hora_salida, 
                c.hora_entrada_v, 
                c.hora_salida_v, 
                c.observaciones 
            FROM public.control_asistencia c
            INNER JOIN public.empleados e 
                ON TRIM(c.id_empleado::text) = TRIM(e.id_empleado::text)
            WHERE c.fecha >= CAST(:f_ini AS DATE) 
              AND c.fecha <= CAST(:f_fin AS DATE)
        """
        params_oficina = {"f_ini": filtro.fecha_inicio, "f_fin": filtro.fecha_fin}
        if filtro.empleado and filtro.empleado != "👥 TODOS":
            query_oficina += " AND TRIM(e.nombre) = TRIM(:emp)"
            params_oficina["emp"] = filtro.empleado
            
        with engine_personal.connect() as conn: 
            res_oficina = conn.execute(text(query_oficina), params_oficina).mappings().all()

        query_gira = """
            SELECT 
                al.fecha_jornada as fecha, 
                al.nombre_empleado as nombre, 
                al.hora_entrada, 
                al.hora_salida, 
                al.t_desayuno, 
                al.t_comida, 
                al.t_cena, 
                al.observaciones,
                COALESCE(e.folio::text, e.id_evento::text) as folio_op,
                e.nombre_evento
            FROM public.asistencia_locacion al
            LEFT JOIN public.eventos e ON al.id_evento = e.id_evento
            WHERE al.fecha_jornada >= CAST(:f_ini AS DATE) 
              AND al.fecha_jornada <= CAST(:f_fin AS DATE)
        """
        params_gira = {"f_ini": filtro.fecha_inicio, "f_fin": filtro.fecha_fin}
        if filtro.empleado and filtro.empleado != "👥 TODOS":
            query_gira += " AND TRIM(al.nombre_empleado) = TRIM(:emp)"
            params_gira["emp"] = filtro.empleado

        with engine_eventos.connect() as conn2:
            res_gira = conn2.execute(text(query_gira), params_gira).mappings().all()

        mapa_combinado = {}

        for r in res_oficina:
            f_str = str(r['fecha']) if r['fecha'] else ""
            nom = str(r['nombre']).strip() if r['nombre'] else ""
            key = (f_str, _norm_nom(nom))
            
            h_sal_v_str = _fmt_h(r['hora_salida_v'])
            obs_of = str(r['observaciones']).strip() if r.get('observaciones') else ""
            if h_sal_v_str and ("(+1D)" in obs_of.upper() or "MADRUGADA" in obs_of.upper()) and "(+1D)" not in h_sal_v_str.upper():
                h_sal_v_str = h_sal_v_str[:5] + " (+1d)"

            mapa_combinado[key] = {
                "fecha": f_str,
                "nombre": nom,
                "hora_entrada": _fmt_h(r['hora_entrada']),
                "hora_salida": _fmt_h(r['hora_salida']),
                "hora_entrada_v": _fmt_h(r['hora_entrada_v']) or "--:--",
                "hora_salida_v": h_sal_v_str or "--:--",
                "observaciones": obs_of
            }

        for r in res_gira:
            f_str = str(r['fecha']) if r['fecha'] else ""
            nom = str(r['nombre']).strip() if r['nombre'] else ""
            key = (f_str, _norm_nom(nom))

            t_des = float(r.get('t_desayuno') or 0.0)
            t_com = float(r.get('t_comida') or 0.0)
            t_cen = float(r.get('t_cena') or 0.0)
            obs_gira_orig = str(r.get('observaciones') or "").strip()
            texto_comidas = f" (Alimentos: {t_des:.2f}D/{t_com:.2f}C/{t_cen:.2f}C)" if (t_des > 0 or t_com > 0 or t_cen > 0) else ""
            folio = r.get('folio_op')
            nom_ev = reparar_mojibake(r.get('nombre_evento'))
            op_info = f" OP-{folio} - {nom_ev}" if (folio and nom_ev) else ""
            nota_gira = f"📍 [EN GIRA]{op_info}{texto_comidas} {obs_gira_orig}".strip()

            gira_in = _fmt_h(r['hora_entrada'])
            gira_out = _fmt_h(r['hora_salida'])

            if key not in mapa_combinado:
                mapa_combinado[key] = {
                    "fecha": f_str,
                    "nombre": nom,
                    "hora_entrada": gira_in or ("00:00:00" if str(r['hora_entrada']).strip()[:5] == "00:00" else ""),
                    "hora_salida": gira_out or ("00:00:00" if str(r['hora_salida']).strip()[:5] == "00:00" else ""),
                    "hora_entrada_v": "--:--",
                    "hora_salida_v": "--:--",
                    "observaciones": nota_gira
                }
            else:
                # 🌟 ¡FUSIÓN INTELIGENTE EN EL MISMO RENGLÓN!
                reg = mapa_combinado[key]
                of_in = reg['hora_entrada']
                of_out = reg['hora_salida']

                # 1. Unificar Entrada Matutina / Vespertina
                if not _es_valida(of_in) and _es_valida(gira_in):
                    if gira_in < "12:00:00":
                        reg['hora_entrada'] = gira_in
                    else:
                        # Si la hora de gira es >= 12:00:00 y no hay entrada vespertina en oficina, asignarla
                        if not _es_valida(reg.get('hora_entrada_v')):
                            reg['hora_entrada_v'] = gira_in
                elif _es_valida(of_in) and _es_valida(gira_in):
                    # Si checó en oficina después de las 12:00 y la gira empezó antes de las 12:00,
                    # la checada de oficina fue salida matutina (comida), no entrada
                    if of_in >= "12:00:00" and gira_in < "12:00:00":
                        if not _es_valida(of_out):
                            reg['hora_salida'] = of_in
                        reg['hora_entrada'] = gira_in
                    elif gira_in < "12:00:00":
                        reg['hora_entrada'] = min(of_in, gira_in)

                # 2. Unificar Salida Matutina / Jornada
                if _es_valida(gira_out):
                    if gira_out >= "18:00:00":
                        if not _es_valida(reg['hora_salida_v']):
                            reg['hora_salida_v'] = gira_out
                        else:
                            reg['hora_salida_v'] = max(reg['hora_salida_v'], gira_out)
                        if _es_valida(reg.get('hora_salida')) and reg['hora_salida'] >= "18:00:00":
                            reg['hora_salida'] = "--:--"
                    elif _es_valida(reg.get('hora_entrada')) and gira_out < "15:00:00":
                        # Solo es salida a comer si realmente hubo entrada matutina
                        if not _es_valida(reg['hora_salida']):
                            reg['hora_salida'] = gira_out
                        else:
                            reg['hora_salida'] = max(reg['hora_salida'], gira_out)

                # 3. Unificar Observaciones (Evitar duplicar OP o nombre de evento)
                obs_act = reg.get('observaciones', '').strip()
                op_tag = f"OP-{folio}" if folio else ""
                ya_tiene_op = bool(op_tag and op_tag.upper() in obs_act.upper())

                if not ya_tiene_op and "EN GIRA" not in obs_act.upper():
                    if nota_gira:
                        reg['observaciones'] = f"{obs_act} | {nota_gira}".strip(" |")
                elif ya_tiene_op and texto_comidas and texto_comidas not in obs_act:
                    # Si ya tiene la OP vinculada, solo anexar viáticos/alimentos si existen
                    reg['observaciones'] = f"{obs_act} | {texto_comidas.strip()}".strip(" |")

        # Asegurar que cualquier salida de fin de jornada (>= 18:00:00) esté en el turno vespertino
        for reg in mapa_combinado.values():
            if _es_valida(reg.get('hora_salida')) and reg['hora_salida'] >= "18:00:00" and not _es_valida(reg.get('hora_salida_v')):
                reg['hora_salida_v'] = reg['hora_salida']
                reg['hora_salida'] = "--:--"

        datos_limpios = list(mapa_combinado.values())
        datos_limpios.sort(key=lambda x: (x['fecha'], x['nombre']), reverse=True)
        return datos_limpios
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# --- RUTAS DE CHECADOR (KIOSCO) ---

@router.get("/status/{id_empleado}", tags=["🕒 Checador Asistencia"])
def extraer_estado_asistencia_diaria(id_empleado: str):
    """Consulta el estatus actual de asistencia del empleado hoy."""
    ahora = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(hours=7)
    hoy_str = ahora.strftime('%Y-%m-%d')
    
    query = text("""
        SELECT id_registro, hora_entrada, hora_salida, estatus, observaciones, hora_entrada_v, hora_salida_v 
        FROM public.control_asistencia 
        WHERE TRIM(id_empleado) = :emp AND fecha = CAST(:hoy AS date)
        ORDER BY id_registro DESC LIMIT 1
    """)
    try:
        with engine_personal.connect() as conn: 
            row = conn.execute(query, {"emp": id_empleado.strip(), "hoy": hoy_str}).mappings().first()
        if row:
            es_rh_justificado = str(row["estatus"] or "").upper() in ("VACACIONES", "PERMISO", "INCAPACIDAD", "DESCANSO")
            return {
                "registrado": True, 
                "id_registro": row["id_registro"],
                "hora_entrada": str(row["hora_entrada"]) if row["hora_entrada"] else None,
                "hora_salida": str(row["hora_salida"]) if row["hora_salida"] else None,
                "hora_entrada_v": str(row["hora_entrada_v"]) if row["hora_entrada_v"] else None,
                "hora_salida_v": str(row["hora_salida_v"]) if row["hora_salida_v"] else None,
                "estatus": row["estatus"], 
                "observaciones": row["observaciones"],
                "completo": es_rh_justificado or (row["hora_salida_v"] is not None),
                "es_permiso_o_vacaciones": es_rh_justificado,
                "tipo_justificante": row["estatus"] if es_rh_justificado else None
            }

        # 🌴 Verificar si tiene Vacaciones, Permiso o Incapacidad activa hoy en Recursos Humanos
        query_rh = text("""
            SELECT 'VACACIONES' as tipo, fecha_inicio_goce as f_ini, fecha_fin_goce as f_fin, observaciones as nota
            FROM public.rh_vacaciones
            WHERE TRIM(id_empleado) = :emp 
              AND CAST(:hoy AS date) BETWEEN fecha_inicio_goce AND fecha_fin_goce
              AND estatus IN ('APROBADO', 'EN_GOCE', 'DISFRUTADO', 'REGISTRADO')
            UNION ALL
            SELECT 'PERMISO' as tipo, fecha_inicio as f_ini, fecha_fin as f_fin, justificacion as nota
            FROM public.rh_permisos
            WHERE TRIM(id_empleado) = :emp 
              AND CAST(:hoy AS date) BETWEEN fecha_inicio AND fecha_fin
              AND estatus IN ('APROBADO', 'AUTORIZADO', 'EN_GOCE')
              AND COALESCE(modalidad, 'DIAS') = 'DIAS' 
            UNION ALL
            SELECT 'INCAPACIDAD' as tipo, fecha_inicio as f_ini, fecha_fin as f_fin, diagnostico as nota
            FROM public.rh_incapacidades
            WHERE TRIM(id_empleado) = :emp 
              AND CAST(:hoy AS date) BETWEEN fecha_inicio AND fecha_fin
              AND estatus IN ('VALIDADA', 'ACTIVA', 'APROBADA')
            LIMIT 1
        """)
        with engine_personal.connect() as conn_rh:
            rh_row = conn_rh.execute(query_rh, {"emp": id_empleado.strip(), "hoy": hoy_str}).mappings().first()
        if rh_row:
            tipo_rh = rh_row["tipo"]
            return {
                "registrado": True,
                "id_registro": None,
                "hora_entrada": None,
                "hora_salida": None,
                "hora_entrada_v": None,
                "hora_salida_v": None,
                "estatus": tipo_rh,
                "observaciones": f"🌴 Colaborador en {tipo_rh} (del {rh_row['f_ini']} al {rh_row['f_fin']})",
                "completo": True,
                "es_permiso_o_vacaciones": True,
                "tipo_justificante": tipo_rh
            }

        # 🔍 Si no hay registro en oficina hoy, revisar si coordinación registró entrada en Gira
        query_emp = text("SELECT nombre FROM public.empleados WHERE TRIM(id_empleado) = :emp LIMIT 1")
        with engine_personal.connect() as conn_emp:
            row_emp = conn_emp.execute(query_emp, {"emp": id_empleado.strip()}).mappings().first()
        
        if row_emp and row_emp.get("nombre"):
            nom_emp = str(row_emp["nombre"]).strip()
            query_loc = text("""
                SELECT id_asistencia, hora_entrada, hora_salida, observaciones 
                FROM public.asistencia_locacion 
                WHERE fecha_jornada = CAST(:hoy AS date) 
                  AND TRIM(nombre_empleado) = :nom
                ORDER BY id_asistencia DESC LIMIT 1
            """)
            with engine_eventos.connect() as conn_ev:
                row_loc = conn_ev.execute(query_loc, {"hoy": hoy_str, "nom": nom_emp}).mappings().first()
            
            if row_loc and row_loc.get("hora_entrada"):
                h_in_str = str(row_loc["hora_entrada"]).strip()
                h_out_str = str(row_loc["hora_salida"]).strip() if row_loc.get("hora_salida") else ""
                if h_in_str not in ["", "None", "00:00:00", "00:00"] and h_out_str in ["", "None", "00:00:00", "00:00"]:
                    return {
                        "registrado": True,
                        "id_registro": None,
                        "hora_entrada": h_in_str[:8],
                        "hora_salida": None,
                        "hora_entrada_v": None,
                        "hora_salida_v": None,
                        "estatus": "GIRA / LOCACIÓN",
                        "observaciones": f"📍 [EN GIRA] Entrada Coord.: {h_in_str[:5]}",
                        "completo": False
                    }

        return {"registrado": False, "completo": False}
    except Exception as e: 
        raise HTTPException(status_code=500, detail=str(e))


def extraer_hora_de_texto(texto: str):
    """Convierte fragmentos como '8:00 AM', '3:00 PM', '15:00', '8am' a objeto datetime.time."""
    if not texto:
        return None
    m = re.search(r'(\d{1,2}):(\d{2})(?:\s*([ap]\.?m\.?))?', texto, re.IGNORECASE)
    if not m:
        m2 = re.search(r'(\d{1,2})(?:\s*([ap]\.?m\.?))', texto, re.IGNORECASE)
        if m2:
            hh = int(m2.group(1))
            ampm = m2.group(2).lower()
            if 'p' in ampm and hh < 12: hh += 12
            elif 'a' in ampm and hh == 12: hh = 0
            return datetime.time(hh, 0)
        return None

    hh = int(m.group(1))
    mm = int(m.group(2))
    ampm = (m.group(3) or '').lower()

    if 'p' in ampm and hh < 12:
        hh += 12
    elif 'a' in ampm and hh == 12:
        hh = 0

    if 0 <= hh <= 23 and 0 <= mm <= 59:
        return datetime.time(hh, mm)
    return None

def resolver_llamado_diferenciado_op(detalle_llamado: str, nom_emp: str, es_remoto_foraneo: bool = False):
    """
    Analiza horarios diferenciados en la OP (ej. 'Manuel: 8:00 AM Estudio: 3:00 PM').
    Prioriza si el colaborador está convocado por su nombre o si pertenece a Estudio/Cabina vs Cancha/Gira.
    """
    if not detalle_llamado:
        return None

    det = str(detalle_llamado).strip()
    partes = re.split(r'[|\n;/]+', det)
    if len(partes) == 1 and (':' in det):
        subpartes = re.findall(r'([^:]+:\s*\d{1,2}(?::\d{2})?\s*(?:[ap]\.?m\.?)?)', det, re.IGNORECASE)
        if subpartes:
            partes = subpartes

    nom_clean = ''.join(c for c in unicodedata.normalize('NFD', str(nom_emp).strip().upper()) if unicodedata.category(c) != 'Mn')

    # 1. Coincidencia por nombre individual
    for p in partes:
        p_str = p.strip()
        p_up = ''.join(c for c in unicodedata.normalize('NFD', p_str.upper()) if unicodedata.category(c) != 'Mn')
        for token in nom_clean.split():
            if len(token) >= 4 and token in p_up:
                h = extraer_hora_de_texto(p_str)
                if h:
                    etiqueta = p_str.split(':')[0].strip()
                    return h, f"LLAMADO ESPECÍFICO ({etiqueta})"

    # 2. Coincidencia por grupo: Estudio vs Locación / Cancha
    h_estudio = None
    h_cancha = None
    for p in partes:
        p_str = p.strip()
        p_up = p_str.upper()
        if any(kw in p_up for kw in ['ESTUDIO', 'CABINA', 'MASTER', 'OFICINA']):
            h = extraer_hora_de_texto(p_str)
            if h: h_estudio = h
        elif any(kw in p_up for kw in ['CANCHA', 'LOCACION', 'GIRA', 'FORANEO', 'VIAJE', 'TRANSMISION']):
            h = extraer_hora_de_texto(p_str)
            if h: h_cancha = h

    if es_remoto_foraneo and h_cancha:
        return h_cancha, "LLAMADO EN CANCHA / LOCACIÓN"
    elif not es_remoto_foraneo and h_estudio:
        return h_estudio, "LLAMADO EN ESTUDIO DE TV / CABINA"

    return None

def resolver_llamado_op_empleado(nom_emp: str, hoy_date: datetime.date, hora_ref: Optional[time] = None):
    """
    Busca si el empleado está convocado en una o más OPs activas para el día de hoy.
    Si se proporciona hora_ref (hora actual de checado), resuelve inteligentemente
    la OP y horario más cercano a ese momento (ej. OP matutina vs OP vespertina).
    Retorna (op_dict, hora_objetivo, tipo_jornada) o (None, None, None).
    """
    if not nom_emp:
        return None, None, None

    def _clean(txt):
        return ''.join(c for c in unicodedata.normalize('NFD', str(txt).strip().upper()) if unicodedata.category(c) != 'Mn')

    emp_clean = _clean(nom_emp)
    
    try:
        with engine_eventos.connect() as conn_ev:
            candidatas = conn_ev.execute(text("""
                SELECT id_evento, folio, nombre_evento, fec_de_instalacion, hra_de_instalacion,
                       fec_del_evento, fec_fin_evento, hra_de_llamado, inicio_del_evento, 
                       vehiculo_destino, para_q_cliente, detalle_llamado, resp_de_produccion, chofer,
                       (COALESCE(personal_convocado_op, '{}'::text[]) || COALESCE(personal_remoto_foraneo, '{}'::text[])) AS personal_convocado_op,
                       COALESCE(personal_remoto_foraneo, '{}'::text[]) AS personal_remoto_foraneo
                FROM public.eventos
                WHERE (UPPER(COALESCE(estatus, 'ACTIVA')) NOT LIKE '%CANCELAD%')
                  AND (
                      fec_de_instalacion = :hoy
                      OR (fec_del_evento <= :hoy AND COALESCE(fec_fin_evento, fec_del_evento) >= :hoy)
                  )
                ORDER BY id_evento DESC
            """), {"hoy": hoy_date}).mappings().all()

            opciones_llamados = []
            for op in candidatas:
                personal_lista = parse_pg_array(str(op.get("personal_convocado_op", ""))) if isinstance(op.get("personal_convocado_op"), str) else (op.get("personal_convocado_op") or [])
                remotos_lista = parse_pg_array(str(op.get("personal_remoto_foraneo", ""))) if isinstance(op.get("personal_remoto_foraneo"), str) else (op.get("personal_remoto_foraneo") or [])
                
                # Considerar también si es responsable de producción o chofer asignado a la OP
                prod_resp = str(op.get("resp_de_produccion") or "")
                chofer_op = str(op.get("chofer") or "")
                esta_convocado = any(emp_clean in _clean(str(p)) for p in personal_lista) or (emp_clean in _clean(prod_resp)) or (emp_clean in _clean(chofer_op))
                es_remoto_foraneo = any(emp_clean in _clean(str(p)) for p in remotos_lista) or (emp_clean in _clean(prod_resp)) or (emp_clean in _clean(chofer_op))

                if esta_convocado:
                    f_inst = op.get("fec_de_instalacion")
                    h_inst = op.get("hra_de_instalacion")
                    f_ini = op.get("fec_del_evento")
                    f_fin = op.get("fec_fin_evento") or f_ini
                    h_llam = op.get("hra_de_llamado")
                    h_ini_ev = op.get("inicio_del_evento")
                    det_llam = op.get("detalle_llamado")

                    # 🎯 Prioridad 0: Si la OP tiene 'detalle_llamado' diferenciado (ej. 'Manuel: 8:00 AM Estudio: 3:00 PM')
                    if det_llam:
                        resp_dif = resolver_llamado_diferenciado_op(det_llam, nom_emp, es_remoto_foraneo)
                        if resp_dif:
                            h_dif, tipo_dif = resp_dif
                            opciones_llamados.append((dict(op), h_dif, tipo_dif))
                            continue

                    candidatos = []
                    tipo = "OP"

                    es_inst = (f_inst == hoy_date)
                    es_ev = (f_ini and f_ini <= hoy_date <= f_fin)

                    def _es_h_val(h):
                        if not h: return False
                        s = str(h).strip()
                        return s not in ["", "None", "00:00:00", "00:00", "0:00"]

                    if es_inst:
                        tipo = "INSTALACIÓN"
                        if _es_h_val(h_llam): candidatos.append(h_llam)
                        if _es_h_val(h_inst): candidatos.append(h_inst)

                    if es_ev:
                        tipo = "EVENTO" if not es_inst else "INSTALACIÓN / EVENTO"
                        if _es_h_val(h_llam): candidatos.append(h_llam)
                        if _es_h_val(h_ini_ev): candidatos.append(h_ini_ev)

                    # 🕒 Prioridad 1: Verificar si en la bitácora de locación se programó un llamado específico para este día
                    try:
                        regs_loc = conn_ev.execute(text("""
                            SELECT nombre_empleado, hora_entrada 
                            FROM public.asistencia_locacion 
                            WHERE id_evento = :id_ev 
                              AND fecha_jornada = :hoy
                        """), {"id_ev": op["id_evento"], "hoy": hoy_date}).mappings().all()

                        if regs_loc:
                            encontrado_loc = False
                            for rl in regs_loc:
                                if emp_clean in _clean(str(rl.get("nombre_empleado") or "")):
                                    h_in_loc = rl.get("hora_entrada")
                                    if _es_h_val(h_in_loc):
                                        opciones_llamados.append((dict(op), h_in_loc, f"LLAMADO DÍA ({tipo})"))
                                        encontrado_loc = True
                                        break
                            if encontrado_loc:
                                continue
                    except Exception as e_loc:
                        print(f"⚠️ Nota al consultar llamado en asistencia_locacion: {e_loc}")

                    h_target = min(candidatos) if candidatos else None
                    if h_target:
                        opciones_llamados.append((dict(op), h_target, tipo))

            if opciones_llamados:
                if hora_ref:
                    actual_secs = hora_ref.hour * 3600 + hora_ref.minute * 60 + hora_ref.second
                    return min(opciones_llamados, key=lambda x: abs((x[1].hour * 3600 + x[1].minute * 60 + x[1].second) - actual_secs))
                return opciones_llamados[0]
    except Exception as e:
        print(f"⚠️ Error al resolver llamado de OP para {nom_emp}: {e}")

    return None, None, None

@router.post("/checar", tags=["🕒 Checador Asistencia"])
def registrar_tarjetazo_asistencia(payload: ChecadaPayload):
    """Registra la marca de asistencia (entrada/salida matutina o vespertina)."""
    ahora = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None) - datetime.timedelta(hours=7)
    hoy_str = ahora.strftime('%Y-%m-%d')
    hora_str = ahora.strftime('%H:%M:%S')

    try:
        emp_id_clean = payload.id_empleado.strip()
        with engine_personal.begin() as conn:
            # 🔍 Consultar datos del colaborador de forma global para todos los flujos
            row_emp = conn.execute(text("""
                SELECT id_empleado, nombre 
                FROM public.empleados 
                WHERE TRIM(id_empleado) = :emp 
                   OR LTRIM(TRIM(id_empleado), '0') = LTRIM(:emp, '0')
                LIMIT 1
            """), {"emp": emp_id_clean}).mappings().first()

            if not row_emp:
                raise HTTPException(
                    status_code=404,
                    detail=f"El código '{emp_id_clean}' no corresponde a ningún empleado registrado en el catálogo."
                )

            emp_id_real = str(row_emp["id_empleado"]).strip()
            payload.id_empleado = emp_id_real
            nom_emp = str(row_emp["nombre"]).strip() if row_emp.get("nombre") else "Empleado"

            # 🌴 Validar si el colaborador se encuentra en periodo de Vacaciones, Permiso o Incapacidad activa hoy
            rh_activo = conn.execute(text("""
                SELECT 'VACACIONES' as tipo, fecha_inicio_goce as f_ini, fecha_fin_goce as f_fin
                FROM public.rh_vacaciones
                WHERE TRIM(id_empleado) = :emp 
                  AND CAST(:hoy AS date) BETWEEN fecha_inicio_goce AND fecha_fin_goce
                  AND estatus IN ('APROBADO', 'EN_GOCE', 'DISFRUTADO', 'REGISTRADO')
                UNION ALL
                SELECT 'PERMISO' as tipo, fecha_inicio as f_ini, fecha_fin as f_fin
                FROM public.rh_permisos
                WHERE TRIM(id_empleado) = :emp 
                  AND CAST(:hoy AS date) BETWEEN fecha_inicio AND fecha_fin
                  AND estatus IN ('APROBADO', 'AUTORIZADO', 'EN_GOCE')
                  AND COALESCE(modalidad, 'DIAS') = 'DIAS' 
                UNION ALL
                SELECT 'INCAPACIDAD' as tipo, fecha_inicio as f_ini, fecha_fin as f_fin
                FROM public.rh_incapacidades
                WHERE TRIM(id_empleado) = :emp 
                  AND CAST(:hoy AS date) BETWEEN fecha_inicio AND fecha_fin
                  AND estatus IN ('VALIDADA', 'ACTIVA', 'APROBADA')
                LIMIT 1
            """), {"emp": payload.id_empleado.strip(), "hoy": hoy_str}).mappings().first()

            if rh_activo:
                tipo_rh = rh_activo["tipo"]
                return {
                    "status": "WARNING",
                    "mensaje": f"🌴 Colaborador en periodo de {tipo_rh} ({rh_activo['f_ini']} al {rh_activo['f_fin']}). Su asistencia se encuentra justificada.",
                    "tipo_rh": tipo_rh
                }

            registro_hoy = conn.execute(text("""
                SELECT id_registro, hora_entrada, hora_salida, hora_entrada_v, hora_salida_v, estatus, observaciones
                FROM public.control_asistencia 
                WHERE TRIM(id_empleado) = :emp AND fecha = CAST(:hoy AS date)
                ORDER BY id_registro DESC LIMIT 1
            """), {"emp": payload.id_empleado.strip(), "hoy": hoy_str}).mappings().first()

            if registro_hoy and str(registro_hoy.get("estatus") or "").upper() in ("VACACIONES", "PERMISO", "INCAPACIDAD", "DESCANSO"):
                est_hoy = str(registro_hoy["estatus"]).upper()
                obs_hoy = registro_hoy.get("observaciones") or f"Ausencia justificada ({est_hoy})"
                return {
                    "status": "WARNING",
                    "mensaje": f"🗓️ Colaborador con {est_hoy} registrado hoy: {obs_hoy}",
                    "tipo_rh": est_hoy
                }

            if not registro_hoy:
                # 🌙 REGLA DE MADRUGADA (< 06:00 AM): CRUCE DE MEDIANOCHE / JORNADA EXTENDIDA
                if hora_str < "06:00:00":
                    ayer = ahora.date() - datetime.timedelta(days=1)
                    ayer_str = ayer.strftime('%Y-%m-%d')
                    registro_ayer = conn.execute(text("""
                        SELECT id_registro, hora_entrada, hora_salida, hora_entrada_v, hora_salida_v, observaciones
                        FROM public.control_asistencia
                        WHERE TRIM(id_empleado) = :emp AND fecha = CAST(:ayer AS date)
                        ORDER BY id_registro DESC LIMIT 1
                    """), {"emp": payload.id_empleado.strip(), "ayer": ayer_str}).mappings().first()

                    if registro_ayer and registro_ayer["hora_salida_v"] is None:
                        row_emp = conn.execute(text("SELECT nombre FROM public.empleados WHERE TRIM(id_empleado) = :emp LIMIT 1"), {"emp": payload.id_empleado.strip()}).mappings().first()
                        nom_emp = str(row_emp["nombre"]).strip() if row_emp else "Empleado"

                        # Buscar OP activa de los últimos 2 días donde el empleado esté convocado
                        evento_op = None
                        try:
                            with engine_eventos.connect() as conn_ev:
                                ops = conn_ev.execute(text("""
                                    SELECT id_evento, folio, nombre_evento, resp_de_produccion, 
                                           (COALESCE(personal_convocado_op, '{}'::text[]) || COALESCE(personal_remoto_foraneo, '{}'::text[])) AS personal_convocado_op
                                    FROM public.eventos
                                    WHERE fec_del_evento - INTERVAL '2 days' <= CAST(:ayer AS date)
                                      AND COALESCE(fec_fin_evento, fec_del_evento) >= CAST(:ayer AS date)
                                    ORDER BY id_evento DESC
                                """), {"ayer": ayer_str}).mappings().all()

                                def _clean_txt(txt):
                                    return ''.join(c for c in unicodedata.normalize('NFD', str(txt).strip().upper()) if unicodedata.category(c) != 'Mn')

                                for op in ops:
                                    personal_lista = parse_pg_array(str(op.get("personal_convocado_op", ""))) if isinstance(op.get("personal_convocado_op"), str) else (op.get("personal_convocado_op") or [])
                                    if any(_clean_txt(nom_emp) in _clean_txt(str(p)) for p in personal_lista):
                                        evento_op = op
                                        break
                        except Exception as e:
                            print(f"⚠️ SILENCED ERROR in asistencia.py: {e}")

                        id_ev = evento_op["id_evento"] if evento_op else None
                        folio = evento_op["folio"] if evento_op else (str(id_ev) if id_ev else "S/N")
                        nom_ev = reparar_mojibake(evento_op["nombre_evento"]) if evento_op else "Servicio Nocturno / Oficina"
                        productor = evento_op["resp_de_produccion"] if evento_op else "Administración VPRO"

                        # ── SPLIT DE JORNADA NOCTURNA ─────────────────────────────────────────
                        # Día anterior: cerrar la jornada a 23:59:59 (fin del día laboral)
                        obs_ayer = (registro_ayer["observaciones"] or "").strip()
                        nota_op = f"📍 [EN GIRA] OP-{folio} - {nom_ev}" if (evento_op and "EN GIRA" not in obs_ayer.upper()) else ""
                        # Limpiar cualquier tag previo de madrugada y armar obs del día anterior
                        import re as _re
                        obs_ayer_limpia = _re.sub(r'\s*\|\s*🌙[^|]*', '', obs_ayer, flags=_re.IGNORECASE).strip().strip("|").strip()
                        piezas_ayer = [p for p in [obs_ayer_limpia, nota_op] if p]
                        obs_dia_ant = " | ".join(piezas_ayer)

                        conn.execute(text("""
                            UPDATE public.control_asistencia
                            SET hora_salida_v = '23:59:59'::time,
                                observaciones = :obs
                            WHERE id_registro = :id
                        """), {"obs": obs_dia_ant, "id": registro_ayer["id_registro"]})

                        # Día actual (madrugada): insertar nuevo registro con hora_entrada=00:00
                        # y hora_salida_v = hora real de la madrugada
                        from core.utils import es_feriado_mexico as _es_fer
                        _es_feriado, _nom_fer = _es_fer(ahora.date())
                        if _es_feriado:
                            obs_hoy_base = f"🗓️ Día no laborable ({_nom_fer})"
                        else:
                            obs_hoy_base = "🌙 Continuación jornada nocturna"
                        nota_op_hoy = f"📍 [EN GIRA] OP-{folio} - {nom_ev}" if evento_op else ""
                        piezas_hoy = [p for p in [obs_hoy_base, nota_op_hoy] if p]
                        obs_dia_hoy = " | ".join(piezas_hoy)

                        conn.execute(text("""
                            INSERT INTO public.control_asistencia
                                (id_empleado, fecha, hora_entrada, hora_salida, hora_entrada_v, hora_salida_v, estatus, observaciones)
                            VALUES
                                (:emp, CAST(:hoy AS date), '00:00:00'::time, NULL, NULL,
                                 CAST(:hora_mad AS time), :estatus, :obs)
                            ON CONFLICT DO NOTHING
                        """), {
                            "emp": payload.id_empleado.strip(),
                            "hoy": hoy_str,
                            "hora_mad": hora_str,
                            "estatus": "GIRA / LOCACIÓN" if evento_op else "ASISTENCIA",
                            "obs": obs_dia_hoy
                        })

                        # Corte Ordinario: 14:00 si fue Sábado, 19:00 L-V
                        h_corte = datetime.time(14, 0, 0) if ayer.weekday() == 5 else datetime.time(19, 0, 0)
                        mins_antes_medianoche = ((24 - h_corte.hour) * 60) - h_corte.minute
                        h_madrugada = ahora.time()
                        mins_despues_medianoche = (h_madrugada.hour * 60) + h_madrugada.minute
                        total_mins_extra = max(0, mins_antes_medianoche + mins_despues_medianoche)
                        horas_extra = round(total_mins_extra / 60.0, 2)

                        conn.execute(text("""
                            INSERT INTO public.control_horas_extras (
                                id_registro_asistencia, id_empleado, nombre_empleado,
                                id_evento, folio_op, nombre_evento, productor_responsable,
                                fecha_jornada, hora_entrada, hora_salida_madrugada,
                                corte_ordinario, horas_extra_calculadas, estatus_aprobacion, observaciones
                            ) VALUES (
                                :id_reg, :emp, :nom,
                                :id_ev, :fol, :nom_ev, :prod,
                                CAST(:ayer AS date), :h_ent, CAST(:h_sal AS time),
                                CAST(:corte AS time), :he, 'PENDIENTE', :obs_he
                            )
                        """), {
                            "id_reg": registro_ayer["id_registro"],
                            "emp": payload.id_empleado.strip(),
                            "nom": nom_emp,
                            "id_ev": id_ev,
                            "fol": folio,
                            "nom_ev": nom_ev,
                            "prod": productor,
                            "ayer": ayer_str,
                            "h_ent": registro_ayer["hora_entrada"],
                            "h_sal": hora_str,
                            "corte": h_corte.strftime('%H:%M:%S'),
                            "he": horas_extra,
                            "obs_he": f"Jornada nocturna {ayer_str} → {hoy_str} ({horas_extra} hrs extras)"
                        })

                        return {
                            "status": "SUCCESS",
                            "mensaje": f"🌙 JORNADA NOCTURNA REGISTRADA. Salida {ayer_str} 23:59 / Entrada {hoy_str} 00:00 / Salida {hora_str[:5]}. Horas extras enviadas a visto bueno."
                        }

                # 🔍 Consultar nombre del empleado
                query_emp = text("SELECT nombre FROM public.empleados WHERE TRIM(id_empleado) = :emp LIMIT 1")
                row_emp = conn.execute(query_emp, {"emp": payload.id_empleado.strip()}).mappings().first()
                nom_emp = str(row_emp["nombre"]).strip() if row_emp and row_emp.get("nombre") else "Empleado"

                # 🎯 VINCULACIÓN DINÁMICA CON LLAMADO / INSTALACIÓN DE LA OP (hora_ref = ahora.time())
                op_hoy, hora_target, tipo_jornada = resolver_llamado_op_empleado(nom_emp, ahora.date(), ahora.time())
                h_actual_secs = ahora.hour * 3600 + ahora.minute * 60 + ahora.second

                if op_hoy and hora_target:
                    folio_op = str(op_hoy.get("folio") or op_hoy.get("id_evento") or "").strip()
                    nom_ev = reparar_mojibake(op_hoy.get("nombre_evento") or "Evento VPRO")
                    h_target_str = hora_target.strftime("%H:%M")
                    h_target_secs = hora_target.hour * 3600 + hora_target.minute * 60 + hora_target.second
                    limite_secs = h_target_secs + (10 * 60)  # 10 minutos exactos de tolerancia oficial VPRO

                    if h_actual_secs <= limite_secs:
                        estatus_reg = "ASISTENCIA"
                        obs_op = f"📍 [OP-{folio_op}] Llamado: {h_target_str} | {nom_ev}"
                        msg_resp = f"A TIEMPO | Llamado OP-{folio_op} a las {h_target_str}"
                    else:
                        mins_tarde = (h_actual_secs - h_target_secs) // 60
                        estatus_reg = "RETARDO"
                        obs_op = f"📍 [OP-{folio_op}] Llamado: {h_target_str} | {nom_ev} | Retardo {mins_tarde}m"
                        msg_resp = f"RETARDO ({mins_tarde}m) | Llamado OP-{folio_op} era a las {h_target_str}"

                    op_vinculada_info = {
                        "id_evento": op_hoy.get("id_evento"),
                        "folio": folio_op,
                        "nombre_evento": nom_ev,
                        "hora_llamado": h_target_str,
                        "tipo_jornada": tipo_jornada,
                        "estatus": estatus_reg
                    }
                else:
                    # Horario normal de oficina (09:00 a. m.)
                    h_base_secs = 9 * 3600
                    limite_secs = h_base_secs + (10 * 60)  # 10 minutos exactos de tolerancia oficial VPRO (hasta 09:10:00)

                    # ⏱️ Verificar si tiene Permiso por Horas aprobado para hoy
                    permiso_h = conn.execute(text("""
                        SELECT horas_solicitadas, hora_inicio, hora_fin, tipo_permiso
                        FROM public.rh_permisos
                        WHERE TRIM(id_empleado) = :emp 
                          AND fecha_inicio = CAST(:hoy AS date)
                          AND estatus IN ('APROBADO', 'AUTORIZADO', 'EN_GOCE')
                          AND modalidad = 'HORAS'
                        ORDER BY id_permiso DESC
                        LIMIT 1
                    """), {"emp": payload.id_empleado.strip(), "hoy": hoy_str}).mappings().first()

                    if permiso_h:
                        hrs = float(permiso_h["horas_solicitadas"] or 0)
                        if permiso_h.get("hora_fin"):
                            h_fin_p = permiso_h["hora_fin"]
                            h_base_secs = (h_fin_p.hour * 3600) + (h_fin_p.minute * 60)
                        elif hrs > 0:
                            h_base_secs = (9 * 3600) + int(hrs * 3600)
                        limite_secs = h_base_secs + (10 * 60)

                        if h_actual_secs <= limite_secs:
                            estatus_reg = "ASISTENCIA"
                            obs_op = f"Kiosco HTML | ⏱️ Permiso por Horas Justificado ({hrs}h {permiso_h['tipo_permiso']})"
                            msg_resp = f"ENTRADA REGISTRADA (Permiso {hrs}h Justificado)"
                        else:
                            mins_tarde = (h_actual_secs - h_base_secs) // 60
                            estatus_reg = "RETARDO"
                            obs_op = f"Kiosco HTML | Retardo {mins_tarde}m excediendo permiso {hrs}h"
                            msg_resp = f"ENTRADA REGISTRADA (Retardo {mins_tarde} min vs permiso)"
                    elif h_actual_secs <= limite_secs:
                        estatus_reg = "ASISTENCIA"
                        obs_op = payload.observaciones or "Kiosco HTML"
                        msg_resp = "ENTRADA MATUTINA REGISTRADA"
                    else:
                        mins_tarde = (h_actual_secs - h_base_secs) // 60
                        estatus_reg = "RETARDO"
                        obs_op = f"Kiosco HTML | Retardo {mins_tarde}m"
                        msg_resp = f"ENTRADA REGISTRADA (Retardo {mins_tarde} min vs 09:00)"
                    op_vinculada_info = None

                # 🌟 Si es su primer toque del día y es llamado vespertino (>= 13:00) o ingresa en la tarde (>= 13:30),
                # se registra directo en hora_entrada_v dejando la mañana libre autorizada.
                es_primer_toque_vespertino = (hora_target and hora_target >= datetime.time(13, 0)) or (hora_str >= "13:30:00")
                if es_primer_toque_vespertino:
                    obs_op_final = f"{obs_op} | Turno Vespertino (Mañana libre autorizada)".strip(" |")
                    conn.execute(text("""
                        INSERT INTO public.control_asistencia (id_empleado, fecha, hora_entrada, hora_salida, hora_entrada_v, estatus, observaciones)
                        VALUES (:emp, CAST(:hoy AS date), NULL, NULL, CAST(:hora AS time), :est, :obs)
                    """), {"emp": payload.id_empleado.strip(), "hoy": hoy_str, "hora": hora_str, "est": estatus_reg, "obs": obs_op_final})
                    msg_resp = f"ENTRADA VESPERTINA REGISTRADA | {msg_resp}"
                else:
                    conn.execute(text("""
                        INSERT INTO public.control_asistencia (id_empleado, fecha, hora_entrada, estatus, observaciones)
                        VALUES (:emp, CAST(:hoy AS date), CAST(:hora AS time), :est, :obs)
                    """), {"emp": payload.id_empleado.strip(), "hoy": hoy_str, "hora": hora_str, "est": estatus_reg, "obs": obs_op})

                return {
                    "status": "SUCCESS" if estatus_reg == "ASISTENCIA" else "WARNING",
                    "mensaje": f"{'✅' if estatus_reg == 'ASISTENCIA' else '⚠️'} {msg_resp}",
                    "nombre_empleado": nom_emp,
                    "op_vinculada": op_vinculada_info
                }

            id_reg = registro_hoy["id_registro"]

            if registro_hoy["hora_entrada"] is not None and registro_hoy["hora_salida"] is None:
                # 🔍 Consultar datos del empleado para verificar excepción de Villarreal
                row_emp = conn.execute(text("SELECT nombre FROM public.empleados WHERE TRIM(id_empleado) = :emp LIMIT 1"), {"emp": payload.id_empleado.strip()}).mappings().first()
                nom_emp = str(row_emp["nombre"]).strip() if row_emp and row_emp.get("nombre") else "Empleado"
                es_villarreal = "VILLARREAL" in nom_emp.upper()

                # Si checa después de las 16:30:00, ya no es salida a comer, es salida de fin de jornada
                if hora_str >= "16:30:00":
                    hora_ent_val = str(registro_hoy["hora_entrada"])
                    es_tarde_o_evento = hora_ent_val >= "13:00:00" or bool(registro_hoy.get("op_vinculada")) or "[OP-" in str(registro_hoy.get("observaciones") or "")

                    if not es_villarreal and not es_tarde_o_evento:
                        # 🚨 PRÁCTICA IRRESPONSABLE DETECTADA: Entrada matutina (antes de las 13:00) y salida nocturna sin checar comida
                        obs_omision = "🚨 ADVERTENCIA: OMISIÓN DE COMIDA (Entrada 09:00 - Salida 19:00 sin registrar alimentos)"
                        conn.execute(text("""
                            UPDATE public.control_asistencia 
                            SET hora_salida_v = CAST(:hora AS time), 
                                estatus = 'OMISIÓN COMIDA',
                                observaciones = COALESCE(observaciones, '') || ' | ' || :obs
                            WHERE id_registro = :id
                        """), {"hora": hora_str, "obs": obs_omision, "id": id_reg})
                        
                        msg_adv = f"⚠️ ATENCIÓN {nom_emp}: Registraste entrada en la mañana pero OMITISTE registrar tu salida y regreso de comida. Checar solo entrada y salida corrida es una práctica incorrecta y no autorizada."
                        return {
                            "status": "WARNING",
                            "mensaje": "⚠️ SALIDA REGISTRADA CON ADVERTENCIA: Omitiste tus horarios de comida.",
                            "advertencia": msg_adv
                        }
                    else:
                        # Salida vespertina limpia: Familia Villarreal, eventos en locación OP o personal ingresado en turno tarde
                        obs_extra = payload.observaciones or ("Salida OP / turno vespertino" if es_tarde_o_evento else "")
                        conn.execute(text("""
                            UPDATE public.control_asistencia 
                            SET hora_salida_v = CAST(:hora AS time), 
                                observaciones = CASE WHEN :obs <> '' THEN COALESCE(observaciones, '') || ' | ' || :obs ELSE observaciones END
                            WHERE id_registro = :id
                        """), {"hora": hora_str, "obs": obs_extra, "id": id_reg})
                        return {"status": "SUCCESS", "mensaje": "✅ SALIDA VESPERTINA REGISTRADA"}
                else:
                    # 💡 OPCIÓN 3: Detección inteligente de omisión de salida a comer
                    # Si checa a partir de las 14:30 y tiene llamado vespertino de OP (>= 13:00), o si checa a partir de las 15:00:
                    op_vesp, h_target_vesp, tipo_vesp = resolver_llamado_op_empleado(nom_emp, ahora.date(), ahora.time())
                    es_entrada_vesp_automatica = False

                    if hora_str >= "14:30:00" and h_target_vesp and h_target_vesp >= datetime.time(13, 0):
                        es_entrada_vesp_automatica = True
                    elif hora_str >= "15:00:00":
                        es_entrada_vesp_automatica = True

                    if es_entrada_vesp_automatica:
                        # 1. Regularizar salida matutina a las 14:00 (hora oficial de comida)
                        h_sal_auto = "14:00:00"
                        obs_auto = f"Salida matutina ajustada auto 14:00 (omisión detectada al checar entrada vesp {hora_str[:5]})"

                        # 2. Evaluar puntualidad vespertina contra la OP de la tarde (solo si el llamado es vespertino >= 13:00)
                        if op_vesp and h_target_vesp and h_target_vesp >= datetime.time(13, 0):
                            folio_op = str(op_vesp.get("folio") or op_vesp.get("id_evento") or "").strip()
                            nom_ev = reparar_mojibake(op_vesp.get("nombre_evento") or "Evento VPRO")
                            h_target_str = h_target_vesp.strftime("%H:%M")
                            h_target_secs = h_target_vesp.hour * 3600 + h_target_vesp.minute * 60 + h_target_vesp.second
                            h_actual_secs = ahora.hour * 3600 + ahora.minute * 60 + ahora.second
                            limite_secs = h_target_secs + (10 * 60) # 10 minutos tolerancia oficial

                            if h_actual_secs <= limite_secs:
                                estatus_vesp = "ASISTENCIA"
                                nota_vesp = f"📍 [OP-{folio_op}] Llamado: {h_target_str} | {nom_ev}"
                                msg_resp = f"A TIEMPO | Llamado OP-{folio_op} a las {h_target_str}"
                            else:
                                mins_tarde = (h_actual_secs - h_target_secs) // 60
                                estatus_vesp = "RETARDO"
                                nota_vesp = f"📍 [OP-{folio_op}] Llamado: {h_target_str} | {nom_ev} | Retardo {mins_tarde}m"
                                msg_resp = f"RETARDO ({mins_tarde}m) | Llamado OP-{folio_op} era a las {h_target_str}"

                            op_vinculada_info = {
                                "id_evento": op_vesp.get("id_evento"),
                                "folio": folio_op,
                                "nombre_evento": nom_ev,
                                "hora_llamado": h_target_str,
                                "tipo_jornada": tipo_vesp,
                                "estatus": estatus_vesp
                            }
                        else:
                            estatus_vesp = "ASISTENCIA"
                            nota_vesp = f"Kiosco HTML - Entrada Vespertina {hora_str[:5]}"
                            msg_resp = f"ENTRADA VESPERTINA ({hora_str[:5]})"
                            op_vinculada_info = None

                        obs_total = f"{obs_auto} | {nota_vesp}".strip(" |")
                        conn.execute(text("""
                            UPDATE public.control_asistencia
                            SET hora_salida = CAST(:h_sal AS time),
                                hora_entrada_v = CAST(:h_ent_v AS time),
                                estatus = CASE WHEN estatus = 'RETARDO' THEN 'RETARDO' ELSE :est END,
                                observaciones = COALESCE(observaciones, '') || ' | ' || :obs
                            WHERE id_registro = :id
                        """), {
                            "h_sal": h_sal_auto,
                            "h_ent_v": hora_str,
                            "est": estatus_vesp,
                            "obs": obs_total,
                            "id": id_reg
                        })

                        return {
                            "status": "SUCCESS" if estatus_vesp == "ASISTENCIA" else "WARNING",
                            "mensaje": f"{'✅' if estatus_vesp == 'ASISTENCIA' else '⚠️'} {msg_resp}. (Salida matutina ajustada auto a 14:00)",
                            "nombre_empleado": nom_emp,
                            "op_vinculada": op_vinculada_info,
                            "advertencia": f"⚠️ ATENCIÓN {nom_emp}: Omitiste checar salida a comer a las 14:00. El sistema la auto-regularizó para que tu salida nocturna quede exacta."
                        }
                    else:
                        # Checada normal antes de las 14:30 o sin llamado de tarde -> Salida a comer
                        conn.execute(text("UPDATE public.control_asistencia SET hora_salida = CAST(:hora AS time) WHERE id_registro = :id"), {"hora": hora_str, "id": id_reg})
                        return {"status": "SUCCESS", "mensaje": "✅ SALIDA MATUTINA REGISTRADA"}
            elif registro_hoy["hora_salida"] is not None and registro_hoy.get("hora_entrada_v") is None:
                # 🎯 Checada normal de regreso de comida / entrada vespertina: vincular OP solo si su llamado es vespertino (>= 13:00)
                op_vesp, h_target_vesp, tipo_vesp = resolver_llamado_op_empleado(nom_emp, ahora.date(), ahora.time())
                if op_vesp and h_target_vesp and h_target_vesp >= datetime.time(13, 0):
                    folio_op = str(op_vesp.get("folio") or op_vesp.get("id_evento") or "").strip()
                    nom_ev = reparar_mojibake(op_vesp.get("nombre_evento") or "Evento VPRO")
                    h_target_str = h_target_vesp.strftime("%H:%M")
                    h_target_secs = h_target_vesp.hour * 3600 + h_target_vesp.minute * 60 + h_target_vesp.second
                    h_actual_secs = ahora.hour * 3600 + ahora.minute * 60 + ahora.second
                    limite_secs = h_target_secs + (10 * 60)

                    if h_actual_secs <= limite_secs:
                        est_v = "ASISTENCIA"
                        nota_v = f"📍 [OP-{folio_op}] Llamado: {h_target_str} | {nom_ev}"
                        msg_v = f"A TIEMPO | Llamado OP-{folio_op} a las {h_target_str}"
                    else:
                        mins_tarde = (h_actual_secs - h_target_secs) // 60
                        est_v = "RETARDO"
                        nota_v = f"📍 [OP-{folio_op}] Llamado: {h_target_str} | {nom_ev} | Retardo {mins_tarde}m"
                        msg_v = f"RETARDO ({mins_tarde}m) | Llamado OP-{folio_op} era a las {h_target_str}"

                    conn.execute(text("""
                        UPDATE public.control_asistencia
                        SET hora_entrada_v = CAST(:hora AS time),
                            estatus = CASE WHEN estatus = 'RETARDO' THEN 'RETARDO' ELSE :est END,
                            observaciones = COALESCE(observaciones, '') || ' | ' || :obs
                        WHERE id_registro = :id
                    """), {"hora": hora_str, "est": est_v, "obs": nota_v, "id": id_reg})

                    return {
                        "status": "SUCCESS" if est_v == "ASISTENCIA" else "WARNING",
                        "mensaje": f"{'✅' if est_v == 'ASISTENCIA' else '⚠️'} ENTRADA VESPERTINA REGISTRADA | {msg_v}",
                        "nombre_empleado": nom_emp,
                        "op_vinculada": {
                            "id_evento": op_vesp.get("id_evento"),
                            "folio": folio_op,
                            "nombre_evento": nom_ev,
                            "hora_llamado": h_target_str,
                            "tipo_jornada": tipo_vesp,
                            "estatus": est_v
                        }
                    }
                else:
                    conn.execute(text("UPDATE public.control_asistencia SET hora_entrada_v = CAST(:hora AS time) WHERE id_registro = :id"), {"hora": hora_str, "id": id_reg})
                    return {"status": "SUCCESS", "mensaje": "✅ ENTRADA VESPERTINA REGISTRADA"}
            elif registro_hoy.get("hora_entrada_v") is not None and registro_hoy.get("hora_salida_v") is None:
                conn.execute(text("UPDATE public.control_asistencia SET hora_salida_v = CAST(:hora AS time), estatus = CASE WHEN estatus = 'RETARDO' THEN 'RETARDO' ELSE 'COMPLETO' END WHERE id_registro = :id"), {"hora": hora_str, "id": id_reg})
                return {"status": "SUCCESS", "mensaje": "✅ SALIDA VESPERTINA REGISTRADA"}
            else:
                raise HTTPException(status_code=400, detail="Tranquilo, ya completaste tus registros de hoy.")
    except HTTPException as he:
        raise he
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/reporte", tags=["🕒 Checador Asistencia"])
def obtener_reporte_asistencia_global():
    """Extrae la bitácora completa de asistencias."""
    query = text("""
        SELECT c.id_registro, 
               c.fecha, 
               TRIM(c.id_empleado) as id_emp, 
               encode(e.nombre::bytea, 'hex') as nombre_empleado, 
               encode(e.depto::bytea, 'hex') as depto, 
               c.hora_entrada, 
               c.hora_salida, 
               c.estatus, 
               c.observaciones,
               c.hora_entrada_v, 
               c.hora_salida_v
        FROM public.control_asistencia c
        LEFT JOIN public.empleados e ON TRIM(c.id_empleado) = TRIM(e.id_empleado)
        ORDER BY c.fecha DESC, c.hora_entrada DESC
    """)
    try:
        with engine_personal.connect() as conn:
            rows = conn.execute(query).fetchall()
            
        reporte_list = []
        for r in rows:
            reporte_list.append({
                "id_registro": r[0],
                "fecha": str(r[1]) if r[1] else "",
                "id_empleado": str(r[2]) if r[2] else "",
                "nombre_empleado": safe_decode_hex(r[3]) if r[3] else "Desconocido",
                "depto": safe_decode_hex(r[4]) if r[4] else "N/A",
                "hora_entrada": str(r[5]) if r[5] else None,
                "hora_salida": str(r[6]) if r[6] else None,
                "estatus": str(r[7]) if r[7] else "ASISTENCIA",
                "observaciones": str(r[8]) if r[8] else "",
                "hora_entrada_v": str(r[9]) if r[9] else None,
                "hora_salida_v": (str(r[10])[:5] + " (+1d)") if (r[10] and ("(+1D)" in str(r[8]).upper() or "MADRUGADA" in str(r[8]).upper()) and "(+1D)" not in str(r[10]).upper()) else (str(r[10]) if r[10] else None)
            })
        return reporte_list
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error en consulta de asistencia: {str(e)}")

@router.post("/sellar-ruta", tags=["🕒 Checador Asistencia"])
def sellar_asistencia_viaje_ruta(payload: dict):
    """Registra comisión foránea para el personal en el rango de fechas indicado."""
    try:
        fecha_inicio = date.fromisoformat(payload.get("fecha_inicio"))
        fecha_fin = date.fromisoformat(payload.get("fecha_fin"))
        personal = payload.get("personal", [])
        estatus_dinamico = payload.get("estatus_dinamico", "VIAJE DE RUTA")
        
        query_ids = text("SELECT nombre, id_empleado FROM public.empleados")
        query_insert = text("""
            INSERT INTO public.control_asistencia (id_empleado, fecha, estatus, observaciones)
            VALUES (:id, :fecha, :estatus, :obs)
            ON CONFLICT DO NOTHING
        """)
        
        with engine_personal.connect() as conn_p:
            rows = conn_p.execute(query_ids).fetchall()
            name_to_id = {str(r[0]).strip().upper(): str(r[1]).strip() for r in rows}
        
        num_dias = (fecha_fin - fecha_inicio).days + 1
        with engine_personal.begin() as conn_ins:
            for operario in personal:
                emp_name_clean = str(operario).strip().upper()
                if emp_name_clean in name_to_id:
                    emp_id = name_to_id[emp_name_clean]
                    for i in range(num_dias):
                        dia_evaluado = fecha_inicio + datetime.timedelta(days=i)
                        conn_ins.execute(query_insert, {
                            "id": emp_id, "fecha": dia_evaluado, 
                            "estatus": estatus_dinamico.strip().upper(), 
                            "obs": "Logística VPRO: Comisión Foránea"
                        })
        return {"status": "SUCCESS"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/sellar-ruta-exacta", tags=["🕒 Checador Asistencia"])
def sellar_asistencia_ruta_exacta(payload: SellarRutaExactaPayload):
    """Registra marca exacta de ruta para el personal convocado."""
    try:
        query_ids = text("SELECT nombre, id_empleado FROM public.empleados")
        with engine_personal.connect() as conn_p:
            rows = conn_p.execute(query_ids).fetchall()
            name_to_id = {str(r[0]).strip().upper(): str(r[1]).strip() for r in rows}

        with engine_personal.begin() as conn:
            for operario in payload.personal:
                emp_name_clean = str(operario).strip().upper()
                if emp_name_clean in name_to_id:
                    emp_clean = name_to_id[emp_name_clean]
                    
                    if payload.tipo_movimiento.upper() == "ENTRADA":
                        existe = conn.execute(text("SELECT 1 FROM public.control_asistencia WHERE TRIM(id_empleado) = :emp AND fecha = CAST(:fec AS date) AND hora_salida IS NULL"), {"emp": emp_clean, "fec": payload.fecha}).scalar()
                        if not existe:
                            conn.execute(text("INSERT INTO public.control_asistencia (id_empleado, fecha, hora_entrada, estatus, observaciones) VALUES (:emp, CAST(:fec AS date), CAST(:hora AS time), :est, :obs)"), {"emp": emp_clean, "fec": payload.fecha, "hora": payload.hora_personalizada, "est": "ASISTENCIA", "obs": payload.estatus_dinamico})
                    else:
                        id_reg = conn.execute(text("SELECT id_registro FROM public.control_asistencia WHERE TRIM(id_empleado) = :emp AND fecha = CAST(:fec AS date) AND hora_salida IS NULL ORDER BY id_registro DESC LIMIT 1"), {"emp": emp_clean, "fec": payload.fecha}).scalar()
                        if id_reg:
                            conn.execute(text("UPDATE public.control_asistencia SET hora_salida = CAST(:hora AS time), observaciones = observaciones || ' | ' || :obs WHERE id_registro = :id"), {"id": id_reg, "hora": payload.hora_personalizada, "obs": f"Salida Locación: {payload.hora_personalizada}"})
        return {"status": "SUCCESS"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/guardar-cambios", tags=["🕒 Checador Asistencia"])
def guardar_cambios_asistencia_admin(logs: List[dict]):
    """Permite a los administradores corregir y guardar cambios de asistencias."""
    try:
        with engine_personal.begin() as conn:
            for log in logs:
                h_ent = str(log.get("hora_entrada", "")).strip()
                h_sal = str(log.get("hora_salida", "")).strip()
                if h_ent in ["", "None", "??:??"]:
                    h_ent = None
                if h_sal in ["", "None", "En Set", "??:??"]:
                    h_sal = None
                
                set_clauses = [
                    "hora_entrada = CAST(:hora_entrada AS time)",
                    "hora_salida = CAST(:hora_salida AS time)",
                    "estatus = :estatus",
                    "observaciones = :observaciones"
                ]
                params = {
                    "hora_entrada": h_ent,
                    "hora_salida": h_sal,
                    "estatus": str(log.get("estatus", "ASISTENCIA")).strip().upper(),
                    "observaciones": str(log.get("observaciones", "")).strip(),
                    "id_registro": int(log.get("id_registro"))
                }

                if "hora_entrada_v" in log:
                    h_ent_v = str(log.get("hora_entrada_v", "")).strip()
                    if h_ent_v in ["", "None", "??:??", "--:--"]:
                        h_ent_v = None
                    set_clauses.append("hora_entrada_v = CAST(:hora_entrada_v AS time)")
                    params["hora_entrada_v"] = h_ent_v

                if "hora_salida_v" in log:
                    h_sal_v = str(log.get("hora_salida_v", "")).strip()
                    if h_sal_v in ["", "None", "En Set", "??:??", "--:--"]:
                        h_sal_v = None
                    set_clauses.append("hora_salida_v = CAST(:hora_salida_v AS time)")
                    params["hora_salida_v"] = h_sal_v

                query = text(f"""
                    UPDATE public.control_asistencia
                    SET {', '.join(set_clauses)}
                    WHERE id_registro = :id_registro
                """)
                conn.execute(query, params)
        return {"status": "SUCCESS"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/comision-local", tags=["🕒 Checador Asistencia"])
def registrar_comision_local(payload: ComisionLocalPayload):
    """Registra o regulariza una salida imprevista a servicio/comisión local con cliente.
    Ajusta la bitácora del día con la hora real y el estatus justificado.
    """
    try:
        fec = date.fromisoformat(payload.fecha)
        ahora = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None) - datetime.timedelta(hours=7)
        hora_actual = ahora.strftime('%H:%M:%S')
        
        motivo_limpio = payload.cliente_o_motivo.strip() if payload.cliente_o_motivo else "Servicio a Cliente"
        obs_texto = f"🚗 [COMISIÓN LOCAL] {motivo_limpio}"

        with engine_personal.begin() as conn:
            reg = conn.execute(text("""
                SELECT id_registro, hora_entrada, hora_salida, hora_entrada_v, hora_salida_v, observaciones
                FROM public.control_asistencia
                WHERE TRIM(id_empleado) = :emp AND fecha = :fec
                ORDER BY id_registro DESC LIMIT 1
            """), {"emp": payload.id_empleado.strip(), "fec": fec}).mappings().first()

            if not reg:
                # Si el empleado estuvo todo el día en campo desde temprano:
                conn.execute(text("""
                    INSERT INTO public.control_asistencia 
                    (id_empleado, fecha, hora_entrada, estatus, observaciones)
                    VALUES (:emp, :fec, CAST(:ha AS time), 'COMISIÓN LOCAL', :obs)
                """), {"emp": payload.id_empleado.strip(), "fec": fec, "ha": hora_actual, "obs": obs_texto})
            else:
                id_r = reg["id_registro"]
                obs_act = (reg["observaciones"] or "").strip()
                nueva_obs = f"{obs_act} | {obs_texto}".strip(" |")

                # Si no ha registrado salida vespertina, NO inventamos 19:00: registramos la hora actual del movimiento
                conn.execute(text("""
                    UPDATE public.control_asistencia
                    SET hora_salida_v = COALESCE(hora_salida_v, CAST(:ha AS time)),
                        estatus = 'COMISIÓN LOCAL',
                        observaciones = :obs
                    WHERE id_registro = :id
                """), {"ha": hora_actual, "obs": nueva_obs, "id": id_r})

        return {"status": "SUCCESS", "mensaje": "Comisión local registrada con la hora real del movimiento."}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# --- RUTAS DE HORAS EXTRAS Y JORNADA EXTENDIDA ---

@router.get("/horas-extras/pendientes/{usuario}", tags=["⏱️ Asistencia y Kiosco"])
def obtener_horas_extras_pendientes(usuario: str):
    """Consulta las solicitudes de horas extras pendientes de autorización para el productor o admin."""
    try:
        def _clean_n(n: str) -> str:
            if not n: return ""
            return ''.join(c for c in unicodedata.normalize('NFD', str(n).strip().upper()) if unicodedata.category(c) != 'Mn')

        u_norm = _clean_n(usuario)
        es_admin = any(adm in u_norm for adm in ["ADMIN", "CUAUHTEMOC", "ANA LILIA", "TODOS"])

        with engine_personal.connect() as conn:
            query = text("""
                SELECT id_autorizacion, id_registro_asistencia, id_empleado, nombre_empleado,
                       id_evento, folio_op, nombre_evento, productor_responsable,
                       fecha_jornada, hora_entrada, hora_salida_madrugada, corte_ordinario,
                       horas_extra_calculadas, estatus_aprobacion, observaciones
                FROM public.control_horas_extras
                WHERE estatus_aprobacion = 'PENDIENTE'
                ORDER BY fecha_jornada DESC, id_autorizacion ASC
            """)
            all_rows = conn.execute(query).mappings().all()

            if es_admin:
                rows = all_rows
            else:
                rows = [r for r in all_rows if _clean_n(r.get("productor_responsable", "")) == u_norm]

            resultado = []
            for r in rows:
                resultado.append({
                    "id_autorizacion": r["id_autorizacion"],
                    "id_registro_asistencia": r["id_registro_asistencia"],
                    "id_empleado": str(r["id_empleado"]).strip(),
                    "nombre_empleado": str(r["nombre_empleado"]).strip(),
                    "id_evento": r["id_evento"],
                    "folio_op": str(r["folio_op"]),
                    "nombre_evento": str(r["nombre_evento"]),
                    "productor_responsable": str(r["productor_responsable"]),
                    "fecha_jornada": str(r["fecha_jornada"]),
                    "hora_entrada": str(r["hora_entrada"])[:5] if r["hora_entrada"] else "--:--",
                    "hora_salida_madrugada": str(r["hora_salida_madrugada"])[:5] if r["hora_salida_madrugada"] else "--:--",
                    "corte_ordinario": str(r["corte_ordinario"])[:5] if r["corte_ordinario"] else "19:00",
                    "horas_extra_calculadas": float(r["horas_extra_calculadas"] or 0.0),
                    "estatus_aprobacion": str(r["estatus_aprobacion"]),
                    "observaciones": str(r["observaciones"] or "")
                })
            return resultado
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/horas-extras/autorizar", tags=["⏱️ Asistencia y Kiosco"])
def autorizar_horas_extras(payload: AutorizarHorasExtrasPayload):
    """Permite al productor responsable o admin autorizar o rechazar horas extras de jornada nocturna."""
    try:
        ahora = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None) - datetime.timedelta(hours=7)
        nuevo_estatus = "AUTORIZADO" if payload.accion.upper() == "APROBAR" else "RECHAZADO"

        with engine_personal.begin() as conn:
            for id_aut in payload.ids_autorizacion:
                row_aut = conn.execute(text("""
                    SELECT id_autorizacion, id_registro_asistencia, horas_extra_calculadas, folio_op
                    FROM public.control_horas_extras
                    WHERE id_autorizacion = :id
                """), {"id": id_aut}).mappings().first()

                if row_aut:
                    conn.execute(text("""
                        UPDATE public.control_horas_extras
                        SET estatus_aprobacion = :est,
                            aprobado_por = :usr,
                            fecha_aprobacion = :fec,
                            observaciones = COALESCE(observaciones, '') || ' | ' || :obs
                        WHERE id_autorizacion = :id
                    """), {
                        "est": nuevo_estatus,
                        "usr": payload.aprobado_por,
                        "fec": ahora,
                        "obs": f"{nuevo_estatus} por {payload.aprobado_por}",
                        "id": id_aut
                    })

                    id_reg = row_aut["id_registro_asistencia"]
                    he = row_aut["horas_extra_calculadas"]
                    if id_reg:
                        nota_extra = f"✅ [HORAS EXTRA: {he}h {nuevo_estatus} por {payload.aprobado_por}]"
                        conn.execute(text("""
                            UPDATE public.control_asistencia
                            SET observaciones = COALESCE(observaciones, '') || ' | ' || :nota
                            WHERE id_registro = :id_reg
                        """), {"nota": nota_extra, "id_reg": id_reg})

        return {"status": "SUCCESS", "mensaje": f"Horas extras actualizadas a {nuevo_estatus} correctamente."}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/aclaraciones", tags=["🕒 Checador Asistencia"])
def crear_solicitud_aclaracion_checada(payload: dict):
    """Permite a un colaborador solicitar la aclaración/corrección de una checada omitida o errónea."""
    id_emp = str(payload.get("id_empleado") or "").strip()
    fecha = str(payload.get("fecha") or "").strip()
    campo = str(payload.get("campo") or "").strip()
    hora_sol = str(payload.get("hora_solicitada") or "").strip()
    motivo = str(payload.get("motivo") or "").strip()
    nombre_emp = str(payload.get("nombre_empleado") or "").strip()

    campos_validos = {"hora_entrada", "hora_salida", "hora_entrada_v", "hora_salida_v"}
    if not id_emp or not fecha or campo not in campos_validos or not hora_sol or not motivo:
        raise HTTPException(status_code=400, detail="Faltan datos obligatorios o el campo de horario es inválido.")

    try:
        with engine_personal.begin() as conn:
            if not nombre_emp:
                row_e = conn.execute(
                    text("SELECT nombre FROM public.empleados WHERE TRIM(id_empleado) = :emp LIMIT 1"),
                    {"emp": id_emp}
                ).mappings().first()
                nombre_emp = str(row_e["nombre"]).strip() if row_e else f"ID {id_emp}"

            conn.execute(text("""
                INSERT INTO public.asistencia_aclaraciones
                    (id_empleado, nombre_empleado, fecha, campo, hora_solicitada, motivo, estatus)
                VALUES
                    (:emp, :nom, CAST(:fecha AS date), :campo, CAST(:hora AS time), :motivo, 'PENDIENTE')
            """), {
                "emp": id_emp,
                "nom": nombre_emp,
                "fecha": fecha,
                "campo": campo,
                "hora": hora_sol if len(hora_sol) == 8 else f"{hora_sol}:00",
                "motivo": motivo
            })
        return {"status": "SUCCESS", "mensaje": "Solicitud de aclaración enviada a RRHH."}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/aclaraciones", tags=["🕒 Checador Asistencia"])
def listar_aclaraciones_checada(estatus: Optional[str] = "PENDIENTE", id_empleado: Optional[str] = None):
    """Lista solicitudes de aclaración de checada (por estatus o por empleado)."""
    try:
        with engine_personal.connect() as conn:
            conds = ["1=1"]
            params = {}
            if estatus and estatus.upper() != "TODAS":
                conds.append("UPPER(estatus) = :est")
                params["est"] = estatus.upper().strip()
            if id_empleado:
                conds.append("TRIM(id_empleado) = :emp")
                params["emp"] = id_empleado.strip()

            rows = conn.execute(text(f"""
                SELECT id_aclaracion, id_empleado, nombre_empleado, fecha, campo,
                       hora_solicitada, motivo, estatus, dictaminado_por, fecha_solicitud, fecha_dictamen
                FROM public.asistencia_aclaraciones
                WHERE {' AND '.join(conds)}
                ORDER BY fecha_solicitud DESC
            """), params).mappings().all()

            return [
                {
                    **dict(r),
                    "fecha": str(r["fecha"]),
                    "hora_solicitada": str(r["hora_solicitada"])[:5] if r["hora_solicitada"] else "--:--",
                    "fecha_solicitud": str(r["fecha_solicitud"]) if r["fecha_solicitud"] else None,
                    "fecha_dictamen": str(r["fecha_dictamen"]) if r["fecha_dictamen"] else None,
                }
                for r in rows
            ]
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/aclaraciones/{id_aclaracion}/dictaminar", tags=["🕒 Checador Asistencia"])
def dictaminar_aclaracion_checada(id_aclaracion: int, payload: dict):
    """Aprueba o rechaza una aclaración de checada. Si se aprueba, actualiza control_asistencia automáticamente."""
    accion = str(payload.get("accion") or "").upper().strip()
    dictaminador = str(payload.get("dictaminado_por") or "RRHH / ADMIN").strip()
    if accion not in ("APROBAR", "RECHAZAR"):
        raise HTTPException(status_code=400, detail="Acción inválida. Use APROBAR o RECHAZAR.")

    campos_validos = {"hora_entrada", "hora_salida", "hora_entrada_v", "hora_salida_v"}
    ahora = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None) - datetime.timedelta(hours=7)

    try:
        with engine_personal.begin() as conn:
            acl = conn.execute(text("""
                SELECT * FROM public.asistencia_aclaraciones WHERE id_aclaracion = :id
            """), {"id": id_aclaracion}).mappings().first()

            if not acl:
                raise HTTPException(status_code=404, detail="Solicitud de aclaración no encontrada.")

            nuevo_est = "APROBADA" if accion == "APROBAR" else "RECHAZADA"
            conn.execute(text("""
                UPDATE public.asistencia_aclaraciones
                SET estatus = :est, dictaminado_por = :dic, fecha_dictamen = :fec
                WHERE id_aclaracion = :id
            """), {"est": nuevo_est, "dic": dictaminador, "fec": ahora, "id": id_aclaracion})

            if accion == "APROBAR" and acl["campo"] in campos_validos:
                campo_col = acl["campo"]
                nota_acl = f"Aclaración aprobada por {dictaminador} ({acl['motivo']})"
                existe_reg = conn.execute(text("""
                    SELECT id_registro FROM public.control_asistencia
                    WHERE TRIM(id_empleado) = :emp AND fecha = :fec
                """), {"emp": str(acl["id_empleado"]).strip(), "fec": acl["fecha"]}).fetchone()

                if existe_reg:
                    conn.execute(text(f"""
                        UPDATE public.control_asistencia
                        SET {campo_col} = :hora,
                            observaciones = COALESCE(observaciones, '') || ' | ' || :nota
                        WHERE id_registro = :id_reg
                    """), {"hora": acl["hora_solicitada"], "nota": nota_acl, "id_reg": existe_reg[0]})
                else:
                    conn.execute(text(f"""
                        INSERT INTO public.control_asistencia
                            (id_empleado, fecha, {campo_col}, estatus, observaciones)
                        VALUES
                            (:emp, :fec, :hora, 'ASISTENCIA', :nota)
                    """), {"emp": str(acl["id_empleado"]).strip(), "fec": acl["fecha"], "hora": acl["hora_solicitada"], "nota": nota_acl})

        return {"status": "SUCCESS", "mensaje": f"Aclaración {nuevo_est.lower()} correctamente."}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

