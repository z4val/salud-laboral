import streamlit as st
from auth import login
from views import admin, admision, medico, laboratorio, paciente
from db import mark_factura_pagada
from session_store import load_user, delete_sid

st.set_page_config(page_title="Salud Laboral", page_icon="🩺", layout="wide")

def route(user):
    role = user["rol"]
    if role == "admin":
        admin.render(user)
    elif role == "admision":
        admision.render(user)
    elif role == "medico":
        medico.render(user)
    elif role == "laboratorio":
        laboratorio.render(user)
    elif role == "paciente":
        paciente.render(user)
    else:
        st.write("Rol no soportado")

def _get_param(params, key):
    v = params.get(key)
    if v is None:
        return None
    return v[0] if isinstance(v, list) else v

def main():
    params = st.query_params
    sid = _get_param(params, "sid")
    stripe = _get_param(params, "stripe")
    fid_str = _get_param(params, "factura_id")
    if stripe == "success" and fid_str and not st.session_state.get("stripe_marked"):
        try:
            fid = int(fid_str)
            mark_factura_pagada(fid)
            st.session_state["stripe_marked"] = True
            st.success("Pago registrado exitosamente")
            st.query_params.clear()
            if sid:
                st.query_params.update({"sid": sid})
        except Exception:
            st.error("No se pudo registrar el pago")
    user = st.session_state.get("user")
    if not user and sid:
        u = load_user(sid)
        if u:
            st.session_state["user"] = u
            user = u
    if not user:
        login()
    else:
        with st.sidebar:
            st.markdown("🩺 **Salud Laboral**")
            st.markdown(f"👤 **{user['nombre']}**")
            st.markdown(f"🛡️ **{str(user['rol']).capitalize()}**")
            st.divider()
            if st.button("Cerrar sesión"):
                if sid:
                    delete_sid(sid)
                st.session_state.clear()
                st.query_params.clear()
                st.rerun()
        route(user)

if __name__ == "__main__":
    main()
