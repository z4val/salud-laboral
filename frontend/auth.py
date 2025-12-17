import streamlit as st
from db import authenticate_user
from session_store import save_user
import uuid

def login():
    c1, c2, c3 = st.columns([3, 2, 3])
    with c2:
        st.title("Ingreso")
        st.markdown("Bienvenido a Salud Laboral 🩺, por favor ingrese sus credenciales")
        with st.form("login"):
            email = st.text_input("Correo")
            password = st.text_input("Clave", type="password")
            submit = st.form_submit_button("Entrar")
            if submit:
                user = authenticate_user(email, password)
                if user:
                    sid = uuid.uuid4().hex
                    save_user(sid, user)
                    st.query_params.update({"sid": sid})
                    st.session_state["user"] = user
                    st.rerun()
                else:
                    st.error("Credenciales inválidas")
