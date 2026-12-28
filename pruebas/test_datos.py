"""Prueba de la capa de datos con un plano real (CSV de Geomensura) y marcas inventadas.
Se corre con:  python3 -I pruebas/test_datos.py   (desde la carpeta panel)"""
import csv, os, sys, random
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import datos as D
import pandas as pd

ruta = os.path.join(os.path.dirname(os.path.abspath(__file__)), "plano_ejemplo.csv")
rows = list(csv.reader(open(ruta)))
random.seed(1)
estados = [
 {"id": 1, "area": "geologia", "nombre": "No muestreado", "color": "#6b7280", "activo": True, "orden": 1},
 {"id": 2, "area": "geologia", "nombre": "Muestreado", "color": "#22c55e", "activo": True, "orden": 2},
 {"id": 3, "area": "geologia", "nombre": "Sin recuperación", "color": "#ef4444", "activo": True, "orden": 4},
 {"id": 20, "area": "tronadura", "nombre": "Sin avance", "color": "#6b7280", "activo": True, "orden": 1},
 {"id": 21, "area": "tronadura", "nombre": "Con avance", "color": "#f59e0b", "activo": True, "orden": 2},
 {"id": 30, "area": "perforacion", "nombre": "Sin perforar", "color": "#6b7280", "activo": True, "orden": 1},
 {"id": 31, "area": "perforacion", "nombre": "Perforado", "color": "#3b82f6", "activo": True, "orden": 2}]
pozos = [{"p": "7441182", "id": int(r[3]), "e": float(r[0]), "n": float(r[1]), "l": float(r[2]), "c": float(r[4]), "v": True} for r in rows]
pozos.append({"p": "7441182", "id": 9999, "e": 1.0, "n": 2.0, "l": 10.0, "c": 0, "v": False})   # huérfano
ids = [p["id"] for p in pozos if p["v"]]
t0 = 1_766_000_000_000
marcas = []
for i in ids[:100]: marcas.append({"p": "7441182", "w": i, "a": "perforacion", "s": 31, "t": t0 + i})
for i in ids[:60]:  marcas.append({"p": "7441182", "w": i, "a": "geologia", "s": 2, "t": t0 + 86_400_000 + i})
for i in ids[60:65]: marcas.append({"p": "7441182", "w": i, "a": "geologia", "s": 3, "t": t0 + 86_400_000 + i})
for i in ids[100:110]: marcas.append({"p": "7441182", "w": i, "a": "geologia", "s": 1, "t": t0})        # base: no cuenta
for i in ids[50:70]: marcas.append({"p": "7441182", "w": i, "a": "tronadura", "s": 21, "t": t0 + 2*86_400_000 + i})
marcas.append({"p": "7441182", "w": ids[0], "a": "tronadura", "s": None, "t": t0})                    # borrada
raw = {"ahora": t0, "areas": [], "estados": estados, "tronados": [], "pozos": pozos, "marcas": marcas,
       "planos": [{"id": "7441182", "nombre": "1182", "banco": "744", "version": 3, "actualizado": t0, "pozos": len(ids), "faltantes": 1}]}

res = []
def chk(n, c): res.append(bool(c)); print(("PASS " if c else "FAIL ") + n)
t = D.tablas(raw)
n = len(ids)
kp = D.kpi_planos(t); k = kp.iloc[0]
chk(f"pozos vigentes = {n} (el huérfano no cuenta)", k["pozos"] == n)
chk("perforación: 100 pozos con avance", k["perforacion_pozos"] == 100)
chk("geología: 65 con avance (60 muestreados + 5 sin recuperación; 'No muestreado' es base y no cuenta)", k["geologia_pozos"] == 65)
chk("muestreados = 60", k["muestreados"] == 60)
chk("tronadura: 20 con avance", k["con_avance_tronadura"] == 20 and k["tronadura_pozos"] == 20)
chk("porcentaje perforación correcto", abs(k["perforacion_pct"] - round(100 * 100 / n, 1)) < 1e-9)
chk("pozos largos (>=30 m) = los del CSV", k["pozos_largos"] == sum(1 for p in pozos if p["v"] and p["l"] >= 30))
chk("ya_no_vienen = 1", k["ya_no_vienen"] == 1)
al = D.alertas(t)
chk("alerta huérfano presente", (al["alerta"] == "Ya no viene en el plano").sum() == 1)
sin_geo = al[al["alerta"].str.startswith("Con avance de tronadura")]
esp = set(ids[60:70]) - set(ids[60:65])   # tronadura 50..70, geología resuelta 0..65 => quedan 65..70
esp = set(ids[65:70])
chk("alerta tronadura sin geología = pozos 65..69 de la lista", set(sin_geo["pozo"]) == esp)
chk("alerta pozo largo sin perforar coherente", set(al[al["alerta"] == "Pozo largo sin perforar"]["pozo"]) == {p["id"] for p in pozos[100:] if p["v"] and p["l"] >= 30} | {p["id"] for p in pozos[:100] if False})
act = D.actividad_diaria(t)
chk("actividad diaria: 3 días", len(act) == 3)
dist = D.distribucion_estados(t, "geologia")
chk("distribución geología suma = pozos", dist["pozos"].sum() == n)
chk("distribución: 'No muestreado' incluye los sin marca", dist.set_index("estado").loc["No muestreado", "pozos"] == n - 65)
g = D.resumen_global(kp)
chk("resumen global coherente", g["pozos"] == n and g["perforacion_pct"] == k["perforacion_pct"])
vac = D.tablas({"planos": [], "pozos": [], "estados": [], "marcas": []})
chk("datos vacíos no rompen", D.kpi_planos(vac).empty and D.alertas(vac).empty)
br = D.brecha_muestreo(t); rb = D.resumen_brecha(t)
chk("brecha = perforados (100) sin geología resuelta (60 muestreados + 5 sin recuperación)", len(br) == 100 - 65 and set(br["pozo"]) == set(ids[65:100]))
chk("resumen de brecha coincide", int(rb.iloc[0]["pendientes"]) == 35 and int(rb.iloc[0]["perforados"]) == 100)
chk("brecha vacía no rompe", D.brecha_muestreo(vac).empty)
print(sum(res), "PASS", len(res) - sum(res), "FAIL")
sys.exit(0 if all(res) else 1)
