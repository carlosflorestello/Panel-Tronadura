"""Panel de supervisión — Tronadura (solo lectura).
Se ejecuta con:  streamlit run panel.py
Configuración en .streamlit/secrets.toml (ver secrets.toml.example)."""
import io
import pandas as pd
import streamlit as st
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import datos as D

st.set_page_config(page_title="Supervisión · Tronadura", page_icon="🎯", layout="wide")


@st.cache_data(ttl=60, show_spinner="Actualizando datos…")
def cargar(url: str, clave: str, pin: str):
    c = D.Cliente(url, clave)
    c.entrar("supervision", pin)
    raw = c.bajar_todo()
    return raw


def puerta():
    """Pide la clave del panel. Se guarda solo en esta sesión del navegador."""
    if st.session_state.get("ok"):
        return True
    st.title("🎯 Supervisión · Tronadura")
    pin = st.text_input("Clave de supervisión", type="password")
    if st.button("Entrar") and pin:
        try:
            cargar(st.secrets["SUPABASE_URL"], st.secrets["SUPABASE_KEY"], pin)
            st.session_state["ok"], st.session_state["pin"] = True, pin
            st.rerun()
        except PermissionError as e:
            st.error(str(e))
        except Exception as e:
            st.error(f"No se pudo conectar: {e}")
    return False


def barra(pct: float):
    return f"{pct:.0f}%"


def mapa(t, plano, area):
    ea = D.estado_actual(t)
    d = ea[ea["plano"] == plano]
    es = t["estados"][t["estados"]["area"] == area]
    col = dict(zip(es["estado"], es["color"]))
    base = es.sort_values("orden")["estado"].iloc[0] if len(es) else ""
    fig, ax = plt.subplots(figsize=(7, 6))
    fig.patch.set_facecolor("#0f172a"); ax.set_facecolor("#0f172a")
    est = d[area].replace("", base)
    ax.scatter(d["este"], d["norte"], s=26, c=[col.get(e, "#6b7280") for e in est], edgecolors="#0b1220", linewidths=.4)
    if area == "tronadura":
        con = d[d[area].map(D.norm) == "con avance"]
        for _, r in con.iterrows():
            ax.add_patch(plt.Circle((r["este"], r["norte"]), 20, color="#fb923c", alpha=.10, lw=0))
    ax.set_aspect("equal"); ax.tick_params(colors="#94a3b8", labelsize=7)
    for s in ax.spines.values(): s.set_color("#334155")
    handles = [plt.Line2D([], [], marker="o", ls="", color=col[e], label=e) for e in col]
    ax.legend(handles=handles, loc="upper right", fontsize=7, facecolor="#0f172a", labelcolor="#e2e8f0", edgecolor="#334155")
    return fig


def descarga(df: pd.DataFrame, nombre: str):
    st.download_button("⬇ Descargar CSV", df.to_csv(index=False).encode("utf-8-sig"), nombre, "text/csv")


if not puerta():
    st.stop()

raw = cargar(st.secrets["SUPABASE_URL"], st.secrets["SUPABASE_KEY"], st.session_state["pin"])
t = D.tablas(raw)
kp = D.kpi_planos(t)

with st.sidebar:
    st.header("🎯 Supervisión")
    if st.button("🔄 Actualizar ahora"):
        cargar.clear(); st.rerun()
    st.caption("Los datos se refrescan solos cada 60 s. Panel de solo lectura.")
    if st.button("Salir"):
        st.session_state.clear(); st.rerun()

st.title("Supervisión de avance de pozos")
if kp.empty:
    st.info("Todavía no hay planos vigentes cargados.")
    st.stop()

g = D.resumen_global(kp)
c = st.columns(6)
c[0].metric("Planos vigentes", g["planos"])
c[1].metric("Pozos", g["pozos"])
c[2].metric("Metros planificados", f"{g['metros']:,.0f}".replace(",", "."))
c[3].metric("Perforación", barra(g["perforacion_pct"]))
c[4].metric("Geología (muestreados)", barra(g["muestreados_pct"]))
c[5].metric("Tronadura (con avance)", barra(g["tronadura_pct"]))

tab0, tabT, tab1, tab2, tab3, tab4, tab5 = st.tabs(["🧪 Brecha de muestreo", "🕗 Turnos y grupos", "📋 Resumen por plano", "🗺 Mapa", "⚠ Alertas", "📈 Actividad", "ℹ Cómo se calcula"])

with tab0:
    rb = D.resumen_brecha(t)
    tot_p, tot_pe = int(rb["perforados"].sum()), int(rb["pendientes"].sum())
    a, b, c = st.columns(3)
    a.metric("Perforados (informa Perforación)", tot_p)
    b.metric("Con geología resuelta (informa Geología)", tot_p - tot_pe)
    c.metric("Pendientes de muestreo", tot_pe)
    st.dataframe(rb.rename(columns={"nombre": "Plano", "perforados": "Perforados", "con_geologia_resuelta": "Resueltos", "pendientes": "Pendientes", "pendientes_pct": "% pendiente"})[["Plano", "Perforados", "Resueltos", "Pendientes", "% pendiente"]], hide_index=True, use_container_width=True)
    br = D.brecha_muestreo(t)
    if br.empty:
        st.success("Sin pozos pendientes de muestreo.")
    else:
        st.subheader("Pozos pendientes")
        st.dataframe(br, hide_index=True, use_container_width=True)
        descarga(br, "pendientes_muestreo.csv")
    st.caption("Pendiente = Perforación lo marcó con avance y Geología aún no lo resuelve.")

with tabT:
    st.subheader("Cierre de cada turno")
    st.caption("Al terminar cada turno (día 08:00-20:00, noche 20:00-08:00): pozos que perforó Perforación, pozos que resolvió Geología y pendientes de muestreo.")
    bc = D.brecha_cierre_turno(t)
    if bc.empty:
        st.info("Aún no hay historial de marcas. Aparece desde que la app v5 empiece a registrar.")
    else:
        v = bc.rename(columns={"fecha_turno": "Fecha", "turno": "Turno", "grupo_programado": "Grupo programado", "perforados_turno": "Perforados en el turno", "resueltos_turno": "Resueltos por Geología", "pendientes_cierre": "Pendientes al cierre", "turno_abierto": "Turno abierto"})
        st.dataframe(v, hide_index=True, use_container_width=True)
        st.bar_chart(bc.assign(turno_id=bc["fecha_turno"] + " " + bc["turno"]).set_index("turno_id")[["pendientes_cierre"]].iloc[::-1])
        descarga(v, "cierre_turnos.csv")
    st.subheader("Muestreo por turno y grupo")
    mt = D.muestreo_por_turno(t)
    if mt.empty:
        st.info("Todavía no hay muestreos con grupo registrado.")
    else:
        mv = mt.rename(columns={"fecha_turno": "Fecha", "turno": "Turno", "grupo": "Grupo", "pozos": "Pozos resueltos", "grupo_programado": "Grupo programado", "coincide": "Coincide con el programa"})
        st.dataframe(mv, hide_index=True, use_container_width=True)
        por_grupo = mt.groupby("grupo", dropna=False)["pozos"].sum().rename("Pozos resueltos").reset_index().rename(columns={"grupo": "Grupo"})
        st.bar_chart(por_grupo.set_index("Grupo"))
        st.caption("Cuenta el primer momento en que cada pozo quedó resuelto; repintar un pozo no lo cuenta de nuevo. 'Grupo' vacío = marca hecha sin grupo (app anterior a v5).")

with tab1:
    v = kp.rename(columns={
        "nombre": "Plano", "banco": "Banco", "version": "Versión", "pozos": "Pozos", "metros": "Metros",
        "pozos_largos": "Pozos largos", "ya_no_vienen": "Ya no vienen",
        "perforacion_pct": "Perforación %", "geologia_pct": "Geología %", "muestreados_pct": "Muestreados %",
        "tronadura_pct": "Tronadura %"})
    cols = ["Plano", "Banco", "Versión", "Pozos", "Metros", "Pozos largos", "Perforación %", "Geología %", "Muestreados %", "Tronadura %", "Ya no vienen"]
    st.dataframe(v[cols], hide_index=True, use_container_width=True,
                 column_config={k: st.column_config.ProgressColumn(k, min_value=0, max_value=100, format="%.0f%%")
                                for k in ["Perforación %", "Geología %", "Muestreados %", "Tronadura %"]})
    descarga(v[cols], "resumen_planos.csv")
    st.subheader("Por banco")
    b = kp.groupby("banco").agg(Planos=("plano", "count"), Pozos=("pozos", "sum"), Metros=("metros", "sum"),
                                 Perforados=("perforacion_pozos", "sum"), Muestreados=("muestreados", "sum"),
                                 Tronadura=("con_avance_tronadura", "sum")).reset_index()
    for k in ["Perforados", "Muestreados", "Tronadura"]:
        b[k + " %"] = (100 * b[k] / b["Pozos"]).round(1)
    st.dataframe(b, hide_index=True, use_container_width=True)

with tab2:
    a, b2 = st.columns([1, 1])
    plano = a.selectbox("Plano", kp["plano"], format_func=lambda x: f"{kp.set_index('plano').loc[x, 'nombre']} · banco {kp.set_index('plano').loc[x, 'banco']}")
    area = b2.selectbox("Capa", D.AREAS_PINTAN, index=2, format_func=lambda x: D.NOMBRE_AREA[x])
    l, r = st.columns([3, 2])
    l.pyplot(mapa(t, plano, area))
    dist = D.distribucion_estados(t, area, plano)
    r.dataframe(dist[["estado", "pozos"]], hide_index=True, use_container_width=True)
    if area == "tronadura":
        r.caption("El halo naranja marca 20 m alrededor de cada pozo con avance.")

with tab3:
    al = D.alertas(t)
    if al.empty:
        st.success("Sin alertas.")
    else:
        resumen = al.groupby("alerta").size().rename("Pozos").reset_index()
        st.dataframe(resumen, hide_index=True, use_container_width=True)
        tipo = st.selectbox("Ver detalle", ["(todas)"] + list(resumen["alerta"]))
        det = al if tipo == "(todas)" else al[al["alerta"] == tipo]
        st.dataframe(det, hide_index=True, use_container_width=True)
        descarga(det, "alertas.csv")

with tab4:
    act = D.actividad_diaria(t)
    if act.empty:
        st.info("Aún no hay marcas.")
    else:
        act = act.rename(columns=D.NOMBRE_AREA)
        st.bar_chart(act)
        st.caption("Pozos cuya última marca de cada área cayó en ese día.")
        st.dataframe(D.ultima_actividad(t), hide_index=True)

with tab5:
    st.markdown(open("DEFINICIONES.md", encoding="utf-8").read() if __import__("os").path.exists("DEFINICIONES.md") else "Ver DEFINICIONES.md")
