import streamlit as st

def render(user):
    st.title("Panel laboratorio")
    st.write(f"Bienvenido {user['nombre']}")
    st.write("Resultados de laboratorio")
