import streamlit as st
from db import get_paciente_by_usuario_id, list_facturas_by_paciente_id, build_boleta_pdf_bytes, create_stripe_checkout_session, mark_factura_pagada
import os
import base64

def render(user):
    st.title("Panel paciente")
    st.write(f"Bienvenido {user['nombre']}")
    tabs = st.tabs(["Resumen", "Billing"])

    with tabs[0]:
        st.write("Resultados y certificados")

    with tabs[1]:
        st.subheader("Facturación")
        paciente = get_paciente_by_usuario_id(user["id"])
        if not paciente:
            st.info("Aún no tienes un perfil de paciente vinculado")
            return
        facturas = list_facturas_by_paciente_id(paciente["id"])
        if not facturas:
            st.write("No hay facturas")
            return
        for f in facturas:
            col1, col2, col3, col4 = st.columns([3,2,2,3])
            col1.write(f"{f['numero_serie']} - {f['fecha_emision']}")
            col2.write(f"S/ {float(f['monto_total']):.2f}")
            col3.write(f["estado_pago"])
            if f["estado_pago"] == "pagado":
                pdf_bytes = build_boleta_pdf_bytes(f, paciente)
                b64 = base64.b64encode(pdf_bytes).decode("utf-8")
                url = f"data:application/pdf;base64,{b64}"
                col4.markdown(f"<a href=\"{url}\" target=\"_blank\">Ver boleta PDF</a>", unsafe_allow_html=True)
            else:
                sid_v = st.query_params.get("sid")
                sid = sid_v[0] if isinstance(sid_v, list) else sid_v
                base_url = os.getenv("STRIPE_BASE_URL", "http://localhost:8501")
                success_url = f"{base_url}?stripe=success&factura_id={f['id']}" + (f"&sid={sid}" if sid else "")
                url = create_stripe_checkout_session(f["id"], customer_email=paciente.get("email") or None, success_url=success_url)
                print(url)
                if url:
                    col4.markdown(f"[Pagar con Stripe]({url})")
                else:
                    col4.write("Configura STRIPE_SECRET_KEY para habilitar pagos")
