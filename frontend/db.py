import os
import io
import datetime as dt
import requests
from collections import defaultdict
from typing import Any, Dict, List, Optional
from supabase import create_client, Client
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
import stripe
from dotenv import load_dotenv

def _load_env():
    here = os.path.dirname(__file__)
    candidates = [
        os.path.join(here, ".env"),          # ✅ frontend/.env
        os.path.join(here, "..", ".env"),    # root/.env
        os.path.join(os.getcwd(), ".env"),   # cwd/.env
    ]
    for p in candidates:
        if os.path.exists(p):
            load_dotenv(p, override=False)
            break

_load_env()

DEFAULT_SUPABASE_URL = "https://krdxdrxknfghlopjiaqi.supabase.co"
DEFAULT_SUPABASE_KEY = (
    "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6ImtyZHhkcnhrbmZnaGxvcGppYXFpIiwicm9sZSI6InNlcnZpY2Vfcm9sZSIsImlhdCI6MTc2NTE2MTU4MiwiZXhwIjoyMDgwNzM3NTgyfQ.1uBAOA6c5T6kPD8S1VkS4Pp4tRrnZg7SbYLC2uk4lDY"
)

_sb: Optional[Client] = None


def _supabase() -> Client:
    global _sb
    if _sb is None:
        url = os.getenv("SUPABASE_URL", DEFAULT_SUPABASE_URL)
        key = os.getenv("SUPABASE_KEY", DEFAULT_SUPABASE_KEY)
        if not url or not key:
            raise RuntimeError("Supabase no configurado (SUPABASE_URL / SUPABASE_KEY)")
        _sb = create_client(url, key)
    return _sb


def _single(data: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    return data[0] if data else None


def _to_iso_date(val):
    if isinstance(val, dt.datetime):
        return val.date().isoformat()
    if isinstance(val, dt.date):
        return val.isoformat()
    return val

def fetch_user(email):
    sb = _supabase()
    res = (
        sb.table("usuarios")
        .select("id,nombre_completo,email,password_hash,rol")
        .eq("email", email)
        .limit(1)
        .execute()
    )
    return _single(res.data)

def authenticate_user(email, password):
    u = fetch_user(email)
    if not u:
        return None
    if password == u["password_hash"]:
        return {"id": u["id"], "nombre": u["nombre_completo"], "email": u["email"], "rol": u["rol"]}
    return None

 

def pacientes_atendidos_last_30_days():
    sb = _supabase()
    start = (dt.date.today() - dt.timedelta(days=30)).isoformat()
    res = sb.table("admisiones").select("fecha_atencion").gte("fecha_atencion", start).order("fecha_atencion").execute()
    counts: Dict[str, int] = defaultdict(int)
    for row in res.data or []:
        fecha = row.get("fecha_atencion")
        if not fecha:
            continue
        try:
            dia = dt.datetime.fromisoformat(str(fecha)).date().isoformat()
            counts[dia] += 1
        except Exception:
            continue
    return [{"dia": k, "total": v} for k, v in sorted(counts.items())]

def ingresos_mes():
    sb = _supabase()
    today = dt.date.today()
    start = today.replace(day=1)
    if start.month == 12:
        end = start.replace(year=start.year + 1, month=1)
    else:
        end = start.replace(month=start.month + 1)
    start_iso = start.isoformat()
    end_iso = end.isoformat()

    facturas_resp = (
        sb.table("facturas")
        .select("fecha_emision,monto_total,estado_pago")
        .gte("fecha_emision", start_iso)
        .lt("fecha_emision", end_iso)
        .order("fecha_emision")
        .execute()
    )
    emitido = 0.0
    pagado = 0.0
    diario_resp = facturas_resp
    diarios: Dict[str, float] = defaultdict(float)
    for row in facturas_resp.data or []:
        monto = float(row.get("monto_total") or 0)
        emitido += monto
        if str(row.get("estado_pago")) == "pagado":
            pagado += monto
        fecha = row.get("fecha_emision")
        if not fecha:
            continue
        try:
            dia = dt.datetime.fromisoformat(str(fecha)).date().isoformat()
            diarios[dia] += float(row.get("monto_total") or 0)
        except Exception:
            continue
    diario = [{"dia": k, "total": v} for k, v in sorted(diarios.items())]
    return {"emitido": emitido, "pagado": pagado, "diario": diario}

def list_users():
    sb = _supabase()
    res = sb.table("usuarios").select("id,nombre_completo,email,rol,creado_en").order("id", desc=True).execute()
    return res.data or []

def add_user(nombre_completo, email, password, rol):
    sb = _supabase()
    res = sb.table("usuarios").insert(
        {"nombre_completo": nombre_completo, "email": email, "password_hash": password, "rol": rol}
    ).execute()
    row = _single(res.data)
    return row["id"] if row else None

def delete_user(user_id):
    sb = _supabase()
    sb.table("usuarios").delete().eq("id", user_id).execute()
    return True

def list_inventario():
    sb = _supabase()
    res = (
        sb.table("inventario")
        .select("id,nombre_producto,stock_actual,stock_minimo,unidad_medida")
        .order("id", desc=True)
        .execute()
    )
    return res.data or []

def add_inventario(nombre_producto, stock_actual, stock_minimo, unidad_medida):
    sb = _supabase()
    sb.table("inventario").insert(
        {
            "nombre_producto": nombre_producto,
            "stock_actual": stock_actual,
            "stock_minimo": stock_minimo,
            "unidad_medida": unidad_medida,
        }
    ).execute()
    return True

def update_inventario_stock(item_id, stock_actual):
    sb = _supabase()
    sb.table("inventario").update({"stock_actual": stock_actual}).eq("id", item_id).execute()
    return True

def delete_inventario(item_id):
    sb = _supabase()
    sb.table("inventario").delete().eq("id", item_id).execute()
    return True

def list_pacientes(query_dni=None, offset=0, limit=10):
    sb = _supabase()
    q = sb.table("pacientes").select("id,dni,nombres,apellidos,empresa_actual_id").order("id", desc=True)
    if query_dni:
        q = q.ilike("dni", f"%{query_dni}%")
    q = q.range(offset, offset + limit - 1)
    res = q.execute()
    return res.data or []

def count_pacientes(query_dni=None):
    sb = _supabase()
    q = sb.table("pacientes").select("id", count="exact")
    if query_dni:
        q = q.ilike("dni", f"%{query_dni}%")
    res = q.execute()
    return res.count or 0

def create_paciente(dni, nombres, apellidos, fecha_nacimiento, empresa_id=None, telefono=None, email=None, usuario_id=None):
    sb = _supabase()
    sb.table("pacientes").insert(
        {
            "dni": dni,
            "nombres": nombres,
            "apellidos": apellidos,
            "fecha_nacimiento": _to_iso_date(fecha_nacimiento),
            "telefono": telefono,
            "email": email,
            "empresa_actual_id": empresa_id,
            "usuario_id": usuario_id,
        }
    ).execute()
    return True

def create_paciente_with_user(dni, nombres, apellidos, fecha_nacimiento, empresa_id=None, telefono=None, email=None, nombre_usuario=None):
    nombre_usuario = nombre_usuario or f"{nombres} {apellidos}"
    pwd_hash = dni
    sb = _supabase()
    usr_res = sb.table("usuarios").insert(
        {
            "nombre_completo": nombre_usuario,
            "email": email or f"{dni}@paciente.local",
            "password_hash": pwd_hash,
            "rol": "paciente",
        }
    ).execute()
    uid = (_single(usr_res.data) or {}).get("id")
    sb.table("pacientes").insert(
        {
            "dni": dni,
            "nombres": nombres,
            "apellidos": apellidos,
            "fecha_nacimiento": _to_iso_date(fecha_nacimiento),
            "telefono": telefono,
            "email": email,
            "empresa_actual_id": empresa_id,
            "usuario_id": uid,
        }
    ).execute()
    return {"usuario_id": uid}

def list_empresas():
    sb = _supabase()
    res = sb.table("empresas").select("id,razon_social").order("razon_social", desc=False).execute()
    return res.data or []

def set_paciente_empresa(paciente_id, empresa_id):
    sb = _supabase()
    sb.table("pacientes").update({"empresa_actual_id": empresa_id}).eq("id", paciente_id).execute()
    return True

def get_paciente_by_usuario_id(usuario_id):
    sb = _supabase()
    res = (
        sb.table("pacientes")
        .select("id,dni,nombres,apellidos,email")
        .eq("usuario_id", usuario_id)
        .limit(1)
        .execute()
    )
    return _single(res.data)

def list_facturas_by_paciente_id(paciente_id):
    sb = _supabase()
    adm_res = sb.table("admisiones").select("id").eq("paciente_id", paciente_id).execute()
    adm_ids = [row["id"] for row in adm_res.data or []]
    if not adm_ids:
        return []
    res = (
        sb.table("facturas")
        .select("id,numero_serie,monto_total,estado_pago,fecha_emision,pdf_url")
        .in_("admision_id", adm_ids)
        .order("fecha_emision", desc=True)
        .execute()
    )
    return res.data or []

def build_boleta_pdf_bytes(factura, paciente):
    buffer = io.BytesIO()
    c = canvas.Canvas(buffer, pagesize=A4)
    width, height = A4
    c.setFont("Helvetica-Bold", 16)
    c.drawString(50, height - 50, "Boleta de Venta")
    c.setFont("Helvetica", 12)
    c.drawString(50, height - 80, f"N°: {factura['numero_serie']}")
    c.drawString(50, height - 100, f"Fecha: {factura['fecha_emision']}")
    c.drawString(50, height - 120, f"Paciente: {paciente['nombres']} {paciente['apellidos']}")
    c.drawString(50, height - 140, f"DNI: {paciente['dni']}")
    c.drawString(50, height - 160, f"Monto: S/ {float(factura['monto_total']):.2f}")
    c.line(50, height - 170, width - 50, height - 170)
    c.drawString(50, height - 200, "Detalle:")
    c.drawString(80, height - 220, "Servicios médicos ocupacionales")
    c.showPage()
    c.save()
    buffer.seek(0)
    return buffer.read()

def create_stripe_checkout_session(factura_id, customer_email=None, success_url=None, cancel_url=None):
    key = os.getenv("STRIPE_SECRET_KEY")
    if not key:
        return None
    stripe.api_key = key
    currency = os.getenv("STRIPE_CURRENCY", "PEN")
    base_url = os.getenv("STRIPE_BASE_URL", "http://localhost:8501")
    success_url = success_url or f"{base_url}?stripe=success&factura_id={factura_id}"
    cancel_url = cancel_url or f"{base_url}?stripe=cancel"
    factura = get_factura(factura_id)
    amount = int(float(factura["monto_total"]) * 100)
    try:
        session = stripe.checkout.Session.create(
            mode="payment",
            line_items=[{
                "price_data": {
                    "currency": currency,
                    "product_data": {"name": f"Factura {factura['numero_serie']}"},
                    "unit_amount": amount,
                },
                "quantity": 1,
            }],
            success_url=success_url,
            cancel_url=cancel_url,
            customer_email=customer_email,
            metadata={"factura_id": str(factura_id)},
        )
        return session.url
    except Exception as e:
        return f"Error: {e}"

def create_admision(paciente_id, usuario_creador_id, tipo_examen):
    sb = _supabase()
    res = sb.table("admisiones").insert(
        {"paciente_id": paciente_id, "usuario_creador_id": usuario_creador_id, "tipo_examen": tipo_examen}
    ).execute()
    row = _single(res.data) or {}
    return row.get("id")

def create_factura(admision_id, monto_total, estado_pago="pendiente", numero_serie=None):
    if not numero_serie:
        numero_serie = "F001-" + str(int(__import__("time").time()))
    sb = _supabase()
    res = sb.table("facturas").insert(
        {"admision_id": admision_id, "numero_serie": numero_serie, "monto_total": monto_total, "estado_pago": estado_pago}
    ).execute()
    return _single(res.data)

def get_factura(factura_id):
    sb = _supabase()
    res = (
        sb.table("facturas")
        .select("id,numero_serie,monto_total,estado_pago,fecha_emision,pdf_url")
        .eq("id", factura_id)
        .limit(1)
        .execute()
    )
    return _single(res.data)

def update_factura_pdf(factura_id, pdf_url):
    sb = _supabase()
    sb.table("facturas").update({"pdf_url": pdf_url}).eq("id", factura_id).execute()
    return True

def emitir_ticket_n8n(factura_id, email):
    url = os.getenv("N8N_WEBHOOK_URL")  # ✅ webhook de CAJA
    if not url:
        return False
    factura = get_factura(factura_id)
    payload = {
        "factura_id": int(factura_id),
        "numero_serie": factura["numero_serie"],
        "monto_total": float(factura["monto_total"]),
        "email_to": email,  # ✅ usa email_to para consistencia
    }
    try:
        r = requests.post(url, json=payload, timeout=15)
        return bool(r.ok)
    except Exception:
        return False

def mark_factura_pagada(factura_id):
    sb = _supabase()
    sb.table("facturas").update({"estado_pago": "pagado"}).eq("id", factura_id).execute()
    return True


def dashboard_counts():
    sb = _supabase()

    def _count(table):
        res = sb.table(table).select("id", count="exact").execute()
        return res.count or 0

    return {
        "usuarios": _count("usuarios"),
        "empresas": _count("empresas"),
        "inventario": _count("inventario"),
    }

# =========================
# MEDICO: WORKLIST + HISTORIA + ANTECEDENTES + FACTURA POR ADMISION
# =========================

def get_medico_worklist():
    """
    Lista de espera para médico: admisiones en estado registrado o en_circuito
    + datos del paciente y empresa (si hay).
    """
    sb = _supabase()
    res = (
        sb.table("admisiones")
        .select("""
            id, estado, fecha_atencion, tipo_examen,
            pacientes:paciente_id(
                id, dni, nombres, apellidos, email, telefono,
                empresas:empresa_actual_id(id, razon_social, ruc, contacto_email)
            )
        """)
        .in_("estado", ["registrado", "en_circuito"])
        .order("fecha_atencion", desc=True)
        .execute()
    )

    out = []
    for a in (res.data or []):
        p = a.get("pacientes") or {}
        emp = p.get("empresas") or {}
        out.append({
            "id": a.get("id"),
            "estado": a.get("estado"),
            "fecha_atencion": a.get("fecha_atencion"),
            "tipo_examen": a.get("tipo_examen"),
            "paciente": {
                "id": p.get("id"),
                "dni": p.get("dni"),
                "nombres": p.get("nombres"),
                "apellidos": p.get("apellidos"),
                "email": p.get("email"),
                "telefono": p.get("telefono"),
                "empresa": emp,
            }
        })
    return out


def get_admision_full(admision_id: int):
    """
    Trae admisión + paciente + empresa + historia_clinica (si existe).
    """
    sb = _supabase()
    res = (
        sb.table("admisiones")
        .select("""
            id, estado, fecha_atencion, tipo_examen, costo_total,
            pacientes:paciente_id(
                id, dni, nombres, apellidos, email, telefono,
                empresas:empresa_actual_id(id, razon_social, ruc, contacto_email)
            ),
            historia_clinica(*)
        """)
        .eq("id", admision_id)
        .limit(1)
        .execute()
    )
    a = _single(res.data)
    if not a:
        return None

    p = a.get("pacientes") or {}
    emp = p.get("empresas") or {}

    # historia_clinica puede venir como lista o dict dependiendo del cliente; normalizamos
    historia = a.get("historia_clinica")
    if isinstance(historia, list):
        historia = historia[0] if historia else None

    return {
        "id": a.get("id"),
        "estado": a.get("estado"),
        "fecha_atencion": a.get("fecha_atencion"),
        "tipo_examen": a.get("tipo_examen"),
        "costo_total": a.get("costo_total"),
        "paciente": {
            "id": p.get("id"),
            "dni": p.get("dni"),
            "nombres": p.get("nombres"),
            "apellidos": p.get("apellidos"),
            "email": p.get("email"),
            "telefono": p.get("telefono"),
            "empresa": emp,
        },
        "historia": historia,
    }


def get_antecedentes_por_paciente(paciente_id: int, exclude_admision_id: Optional[int] = None):
    """
    Admisiones previas del paciente (para antecedentes).
    """
    sb = _supabase()
    q = (
        sb.table("admisiones")
        .select("id, fecha_atencion, tipo_examen, estado, costo_total")
        .eq("paciente_id", paciente_id)
        .order("fecha_atencion", desc=True)
    )
    if exclude_admision_id is not None:
        q = q.neq("id", exclude_admision_id)
    res = q.execute()
    return res.data or []


def upsert_historia_clinica(payload: Dict[str, Any]):
    """
    Inserta o actualiza historia_clinica usando admision_id como unique.
    payload esperado:
      admision_id, medico_id, presion_arterial, temperatura, peso_kg, talla_cm, imc,
      datos_examen (dict), conclusion_medica, aptitud, fecha_cierre (iso o None)
    """
    sb = _supabase()
    data = {
        "admision_id": payload["admision_id"],
        "medico_id": payload.get("medico_id"),
        "presion_arterial": payload.get("presion_arterial"),
        "temperatura": payload.get("temperatura"),
        "peso_kg": payload.get("peso_kg"),
        "talla_cm": payload.get("talla_cm"),
        "imc": payload.get("imc"),
        "datos_examen": payload.get("datos_examen") or {},
        "conclusion_medica": payload.get("conclusion_medica"),
        "aptitud": payload.get("aptitud") or "evaluado",
        "fecha_cierre": payload.get("fecha_cierre"),
    }
    # upsert con on_conflict admision_id (porque es UNIQUE en tu tabla)
    return sb.table("historia_clinica").upsert(data, on_conflict="admision_id").execute()


def update_admision_estado(admision_id: int, estado: str):
    sb = _supabase()
    sb.table("admisiones").update({"estado": estado}).eq("id", admision_id).execute()
    return True


def get_historia_by_medico(medico_id: int):
    """
    Para 'Mis Resultados': historias cerradas por este médico.
    """
    sb = _supabase()
    res = (
        sb.table("historia_clinica")
        .select("admision_id, aptitud, fecha_cierre, conclusion_medica")
        .eq("medico_id", medico_id)
        .order("fecha_cierre", desc=True)
        .execute()
    )
    return res.data or []


def get_factura_by_admision(admision_id: int):
    """
    Devuelve la última factura de una admisión (si existe).
    """
    sb = _supabase()
    res = (
        sb.table("facturas")
        .select("id,numero_serie,monto_total,estado_pago,fecha_emision,pdf_url,admision_id")
        .eq("admision_id", admision_id)
        .order("fecha_emision", desc=True)
        .limit(1)
        .execute()
    )
    return _single(res.data)

def emitir_resultados_medico_n8n(admision_id: int, email_to: Optional[str] = None):
    url = os.getenv("N8N_WEBHOOK_MEDICO_URL")  # ✅ webhook del workflow médico
    if not url:
        return False
    payload = {"admision_id": int(admision_id)}
    if email_to:
        payload["email_to"] = email_to
    try:
        r = requests.post(url, json=payload, timeout=20)
        return bool(r.ok)
    except Exception:
        return False
