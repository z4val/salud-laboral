import streamlit as st
from db import list_pacientes, count_pacientes, create_paciente, list_empresas, set_paciente_empresa, create_admision, create_factura, emitir_ticket_n8n

def render(user):
    st.title("Panel admisión")
    st.write(f"Bienvenido {user['nombre']}")

    tab_home, tab_adm, tab_checkin, tab_caja = st.tabs(["Home", "Admisión", "Check-In", "Caja"])

    with tab_home:
        st.subheader("Bienvenido")
        sel = st.session_state.get("adm_paciente")
        if sel:
            st.write(f"Paciente seleccionado: {sel['dni']} - {sel['nombres']} {sel['apellidos']}")
        else:
            st.write("Sin paciente seleccionado")

    with tab_adm:
        st.subheader("Buscar paciente por DNI")
        q = st.text_input("DNI", key="dni_busqueda")
        page_size = st.selectbox("Filas por página", [5,10,20], index=1)
        total = count_pacientes(q)
        pages = max(1, (total + page_size - 1) // page_size)
        page = st.number_input("Página", min_value=1, max_value=pages, value=1)
        offset = (page - 1) * page_size
        pacientes = list_pacientes(q, offset, page_size)
        st.table(pacientes)
        if pacientes:
            ids = [p["id"] for p in pacientes]
            pid = st.selectbox("Seleccionar paciente", ids)
            if st.button("Usar paciente"):
                p = next(x for x in pacientes if x["id"] == pid)
                st.session_state["adm_paciente"] = p
                st.success("Paciente seleccionado")

        st.divider()
        st.subheader("Crear paciente")
        with st.form("crear_paciente"):
            dni = st.text_input("DNI")
            nombres = st.text_input("Nombres")
            apellidos = st.text_input("Apellidos")
            fecha_nac = st.date_input("Fecha de nacimiento")
            telefono = st.text_input("Teléfono", value="")
            email = st.text_input("Email", value="")
            nombre_usuario = st.text_input("Nombre usuario (por defecto nombres y apellidos)", value=f"{nombres} {apellidos}")
            emp_all = list_empresas()
            emp_options = ["Sin empresa"] + [f"{e['id']} - {e['razon_social']}" for e in emp_all]
            emp_sel = st.selectbox("Empresa", emp_options)
            submit = st.form_submit_button("Crear")
            if submit and dni and nombres and apellidos and fecha_nac:
                emp_id = None
                if emp_sel != "Sin empresa":
                    emp_id = int(emp_sel.split(" - ")[0])
                from db import create_paciente_with_user
                create_paciente_with_user(
                    dni,
                    nombres,
                    apellidos,
                    fecha_nac,
                    emp_id,
                    telefono or None,
                    email or None,
                    nombre_usuario or None,
                )
                st.success("Usuario y paciente creado")
                st.rerun()

    with tab_checkin:
        st.subheader("Registrar admisión")
        p = st.session_state.get("adm_paciente")
        if not p:
            st.info("Selecciona primero un paciente en la pestaña Admisión")
        else:
            tipos = ["Pre-ocupacional", "Periódico", "Retiro"]
            tipo = st.selectbox("Tipo de examen", tipos)
            empresas = list_empresas()
            emp_sel = st.selectbox("Empresa", [f"{e['id']} - {e['razon_social']}" for e in empresas])
            if st.button("Crear admisión"):
                emp_id = int(emp_sel.split(" - ")[0])
                set_paciente_empresa(p["id"], emp_id)
                adm_id = create_admision(p["id"], user["id"], tipo)
                st.session_state["adm_admision_id"] = adm_id
                st.success(f"Admisión creada: {adm_id}")

    with tab_caja:
        st.subheader("Caja")
        adm_id = st.session_state.get("adm_admision_id")
        p = st.session_state.get("adm_paciente")
        if not adm_id or not p:
            st.info("Crea la admisión antes de registrar la factura")
        else:
            monto = st.number_input("Monto a pagar", min_value=0.0, value=0.0, step=1.0)
            estado = st.selectbox("Estado", ["pendiente", "pagado"]) 
            if st.button("Registrar factura"):
                factura = create_factura(adm_id, monto, estado)
                st.session_state["adm_factura_id"] = factura["id"]
                st.success(f"Factura registrada: {factura['numero_serie']}")
            fid = st.session_state.get("adm_factura_id")
            if fid:
                if st.button("Emitir ticket"):
                    ok = emitir_ticket_n8n(fid, p.get("email") or "")
                    if ok:
                        st.success("Ticket emitido")
                    else:
                        st.error("No se pudo emitir ticket")
