"""Capa de datos del panel de supervisión (solo lectura).

Habla con Supabase únicamente por las mismas funciones RPC que usa la app
(login + bajar_todo). No escribe nada. Aquí no hay nada de Streamlit, para
poder probarlo con pandas solo.
"""
from __future__ import annotations
import unicodedata
import pandas as pd
import requests

TZ = "America/Santiago"
AREAS_PINTAN = ["perforacion", "geologia", "tronadura"]
NOMBRE_AREA = {"perforacion": "Perforación", "geologia": "Geología", "tronadura": "Tronadura"}
LARGO_ALARGUE_M = 30.0   # pozos de este largo o más se cuentan como "largos"


def norm(t: str) -> str:
    t = unicodedata.normalize("NFD", str(t or ""))
    return "".join(c for c in t if unicodedata.category(c) != "Mn").strip().lower()


# ---------------------------------------------------------------- Supabase
class Cliente:
    def __init__(self, url: str, clave: str, timeout: int = 30):
        self.url = url.rstrip("/")
        self.h = {"apikey": clave, "Content-Type": "application/json"}
        if clave.startswith("eyJ"):          # clave antigua (JWT); la nueva sb_publishable_ no lleva Authorization
            self.h["Authorization"] = "Bearer " + clave
        self.timeout = timeout
        self.token = None

    def rpc(self, nombre: str, **args):
        r = requests.post(f"{self.url}/rest/v1/rpc/{nombre}", json=args, headers=self.h, timeout=self.timeout)
        if r.status_code >= 400:
            try:
                msg = r.json().get("message", r.text)
            except Exception:
                msg = r.text
            raise RuntimeError(msg)
        return r.json()

    def entrar(self, area: str, pin: str):
        r = self.rpc("login", p_area=area, p_pin=pin)
        if not r.get("ok"):
            raise PermissionError(r.get("error", "Clave incorrecta"))
        self.token = r["token"]
        return r

    def bajar_todo(self) -> dict:
        return self.rpc("bajar_todo", p_token=self.token)


# ---------------------------------------------------------------- Tablas
def tablas(raw: dict) -> dict[str, pd.DataFrame]:
    """Convierte el JSON de bajar_todo en DataFrames listos para analizar."""
    pl = pd.DataFrame(raw.get("planos", []))
    if pl.empty:
        pl = pd.DataFrame(columns=["id", "nombre", "banco", "version", "actualizado", "pozos", "faltantes"])
    pl = pl.rename(columns={"id": "plano"})
    if "actualizado" in pl:
        pl["actualizado"] = pd.to_datetime(pl["actualizado"], unit="ms", utc=True).dt.tz_convert(TZ)

    po = pd.DataFrame(raw.get("pozos", []), columns=["p", "id", "e", "n", "l", "c", "v"]).rename(
        columns={"p": "plano", "id": "pozo", "e": "este", "n": "norte", "l": "largo", "c": "cota", "v": "vigente"})
    for c in ("este", "norte", "largo", "cota"):
        po[c] = pd.to_numeric(po[c], errors="coerce")

    es = pd.DataFrame(raw.get("estados", []), columns=["id", "area", "nombre", "color", "activo", "orden"]).rename(
        columns={"id": "estado_id", "nombre": "estado"})

    ma = pd.DataFrame(raw.get("marcas", []), columns=["p", "w", "a", "s", "t"]).rename(
        columns={"p": "plano", "w": "pozo", "a": "area", "s": "estado_id", "t": "ms"})
    ma["estado_id"] = pd.to_numeric(ma["estado_id"], errors="coerce")
    ma["cuando"] = pd.to_datetime(ma["ms"], unit="ms", utc=True).dt.tz_convert(TZ)
    ma = ma.sort_values("ms").drop_duplicates(["plano", "pozo", "area"], keep="last")   # una marca por pozo y área
    ma = ma.merge(es[["estado_id", "estado", "color", "orden"]], on="estado_id", how="left")

    # estado "base" de cada área = la opción activa de menor orden (Sin avance / No muestreado / Sin perforar)
    base = (es[es["activo"] == True].sort_values(["area", "orden", "estado_id"]).groupby("area").first()["estado_id"]
            if len(es) else pd.Series(dtype="int64"))
    ma["avance"] = ma["estado_id"].notna() & ~ma.apply(lambda r: base.get(r["area"]) == r["estado_id"], axis=1)
    return {"planos": pl, "pozos": po, "estados": es, "marcas": ma, "base": base.to_frame("estado_id")}


# ---------------------------------------------------------------- KPIs
def estado_actual(t: dict) -> pd.DataFrame:
    """Una fila por (plano, pozo) vigente con una columna por área: nombre del estado o '' si sin marca."""
    po = t["pozos"][t["pozos"]["vigente"] == True][["plano", "pozo", "este", "norte", "largo", "cota"]].copy()
    for a in AREAS_PINTAN:
        m = t["marcas"][t["marcas"]["area"] == a][["plano", "pozo", "estado", "avance", "cuando"]]
        m = m.rename(columns={"estado": a, "avance": a + "_avance", "cuando": a + "_cuando"})
        po = po.merge(m, on=["plano", "pozo"], how="left")
        po[a] = po[a].fillna("")
        po[a + "_avance"] = po[a + "_avance"].fillna(False).astype(bool)
    return po


def kpi_planos(t: dict) -> pd.DataFrame:
    """Resumen por plano: pozos, metros, y % de avance de cada área."""
    ea = estado_actual(t)
    filas = []
    for _, p in t["planos"].iterrows():
        d = ea[ea["plano"] == p["plano"]]
        n = len(d)
        fila = {
            "plano": p["plano"], "nombre": p["nombre"], "banco": p["banco"], "version": p["version"],
            "pozos": n, "metros": round(float(d["largo"].sum()), 1),
            "pozos_largos": int((d["largo"] >= LARGO_ALARGUE_M).sum()),
            "ya_no_vienen": int(p.get("faltantes", 0) or 0),
            "actualizado": p.get("actualizado"),
        }
        for a in AREAS_PINTAN:
            fila[a + "_pozos"] = int(d[a + "_avance"].sum())
            fila[a + "_pct"] = round(100 * fila[a + "_pozos"] / n, 1) if n else 0.0
        fila["muestreados"] = int((d["geologia"].map(norm) == "muestreado").sum())
        fila["muestreados_pct"] = round(100 * fila["muestreados"] / n, 1) if n else 0.0
        fila["con_avance_tronadura"] = int((d["tronadura"].map(norm) == "con avance").sum())
        filas.append(fila)
    return pd.DataFrame(filas)


def alertas(t: dict) -> pd.DataFrame:
    """Pozos que piden atención. Tipos:
    - 'Con avance de tronadura sin geología resuelta': se está tronando algo que geología no cerró.
    - 'Largo sin perforar': pozo de alargue sin avance de perforación.
    - 'Ya no viene en el plano': quedó huérfano tras una versión nueva."""
    ea = estado_actual(t)
    out = []
    tr = ea[(ea["tronadura"].map(norm) == "con avance") & (~ea["geologia_avance"])]
    out.append(tr.assign(alerta="Con avance de tronadura sin geología resuelta"))
    lg = ea[(ea["largo"] >= LARGO_ALARGUE_M) & (~ea["perforacion_avance"])]
    out.append(lg.assign(alerta="Pozo largo sin perforar"))
    huer = t["pozos"][t["pozos"]["vigente"] == False][["plano", "pozo", "este", "norte", "largo"]]
    out.append(huer.assign(alerta="Ya no viene en el plano"))
    r = pd.concat(out, ignore_index=True)[["alerta", "plano", "pozo", "este", "norte", "largo"]]
    return r.sort_values(["alerta", "plano", "pozo"]).reset_index(drop=True)


def actividad_diaria(t: dict) -> pd.DataFrame:
    """Marcas por día y área (la última marca de cada pozo/área; no el historial completo)."""
    m = t["marcas"].dropna(subset=["cuando"]).copy()
    m["dia"] = m["cuando"].dt.date
    return m.pivot_table(index="dia", columns="area", values="pozo", aggfunc="count", fill_value=0).sort_index()


def ultima_actividad(t: dict) -> pd.DataFrame:
    m = t["marcas"].dropna(subset=["cuando"])
    g = m.groupby("area")["cuando"].max().reset_index()
    g["area"] = g["area"].map(lambda a: NOMBRE_AREA.get(a, a))
    return g.rename(columns={"area": "Área", "cuando": "Última marca"})


def distribucion_estados(t: dict, area: str, plano: str | None = None) -> pd.DataFrame:
    """Cuántos pozos hay en cada opción del área (los sin marca cuentan como la opción base)."""
    ea = estado_actual(t)
    if plano:
        ea = ea[ea["plano"] == plano]
    es = t["estados"][(t["estados"]["area"] == area) & (t["estados"]["activo"] == True)].sort_values("orden")
    base_nombre = es["estado"].iloc[0] if len(es) else "Sin marca"
    col = ea[area].replace("", base_nombre)
    cuenta = col.value_counts().reindex(es["estado"], fill_value=0)
    return pd.DataFrame({"estado": cuenta.index, "pozos": cuenta.values,
                         "color": es.set_index("estado").loc[cuenta.index, "color"].values})


def resumen_global(kp: pd.DataFrame) -> dict:
    if kp.empty:
        return {"planos": 0, "pozos": 0, "metros": 0.0}
    tot = int(kp["pozos"].sum())
    r = {"planos": len(kp), "pozos": tot, "metros": round(float(kp["metros"].sum()), 1)}
    for a in AREAS_PINTAN:
        r[a + "_pct"] = round(100 * kp[a + "_pozos"].sum() / tot, 1) if tot else 0.0
    r["muestreados_pct"] = round(100 * kp["muestreados"].sum() / tot, 1) if tot else 0.0
    return r


def brecha_muestreo(t: dict) -> pd.DataFrame:
    """Pozos que Perforación ya informó (estado distinto del base) y Geología aún no resuelve.
    Es la brecha que Geología debe cerrar turno a turno. Una fila por pozo pendiente."""
    ea = estado_actual(t)
    d = ea[ea["perforacion_avance"] & ~ea["geologia_avance"]].copy()
    d["perforado_desde"] = d["perforacion_cuando"]
    ahora = pd.Timestamp.now(tz=TZ)
    d["horas_pendiente"] = ((ahora - d["perforado_desde"]).dt.total_seconds() / 3600).round(1)
    d["largo_m"] = d["largo"]
    return d[["plano", "pozo", "largo_m", "perforacion", "geologia", "perforado_desde", "horas_pendiente"]].rename(
        columns={"perforacion": "estado_perforacion", "geologia": "estado_geologia"}).sort_values(
        ["plano", "perforado_desde"]).reset_index(drop=True)


def resumen_brecha(t: dict) -> pd.DataFrame:
    """Por plano: perforados, muestreados (resueltos) y pendientes."""
    ea = estado_actual(t)
    filas = []
    for _, p in t["planos"].iterrows():
        d = ea[ea["plano"] == p["plano"]]
        perf = int(d["perforacion_avance"].sum())
        pend = int((d["perforacion_avance"] & ~d["geologia_avance"]).sum())
        filas.append({"plano": p["plano"], "nombre": p["nombre"], "perforados": perf,
                      "con_geologia_resuelta": perf - pend, "pendientes": pend,
                      "pendientes_pct": round(100 * pend / perf, 1) if perf else 0.0})
    return pd.DataFrame(filas)
