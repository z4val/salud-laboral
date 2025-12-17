import streamlit as st
from db import (
    pacientes_atendidos_last_30_days,
    ingresos_mes,
    list_users,
    add_user,
    delete_user,
    list_inventario,
    add_inventario,
    update_inventario_stock,
    delete_inventario,
    create_paciente,
    list_empresas,
    dashboard_counts,
)
import io
import base64
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from reportlab.lib import colors

def render(user):
    st.title("Panel admin")
    st.write(f"Bienvenido {user['nombre']}")
    t1, t2, t3 = st.tabs(["Dashboard", "Usuarios", "Inventario"])

    with t1:
        col1, col2, col3 = st.columns(3)
        counts = dashboard_counts()
        col1.metric("Usuarios", counts["usuarios"])
        col2.metric("Empresas", counts["empresas"])
        col3.metric("Inventario", counts["inventario"])

        colA, colB = st.columns(2)
        with colA:
            st.subheader("Pacientes atendidos (30 días)")
            datos = pacientes_atendidos_last_30_days()
            xs = [d["dia"] for d in datos]
            ys = [d["total"] for d in datos]
            st.scatter_chart({"dia": xs, "total": ys}, x="dia", y="total")
        with colB:
            st.subheader("Ingresos del mes")
            ing = ingresos_mes()
            st.metric("Emitido", f"{ing['emitido']:.2f}")
            st.metric("Pagado", f"{ing['pagado']:.2f}")
            diarios = [float(d["total"]) for d in ing["diario"]]
            st.bar_chart(diarios)
        buf = io.BytesIO()
        c = canvas.Canvas(buf, pagesize=A4)
        w, h = A4
        m = 50
        cw = w - 2 * m
        ch = (h - 3 * m) / 2

        def _to_float(v):
            try:
                return float(v)
            except Exception:
                return 0.0

        def _draw_axes(cnv, ox, oy, aw, ah, xlabel, ylabel):
            cnv.setStrokeColor(colors.black)
            cnv.line(ox, oy, ox + aw, oy)
            cnv.line(ox, oy, ox, oy + ah)
            cnv.setFont("Helvetica", 10)
            cnv.drawString(ox + aw / 2 - 20, oy - 20, xlabel)
            cnv.drawString(ox + 6, oy + ah + 6, ylabel)

        def _draw_scatter(cnv, ys, labels, title, ox, oy, aw, ah):
            if not ys:
                max_y = 1.0
            else:
                max_y = max([_to_float(v) for v in ys]) or 1.0
            n = len(ys)
            _draw_axes(cnv, ox, oy, aw, ah, "Fecha", "Pacientes")
            cnv.setStrokeColor(colors.lightgrey)
            cnv.setFont("Helvetica", 8)
            for t in range(5):
                val = (max_y * t) / 4.0
                ytick = oy + (val / max_y) * ah
                cnv.line(ox, ytick, ox + aw, ytick)
                cnv.setFillColor(colors.black)
                cnv.drawString(ox - 32, ytick - 3, f"{int(val)}")
            step_idx = max(1, n // 6) if n > 0 else 1
            for i in range(0, n, step_idx):
                xlab = ox + (i / max(1, n - 1)) * aw
                lab = str(labels[i])[:10]
                cnv.drawString(xlab - 10, oy - 32, lab)
            cnv.setFillColor(colors.HexColor("#1f77b4"))
            for i, val in enumerate(ys):
                x = ox + (i / max(1, n - 1)) * aw
                y = oy + (_to_float(val) / max_y) * ah
                cnv.circle(x, y, 3, fill=1, stroke=0)
            cnv.setFillColor(colors.black)
            cnv.setFont("Helvetica-Bold", 12)
            cnv.drawString(ox, oy + ah + 16, title)

        def _draw_bars(cnv, vals, labels, title, ox, oy, aw, ah):
            if not vals:
                max_v = 1.0
            else:
                max_v = max([_to_float(v) for v in vals]) or 1.0
            n = len(vals)
            step = aw / max(1, n)
            bw = max(6, step * 0.6)
            _draw_axes(cnv, ox, oy, aw, ah, "Fecha", "Ingresos (S/)")
            cnv.setStrokeColor(colors.lightgrey)
            cnv.setFont("Helvetica", 8)
            for t in range(5):
                val = (max_v * t) / 4.0
                ytick = oy + (val / max_v) * ah
                cnv.line(ox, ytick, ox + aw, ytick)
                cnv.setFillColor(colors.black)
                cnv.drawString(ox - 40, ytick - 3, f"{val:.0f}")
            step_idx = max(1, n // 6) if n > 0 else 1
            for i in range(0, n, step_idx):
                xlab = ox + i * step
                lab = str(labels[i])[:10]
                cnv.drawString(xlab - 10, oy - 32, lab)
            cnv.setFillColor(colors.HexColor("#ff7f0e"))
            for i, val in enumerate(vals):
                x = ox + i * step
                hbar = (_to_float(val) / max_v) * ah
                cnv.rect(x, oy, bw, hbar, fill=1, stroke=0)
                if n <= 30:
                    cnv.setFillColor(colors.black)
                    cnv.setFont("Helvetica", 7)
                    cnv.drawString(x, oy + hbar + 4, f"{_to_float(val):.0f}")
            cnv.setFillColor(colors.black)
            cnv.setFont("Helvetica-Bold", 12)
            cnv.drawString(ox, oy + ah + 16, title)

        datos = pacientes_atendidos_last_30_days()
        ys1 = [d["total"] for d in datos]
        labels1 = [str(d["dia"]) for d in datos]
        _draw_scatter(c, ys1, labels1, "Pacientes atendidos (30 días)", m, m + ch + m, cw, ch)

        ing = ingresos_mes()
        di = ing.get("diario", [])
        vals2 = [d["total"] for d in di]
        labels2 = [str(d.get("dia", "")) for d in di]
        _draw_bars(c, vals2, labels2, "Ingresos diarios del mes", m, m, cw, ch)

        c.showPage()
        c.save()
        buf.seek(0)
        pdf_b64 = base64.b64encode(buf.getvalue()).decode("utf-8")
        pdf_url = f"data:application/pdf;base64,{pdf_b64}"
        st.markdown(f"<a href=\"{pdf_url}\" download=\"graficos.pdf\" target=\"_blank\">Exportar gráficos en PDF</a>", unsafe_allow_html=True)

    with t2:
        st.subheader("Gestión de usuarios")
        users = list_users()
        st.table(users)
        def _html_table(data):
            if not data:
                return "<table></table>"
            cols = list(data[0].keys())
            rows = ["<tr>" + "".join([f"<th>{c}</th>" for c in cols]) + "</tr>"]
            for r in data:
                rows.append("<tr>" + "".join([f"<td>{r.get(c,'')}</td>" for c in cols]) + "</tr>")
            return "<html><head><meta charset='utf-8'></head><body><table border='1'>" + "".join(rows) + "</table></body></html>"
        html_users = _html_table(users)
        users_b64 = base64.b64encode(html_users.encode("utf-8")).decode("utf-8")
        users_url = f"data:application/vnd.ms-excel;base64,{users_b64}"
        st.markdown(f"<a href=\"{users_url}\" download=\"usuarios.xls\" target=\"_blank\">Exportar usuarios a Excel</a>", unsafe_allow_html=True)
        st.divider()
        st.subheader("Añadir usuario")
        with st.form("add_user"):
            nombre = st.text_input("Nombre completo")
            email = st.text_input("Correo")
            password = st.text_input("Clave", type="password")
            rol = st.selectbox("Rol", ["admin", "admision", "medico", "laboratorio", "paciente"])
            dni = nombres = apellidos = fecha_nac = telefono = email_pac = None
            emp_id = None
            if rol == "paciente":
                st.markdown("Datos del paciente")
                dni = st.text_input("DNI")
                nombres = st.text_input("Nombres")
                apellidos = st.text_input("Apellidos")
                fecha_nac = st.date_input("Fecha de nacimiento")
                telefono = st.text_input("Teléfono", value="")
                email_pac = st.text_input("Email paciente", value=email)
                emp_options = ["Sin empresa"]
                empresas = list_empresas()
                emp_options += [f"{e['id']} - {e['razon_social']}" for e in empresas]
                emp_sel = st.selectbox("Empresa", emp_options)
                if emp_sel != "Sin empresa":
                    emp_id = int(emp_sel.split(" - ")[0])
            submit = st.form_submit_button("Crear")
            if submit and nombre and email:
                if rol == "paciente":
                    if not (dni and nombres and apellidos and fecha_nac):
                        st.error("Completa DNI, nombres, apellidos y fecha de nacimiento")
                        st.stop()
                    from db import create_paciente_with_user
                    create_paciente_with_user(
                        dni,
                        nombres,
                        apellidos,
                        fecha_nac,
                        emp_id,
                        telefono or None,
                        email_pac or None,
                        nombre_usuario=nombre,
                    )
                    st.success("Usuario y paciente creado")
                    st.rerun()
                else:
                    uid = add_user(nombre, email, password, rol)
                    st.success("Usuario creado")
                    st.rerun()
        st.divider()
        st.subheader("Eliminar usuario")
        if users:
            user_ids = [u["id"] for u in users]
            uid = st.selectbox("Usuario a eliminar", user_ids)
            if st.button("Eliminar", type="primary"):
                delete_user(uid)
                st.success("Usuario eliminado")
                st.rerun()

    with t3:
        st.subheader("Inventario")
        items = list_inventario()
        st.table(items)
        html_items = _html_table(items)
        items_b64 = base64.b64encode(html_items.encode("utf-8")).decode("utf-8")
        items_url = f"data:application/vnd.ms-excel;base64,{items_b64}"
        st.markdown(f"<a href=\"{items_url}\" download=\"inventario.xls\" target=\"_blank\">Exportar inventario a Excel</a>", unsafe_allow_html=True)
        st.divider()
        st.subheader("Añadir insumo")
        with st.form("add_item"):
            nombre = st.text_input("Nombre")
            stock = st.number_input("Stock", min_value=0, value=0)
            minimo = st.number_input("Stock mínimo", min_value=0, value=5)
            unidad = st.text_input("Unidad")
            submit = st.form_submit_button("Agregar")
            if submit and nombre and unidad:
                add_inventario(nombre, int(stock), int(minimo), unidad)
                st.success("Insumo agregado")
                st.rerun()
        st.divider()
        st.subheader("Actualizar stock")
        if items:
            item_ids = [i["id"] for i in items]
            iid = st.selectbox("Item", item_ids)
            nuevo_stock = st.number_input("Nuevo stock", min_value=0, value=0)
            if st.button("Actualizar"):
                update_inventario_stock(iid, int(nuevo_stock))
                st.success("Stock actualizado")
                st.rerun()
        st.divider()
        st.subheader("Eliminar insumo")
        if items:
            iid_del = st.selectbox("Item a eliminar", [i["id"] for i in items], key="del_item")
            if st.button("Eliminar insumo"):
                delete_inventario(iid_del)
                st.success("Insumo eliminado")
                st.rerun()
