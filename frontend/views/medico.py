# views/medico.py
import os
import json
import datetime as dt
import requests
import streamlit as st

from db import (
    get_medico_worklist,
    get_admision_full,
    get_antecedentes_por_paciente,
    upsert_historia_clinica,
    update_admision_estado,
    get_historia_by_medico,
    get_factura_by_admision,
)

N8N_WEBHOOK_MEDICO_URL = os.getenv("N8N_WEBHOOK_MEDICO_URL", "").strip()

def _fmt_adm(a: dict) -> str:
    p = a.get("paciente", {})
    nombre = f"{p.get('apellidos','')} {p.get('nombres','')}".strip()
    estado = a.get("estado", "")
    fecha = a.get("fecha_atencion", "")
    return f"ADM {a.get('id')} · {nombre} · {estado} · {fecha}"

def _norm_talla_cm(talla_val):
    """
    Si talla <= 3 asumimos metros (ej 1.72) y convertimos a cm.
    Si talla > 3 asumimos ya está en cm (ej 172).
    """
    try:
        if talla_val is None:
            return None
        t = float(talla_val)
        if t <= 0:
            return None
        if t <= 3:      # metros
            return round(t * 100.0, 2)
        return round(t, 2)  # cm
    except Exception:
        return None

def _calc_imc(peso_kg, talla_input):
    try:
        if peso_kg is None or talla_input is None:
            return None
        talla_cm = _norm_talla_cm(talla_input)
        if not talla_cm:
            return None
        t_m = float(talla_cm) / 100.0
        return round(float(peso_kg) / (t_m * t_m), 2)
    except Exception:
        return None


def render(user):
    st.title("👨‍⚕️ Médico Ocupacional")
    st.caption("Objetivo: Análisis y Decisión. Revisar datos, llenar historia y dictaminar aptitud.")

    # Estado UI
    if "medico_selected_admision" not in st.session_state:
        st.session_state["medico_selected_admision"] = None

    tab_lista, tab_historia, tab_mis = st.tabs(["🕒 Lista de Espera", "📝 Historia Clínica", "📄 Mis Resultados"])

    # =========================
    # 1) LISTA DE ESPERA
    # =========================
    with tab_lista:
        st.subheader("Lista de Pacientes (Worklist)")
        st.write("Muestra solo pacientes con admisión en estado **registrado** o **en_circuito**.")

        worklist = get_medico_worklist()
        if not worklist:
            st.info("No hay pacientes en lista de espera.")
        else:
            options = { _fmt_adm(a): a["id"] for a in worklist }
            selected_label = st.selectbox("Selecciona una admisión", list(options.keys()))
            selected_id = options[selected_label]

            cols = st.columns([1,1,2])
            with cols[0]:
                if st.button("Abrir Historia Clínica", type="primary"):
                    st.session_state["medico_selected_admision"] = selected_id
                    st.toast("Admisión seleccionada ✔️")
                    st.rerun()

            with cols[1]:
                if st.button("Refrescar"):
                    st.rerun()

            # mini resumen
            a = get_admision_full(selected_id)
            if a:
                p = a.get("paciente", {})
                st.divider()
                st.markdown("**Resumen**")
                st.write({
                    "admision_id": a.get("id"),
                    "estado": a.get("estado"),
                    "tipo_examen": a.get("tipo_examen"),
                    "paciente": f"{p.get('apellidos','')} {p.get('nombres','')}".strip(),
                    "dni": p.get("dni"),
                    "empresa": (p.get("empresa") or {}).get("razon_social"),
                })

    # =========================
    # 2) HISTORIA CLÍNICA
    # =========================
    with tab_historia:
        st.subheader("Formulario Médico (Historia Clínica)")

        admision_id = st.session_state.get("medico_selected_admision")
        if not admision_id:
            # fallback: elegir desde acá también
            worklist = get_medico_worklist()
            if not worklist:
                st.warning("Selecciona una admisión en **Lista de Espera**.")
                return
            options = { _fmt_adm(a): a["id"] for a in worklist }
            selected_label = st.selectbox("Selecciona una admisión (worklist)", list(options.keys()))
            admision_id = options[selected_label]
            st.session_state["medico_selected_admision"] = admision_id

        a = get_admision_full(admision_id)
        if not a:
            st.error("No se pudo cargar la admisión.")
            return

        p = a.get("paciente", {})
        emp = (p.get("empresa") or {})

        # Header paciente
        c1, c2, c3, c4 = st.columns([2,2,2,2])
        c1.metric("Paciente", f"{p.get('apellidos','')} {p.get('nombres','')}".strip())
        c2.metric("DNI", p.get("dni", ""))
        c3.metric("Tipo Examen", a.get("tipo_examen", ""))
        c4.metric("Estado", a.get("estado", ""))

        # Antecedentes
        with st.expander("📚 Antecedentes (admisiones previas de este paciente)", expanded=False):
            antecedentes = get_antecedentes_por_paciente(p.get("id"), exclude_admision_id=admision_id)
            if not antecedentes:
                st.write("Sin antecedentes registrados.")
            else:
                st.dataframe(antecedentes, use_container_width=True, hide_index=True)

        # Cargar si ya existía historia (para editar)
        historia_prev = a.get("historia") or {}
        datos_examen_prev = historia_prev.get("datos_examen") or {}

        # Form principal
        with st.form("historia_form", clear_on_submit=False):
            st.markdown("### 🧾 Datos Vitales")
            v1, v2, v3, v4, v5 = st.columns(5)
            presion = v1.text_input("Presión Arterial", value=historia_prev.get("presion_arterial") or "")
            temp = v2.number_input("Temperatura (°C)", value=float(historia_prev.get("temperatura") or 0.0), step=0.1)
            peso = v3.number_input("Peso (kg)", value=float(historia_prev.get("peso_kg") or 0.0), step=0.1)
            talla = v4.number_input("Talla (cm)", value=float(historia_prev.get("talla_cm") or 0.0), step=0.1)
            imc_auto = _calc_imc(peso if peso > 0 else None, talla if talla > 0 else None)
            imc = v5.number_input("IMC", value=float(historia_prev.get("imc") or (imc_auto or 0.0)), step=0.01)

            st.markdown("### 🧪 Exámenes (por secciones)")

            datos_examen = {}

            with st.expander("🩺 Triaje", expanded=True):
                # Puedes ampliar campos sin cambiar BD (va a JSONB)
                sat = st.text_input("Saturación O2 (%)", value=(datos_examen_prev.get("triaje", {}).get("sat_o2") or ""))
                fc = st.text_input("Frecuencia cardiaca (lpm)", value=(datos_examen_prev.get("triaje", {}).get("fc") or ""))
                fr = st.text_input("Frecuencia respiratoria (rpm)", value=(datos_examen_prev.get("triaje", {}).get("fr") or ""))
                obs_triaje = st.text_area("Observaciones (Triaje)", value=(datos_examen_prev.get("triaje", {}).get("obs") or ""))
                datos_examen["triaje"] = {"sat_o2": sat, "fc": fc, "fr": fr, "obs": obs_triaje}

            with st.expander("🎧 Audiometría", expanded=False):
                od = st.text_input("Oído derecho (resumen)", value=(datos_examen_prev.get("audiometria", {}).get("od") or ""))
                oi = st.text_input("Oído izquierdo (resumen)", value=(datos_examen_prev.get("audiometria", {}).get("oi") or ""))
                obs_aud = st.text_area("Observaciones (Audiometría)", value=(datos_examen_prev.get("audiometria", {}).get("obs") or ""))
                datos_examen["audiometria"] = {"od": od, "oi": oi, "obs": obs_aud}

            with st.expander("💪 Osteomuscular", expanded=False):
                columna = st.selectbox("Columna", ["Normal", "Dolor", "Limitación"], index=["Normal","Dolor","Limitación"].index(datos_examen_prev.get("osteomuscular", {}).get("columna") or "Normal"))
                hombro = st.selectbox("Hombros", ["Normal", "Dolor", "Limitación"], index=["Normal","Dolor","Limitación"].index(datos_examen_prev.get("osteomuscular", {}).get("hombros") or "Normal"))
                rodilla = st.selectbox("Rodillas", ["Normal", "Dolor", "Limitación"], index=["Normal","Dolor","Limitación"].index(datos_examen_prev.get("osteomuscular", {}).get("rodillas") or "Normal"))
                obs_ost = st.text_area("Observaciones (Osteomuscular)", value=(datos_examen_prev.get("osteomuscular", {}).get("obs") or ""))
                datos_examen["osteomuscular"] = {"columna": columna, "hombros": hombro, "rodillas": rodilla, "obs": obs_ost}

            st.markdown("### ✅ Dictamen de Aptitud")
            aptitud_map = {
                "APTO": "apto",
                "NO APTO": "no_apto",
                "APTO CON RESTRICCIONES": "apto_con_restriccion",
            }
            apt_label_default = "APTO"
            inv = {v:k for k,v in aptitud_map.items()}
            if historia_prev.get("aptitud") in inv:
                apt_label_default = inv[historia_prev.get("aptitud")]

            apt_label = st.selectbox("Aptitud", list(aptitud_map.keys()), index=list(aptitud_map.keys()).index(apt_label_default))
            restricciones = ""
            if apt_label == "APTO CON RESTRICCIONES":
                restricciones = st.text_area("Restricciones", value=(datos_examen_prev.get("restricciones") or ""))

            st.markdown("### 🧠 Conclusión")
            conclusion = st.text_area("Conclusión médica", value=historia_prev.get("conclusion_medica") or "", height=120)

            submitted = st.form_submit_button("💾 Guardar (sin firmar)")
            firmar = st.form_submit_button("🖊️ Finalizar y Firmar (genera PDF y envía correo)", type="primary")

        # Acciones post-form
        if submitted or firmar:
            # Guardado en BD
            if apt_label == "APTO CON RESTRICCIONES":
                datos_examen["restricciones"] = restricciones

            payload = {
                "admision_id": admision_id,
                "medico_id": user["id"],
                "presion_arterial": presion.strip() if presion else None,
                "temperatura": temp if temp > 0 else None,
                "peso_kg": peso if peso > 0 else None,
                "talla_cm": talla if talla > 0 else None,
                "imc": imc if imc > 0 else imc_auto,
                "datos_examen": datos_examen,  # JSONB
                "conclusion_medica": conclusion.strip() if conclusion else None,
                "aptitud": aptitud_map[apt_label],
                "fecha_cierre": dt.datetime.now().isoformat() if firmar else None,
            }

            try:
                upsert_historia_clinica(payload)
                st.success("Historia clínica guardada en Supabase ✅")
            except Exception as e:
                st.error(f"Error guardando historia clínica: {e}")
                return

            # Si firma, avanzamos estado + disparamos n8n
            if firmar:
                try:
                    # Estado sugerido: resultados_listos (tu enum lo permite)
                    update_admision_estado(admision_id, "resultados_listos")
                except Exception:
                    pass

                # Buscar factura para enviar boleta (si existe)
                factura = None
                try:
                    factura = get_factura_by_admision(admision_id)
                except Exception:
                    factura = None

                # Disparar n8n
                if not N8N_WEBHOOK_MEDICO_URL:
                    st.warning("No hay N8N_WEBHOOK_MEDICO_URL configurado. Se guardó todo, pero no se envió correo.")
                else:
                    # Email destino: paciente -> empresa -> override
                    email_to = p.get("email") or emp.get("contacto_email") or ""
                    try:
                        r = requests.post(
                            N8N_WEBHOOK_MEDICO_URL,
                            json={
                                "admision_id": admision_id,
                                "factura_id": (factura or {}).get("id"),
                                "email_to": email_to,
                            },
                            timeout=20,
                        )
                        if 200 <= r.status_code < 300:
                            st.success("Workflow n8n disparado ✔️ (PDFs + correo)")
                        else:
                            st.error(f"n8n respondió {r.status_code}: {r.text}")
                    except Exception as e:
                        st.error(f"No se pudo llamar a n8n: {e}")

                st.toast("Proceso finalizado ✅")
                st.rerun()

    # =========================
    # 3) MIS RESULTADOS
    # =========================
    with tab_mis:
        st.subheader("Mis Resultados (Historias que cerré)")
        rows = get_historia_by_medico(user["id"])
        if not rows:
            st.info("Aún no tienes historias cerradas.")
        else:
            st.dataframe(rows, use_container_width=True, hide_index=True)
