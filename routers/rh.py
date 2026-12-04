import datetime

from datetime import date, time

from typing import List, Optional, Dict, Any

from fastapi import APIRouter, HTTPException

from pydantic import BaseModel

from sqlalchemy import text



from core.database import engine_personal

from core.utils import safe_decode_hex



router = APIRouter(prefix="/api/rh", tags=["👥 Recursos Humanos"])



# --- HELPERS ---

def _registrar_historial(conn, id_empleado, tipo_evento, descripcion, tabla, ref_id, usuario, automatico=True):

    query_hist = text("""

        INSERT INTO public.rh_historial 

        (id_empleado, fecha_evento, tipo_evento, descripcion, referencia_tabla, referencia_id, registrado_por, es_automatico)

        VALUES 

        (:id_empleado, CURRENT_TIMESTAMP, :tipo_evento, :descripcion, :tabla, :ref_id, :usuario, :automatico)

    """)

    conn.execute(query_hist, {

        "id_empleado": id_empleado,

        "tipo_evento": tipo_evento,

        "descripcion": descripcion,

        "tabla": tabla,

        "ref_id": ref_id,

        "usuario": usuario,

        "automatico": automatico

    })



def calcular_anios_trabajados(fecha_ing: Optional[date]) -> int:

    if not fecha_ing:

        return 0

    return (date.today() - fecha_ing).days // 365



def calcular_dias_vacaciones_lft(fecha_ing: Optional[date]) -> int:
    anios = calcular_anios_trabajados(fecha_ing)
    if anios == 0:
        return 0
    elif anios == 1:
        return 12
    elif anios == 2:
        return 14
    elif anios == 3:
        return 16
    elif anios == 4:
        return 18
    elif 5 <= anios <= 9:
        return 20
    elif 10 <= anios <= 14:
        return 22
    elif 15 <= anios <= 19:
        return 24
    elif 20 <= anios <= 24:
        return 26
    elif 25 <= anios <= 29:
        return 28
    else:
        return 30


def calcular_dias_laborales_vacaciones(fecha_inicio: date, fecha_fin: date) -> int:
    """
    Calcula los días laborables para vacaciones según la Ley Federal del Trabajo (LFT).
    Excluye domingos por ser día de descanso obligatorio semanal (Art. 69 LFT).
    """
    if not fecha_inicio or not fecha_fin or fecha_fin < fecha_inicio:
        return 1
    dias = 0
    cur = fecha_inicio
    while cur <= fecha_fin:
        if cur.weekday() != 6:  # 6 es Domingo en Python (0 = Lunes)
            dias += 1
        cur += datetime.timedelta(days=1)
    return max(1, dias)





# --- MODELOS PYDANTIC ---

# Empleados
class EmpleadoCreate(BaseModel):
    id_empleado: str
    nombre: str
    depto: Optional[str] = "ADMINISTRACION"
    puesto: Optional[str] = None
    rol: Optional[str] = "ADMIN"
    email: Optional[str] = None
    cel: Optional[str] = None
    fecha_nac: Optional[date] = None
    fecha_ing: Optional[date] = None
    licencia_vence: Optional[date] = None
    password: Optional[str] = None
    rfc: Optional[str] = None
    curp: Optional[str] = None
    nss: Optional[str] = None
    salario_mensual: Optional[float] = None
    tipo_contrato: Optional[str] = "PLANTA"
    escolaridad: Optional[str] = None
    estado_civil: Optional[str] = None
    domicilio: Optional[str] = None
    ciudad: Optional[str] = None
    cp: Optional[str] = None
    contacto_emergencia: Optional[str] = None
    tel_emergencia: Optional[str] = None
    parentesco_emergencia: Optional[str] = None
    estatus_empleado: Optional[str] = "ACTIVO"
    registrado_por: Optional[str] = None

class EmpleadoUpdate(BaseModel):
    nombre: Optional[str] = None
    depto: Optional[str] = None
    email: Optional[str] = None
    cel: Optional[str] = None
    fecha_nac: Optional[date] = None
    fecha_ing: Optional[date] = None
    licencia_vence: Optional[date] = None
    password: Optional[str] = None
    rfc: Optional[str] = None
    curp: Optional[str] = None
    nss: Optional[str] = None
    estado_civil: Optional[str] = None
    domicilio: Optional[str] = None
    ciudad: Optional[str] = None
    cp: Optional[str] = None
    contacto_emergencia: Optional[str] = None
    tel_emergencia: Optional[str] = None
    parentesco_emergencia: Optional[str] = None
    escolaridad: Optional[str] = None
    puesto: Optional[str] = None
    tipo_contrato: Optional[str] = None
    salario_mensual: Optional[float] = None
    foto_url: Optional[str] = None
    estatus_empleado: Optional[str] = None
    fecha_baja: Optional[date] = None
    motivo_baja: Optional[str] = None
    rol: Optional[str] = None
    registrado_por: Optional[str] = None



# Solicitudes

class SolicitudCreate(BaseModel):

    nombre_completo: str

    email: Optional[str] = None

    tel_celular: Optional[str] = None

    fecha_nac: Optional[date] = None

    rfc: Optional[str] = None

    curp: Optional[str] = None

    domicilio: Optional[str] = None

    escolaridad: Optional[str] = None

    carrera_especialidad: Optional[str] = None

    cedula_profesional: Optional[str] = None

    puesto_solicitado: Optional[str] = None

    depto_solicitado: Optional[str] = None

    experiencia_anios: Optional[int] = None

    experiencia_descripcion: Optional[str] = None

    habilidades: Optional[str] = None

    pretension_salarial: Optional[float] = None

    como_se_entero: Optional[str] = None

    referido_por: Optional[str] = None

    disponibilidad_inmediata: Optional[bool] = None

    fecha_disponible: Optional[date] = None

    tiene_auto: Optional[bool] = None

    tiene_licencia: Optional[bool] = None

    cv_url: Optional[str] = None

    creado_por: Optional[str] = None



class SolicitudUpdate(BaseModel):

    estatus: Optional[str] = None

    observaciones_rh: Optional[str] = None

    id_empleado_resultado: Optional[str] = None



# Entrevistas

class EntrevistaCreate(BaseModel):

    id_solicitud: Optional[int] = None

    id_empleado: Optional[str] = None

    tipo_entrevista: str

    fecha_entrevista: date

    hora_inicio: Optional[time] = None

    hora_fin: Optional[time] = None

    entrevistador: Optional[str] = None

    modalidad: Optional[str] = None

    link_videollamada: Optional[str] = None

    resultado: Optional[str] = None

    puntualidad: Optional[float] = None

    presentacion: Optional[float] = None

    conocimientos_tecnicos: Optional[float] = None

    actitud: Optional[float] = None

    comunicacion: Optional[float] = None

    comentarios: Optional[str] = None

    recomendacion: Optional[str] = None

    archivo_prueba_url: Optional[str] = None

    registrado_por: Optional[str] = None



class EntrevistaUpdate(BaseModel):

    resultado: Optional[str] = None

    comentarios: Optional[str] = None

    recomendacion: Optional[str] = None



# Contratos

class ContratoCreate(BaseModel):

    id_empleado: str

    tipo_contrato: str

    fecha_inicio: date

    fecha_fin: Optional[date] = None

    es_indefinido: Optional[bool] = False

    puesto_contratado: Optional[str] = None

    departamento: Optional[str] = None

    salario_mensual: Optional[float] = None

    dias_vacaciones_anuales: Optional[int] = None

    jornada: Optional[str] = None

    horario: Optional[str] = None

    clausulas_especiales: Optional[str] = None

    archivo_contrato_url: Optional[str] = None

    registrado_por: Optional[str] = None



class ContratoUpdate(BaseModel):

    estatus_contrato: Optional[str] = None

    firmado_empleado: Optional[bool] = None

    firmado_empresa: Optional[bool] = None

    fecha_firma: Optional[date] = None

    observaciones: Optional[str] = None



# Vacaciones

class VacacionCreate(BaseModel):

    id_empleado: str

    anio_periodo: int

    dias_tomados: int

    fecha_inicio_goce: date

    fecha_fin_goce: date

    fecha_limite_goce: Optional[date] = None

    tipo: str

    observaciones: Optional[str] = None

    registrado_por: Optional[str] = None



class VacacionUpdate(BaseModel):
    fecha_inicio_goce: Optional[date] = None
    fecha_fin_goce: Optional[date] = None
    dias_tomados: Optional[int] = None
    dias_pendientes: Optional[int] = None
    estatus: Optional[str] = None
    aprobado_por: Optional[str] = None
    fecha_aprobacion: Optional[date] = None
    notificado_admon: Optional[bool] = None
    fecha_notif_admon: Optional[date] = None
    observaciones: Optional[str] = None



# Permisos

class PermisoCreate(BaseModel):

    id_empleado: str

    tipo_permiso: str

    fecha_solicitud: date

    fecha_inicio: date

    fecha_fin: date

    con_goce_de_sueldo: bool

    justificacion: Optional[str] = None

    archivo_justificante: Optional[str] = None

    estatus: Optional[str] = "APROBADO"

    impacta_asistencia: Optional[bool] = True

    registrado_por: Optional[str] = None

    modalidad: Optional[str] = "DIAS"  # 'DIAS' o 'HORAS'

    horas_solicitadas: Optional[float] = None

    hora_inicio: Optional[time] = None

    hora_fin: Optional[time] = None




class DictamenPermisoPayload(BaseModel):
    estatus: str  # 'APROBADO' o 'RECHAZADO'
    con_goce_de_sueldo: bool
    impacta_asistencia: Optional[bool] = True
    observaciones_rh: Optional[str] = ""
    motivo_rechazo: Optional[str] = ""
    dictaminado_por: str

class PermisoUpdate(BaseModel):

    estatus: Optional[str] = None

    aprobado_por: Optional[str] = None

    fecha_aprobacion: Optional[date] = None

    motivo_rechazo: Optional[str] = None

    impacta_asistencia: Optional[bool] = None

    observaciones_rh: Optional[str] = None



# Incapacidades

class IncapacidadCreate(BaseModel):

    id_empleado: str

    tipo: str

    fecha_inicio: date

    fecha_fin: date

    numero_imss: Optional[str] = None

    medico_tratante: Optional[str] = None

    diagnostico: Optional[str] = None

    porcentaje_pago_imss: Optional[float] = None

    archivo_incapacidad_url: Optional[str] = None

    registrado_por: Optional[str] = None



class IncapacidadUpdate(BaseModel):

    estatus: Optional[str] = None

    validado_por_rh: Optional[bool] = None

    fecha_validacion: Optional[date] = None

    observaciones: Optional[str] = None



# Capacitación

class CapacitacionCreate(BaseModel):

    id_empleado: str

    nombre_curso: str

    tipo: str

    institucion: Optional[str] = None

    fecha_inicio: date

    fecha_fin: Optional[date] = None

    horas_duracion: Optional[float] = None

    resultado: Optional[str] = None

    calificacion: Optional[float] = None

    tiene_constancia: Optional[bool] = None

    constancia_url: Optional[str] = None

    costo: Optional[float] = None

    pagado_por_empresa: Optional[bool] = None

    observaciones: Optional[str] = None

    registrado_por: Optional[str] = None



class CapacitacionUpdate(BaseModel):

    resultado: Optional[str] = None

    calificacion: Optional[float] = None

    tiene_constancia: Optional[bool] = None

    constancia_url: Optional[str] = None

    observaciones: Optional[str] = None



# Evaluaciones

class EvaluacionCreate(BaseModel):

    id_empleado: str

    periodo: str

    tipo: str

    evaluador: str

    puesto_evaluador: Optional[str] = None

    puntualidad: float

    calidad_trabajo: float

    trabajo_equipo: float

    responsabilidad: float

    iniciativa: float

    comunicacion: float

    cumplimiento_objetivos: float

    fortalezas: Optional[str] = None

    areas_mejora: Optional[str] = None

    plan_accion: Optional[str] = None

    comentarios_empleado: Optional[str] = None

    archivo_evaluacion_url: Optional[str] = None

    registrado_por: Optional[str] = None



class EvaluacionUpdate(BaseModel):

    firma_empleado: Optional[bool] = None

    archivo_evaluacion_url: Optional[str] = None

    comentarios_empleado: Optional[str] = None



# Documentos

class DocumentoCreate(BaseModel):

    id_empleado: str

    tipo_documento: str

    nombre_archivo: str

    archivo_url: str

    formato: str

    fecha_emision: Optional[date] = None

    fecha_vencimiento: Optional[date] = None

    esta_vigente: Optional[bool] = True

    observaciones: Optional[str] = None

    subido_por: Optional[str] = None



class DocumentoUpdate(BaseModel):

    fecha_vencimiento: Optional[date] = None

    esta_vigente: Optional[bool] = None

    verificado_por_rh: Optional[bool] = None

    observaciones: Optional[str] = None



# --- EMPLEADOS ---

@router.get("/empleados")

def get_empleados(id_empleado: Optional[str] = None):

    params = {}

    filtro_emp = ""

    if id_empleado:

        filtro_emp = "AND id_empleado = :id_empleado"

        params["id_empleado"] = str(id_empleado)



    query = text(f"""

        SELECT id_empleado, nombre, depto, puesto, estatus_empleado, fecha_ing, salario_mensual

        FROM public.empleados

        WHERE estatus_empleado = 'ACTIVO'

        {filtro_emp}

        ORDER BY nombre ASC

    """)

    try:

        with engine_personal.connect() as conn:

            rows = conn.execute(query, params).mappings().fetchall()

            result = []

            for r in rows:

                d = dict(r)

                d["nombre"] = safe_decode_hex(d.get("nombre", ""))

                d["depto"] = safe_decode_hex(d.get("depto", ""))

                if d.get("fecha_ing"):

                    d["fecha_ing"] = str(d["fecha_ing"])

                result.append(d)

            return result

    except Exception as e:

        raise HTTPException(status_code=500, detail=str(e))



@router.get("/empleados/{id_empleado}")

def get_empleado(id_empleado: str):

    query = text("SELECT * FROM public.empleados WHERE id_empleado = :id_empleado")

    try:

        with engine_personal.connect() as conn:

            row = conn.execute(query, {"id_empleado": id_empleado}).mappings().first()

            if not row:

                raise HTTPException(status_code=404, detail="Empleado no encontrado")

            

            d = dict(row)

            d["nombre"] = safe_decode_hex(d.get("nombre", ""))

            d["depto"] = safe_decode_hex(d.get("depto", ""))

            

            # Calcular edad

            if d.get("fecha_nac"):

                d["edad"] = (date.today() - d["fecha_nac"]).days // 365

            else:

                d["edad"] = None

                

            # Calcular años trabajados

            d["anios_trabajados"] = calcular_anios_trabajados(d.get("fecha_ing"))

            

            # Formatear fechas

            for k, v in d.items():

                if isinstance(v, (date, time, datetime.datetime)):

                    d[k] = str(v)

                    

            return d

    except HTTPException:

        raise

    except Exception as e:

        raise HTTPException(status_code=500, detail=str(e))



@router.post("/empleados")
def create_empleado(payload: EmpleadoCreate):
    registrado_por = payload.registrado_por or "RH"
    data = payload.model_dump()
    id_empleado = (data.get("id_empleado") or "").strip()
    nombre = (data.get("nombre") or "").strip()
    if not id_empleado:
        raise HTTPException(status_code=400, detail="El ID del colaborador es obligatorio.")
    if not nombre:
        raise HTTPException(status_code=400, detail="El nombre del colaborador es obligatorio.")

    pwd = (data.get("password") or "vpro2026").strip()
    if not pwd.startswith("$2b$"):
        from core.security import encriptar_password
        pwd = encriptar_password(pwd)
    data["password"] = pwd

    try:
        with engine_personal.begin() as conn:
            chk = conn.execute(text("SELECT id_empleado FROM public.empleados WHERE TRIM(id_empleado) = :id"), {"id": id_empleado}).first()
            if chk:
                raise HTTPException(status_code=400, detail=f"Ya existe un colaborador con el ID {id_empleado}.")

            cols = [
                "id_empleado", "nombre", "depto", "puesto", "rol", "email", "cel",
                "fecha_nac", "fecha_ing", "licencia_vence", "password", "rfc", "curp", "nss",
                "salario_mensual", "tipo_contrato", "escolaridad", "estado_civil",
                "domicilio", "ciudad", "cp", "contacto_emergencia", "tel_emergencia",
                "parentesco_emergencia", "estatus_empleado"
            ]
            insert_params = {c: data.get(c) for c in cols}
            insert_params["id_empleado"] = id_empleado
            insert_params["nombre"] = nombre

            for f in ("fecha_nac", "fecha_ing", "licencia_vence"):
                if insert_params.get(f) == "":
                    insert_params[f] = None

            query = text(f"""
                INSERT INTO public.empleados ({', '.join(cols)})
                VALUES ({', '.join(':' + c for c in cols)})
            """)
            conn.execute(query, insert_params)

            _registrar_historial(conn, id_empleado, "ALTA_EMPLEADO", f"Alta de colaborador: {nombre} (Rol: {data.get('rol', 'ADMIN')})", "empleados", id_empleado, registrado_por)

        return {"status": "ok", "msg": f"Colaborador {nombre} dado de alta exitosamente", "id_empleado": id_empleado}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error al registrar colaborador: {str(e)}")

@router.delete("/empleados/{id_empleado}")
def delete_empleado(id_empleado: str):
    try:
        with engine_personal.begin() as conn:
            conn.execute(text("DELETE FROM public.empleados WHERE TRIM(id_empleado) = :id"), {"id": id_empleado.strip()})
        return {"status": "ok", "msg": f"Colaborador {id_empleado} eliminado correctamente"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error al eliminar colaborador: {str(e)}")

@router.get("/empleados/{id_empleado}/qr")
def get_empleado_qr(id_empleado: str):
    import qrcode
    from io import BytesIO
    import base64
    try:
        with engine_personal.connect() as conn:
            chk = conn.execute(text("SELECT id_empleado FROM public.empleados WHERE TRIM(id_empleado) = :id"), {"id": id_empleado.strip()}).first()
            if not chk:
                raise HTTPException(status_code=404, detail="Colaborador no encontrado")

        qr = qrcode.QRCode(version=1, box_size=10, border=2)
        qr.add_data(id_empleado.strip())
        qr.make(fit=True)
        img = qr.make_image(fill_color="black", back_color="white")
        buffered = BytesIO()
        img.save(buffered, format="PNG")
        img_str = base64.b64encode(buffered.getvalue()).decode()
        return {"status": "SUCCESS", "qr_base64": f"data:image/png;base64,{img_str}"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.put("/empleados/{id_empleado}")
def update_empleado(id_empleado: str, payload: EmpleadoUpdate):
    registrado_por = payload.registrado_por or "SISTEMA"
    raw_data = payload.model_dump()

    update_data = {}
    for k, v in raw_data.items():
        if k == "registrado_por":
            continue
        if v is not None:
            if isinstance(v, str):
                v = v.strip()
                # Si una fecha o string vacío se envía, pasarlo como None a columnas date
                if v == "" and k in ("fecha_nac", "fecha_ing", "fecha_baja", "licencia_vence"):
                    v = None
            if k == "password":
                if not v:
                    continue  # No sobrescribir password si viene vacío
                if not v.startswith("$2b$"):
                    from core.security import encriptar_password
                    v = encriptar_password(v)
            update_data[k] = v

    if not update_data:
        return {"msg": "No hay campos para actualizar"}

    set_clauses = []
    params = {"id_empleado": id_empleado}
    for k, v in update_data.items():
        set_clauses.append(f"{k} = :{k}")
        params[k] = v

    query_str = f"UPDATE public.empleados SET {', '.join(set_clauses)} WHERE id_empleado = :id_empleado"

    try:
        with engine_personal.begin() as conn:
            conn.execute(text(query_str), params)

            # Historial
            desc = f"Actualización de datos: {', '.join(update_data.keys())}"
            _registrar_historial(conn, id_empleado, "ACTUALIZACION_DATOS", desc, "empleados", id_empleado, registrado_por)

            return {"msg": "Empleado actualizado exitosamente"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))



@router.get("/alertas")

def get_alertas(id_empleado: Optional[str] = None):

    try:

        from datetime import timedelta

        with engine_personal.connect() as conn:

            alertas = []

            hoy = date.today()

            manana = hoy + timedelta(days=1)

            

            # Filtro opcional por empleado

            params = {}

            if id_empleado:

                filtro_emp = "AND e.id_empleado = :id_empleado"

                params["id_empleado"] = str(id_empleado)

            else:

                filtro_emp = ""

            

            # 1. Licencia de Chofer por vencer (<= 15 dias) o vencida

            query_doc = text(f"""

                SELECT d.id_documento, d.id_empleado, e.nombre, d.tipo_documento, d.fecha_vencimiento

                FROM public.rh_documentos d

                JOIN public.empleados e ON d.id_empleado = e.id_empleado

                WHERE d.esta_vigente = true

                AND d.tipo_documento ILIKE '%LICENCIA%CHOFER%'

                AND d.fecha_vencimiento IS NOT NULL

                AND e.estatus_empleado = 'ACTIVO'

                {filtro_emp}

            """)

            docs = conn.execute(query_doc, params).mappings().fetchall()

            for d in docs:

                if d["fecha_vencimiento"]:

                    dias_restantes = (d["fecha_vencimiento"] - hoy).days

                    if dias_restantes <= 15:

                        nombre = safe_decode_hex(d.get("nombre", ""))

                        urgencia = "ALTA" if dias_restantes <= 0 else "MEDIA"

                        if dias_restantes < 0:

                            msg = f"🚨 Tu Licencia de Chofer ya venció el {d['fecha_vencimiento']}. Por favor renuévala y entrégala a RH." if id_empleado else f"🚨 La Licencia de Chofer de {nombre} ya venció el {d['fecha_vencimiento']}."

                        elif dias_restantes == 0:

                            msg = f"🚨 Tu Licencia de Chofer vence HOY. Por favor renuévala y entrégala a RH." if id_empleado else f"🚨 La Licencia de Chofer de {nombre} vence HOY."

                        else:

                            msg = f"🚨 Tu Licencia de Chofer está a {dias_restantes} días de vencer. Por favor renuévala y entrégala a RH." if id_empleado else f"🚨 La Licencia de Chofer de {nombre} vence en {dias_restantes} días."

                        

                        alertas.append({

                            "tipo": "DOCUMENTO_POR_VENCER",

                            "empleado": nombre,

                            "id_empleado": d["id_empleado"],

                            "mensaje": msg,

                            "urgencia": urgencia

                        })

            

            # 3. Cumpleaños

            query_nac = text(f"""

                SELECT e.id_empleado, e.nombre, e.fecha_nac 

                FROM public.empleados e

                WHERE e.estatus_empleado = 'ACTIVO'

                AND e.fecha_nac IS NOT NULL

                {filtro_emp}

            """)

            emps = conn.execute(query_nac, params).mappings().fetchall()

            for e in emps:

                if e["fecha_nac"]:

                    nac = e["fecha_nac"]

                    es_hoy = (nac.month == hoy.month and nac.day == hoy.day)

                    es_manana = (nac.month == manana.month and nac.day == manana.day)

                    

                    if es_hoy or es_manana:

                        nombre = safe_decode_hex(e.get("nombre", ""))

                        if es_hoy:

                            msg = f"🎉 ¡Hoy es tu cumpleaños! VPRO te desea un excelente día." if id_empleado else f"🎉 ¡Hoy es el cumpleaños de {nombre}! Deséale un excelente día."

                            urgencia = "ALTA"

                        else:

                            msg = f"🎂 Mañana es tu cumpleaños. ¡Prepárate para celebrar!" if id_empleado else f"🎂 Mañana es el cumpleaños de {nombre}."

                            urgencia = "MEDIA"

                            

                        alertas.append({

                            "tipo": "CUMPLEANOS",

                            "empleado": nombre,

                            "id_empleado": e["id_empleado"],

                            "mensaje": msg,

                            "urgencia": urgencia

                        })

                        

            # 7. Retardos en los últimos 7 días (>= 15 min, Entrada > 09:15), excluye VILLARREAL

            hace_7_dias = hoy - timedelta(days=7)

            query_asis = text(f"""

                SELECT a.id_empleado, e.nombre, a.fecha, a.hora_entrada

                FROM public.control_asistencia a

                JOIN public.empleados e ON a.id_empleado = e.id_empleado

                WHERE a.fecha >= :hace_7_dias

                AND e.estatus_empleado = 'ACTIVO'

                {filtro_emp}

            """)

            params_asis = {"hace_7_dias": hace_7_dias}

            if id_empleado:

                params_asis["id_empleado"] = str(id_empleado)

            asis = conn.execute(query_asis, params_asis).mappings().fetchall()

            

            retardos_por_empleado = {}

            for a in asis:

                nombre_hex = safe_decode_hex(a.get("nombre", ""))

                if "VILLARREAL" in nombre_hex.upper():

                    continue

                    

                if a["hora_entrada"]:

                    hora = a["hora_entrada"]

                    if hora.hour > 9 or (hora.hour == 9 and hora.minute >= 15):

                        emp_id = a["id_empleado"]

                        if emp_id not in retardos_por_empleado:

                            retardos_por_empleado[emp_id] = {"nombre": nombre_hex, "retardos": []}

                        retardos_por_empleado[emp_id]["retardos"].append(f"{a['fecha'].strftime('%d/%m')} ({hora.strftime('%H:%M')})")

                        

            for emp_id, data in retardos_por_empleado.items():

                if len(data["retardos"]) > 0:

                    dias_str = ", ".join(data["retardos"])

                    msg = f"⏱️ Atención: Registraste {len(data['retardos'])} retardo(s) mayores a 15 min en los últimos 7 días: {dias_str}." if id_empleado else f"⏱️ Atención: {data['nombre']} registró {len(data['retardos'])} retardo(s) (>= 15 min) en los últimos 7 días: {dias_str}."

                    alertas.append({

                        "tipo": "RETARDO",

                        "empleado": data["nombre"],

                        "id_empleado": emp_id,

                        "mensaje": msg,

                        "urgencia": "MEDIA"

                    })



            return alertas

    except Exception as e:

        raise HTTPException(status_code=500, detail=str(e))





# --- SOLICITUDES DE EMPLEO ---

@router.get("/solicitudes")

def get_solicitudes(estatus: Optional[str] = None):

    try:

        with engine_personal.connect() as conn:

            if estatus:

                query = text("SELECT * FROM public.rh_solicitudes_empleo WHERE estatus = :estatus ORDER BY fecha_solicitud DESC")

                rows = conn.execute(query, {"estatus": estatus}).mappings().fetchall()

            else:

                query = text("SELECT * FROM public.rh_solicitudes_empleo ORDER BY fecha_solicitud DESC")

                rows = conn.execute(query).mappings().fetchall()

                

            return [{k: str(v) if isinstance(v, (date, time, datetime.datetime)) else v for k, v in r.items()} for r in rows]

    except Exception as e:

        raise HTTPException(status_code=500, detail=str(e))



@router.post("/solicitudes")

def create_solicitud(payload: SolicitudCreate):

    try:

        with engine_personal.begin() as conn:

            # Generar folio SOL-YYYY-NNN

            anio = date.today().year

            query_count = text("SELECT COUNT(*) as c FROM public.rh_solicitudes_empleo WHERE EXTRACT(YEAR FROM fecha_solicitud) = :anio")

            count = conn.execute(query_count, {"anio": anio}).scalar() or 0

            folio = f"SOL-{anio}-{count + 1:03d}"

            

            data = payload.model_dump()

            data["folio"] = folio

            data["fecha_solicitud"] = date.today()

            data["estatus"] = "RECIBIDA"

            

            cols = list(data.keys())

            vals = [f":{c}" for c in cols]

            

            query = text(f"""

                INSERT INTO public.rh_solicitudes_empleo ({', '.join(cols)})

                VALUES ({', '.join(vals)})

                RETURNING id_solicitud

            """)

            

            res = conn.execute(query, data).mappings().first()

            return {"msg": "Solicitud creada", "id_solicitud": res["id_solicitud"], "folio": folio}

    except Exception as e:

        raise HTTPException(status_code=500, detail=str(e))



@router.put("/solicitudes/{id_solicitud}")

def update_solicitud(id_solicitud: int, payload: SolicitudUpdate):

    update_data = {k: v for k, v in payload.model_dump().items() if v is not None}

    if not update_data:

        return {"msg": "No hay campos para actualizar"}

        

    set_clauses = []

    params = {"id_solicitud": id_solicitud}

    for k, v in update_data.items():

        set_clauses.append(f"{k} = :{k}")

        params[k] = v

        

    query_str = f"UPDATE public.rh_solicitudes_empleo SET {', '.join(set_clauses)} WHERE id_solicitud = :id_solicitud"

    

    try:

        with engine_personal.begin() as conn:

            conn.execute(text(query_str), params)

            return {"msg": "Solicitud actualizada"}

    except Exception as e:

        raise HTTPException(status_code=500, detail=str(e))



@router.delete("/solicitudes/{id_solicitud}")

def delete_solicitud(id_solicitud: int):

    try:

        with engine_personal.begin() as conn:

            query = text("SELECT estatus FROM public.rh_solicitudes_empleo WHERE id_solicitud = :id")

            row = conn.execute(query, {"id": id_solicitud}).mappings().first()

            if not row:

                raise HTTPException(status_code=404, detail="Solicitud no encontrada")

            if row["estatus"] != "RECIBIDA":

                raise HTTPException(status_code=400, detail="Solo se pueden eliminar solicitudes en estatus RECIBIDA")

                

            query_del = text("DELETE FROM public.rh_solicitudes_empleo WHERE id_solicitud = :id")

            conn.execute(query_del, {"id": id_solicitud})

            return {"msg": "Solicitud eliminada"}

    except HTTPException:

        raise

    except Exception as e:

        raise HTTPException(status_code=500, detail=str(e))



# --- ENTREVISTAS ---

@router.get("/entrevistas")

def get_entrevistas(id_solicitud: Optional[int] = None, id_empleado: Optional[str] = None):

    try:

        with engine_personal.connect() as conn:

            if id_solicitud:

                query = text("SELECT * FROM public.rh_entrevistas WHERE id_solicitud = :id ORDER BY fecha_entrevista DESC")

                params = {"id": id_solicitud}

            elif id_empleado:

                query = text("SELECT * FROM public.rh_entrevistas WHERE id_empleado = :id ORDER BY fecha_entrevista DESC")

                params = {"id": id_empleado}

            else:

                raise HTTPException(status_code=400, detail="Debe proveer id_solicitud o id_empleado")

                

            rows = conn.execute(query, params).mappings().fetchall()

            return [{k: str(v) if isinstance(v, (date, time, datetime.datetime)) else v for k, v in r.items()} for r in rows]

    except HTTPException:

        raise

    except Exception as e:

        raise HTTPException(status_code=500, detail=str(e))



@router.post("/entrevistas")

def create_entrevista(payload: EntrevistaCreate):

    data = payload.model_dump()

    

    # Calcular promedio

    criterios = [data.get("puntualidad"), data.get("presentacion"), data.get("conocimientos_tecnicos"), data.get("actitud"), data.get("comunicacion")]

    criterios_validos = [c for c in criterios if c is not None]

    if criterios_validos:

        data["calificacion_general"] = sum(criterios_validos) / len(criterios_validos)

    else:

        data["calificacion_general"] = None



    cols = list(data.keys())

    vals = [f":{c}" for c in cols]

    

    try:

        with engine_personal.begin() as conn:

            query = text(f"""

                INSERT INTO public.rh_entrevistas ({', '.join(cols)})

                VALUES ({', '.join(vals)})

                RETURNING id_entrevista

            """)

            res = conn.execute(query, data).mappings().first()

            return {"msg": "Entrevista creada", "id_entrevista": res["id_entrevista"]}

    except Exception as e:

        raise HTTPException(status_code=500, detail=str(e))



@router.put("/entrevistas/{id_entrevista}")

def update_entrevista(id_entrevista: int, payload: EntrevistaUpdate):

    update_data = {k: v for k, v in payload.model_dump().items() if v is not None}

    if not update_data:

        return {"msg": "No hay campos para actualizar"}

        

    set_clauses = []

    params = {"id_entrevista": id_entrevista}

    for k, v in update_data.items():

        set_clauses.append(f"{k} = :{k}")

        params[k] = v

        

    query_str = f"UPDATE public.rh_entrevistas SET {', '.join(set_clauses)} WHERE id_entrevista = :id_entrevista"

    

    try:

        with engine_personal.begin() as conn:

            conn.execute(text(query_str), params)

            return {"msg": "Entrevista actualizada"}

    except Exception as e:

        raise HTTPException(status_code=500, detail=str(e))



# --- CONTRATOS ---

@router.get("/contratos/{id_empleado}")

def get_contratos(id_empleado: str):

    try:

        with engine_personal.connect() as conn:

            query = text("SELECT * FROM public.rh_contratos WHERE id_empleado = :id ORDER BY fecha_inicio DESC")

            rows = conn.execute(query, {"id": id_empleado}).mappings().fetchall()

            return [{k: str(v) if isinstance(v, (date, time, datetime.datetime)) else v for k, v in r.items()} for r in rows]

    except Exception as e:

        raise HTTPException(status_code=500, detail=str(e))



@router.get("/contratos/vigente/{id_empleado}")

def get_contrato_vigente(id_empleado: str):

    try:

        with engine_personal.connect() as conn:

            query = text("SELECT * FROM public.rh_contratos WHERE id_empleado = :id AND estatus_contrato = 'VIGENTE' ORDER BY fecha_inicio DESC LIMIT 1")

            row = conn.execute(query, {"id": id_empleado}).mappings().first()

            if not row:

                return None

            return {k: str(v) if isinstance(v, (date, time, datetime.datetime)) else v for k, v in row.items()}

    except Exception as e:

        raise HTTPException(status_code=500, detail=str(e))



@router.post("/contratos")

def create_contrato(payload: ContratoCreate):

    try:

        with engine_personal.begin() as conn:

            # Folio CTR-YYYY-NNN

            anio = date.today().year

            query_count = text("SELECT COUNT(*) as c FROM public.rh_contratos WHERE EXTRACT(YEAR FROM fecha_registro) = :anio")

            count = conn.execute(query_count, {"anio": anio}).scalar() or 0

            folio = f"CTR-{anio}-{count + 1:03d}"

            

            data = payload.model_dump()

            data["folio_contrato"] = folio

            data["estatus_contrato"] = "VIGENTE"



            # Marcar contratos vigentes anteriores como HISTÓRICO

            conn.execute(text("""

                UPDATE public.rh_contratos 

                SET estatus_contrato = 'HISTÓRICO' 

                WHERE id_empleado = :id AND estatus_contrato = 'VIGENTE'

            """), {"id": data["id_empleado"]})

            

            cols = list(data.keys())

            vals = [f":{c}" for c in cols]

            

            query = text(f"""

                INSERT INTO public.rh_contratos ({', '.join(cols)})

                VALUES ({', '.join(vals)})

                RETURNING id_contrato

            """)

            res = conn.execute(query, data).mappings().first()

            id_contrato = res["id_contrato"]



            # Actualizar datos maestros en public.empleados para mantener sincronía

            conn.execute(text("""

                UPDATE public.empleados 

                SET puesto = COALESCE(:puesto, puesto),

                    depto = COALESCE(:depto, depto),

                    tipo_contrato = COALESCE(:tipo, tipo_contrato),

                    salario_mensual = COALESCE(:salario, salario_mensual)

                WHERE id_empleado = :id

            """), {

                "puesto": data.get("puesto_contratado"),

                "depto": data.get("departamento"),

                "tipo": data.get("tipo_contrato"),

                "salario": data.get("salario_mensual"),

                "id": data["id_empleado"]

            })

            

            # Historial

            _registrar_historial(conn, data["id_empleado"], "NUEVO_CONTRATO", f"Contrato {folio} generado ({data.get('tipo_contrato', '')})", "rh_contratos", str(id_contrato), data.get("registrado_por", "SISTEMA"))

            

            return {"msg": "Contrato creado", "id_contrato": id_contrato, "folio": folio}

    except Exception as e:

        raise HTTPException(status_code=500, detail=str(e))



@router.put("/contratos/{id_contrato}")

def update_contrato(id_contrato: int, payload: ContratoUpdate):

    update_data = {k: v for k, v in payload.model_dump().items() if v is not None}

    if not update_data:

        return {"msg": "No hay campos para actualizar"}

        

    set_clauses = []

    params = {"id_contrato": id_contrato}

    for k, v in update_data.items():

        set_clauses.append(f"{k} = :{k}")

        params[k] = v

        

    query_str = f"UPDATE public.rh_contratos SET {', '.join(set_clauses)} WHERE id_contrato = :id_contrato RETURNING id_empleado"

    

    try:

        with engine_personal.begin() as conn:

            res = conn.execute(text(query_str), params).mappings().first()

            if res:

                _registrar_historial(conn, res["id_empleado"], "ACTUALIZACION_CONTRATO", f"Contrato ID {id_contrato} actualizado", "rh_contratos", str(id_contrato), "SISTEMA")

            return {"msg": "Contrato actualizado"}

    except Exception as e:

        raise HTTPException(status_code=500, detail=str(e))



# --- VACACIONES ---

@router.get("/vacaciones/calendario")

def get_vacaciones_calendario():

    try:

        with engine_personal.connect() as conn:

            query = text("""

                SELECT v.*, e.nombre, e.depto 

                FROM public.rh_vacaciones v

                JOIN public.empleados e ON v.id_empleado = e.id_empleado

                WHERE v.estatus IN ('APROBADO', 'EN_GOCE')

                ORDER BY v.fecha_inicio_goce ASC

            """)

            rows = conn.execute(query).mappings().fetchall()

            result = []

            for r in rows:

                d = dict(r)

                d["nombre"] = safe_decode_hex(d.get("nombre", ""))

                d["depto"] = safe_decode_hex(d.get("depto", ""))

                result.append({k: str(v) if isinstance(v, (date, time, datetime.datetime)) else v for k, v in d.items()})

            return result

    except Exception as e:

        raise HTTPException(status_code=500, detail=str(e))



@router.get("/vacaciones/{id_empleado}")

def get_vacaciones(id_empleado: str):

    try:

        with engine_personal.connect() as conn:

            query_hist = text("SELECT * FROM public.rh_vacaciones WHERE id_empleado = :id ORDER BY anio_periodo DESC")

            rows = conn.execute(query_hist, {"id": id_empleado}).mappings().fetchall()

            historial = [{k: str(v) if isinstance(v, (date, time, datetime.datetime)) else v for k, v in r.items()} for r in rows]

            

            # Calcular resumen

            query_emp = text("SELECT fecha_ing FROM public.empleados WHERE id_empleado = :id")

            emp = conn.execute(query_emp, {"id": id_empleado}).mappings().first()

            

            dias_totales = calcular_dias_vacaciones_lft(emp["fecha_ing"] if emp else None)

            dias_tomados = sum([r["dias_tomados"] for r in rows if r["estatus"] in ("APROBADO", "EN_GOCE", "FINALIZADO")])

            

            resumen = {

                "dias_totales_correspondientes": dias_totales,

                "dias_totales_acumulados": dias_totales,

                "dias_tomados": dias_tomados,

                "dias_pendientes": max(0, dias_totales - dias_tomados)

            }

            

            return {"historial": historial, "resumen": resumen}

    except Exception as e:

        raise HTTPException(status_code=500, detail=str(e))



@router.post("/vacaciones")

def create_vacacion(payload: VacacionCreate):

    try:

        with engine_personal.begin() as conn:

            # Obtener empleado para calcular dias

            query_emp = text("SELECT fecha_ing FROM public.empleados WHERE id_empleado = :id")

            emp = conn.execute(query_emp, {"id": payload.id_empleado}).mappings().first()

            if not emp:

                raise HTTPException(status_code=404, detail="Empleado no encontrado")

                

            dias_corresp = calcular_dias_vacaciones_lft(emp["fecha_ing"])
            dias_laborales_tomar = calcular_dias_laborales_vacaciones(payload.fecha_inicio_goce, payload.fecha_fin_goce)

            # Sumar días previamente tomados
            query_hist = text("SELECT dias_tomados FROM public.rh_vacaciones WHERE id_empleado = :id AND estatus IN ('APROBADO', 'EN_GOCE', 'FINALIZADO')")
            rows_prev = conn.execute(query_hist, {"id": payload.id_empleado}).mappings().fetchall()
            dias_previos = sum([r["dias_tomados"] for r in rows_prev])

            dias_a_registrar = dias_laborales_tomar if (payload.dias_tomados <= 0 or payload.dias_tomados > dias_laborales_tomar) else payload.dias_tomados
            dias_totales_tomados = dias_previos + dias_a_registrar
            dias_pendientes = max(0, dias_corresp - dias_totales_tomados)

            data = payload.model_dump()
            data["dias_tomados"] = dias_a_registrar
            data["dias_correspondientes"] = dias_corresp
            data["dias_pendientes"] = dias_pendientes
            data["estatus"] = "APROBADO"

            

            cols = list(data.keys())

            vals = [f":{c}" for c in cols]

            

            query = text(f"""

                INSERT INTO public.rh_vacaciones ({', '.join(cols)})

                VALUES ({', '.join(vals)})

                RETURNING id_vacacion

            """)

            res = conn.execute(query, data).mappings().first()

            id_vacacion = res["id_vacacion"]

            

            # Sincronizar con control_asistencia para justificar automáticamente ante reloj checador y Kiosco

            try:

                f_cur = data["fecha_inicio_goce"]

                while f_cur <= data["fecha_fin_goce"]:

                    conn.execute(text("""

                        INSERT INTO public.control_asistencia (id_empleado, fecha, estatus, observaciones)

                        VALUES (:emp, :f, 'VACACIONES', :obs)

                        ON CONFLICT DO NOTHING

                    """), {

                        "emp": data["id_empleado"],

                        "f": f_cur,

                        "obs": f"🌴 Vacaciones LFT ({data.get('tipo', 'Gozadas')})"

                    })

                    f_cur += datetime.timedelta(days=1)

            except Exception as e_asist:

                print(f"[WARN] Error al sincronizar asistencia vacaciones: {e_asist}")



            _registrar_historial(conn, data["id_empleado"], "SOLICITUD_VACACIONES", f"Periodo {data['fecha_inicio_goce']} a {data['fecha_fin_goce']}", "rh_vacaciones", str(id_vacacion), data.get("registrado_por", "SISTEMA"))

            

            return {"msg": "Vacaciones registradas", "id_vacacion": id_vacacion}

    except HTTPException:

        raise

    except Exception as e:

        raise HTTPException(status_code=500, detail=str(e))



@router.put("/vacaciones/{id_vacacion}")

def update_vacacion(id_vacacion: int, payload: VacacionUpdate):

    update_data = {k: v for k, v in payload.model_dump().items() if v is not None}

    if not update_data:

        return {"msg": "No hay campos para actualizar"}

        

    set_clauses = []

    params = {"id_vacacion": id_vacacion}

    for k, v in update_data.items():

        set_clauses.append(f"{k} = :{k}")

        params[k] = v

        

    query_str = f"UPDATE public.rh_vacaciones SET {', '.join(set_clauses)} WHERE id_vacacion = :id_vacacion RETURNING id_empleado"

    

    try:

        with engine_personal.begin() as conn:

            res = conn.execute(text(query_str), params).mappings().first()

            if res:

                _registrar_historial(conn, res["id_empleado"], "ACTUALIZACION_VACACIONES", f"Estatus/datos vacación ID {id_vacacion} actualizados", "rh_vacaciones", str(id_vacacion), update_data.get("aprobado_por", "SISTEMA"))

            return {"msg": "Vacaciones actualizadas"}

    except Exception as e:

        raise HTTPException(status_code=500, detail=str(e))



# --- PERMISOS ---


@router.get("/permisos/pendientes")
def get_permisos_pendientes():
    """Retorna la lista de permisos en estatus PENDIENTE junto con datos del empleado para el Centro de Notificaciones."""
    try:
        with engine_personal.connect() as conn:
            query = text("""
                SELECT 
                    p.id_permiso,
                    p.id_empleado,
                    p.folio_permiso,
                    p.tipo_permiso,
                    to_char(p.fecha_solicitud, 'YYYY-MM-DD') AS fecha_solicitud,
                    to_char(p.fecha_inicio, 'YYYY-MM-DD') AS fecha_inicio,
                    to_char(p.fecha_fin, 'YYYY-MM-DD') AS fecha_fin,
                    p.dias_solicitados,
                    p.modalidad,
                    p.horas_solicitadas,
                    to_char(p.hora_inicio, 'HH24:MI') AS hora_inicio,
                    to_char(p.hora_fin, 'HH24:MI') AS hora_fin,
                    p.con_goce_de_sueldo,
                    p.justificacion,
                    p.archivo_justificante,
                    p.estatus,
                    e.nombre AS empleado_nombre,
                    e.puesto AS empleado_puesto,
                    e.depto AS empleado_depto,
                    e.foto_url AS empleado_foto,
                    e.cel AS empleado_cel
                FROM public.rh_permisos p
                LEFT JOIN public.empleados e ON e.id_empleado = p.id_empleado
                WHERE p.estatus = 'PENDIENTE'
                ORDER BY p.fecha_solicitud DESC, p.id_permiso DESC
            """)
            rows = conn.execute(query).mappings().fetchall()
            return [dict(r) for r in rows]
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/permisos/{id_permiso}/dictaminar")
def dictaminar_permiso(id_permiso: int, payload: DictamenPermisoPayload):
    """Dictamina oficialmente una solicitud de permiso laboral (Aprobar / Rechazar) con goce o sin goce de sueldo."""
    try:
        with engine_personal.begin() as conn:
            p = conn.execute(text("SELECT * FROM public.rh_permisos WHERE id_permiso = :id"), {"id": id_permiso}).mappings().first()
            if not p:
                raise HTTPException(status_code=404, detail="Permiso no encontrado")

            nuevo_estatus = payload.estatus.upper().strip()
            if nuevo_estatus not in ("APROBADO", "RECHAZADO"):
                raise HTTPException(status_code=400, detail="Estatus debe ser APROBADO o RECHAZADO")

            es_vacaciones = (p.get("tipo_permiso") or "").upper() == "VACACIONES"
            con_goce_final = True if es_vacaciones else payload.con_goce_de_sueldo
            dias_solicitados_final = p.get("dias_solicitados")
            if es_vacaciones and p.get("fecha_inicio") and p.get("fecha_fin"):
                dias_solicitados_final = calcular_dias_laborales_vacaciones(p["fecha_inicio"], p["fecha_fin"])

            conn.execute(text("""
                UPDATE public.rh_permisos
                SET 
                    estatus = :estatus,
                    con_goce_de_sueldo = :con_goce,
                    dias_solicitados = :dias_sol,
                    impacta_asistencia = :impacta,
                    observaciones_rh = :obs,
                    motivo_rechazo = :motivo_rec,
                    aprobado_por = :aprobador,
                    fecha_aprobacion = CURRENT_DATE
                WHERE id_permiso = :id
            """), {
                "id": id_permiso,
                "estatus": nuevo_estatus,
                "con_goce": con_goce_final,
                "dias_sol": dias_solicitados_final,
                "impacta": payload.impacta_asistencia if payload.impacta_asistencia is not None else True,
                "obs": payload.observaciones_rh or "",
                "motivo_rec": payload.motivo_rechazo if nuevo_estatus == "RECHAZADO" else None,
                "aprobador": payload.dictaminado_por
            })

            # Si se aprueban vacaciones, sincronizar formalmente en public.rh_vacaciones descontando días laborales (sin domingos)
            if nuevo_estatus == "APROBADO" and es_vacaciones:
                try:
                    q_emp = text("SELECT fecha_ing FROM public.empleados WHERE id_empleado = :id")
                    r_emp = conn.execute(q_emp, {"id": p["id_empleado"]}).mappings().first()
                    d_corresp = calcular_dias_vacaciones_lft(r_emp["fecha_ing"]) if r_emp else 12
                    
                    q_prev = text("SELECT dias_tomados FROM public.rh_vacaciones WHERE id_empleado = :id AND estatus IN ('APROBADO', 'EN_GOCE', 'FINALIZADO')")
                    d_previos = sum([r["dias_tomados"] for r in conn.execute(q_prev, {"id": p["id_empleado"]}).mappings().fetchall()])
                    d_pend = max(0, d_corresp - (d_previos + dias_solicitados_final))
                    
                    conn.execute(text("""
                        INSERT INTO public.rh_vacaciones (
                            id_empleado, anio_periodo, dias_correspondientes, dias_tomados, dias_pendientes,
                            fecha_inicio_goce, fecha_fin_goce, tipo, estatus, aprobado_por, fecha_aprobacion, observaciones, registrado_por
                        ) VALUES (
                            :id, :anio, :corresp, :tomados, :pend,
                            :f_ini, :f_fin, 'DÍAS SUELTOS / FRACCIONADOS', 'APROBADO', :aprobador, CURRENT_DATE, :obs, :reg_por
                        )
                    """), {
                        "id": p["id_empleado"],
                        "anio": p["fecha_inicio"].year,
                        "corresp": d_corresp,
                        "tomados": dias_solicitados_final,
                        "pend": d_pend,
                        "f_ini": p["fecha_inicio"],
                        "f_fin": p["fecha_fin"],
                        "aprobador": payload.dictaminado_por,
                        "obs": f"Vacaciones autorizadas vía Folio {p['folio_permiso']} ({dias_solicitados_final} días laborales, domingos de descanso excluidos)",
                        "reg_por": payload.dictaminado_por
                    })
                except Exception as e_sync_vac:
                    print(f"[WARN] Error al sincronizar vacaciones en dictamen: {e_sync_vac}")

            # Si se aprueba e impacta asistencia, justificar en control_asistencia
            modalidad = (p.get("modalidad") or "DIAS").upper()
            if nuevo_estatus == "APROBADO" and payload.impacta_asistencia != False:
                f_cur = p["fecha_inicio"]
                while f_cur <= p["fecha_fin"]:
                    try:
                        if modalidad == "HORAS":
                            h_ini_str = str(p.get("hora_inicio"))[:5] if p.get("hora_inicio") else ""
                            h_fin_str = str(p.get("hora_fin"))[:5] if p.get("hora_fin") else ""
                            horas_txt = f"{p.get('horas_solicitadas') or 0}h"
                            if h_ini_str and h_fin_str:
                                horas_txt += f" ({h_ini_str} a {h_fin_str})"
                            obs_txt = f"⏱️ Permiso {horas_txt} ({p.get('tipo_permiso', 'Permiso')}: {'Con Goce' if payload.con_goce_de_sueldo else 'Sin Goce'}) - Dictaminó: {payload.dictaminado_por}"
                            
                            reg_existente = conn.execute(text("SELECT id_registro, estatus, observaciones FROM public.control_asistencia WHERE TRIM(id_empleado) = :emp AND fecha = :f"), {"emp": str(p["id_empleado"]).strip(), "f": f_cur}).mappings().first()
                            if reg_existente:
                                nuevas_obs = f"{reg_existente['observaciones'] or ''} | {obs_txt}".strip(" |")
                                nuevo_est_asist = "ASISTENCIA" if reg_existente["estatus"] == "RETARDO" else reg_existente["estatus"]
                                conn.execute(text("UPDATE public.control_asistencia SET estatus = :est, observaciones = :obs WHERE id_registro = :id"), {"est": nuevo_est_asist, "obs": nuevas_obs, "id": reg_existente["id_registro"]})
                            else:
                                conn.execute(text("""
                                    INSERT INTO public.control_asistencia (id_empleado, fecha, estatus, observaciones)
                                    VALUES (:emp, :f, 'PERMISO_HORAS', :obs)
                                    ON CONFLICT (id_empleado, fecha) 
                                    DO UPDATE SET observaciones = EXCLUDED.observaciones
                                """), {"emp": p["id_empleado"], "f": f_cur, "obs": obs_txt})
                        else:
                            if es_vacaciones:
                                if f_cur.weekday() == 6:
                                    est_asist = "DESCANSO"
                                    obs_asist = f"🗓️ Descanso Semanal Obligatorio (LFT Art. 69) | Período Vacacional"
                                else:
                                    est_asist = "VACACIONES"
                                    obs_asist = f"🌴 Vacaciones (LFT): Con Goce - Dictaminó: {payload.dictaminado_por}"
                            else:
                                est_asist = "PERMISO"
                                obs_asist = f"📋 Permiso RH ({p['tipo_permiso']}: {'Con Goce' if con_goce_final else 'Sin Goce'}) - Dictaminó: {payload.dictaminado_por}"

                            conn.execute(text("""
                                INSERT INTO public.control_asistencia (id_empleado, fecha, estatus, observaciones)
                                VALUES (:emp, :f, :est, :obs)
                                ON CONFLICT (id_empleado, fecha) 
                                DO UPDATE SET estatus = EXCLUDED.estatus, observaciones = EXCLUDED.observaciones
                            """), {
                                "emp": p["id_empleado"],
                                "f": f_cur,
                                "est": est_asist,
                                "obs": obs_asist
                            })
                    except Exception as e_asist:
                        print(f"[WARN] Error al sincronizar asistencia permiso: {e_asist}")
                    f_cur += datetime.timedelta(days=1)

            # Inyectar notificación de resolución en el Chat Administrativo
            tipo_goce_txt = "Con goce de sueldo" if con_goce_final else "Sin goce de sueldo"
            if modalidad == "HORAS":
                h_ini_txt = str(p.get("hora_inicio"))[:5] if p.get("hora_inicio") else ""
                h_fin_txt = str(p.get("hora_fin"))[:5] if p.get("hora_fin") else ""
                rango_txt = f" de {h_ini_txt} a {h_fin_txt}" if (h_ini_txt and h_fin_txt) else ""
                periodo_res = f"El {p['fecha_inicio']} ({p.get('horas_solicitadas') or 0} hr(s){rango_txt})"
            else:
                periodo_res = f"Del {p['fecha_inicio']} al {p['fecha_fin']} ({dias_solicitados_final} día(s) laborables)"

            if nuevo_estatus == "APROBADO":
                mensaje_resolucion = (
                    f"✅ *SOLICITUD DE PERMISO APROBADA*\n"
                    f"• *Folio:* {p['folio_permiso']}\n"
                    f"• *Modalidad:* {'⏱️ Por Horas (Parcial)' if modalidad == 'HORAS' else '📅 Día(s) Completo(s)'} ({tipo_goce_txt})\n"
                    f"• *Periodo / Horario:* {periodo_res}\n"
                    f"• *Autorizado por:* {payload.dictaminado_por}\n"
                    f"• *Observaciones:* {payload.observaciones_rh or 'Sin observaciones adicionales'}\n"
                    f"• *Asistencia:* Sincronizada y justificada en el Reloj Checador."
                )
            else:
                mensaje_resolucion = (
                    f"❌ *SOLICITUD DE PERMISO NO AUTORIZADA*\n"
                    f"• *Folio:* {p['folio_permiso']}\n"
                    f"• *Periodo / Horario:* {periodo_res}\n"
                    f"• *Revisado por:* {payload.dictaminado_por}\n"
                    f"• *Motivo de rechazo:* {payload.motivo_rechazo or 'Sin motivo especificado'}\n"
                    f"• *Observaciones RH:* {payload.observaciones_rh or 'N/A'}"
                )

            try:
                import json
                meta_res = json.dumps({
                    "id_permiso": id_permiso,
                    "folio": p['folio_permiso'],
                    "estatus": nuevo_estatus,
                    "con_goce": payload.con_goce_de_sueldo,
                    "dictaminado_por": payload.dictaminado_por
                })
                conn.execute(text("""
                    INSERT INTO public.chat_admin_mensajes (
                        id_empleado, autor_id, autor_nombre, autor_rol,
                        mensaje, tipo_mensaje, archivo_url, metadata_extra,
                        leido_por_admin, leido_por_empleado
                    ) VALUES (
                        :id_emp, 'ADMIN', :aut_nom, 'ADMIN',
                        :msj, 'RESOLUCION_PERMISO', NULL, CAST(:meta AS jsonb),
                        TRUE, FALSE
                    )
                """), {
                    "id_emp": str(p["id_empleado"]),
                    "aut_nom": payload.dictaminado_por,
                    "msj": mensaje_resolucion,
                    "meta": meta_res
                })
            except Exception as e_chat_res:
                print(f"[WARN] Error al inyectar resolución en chat: {e_chat_res}")

            _registrar_historial(
                conn, 
                p["id_empleado"], 
                f"PERMISO_{nuevo_estatus}", 
                f"Permiso {p['folio_permiso']} dictaminado como {nuevo_estatus} ({tipo_goce_txt})", 
                "rh_permisos", 
                str(id_permiso), 
                payload.dictaminado_por
            )

            return {
                "msg": f"Permiso {nuevo_estatus.lower()} exitosamente", 
                "estatus": nuevo_estatus,
                "folio": p["folio_permiso"]
            }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/permisos")

def get_permisos(id_empleado: Optional[str] = None, estatus: Optional[str] = None):

    try:

        with engine_personal.connect() as conn:

            conds = []

            params = {}

            if id_empleado:

                conds.append("id_empleado = :id_empleado")

                params["id_empleado"] = id_empleado

            if estatus:

                conds.append("estatus = :estatus")

                params["estatus"] = estatus

                

            where = f"WHERE {' AND '.join(conds)}" if conds else ""

            query = text(f"SELECT * FROM public.rh_permisos {where} ORDER BY fecha_solicitud DESC")

            

            rows = conn.execute(query, params).mappings().fetchall()

            return [{k: str(v) if isinstance(v, (date, time, datetime.datetime)) else v for k, v in r.items()} for r in rows]

    except Exception as e:

        raise HTTPException(status_code=500, detail=str(e))



@router.post("/permisos")

def create_permiso(payload: PermisoCreate):

    try:

        with engine_personal.begin() as conn:

            # Folio PER-YYYY-NNN

            anio = date.today().year
            query_max = text("""
                SELECT COALESCE(MAX(CAST(NULLIF(SPLIT_PART(folio_permiso, '-', 3), '') AS INTEGER)), 0)
                FROM public.rh_permisos
                WHERE folio_permiso LIKE :prefijo
            """)
            max_num = conn.execute(query_max, {"prefijo": f"PER-{anio}-%"}).scalar() or 0
            folio = f"PER-{anio}-{max_num + 1:03d}"

            

            data = payload.model_dump()

            data["folio_permiso"] = folio

            modalidad = (data.get("modalidad") or "DIAS").upper()
            data["modalidad"] = modalidad
            es_vacaciones = (data.get("tipo_permiso") or "").upper() == "VACACIONES"
            if es_vacaciones:
                # Vacaciones son por ley 100% con goce de sueldo
                data["con_goce_de_sueldo"] = True

            if modalidad == "HORAS":
                data["dias_solicitados"] = 0
                data["fecha_fin"] = data["fecha_inicio"]
            else:
                if es_vacaciones:
                    data["dias_solicitados"] = calcular_dias_laborales_vacaciones(data["fecha_inicio"], data["fecha_fin"])
                else:
                    data["dias_solicitados"] = max(1, (data["fecha_fin"] - data["fecha_inicio"]).days + 1)
                data["horas_solicitadas"] = None
                data["hora_inicio"] = None
                data["hora_fin"] = None

            estatus_inicial = data.get("estatus") or "APROBADO"

            data["estatus"] = estatus_inicial

            

            cols = list(data.keys())

            vals = [f":{c}" for c in cols]

            

            query = text(f"""

                INSERT INTO public.rh_permisos ({', '.join(cols)})

                VALUES ({', '.join(vals)})

                RETURNING id_permiso

            """)

            res = conn.execute(query, data).mappings().first()

            id_permiso = res["id_permiso"]

            

            # Si el permiso se registra aprobado y con impacto en asistencia, registrar en control_asistencia

            if estatus_inicial == "APROBADO" and data.get("impacta_asistencia") != False:

                f_cur = data["fecha_inicio"]

                while f_cur <= data["fecha_fin"]:

                    try:

                        conn.execute(text("""

                            INSERT INTO public.control_asistencia (id_empleado, fecha, estatus, observaciones)

                            VALUES (:emp, :f, 'PERMISO', :obs)

                            ON CONFLICT DO NOTHING

                        """), {

                            "emp": data["id_empleado"],

                            "f": f_cur,

                            "obs": f"⏱️ Permiso RH ({data.get('tipo_permiso', 'Permiso')}: {data.get('justificacion') or 'Autorizado'})"

                        })

                    except Exception as e_asist:

                        print(f"[WARN] Error al sincronizar asistencia permiso: {e_asist}")

                    f_cur += datetime.timedelta(days=1)



            
            # Inyectar tarjeta interactiva en el Chat Administrativo
            try:
                import json
                nom_emp = data.get("registrado_por") or "Colaborador"
                try:
                    n_row = conn.execute(text("SELECT nombre FROM public.empleados WHERE id_empleado = :e"), {"e": str(data["id_empleado"])}).scalar()
                    if n_row:
                        nom_emp = n_row
                except Exception:
                    pass

                if modalidad == "HORAS":
                    h_ini = str(data.get("hora_inicio"))[:5] if data.get("hora_inicio") else ""
                    h_fin = str(data.get("hora_fin"))[:5] if data.get("hora_fin") else ""
                    rango_txt = f" de {h_ini} a {h_fin}" if (h_ini and h_fin) else ""
                    periodo_card = f"El {data.get('fecha_inicio')} ({data.get('horas_solicitadas') or 0} hr(s){rango_txt})"
                    mod_card = "⏱️ Por Horas (Llegada tarde / Salida anticipada / Parcial)"
                else:
                    periodo_card = f"Del {data.get('fecha_inicio')} al {data.get('fecha_fin')} ({data.get('dias_solicitados')} día(s))"
                    mod_card = "📅 Día(s) Completo(s)"

                card_mensaje = (
                    f"📋 *NUEVA SOLICITUD DE PERMISO LABORAL*\n"
                    f"• *Folio:* {folio}\n"
                    f"• *Colaborador:* {nom_emp} (ID: {data['id_empleado']})\n"
                    f"• *Modalidad:* {mod_card}\n"
                    f"• *Tipo:* {data.get('tipo_permiso', 'Permiso')}\n"
                    f"• *Periodo / Horario:* {periodo_card}\n"
                    f"• *Goce de Sueldo:* {'Con Goce' if data.get('con_goce_de_sueldo') else 'Sin Goce'}\n"
                    f"• *Motivo:* {data.get('justificacion') or 'Sin justificación'}\n"
                    f"• *Estatus:* ⏳ PENDIENTE DE REVISIÓN EN RH"
                )
                meta_json = json.dumps({
                    "id_permiso": id_permiso,
                    "folio": folio,
                    "id_empleado": str(data["id_empleado"]),
                    "modalidad": modalidad,
                    "horas": data.get("horas_solicitadas"),
                    "hora_inicio": str(data.get("hora_inicio")) if data.get("hora_inicio") else None,
                    "hora_fin": str(data.get("hora_fin")) if data.get("hora_fin") else None,
                    "tipo_permiso": data.get("tipo_permiso"),
                    "fecha_inicio": str(data.get("fecha_inicio")),
                    "fecha_fin": str(data.get("fecha_fin")),
                    "dias": data.get("dias_solicitados"),
                    "con_goce": data.get("con_goce_de_sueldo"),
                    "estatus": estatus_inicial
                })
                with conn.begin_nested():
                    conn.execute(text("""
                        INSERT INTO public.chat_admin_mensajes (
                            id_empleado, autor_id, autor_nombre, autor_rol,
                            mensaje, tipo_mensaje, archivo_url, metadata_extra,
                            leido_por_admin, leido_por_empleado
                        ) VALUES (
                            :id_emp, :aut_id, :aut_nom, 'SISTEMA',
                            :msj, 'SOLICITUD_PERMISO', :arch, CAST(:meta AS jsonb),
                            FALSE, TRUE
                        )
                    """), {
                        "id_emp": str(data["id_empleado"]),
                        "aut_id": str(data["id_empleado"]),
                        "aut_nom": nom_emp,
                        "msj": card_mensaje,
                        "arch": data.get("archivo_justificante"),
                        "meta": meta_json
                    })
            except Exception as e_chat_inj:
                print(f"[WARN] Error al inyectar solicitud en chat: {e_chat_inj}")

            _registrar_historial(conn, data["id_empleado"], "NUEVO_PERMISO", f"Permiso {folio} de {data['dias_solicitados']} días ({estatus_inicial})", "rh_permisos", str(id_permiso), data.get("registrado_por", "SISTEMA"))

            

            return {"msg": "Permiso creado", "id_permiso": id_permiso, "folio": folio}

    except Exception as e:

        raise HTTPException(status_code=500, detail=str(e))



@router.put("/permisos/{id_permiso}")

def update_permiso(id_permiso: int, payload: PermisoUpdate):

    update_data = {k: v for k, v in payload.model_dump().items() if v is not None}

    if not update_data:

        return {"msg": "No hay campos para actualizar"}

        

    set_clauses = []

    params = {"id_permiso": id_permiso}

    for k, v in update_data.items():

        set_clauses.append(f"{k} = :{k}")

        params[k] = v

        

    query_str = f"UPDATE public.rh_permisos SET {', '.join(set_clauses)} WHERE id_permiso = :id_permiso RETURNING *"

    

    try:

        with engine_personal.begin() as conn:

            row = conn.execute(text(query_str), params).mappings().first()

            if row:

                _registrar_historial(conn, row["id_empleado"], "ACTUALIZACION_PERMISO", f"Estatus permiso ID {id_permiso} actualizado a {row['estatus']}", "rh_permisos", str(id_permiso), update_data.get("aprobado_por", "SISTEMA"))

                

                # Inserción en control_asistencia si impacta y está aprobado

                if row.get("estatus") == "APROBADO" and row.get("impacta_asistencia") == True:

                    f_cur = row["fecha_inicio"]

                    while f_cur <= row["fecha_fin"]:

                        try:

                            conn.execute(text("""

                                INSERT INTO public.control_asistencia (id_empleado, fecha, estatus, observaciones)

                                VALUES (:emp, :fecha, 'PERMISO', :obs)

                                ON CONFLICT DO NOTHING

                            """), {

                                "emp": row["id_empleado"],

                                "fecha": f_cur,

                                "obs": f"⏱️ Permiso RH: {row.get('justificacion') or 'Autorizado'}"

                            })

                        except Exception as e:

                            print(f"[WARN] Error al sincronizar permiso: {e}")

                        f_cur += datetime.timedelta(days=1)

                        

            return {"msg": "Permiso actualizado"}

    except Exception as e:

        raise HTTPException(status_code=500, detail=str(e))



@router.delete("/permisos/{id_permiso}")
def delete_permiso(id_permiso: int):
    """Elimina una solicitud de permiso laboral y sus tarjetas vinculadas en el chat administrativo."""
    try:
        with engine_personal.begin() as conn:
            permiso = conn.execute(
                text("SELECT * FROM public.rh_permisos WHERE id_permiso = :id"),
                {"id": id_permiso}
            ).mappings().first()
            
            if not permiso:
                raise HTTPException(status_code=404, detail="Permiso no encontrado")

            folio = permiso.get("folio_permiso") or ""

            # 1. Eliminar tarjetas y mensajes vinculados al permiso en chat_admin_mensajes
            conn.execute(text("""
                DELETE FROM public.chat_admin_mensajes
                WHERE (metadata_extra->>'id_permiso')::text = :id_str
                   OR (metadata_extra->>'folio' = :folio AND :folio <> '')
                   OR mensaje LIKE :folio_pattern
            """), {"id_str": str(id_permiso), "folio": folio, "folio_pattern": f"%{folio}%" if folio else "NO_MATCH"})

            # 2. Eliminar mensajes en chat_soporte_mensajes si los hubiere
            if folio:
                conn.execute(text("""
                    DELETE FROM public.chat_soporte_mensajes
                    WHERE mensaje LIKE :folio_pattern
                """), {"folio_pattern": f"%{folio}%"})

            # 3. Eliminar de rh_historial
            conn.execute(text("""
                DELETE FROM public.rh_historial
                WHERE (referencia_tabla = 'rh_permisos' AND (referencia_id = :id OR referencia_id::text = :id_str))
                   OR descripcion LIKE :folio_pattern
            """), {"id": id_permiso, "id_str": str(id_permiso), "folio_pattern": f"%{folio}%" if folio else "NO_MATCH"})

            # 4. Eliminar el registro en rh_permisos
            conn.execute(text("DELETE FROM public.rh_permisos WHERE id_permiso = :id"), {"id": id_permiso})

            return {"msg": f"Permiso {folio} eliminado correctamente", "id_permiso": id_permiso}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))



# --- INCAPACIDADES ---

@router.get("/incapacidades/{id_empleado}")

def get_incapacidades(id_empleado: str):

    try:

        with engine_personal.connect() as conn:

            query = text("SELECT * FROM public.rh_incapacidades WHERE id_empleado = :id ORDER BY fecha_inicio DESC")

            rows = conn.execute(query, {"id": id_empleado}).mappings().fetchall()

            return [{k: str(v) if isinstance(v, (date, time, datetime.datetime)) else v for k, v in r.items()} for r in rows]

    except Exception as e:

        raise HTTPException(status_code=500, detail=str(e))



@router.post("/incapacidades")

def create_incapacidad(payload: IncapacidadCreate):

    try:

        with engine_personal.begin() as conn:

            # Folio INC-YYYY-NNN

            anio = date.today().year

            query_count = text("SELECT COUNT(*) as c FROM public.rh_incapacidades WHERE EXTRACT(YEAR FROM fecha_registro) = :anio")

            count = conn.execute(query_count, {"anio": anio}).scalar() or 0

            folio = f"INC-{anio}-{count + 1:03d}"

            

            data = payload.model_dump()

            data["folio_incapacidad"] = folio

            data["dias_incapacidad"] = max(1, (data["fecha_fin"] - data["fecha_inicio"]).days + 1)

            data["estatus"] = "ACTIVA"

            

            cols = list(data.keys())

            vals = [f":{c}" for c in cols]

            

            query = text(f"""

                INSERT INTO public.rh_incapacidades ({', '.join(cols)})

                VALUES ({', '.join(vals)})

                RETURNING id_incapacidad

            """)

            res = conn.execute(query, data).mappings().first()

            id_incapacidad = res["id_incapacidad"]



            # Sincronizar automáticamente con control_asistencia

            f_cur = data["fecha_inicio"]

            while f_cur <= data["fecha_fin"]:

                try:

                    conn.execute(text("""

                        INSERT INTO public.control_asistencia (id_empleado, fecha, estatus, observaciones)

                        VALUES (:emp, :fecha, 'INCAPACIDAD', :obs)

                        ON CONFLICT DO NOTHING

                    """), {

                        "emp": data["id_empleado"],

                        "fecha": f_cur,

                        "obs": f"🏥 Incapacidad IMSS {folio}: {data.get('diagnostico') or 'Médica'}"

                    })

                except Exception as e_asist:

                    print(f"[WARN] Error al sincronizar asistencia incapacidad: {e_asist}")

                f_cur += datetime.timedelta(days=1)

            

            _registrar_historial(conn, data["id_empleado"], "NUEVA_INCAPACIDAD", f"Incapacidad {folio}", "rh_incapacidades", str(id_incapacidad), data.get("registrado_por", "SISTEMA"))

            

            return {"msg": "Incapacidad registrada", "id_incapacidad": id_incapacidad, "folio": folio}

    except Exception as e:

        raise HTTPException(status_code=500, detail=str(e))



@router.put("/incapacidades/{id_incapacidad}")

def update_incapacidad(id_incapacidad: int, payload: IncapacidadUpdate):

    update_data = {k: v for k, v in payload.model_dump().items() if v is not None}

    if not update_data:

        return {"msg": "No hay campos para actualizar"}

        

    set_clauses = []

    params = {"id_incapacidad": id_incapacidad}

    for k, v in update_data.items():

        set_clauses.append(f"{k} = :{k}")

        params[k] = v

        

    query_str = f"UPDATE public.rh_incapacidades SET {', '.join(set_clauses)} WHERE id_incapacidad = :id_incapacidad RETURNING id_empleado"

    

    try:

        with engine_personal.begin() as conn:

            res = conn.execute(text(query_str), params).mappings().first()

            if res:

                _registrar_historial(conn, res["id_empleado"], "ACTUALIZACION_INCAPACIDAD", f"Actualización incapacidad ID {id_incapacidad}", "rh_incapacidades", str(id_incapacidad), "SISTEMA")

            return {"msg": "Incapacidad actualizada"}

    except Exception as e:

        raise HTTPException(status_code=500, detail=str(e))





# --- CAPACITACIÓN ---

@router.get("/capacitacion/{id_empleado}")

def get_capacitaciones(id_empleado: str):

    try:

        with engine_personal.connect() as conn:

            query = text("SELECT * FROM public.rh_capacitacion WHERE id_empleado = :id ORDER BY fecha_inicio DESC")

            rows = conn.execute(query, {"id": id_empleado}).mappings().fetchall()

            return [{k: str(v) if isinstance(v, (date, time, datetime.datetime)) else v for k, v in r.items()} for r in rows]

    except Exception as e:

        raise HTTPException(status_code=500, detail=str(e))



@router.post("/capacitacion")

def create_capacitacion(payload: CapacitacionCreate):

    data = payload.model_dump()

    cols = list(data.keys())

    vals = [f":{c}" for c in cols]

    

    try:

        with engine_personal.begin() as conn:

            query = text(f"""

                INSERT INTO public.rh_capacitacion ({', '.join(cols)})

                VALUES ({', '.join(vals)})

                RETURNING id_capacitacion

            """)

            res = conn.execute(query, data).mappings().first()

            id_capacitacion = res["id_capacitacion"]

            

            _registrar_historial(conn, data["id_empleado"], "NUEVA_CAPACITACION", f"Curso: {data['nombre_curso']}", "rh_capacitacion", str(id_capacitacion), data.get("registrado_por", "SISTEMA"))

            

            return {"msg": "Capacitación registrada", "id_capacitacion": id_capacitacion}

    except Exception as e:

        raise HTTPException(status_code=500, detail=str(e))



@router.put("/capacitacion/{id_capacitacion}")

def update_capacitacion(id_capacitacion: int, payload: CapacitacionUpdate):

    update_data = {k: v for k, v in payload.model_dump().items() if v is not None}

    if not update_data:

        return {"msg": "No hay campos para actualizar"}

        

    set_clauses = []

    params = {"id_capacitacion": id_capacitacion}

    for k, v in update_data.items():

        set_clauses.append(f"{k} = :{k}")

        params[k] = v

        

    query_str = f"UPDATE public.rh_capacitacion SET {', '.join(set_clauses)} WHERE id_capacitacion = :id_capacitacion RETURNING id_empleado"

    

    try:

        with engine_personal.begin() as conn:

            res = conn.execute(text(query_str), params).mappings().first()

            if res:

                _registrar_historial(conn, res["id_empleado"], "ACTUALIZACION_CAPACITACION", f"Capacitacion ID {id_capacitacion} actualizada", "rh_capacitacion", str(id_capacitacion), "SISTEMA")

            return {"msg": "Capacitación actualizada"}

    except Exception as e:

        raise HTTPException(status_code=500, detail=str(e))



# --- EVALUACIONES ---

@router.get("/evaluaciones/{id_empleado}")

def get_evaluaciones(id_empleado: str):

    try:

        with engine_personal.connect() as conn:

            query = text("SELECT * FROM public.rh_evaluaciones WHERE id_empleado = :id ORDER BY periodo DESC")

            rows = conn.execute(query, {"id": id_empleado}).mappings().fetchall()

            return [{k: str(v) if isinstance(v, (date, time, datetime.datetime)) else v for k, v in r.items()} for r in rows]

    except Exception as e:

        raise HTTPException(status_code=500, detail=str(e))



@router.post("/evaluaciones")

def create_evaluacion(payload: EvaluacionCreate):

    data = payload.model_dump()

    

    # Calcular promedio

    criterios = [data.get("puntualidad"), data.get("calidad_trabajo"), data.get("trabajo_equipo"), 

                 data.get("responsabilidad"), data.get("iniciativa"), data.get("comunicacion"), data.get("cumplimiento_objetivos")]

    

    calificacion_final = sum(criterios) / len(criterios)

    data["calificacion_final"] = round(calificacion_final, 2)

    

    if calificacion_final >= 9:

        data["nivel_desempeno"] = "EXCELENTE"

    elif calificacion_final >= 7:

        data["nivel_desempeno"] = "BUENO"

    elif calificacion_final >= 5:

        data["nivel_desempeno"] = "REGULAR"

    else:

        data["nivel_desempeno"] = "DEFICIENTE"



    cols = list(data.keys())

    vals = [f":{c}" for c in cols]

    

    try:

        with engine_personal.begin() as conn:

            query = text(f"""

                INSERT INTO public.rh_evaluaciones ({', '.join(cols)})

                VALUES ({', '.join(vals)})

                RETURNING id_evaluacion

            """)

            res = conn.execute(query, data).mappings().first()

            id_evaluacion = res["id_evaluacion"]

            

            _registrar_historial(conn, data["id_empleado"], "NUEVA_EVALUACION", f"Evaluación {data['periodo']} - Nivel: {data['nivel_desempeno']}", "rh_evaluaciones", str(id_evaluacion), data.get("registrado_por", "SISTEMA"))

            

            return {"msg": "Evaluación registrada", "id_evaluacion": id_evaluacion, "calificacion_final": data["calificacion_final"], "nivel_desempeno": data["nivel_desempeno"]}

    except Exception as e:

        raise HTTPException(status_code=500, detail=str(e))



@router.put("/evaluaciones/{id_evaluacion}")

def update_evaluacion(id_evaluacion: int, payload: EvaluacionUpdate):

    update_data = {k: v for k, v in payload.model_dump().items() if v is not None}

    if not update_data:

        return {"msg": "No hay campos para actualizar"}

        

    set_clauses = []

    params = {"id_evaluacion": id_evaluacion}

    for k, v in update_data.items():

        set_clauses.append(f"{k} = :{k}")

        params[k] = v

        

    query_str = f"UPDATE public.rh_evaluaciones SET {', '.join(set_clauses)} WHERE id_evaluacion = :id_evaluacion"

    

    try:

        with engine_personal.begin() as conn:

            conn.execute(text(query_str), params)

            return {"msg": "Evaluación actualizada"}

    except Exception as e:

        raise HTTPException(status_code=500, detail=str(e))



# --- DOCUMENTOS ---

@router.get("/documentos/{id_empleado}")

def get_documentos(id_empleado: str):

    try:

        with engine_personal.connect() as conn:

            query = text("SELECT * FROM public.rh_documentos WHERE id_empleado = :id ORDER BY fecha_subida DESC")

            rows = conn.execute(query, {"id": id_empleado}).mappings().fetchall()

            return [{k: str(v) if isinstance(v, (date, time, datetime.datetime)) else v for k, v in r.items()} for r in rows]

    except Exception as e:

        raise HTTPException(status_code=500, detail=str(e))



@router.post("/documentos")

def create_documento(payload: DocumentoCreate):

    data = payload.model_dump()

    cols = list(data.keys())

    vals = [f":{c}" for c in cols]

    

    try:

        with engine_personal.begin() as conn:

            query = text(f"""

                INSERT INTO public.rh_documentos ({', '.join(cols)})

                VALUES ({', '.join(vals)})

                RETURNING id_documento

            """)

            res = conn.execute(query, data).mappings().first()

            return {"msg": "Documento registrado", "id_documento": res["id_documento"]}

    except Exception as e:

        raise HTTPException(status_code=500, detail=str(e))



@router.put("/documentos/{id_documento}")

def update_documento(id_documento: int, payload: DocumentoUpdate):

    update_data = {k: v for k, v in payload.model_dump().items() if v is not None}

    if not update_data:

        return {"msg": "No hay campos para actualizar"}

        

    set_clauses = []

    params = {"id_documento": id_documento}

    for k, v in update_data.items():

        set_clauses.append(f"{k} = :{k}")

        params[k] = v

        

    query_str = f"UPDATE public.rh_documentos SET {', '.join(set_clauses)} WHERE id_documento = :id_documento"

    

    try:

        with engine_personal.begin() as conn:

            conn.execute(text(query_str), params)

            return {"msg": "Documento actualizado"}

    except Exception as e:

        raise HTTPException(status_code=500, detail=str(e))



@router.delete("/documentos/{id_documento}")

def delete_documento(id_documento: int):

    try:

        with engine_personal.begin() as conn:

            query = text("DELETE FROM public.rh_documentos WHERE id_documento = :id")

            conn.execute(query, {"id": id_documento})

            return {"msg": "Registro de documento eliminado"}

    except Exception as e:

        raise HTTPException(status_code=500, detail=str(e))





# --- HISTORIAL ---

@router.get("/historial/{id_empleado}")

def get_historial(id_empleado: str):

    try:

        with engine_personal.connect() as conn:

            query = text("SELECT * FROM public.rh_historial WHERE id_empleado = :id ORDER BY fecha_evento DESC")

            rows = conn.execute(query, {"id": id_empleado}).mappings().fetchall()

            

            # TODO: Opcionalmente consultar de control_asistencia resumido por mes

            

            return [{k: str(v) if isinstance(v, (date, time, datetime.datetime)) else v for k, v in r.items()} for r in rows]

    except Exception as e:

        raise HTTPException(status_code=500, detail=str(e))





# --- EXPEDIENTE COMPLETO ---

@router.get("/expediente/{id_empleado}")

def get_expediente(id_empleado: str):

    try:

        with engine_personal.connect() as conn:

            expediente = {}

            

            # Datos Personales

            q_emp = text("SELECT * FROM public.empleados WHERE id_empleado = :id")

            row_emp = conn.execute(q_emp, {"id": id_empleado}).mappings().first()

            if not row_emp:

                raise HTTPException(status_code=404, detail="Empleado no encontrado")

                

            d = dict(row_emp)

            d["nombre"] = safe_decode_hex(d.get("nombre", ""))

            d["depto"] = safe_decode_hex(d.get("depto", ""))

            

            # Calcular edad

            if d.get("fecha_nac"):

                d["edad"] = (date.today() - d["fecha_nac"]).days // 365

            else:

                d["edad"] = None

                

            # Calcular años trabajados

            d["anios_trabajados"] = calcular_anios_trabajados(d.get("fecha_ing"))

            

            expediente["datos_personales"] = {k: str(v) if isinstance(v, (date, time, datetime.datetime)) else v for k, v in d.items()}

            

            # Contrato Vigente

            q_ctr = text("SELECT * FROM public.rh_contratos WHERE id_empleado = :id AND estatus_contrato = 'VIGENTE' LIMIT 1")

            row_ctr = conn.execute(q_ctr, {"id": id_empleado}).mappings().first()

            expediente["contrato_vigente"] = {k: str(v) if isinstance(v, (date, time, datetime.datetime)) else v for k, v in row_ctr.items()} if row_ctr else None

            

            # Resumen vacaciones

            q_vac = text("SELECT * FROM public.rh_vacaciones WHERE id_empleado = :id")

            rows_vac = conn.execute(q_vac, {"id": id_empleado}).mappings().fetchall()

            dias_totales = calcular_dias_vacaciones_lft(row_emp.get("fecha_ing"))

            dias_tomados = sum([r["dias_tomados"] for r in rows_vac if r["estatus"] in ("APROBADO", "EN_GOCE", "FINALIZADO")])

            expediente["resumen_vacaciones"] = {

                "dias_totales_acumulados": dias_totales,

                "dias_tomados": dias_tomados,

                "dias_pendientes": max(0, dias_totales - dias_tomados),

                "ultimas_solicitudes": [{k: str(v) if isinstance(v, (date, time, datetime.datetime)) else v for k, v in r.items()} for r in rows_vac[:3]]

            }

            

            # Permisos Activos

            q_per = text("SELECT * FROM public.rh_permisos WHERE id_empleado = :id AND estatus IN ('PENDIENTE', 'APROBADO') AND fecha_fin >= CURRENT_DATE")

            rows_per = conn.execute(q_per, {"id": id_empleado}).mappings().fetchall()

            expediente["permisos_activos"] = [{k: str(v) if isinstance(v, (date, time, datetime.datetime)) else v for k, v in r.items()} for r in rows_per]

            

            # Incapacidades Activas

            q_inc = text("SELECT * FROM public.rh_incapacidades WHERE id_empleado = :id AND estatus = 'ACTIVA'")

            rows_inc = conn.execute(q_inc, {"id": id_empleado}).mappings().fetchall()

            expediente["incapacidades_activas"] = [{k: str(v) if isinstance(v, (date, time, datetime.datetime)) else v for k, v in r.items()} for r in rows_inc]

            

            # Documentos

            q_doc = text("SELECT * FROM public.rh_documentos WHERE id_empleado = :id")

            rows_doc = conn.execute(q_doc, {"id": id_empleado}).mappings().fetchall()

            expediente["documentos"] = [{k: str(v) if isinstance(v, (date, time, datetime.datetime)) else v for k, v in r.items()} for r in rows_doc]

            

            # Ultima evaluacion

            q_eval = text("SELECT * FROM public.rh_evaluaciones WHERE id_empleado = :id ORDER BY periodo DESC LIMIT 1")

            row_eval = conn.execute(q_eval, {"id": id_empleado}).mappings().first()

            expediente["ultima_evaluacion"] = {k: str(v) if isinstance(v, (date, time, datetime.datetime)) else v for k, v in row_eval.items()} if row_eval else None

            

            # Ultimas capacitaciones

            q_cap = text("SELECT * FROM public.rh_capacitacion WHERE id_empleado = :id ORDER BY fecha_inicio DESC LIMIT 3")

            rows_cap = conn.execute(q_cap, {"id": id_empleado}).mappings().fetchall()

            expediente["ultimas_capacitaciones"] = [{k: str(v) if isinstance(v, (date, time, datetime.datetime)) else v for k, v in r.items()} for r in rows_cap]

            

            return expediente

    except HTTPException:

        raise

    except Exception as e:

        raise HTTPException(status_code=500, detail=str(e))





# ══════════════════════════════════════════════════════════════════════════════

# OCR — Lectura automática de documentos escaneados

# ══════════════════════════════════════════════════════════════════════════════



class OCRRequest(BaseModel):

    tipo_documento: str          # INE | CURP | NSS | RFC | ACTA NACIMIENTO | LICENCIA CONDUCIR | COMPROBANTE DOMICILIO | OTRO

    imagen_base64: str           # Imagen en base64 (JPG, PNG o PDF)

    formato: str = "JPG"         # JPG | PNG | PDF

    id_empleado: Optional[str] = None  # Si se provee, actualiza la BD al confirmar





@router.post("/documentos/ocr", summary="🔍 Leer documento escaneado con OCR")

def leer_documento_ocr(req: OCRRequest):

    """

    Recibe un documento escaneado en base64, aplica OCR y extrae los campos

    relevantes según el tipo de documento (INE, CURP, NSS, RFC, etc.).

    

    Retorna los campos detectados con nivel de confianza para revisión del usuario.

    Los campos NO se guardan automáticamente — requieren confirmación via PUT /empleados/{id}.

    """

    import base64

    try:

        # Decodificar imagen de base64

        # Remover prefijo data:image/...;base64, si viene del frontend

        b64_data = req.imagen_base64

        if "," in b64_data:

            b64_data = b64_data.split(",", 1)[1]

        

        imagen_bytes = base64.b64decode(b64_data)

        es_pdf = req.formato.upper() == "PDF"



    except Exception as e:

        raise HTTPException(status_code=400, detail=f"Error decodificando imagen: {e}")



    try:

        from core.ocr_extractor import procesar_documento_ocr

        resultado = procesar_documento_ocr(

            imagen_bytes=imagen_bytes,

            tipo_documento=req.tipo_documento,

            es_pdf=es_pdf

        )

    except Exception as e:

        raise HTTPException(status_code=500, detail=f"Error en OCR: {e}")



    if not resultado["exito"]:

        raise HTTPException(status_code=422, detail=resultado.get("error", "Error OCR desconocido"))



    return {

        "tipo_documento": req.tipo_documento,

        "campos_extraidos": resultado["campos_extraidos"],

        "texto_completo": resultado["texto_completo"],

        "total_campos": resultado["total_campos"],

        "confianza_global": resultado.get("confianza_global", 0),

        "id_empleado": req.id_empleado,

        "mensaje": f"Se detectaron {resultado['total_campos']} campo(s). Revisa y confirma antes de guardar."

    }





class OCRConfirmarRequest(BaseModel):

    id_empleado: str

    campos: Dict[str, Any]       # {campo_db_key: valor_confirmado}

    tipo_documento: str

    registrado_por: str = "RH"





@router.post("/documentos/ocr/confirmar", summary="💾 Confirmar y guardar campos OCR en BD")

def confirmar_campos_ocr(req: OCRConfirmarRequest):

    """

    Recibe los campos revisados/confirmados por el usuario y los guarda en

    la tabla empleados y/o rh_documentos según corresponda.

    

    Mapeo de campos soportados:

      - nombre, curp, nss, rfc, fecha_nac, domicilio, cp, ciudad, licencia_vence

        → tabla empleados

      - fecha_vencimiento

        → rh_documentos (actualiza el último documento del empleado)

    """

    # Campos que van a empleados

    CAMPOS_EMPLEADOS = {

        "nombre", "curp", "nss", "rfc", "fecha_nac",

        "domicilio", "cp", "ciudad", "licencia_vence",

        "fecha_nacimiento"  # alias

    }

    ALIAS = {

        "fecha_nacimiento": "fecha_nac",

        "vencimiento": None,  # va a rh_documentos

    }



    campos_emp = {}

    fecha_vencimiento = None



    for campo, valor in req.campos.items():

        if not valor or str(valor).strip() in ("", "—", "None"):

            continue

        campo_real = ALIAS.get(campo, campo)

        if campo_real is None:

            # Es fecha de vencimiento para rh_documentos

            fecha_vencimiento = valor

        elif campo_real in CAMPOS_EMPLEADOS:

            # Convertir fecha DD/MM/AAAA → AAAA-MM-DD para PostgreSQL

            if campo_real in ("fecha_nac", "licencia_vence") and "/" in str(valor):

                partes = str(valor).split("/")

                if len(partes) == 3:

                    try:

                        valor = f"{partes[2]}-{partes[1].zfill(2)}-{partes[0].zfill(2)}"

                    except Exception as e:

                        print(f"[WARN] SILENCED ERROR in rh.py: {e}")

            campos_emp[campo_real] = valor



    if not campos_emp and not fecha_vencimiento:

        raise HTTPException(status_code=400, detail="No hay campos válidos para guardar.")



    try:

        with engine_personal.begin() as conn:

            actualizados = []



            # Actualizar tabla empleados

            if campos_emp:

                set_parts = [f"{k} = :{k}" for k in campos_emp]

                query_emp = text(

                    f"UPDATE public.empleados SET {', '.join(set_parts)} "

                    f"WHERE id_empleado = :id_empleado"

                )

                params_emp = {**campos_emp, "id_empleado": req.id_empleado}

                conn.execute(query_emp, params_emp)

                actualizados.extend(list(campos_emp.keys()))



            # Actualizar fecha_vencimiento en el último documento registrado

            if fecha_vencimiento:

                # Convertir si es necesario

                if "/" in str(fecha_vencimiento):

                    partes = str(fecha_vencimiento).split("/")

                    if len(partes) == 3:

                        try:

                            fecha_vencimiento = f"{partes[2]}-{partes[1].zfill(2)}-{partes[0].zfill(2)}"

                        except Exception as e:

                            print(f"[WARN] SILENCED ERROR in rh.py: {e}")

                conn.execute(text("""

                    UPDATE public.rh_documentos

                    SET fecha_vencimiento = :fv

                    WHERE id_empleado = :ide

                    AND id_documento = (

                        SELECT id_documento FROM public.rh_documentos

                        WHERE id_empleado = :ide

                        ORDER BY fecha_subida DESC LIMIT 1

                    )

                """), {"fv": fecha_vencimiento, "ide": req.id_empleado})

                actualizados.append("fecha_vencimiento (documento)")



            # Registrar en historial

            desc = (

                f"Datos actualizados via OCR ({req.tipo_documento}): "

                + ", ".join(actualizados)

            )

            _registrar_historial(

                conn, req.id_empleado,

                "ACTUALIZACIÓN", desc,

                "empleados", None,

                req.registrado_por, automatico=True

            )



        return {

            "exito": True,

            "campos_guardados": actualizados,

            "mensaje": f"✅ {len(actualizados)} campo(s) guardados correctamente en la BD."

        }



    except HTTPException:

        raise

    except Exception as e:

        raise HTTPException(status_code=500, detail=str(e))

