"""Flujo completo sobre mercados ABIERTOS: filtro -> pronóstico -> registro fechado. Nadie conoce aún el desenlace."""
import json
import pandas as pd
from src import datos, evaluar, examen, modelo, modelo_propio as mp, polymarket as pm, serie, verificacion as v

CARPETA = datos.MUESTRA.parent / "en_vivo"
POR_NICHO, DIAS = 10, (4, 45)


def capturar():
    """Congela mercados y precios de este momento. Un mercado por evento, orden fijo."""
    ahora, filas, vistos = pd.Timestamp.now("UTC").floor("s"), [], set()
    iso = lambda n: (ahora + pd.Timedelta(days=n)).strftime("%Y-%m-%dT%H:%M:%SZ")
    precios = []
    for nicho, etiquetas in datos.NICHOS.items():
        evs = []
        for e in etiquetas:
            tid = pm.pedir(f"{pm.GAMMA}/tags/slug/{e}")["id"]
            evs += pm.pedir(f"{pm.GAMMA}/events", closed="false", active="true", tag_id=tid, end_date_min=iso(DIAS[0]), end_date_max=iso(DIAS[1]), order="volume", ascending="false", limit=50)
        n = 0
        for ev in evs:
            if n == POR_NICHO:
                break
            if ev["slug"] in vistos:
                continue
            for m in sorted(ev["markets"], key=lambda m: datos.orden(m["id"]))[:8]:
                try:
                    fin, inicio = pd.to_datetime(m["endDate"], utc=True), pd.to_datetime(m["startDate"], utc=True, format="ISO8601")
                    if m.get("closed") or json.loads(m["outcomes"]) != ["Yes", "No"] or (fin - inicio).days < datos.DIAS_MIN or not DIAS[0] <= (fin - ahora).days <= DIAS[1] or float(m.get("volumeNum") or 0) < datos.VOLUMEN_MIN:
                        continue
                    h = pm.historial(json.loads(m["clobTokenIds"])[0])
                except (KeyError, TypeError, ValueError):
                    continue
                if len(h) < datos.PUNTOS_MIN or not datos.PRECIO_MIN <= h[-1][1] <= 1 - datos.PRECIO_MIN or ahora.timestamp() - h[-1][0] > 2 * 86400:
                    continue
                vistos.add(ev["slug"]); n += 1
                filas.append(dict(id=m["id"], nicho=nicho, evento=ev["slug"], pregunta=m["question"].strip(), reglas=(m.get("description") or "")[:900], t0=ahora, fin_programado=fin,
                                  horizonte=max(1, (fin - ahora).days), mercado=h[-1][1]))
                precios += [(m["id"], t, q) for t, q in h if t <= ahora.timestamp()]
                break
    CARPETA.mkdir(exist_ok=True)
    pd.DataFrame(filas).to_csv(CARPETA / "mercados.csv", index=False)
    pd.DataFrame(precios, columns=["id", "t", "precio"]).to_csv(CARPETA / "precios.csv.gz", index=False, compression={"method": "gzip", "mtime": 0})
    return len(filas)


def pronosticar(vivo):
    x = pd.read_csv(CARPETA / "mercados.csv", dtype={"id": str}, keep_default_na=False)
    x["t0"], x["mercado"], x["horizonte"] = pd.to_datetime(x.t0, utc=True), x.mercado.astype(float), x.horizonte.astype(int)
    p = pd.read_csv(CARPETA / "precios.csv.gz", dtype={"id": str})
    f = examen.filtrar(x[["id", "pregunta", "reglas"]].to_dict("records"), "vivo", vivo, lote=20)
    for k in ("decision", "nivel", "via", "motivo"):
        x["filtro" if k == "decision" else k] = x.id.map(lambda i: f[i][k])
    a = x[x.filtro == "admitir"].reset_index(drop=True)  # lo vetado y lo dudoso no se pronostica
    archivo = CARPETA / "serie.csv"
    s = pd.read_csv(archivo, dtype={"id": str}) if archivo.exists() else serie.pronosticar(a, p, archivo)
    a = mp.variables(a, p, s)
    m0, p0, d0 = datos.cargar()
    base = evaluar.preparar(d0, p0)
    a["recalibracion"], a["logistica"] = (mp.ajustar(n, base)(a) for n in ("Recalibración (logística, solo precio)", "Regresión logística"))
    entrada = json.dumps([dict(id=r.id, pregunta=r.pregunta, reglas=r.reglas, hoy=str(r.t0.date()), fecha_limite=r.fin_programado[:10]) for r in a.itertuples()], ensure_ascii=False, indent=1)
    for n in range(3):
        try:
            t = modelo.llamar("pronosticador", "haiku", modelo.prompt("pronosticador"), entrada, "vivo_juicio", vivo)["respuesta"]
            break
        except modelo.FallaModelo as e:
            print(e, flush=True)
            if n == 2:
                raise
    c = {str(r["id"]): float(r["probabilidad"]) for r in json.loads(t[t.index("["):t.rindex("]") + 1])}
    a["claude"] = a.id.map(c)
    x[["id", "nicho", "pregunta", "filtro", "nivel", "via", "motivo"]].to_csv(CARPETA / "filtro.csv", index=False)
    r = a[["id", "nicho", "evento", "pregunta", "t0", "fin_programado", "mercado", "serie", "recalibracion", "logistica", "claude"]].round(4)
    r.to_csv(CARPETA / "registro.csv", index=False)
    return x, r


def puntuar():
    """Se corre cuando cierren: consulta el desenlace y compara con lo registrado, sin tocar el registro."""
    r = pd.read_csv(CARPETA / "registro.csv", dtype={"id": str})
    si = {}
    for i in r.id:
        m = pm.pedir(f"{pm.GAMMA}/markets/{i}")
        q = [float(z) for z in json.loads(m.get("outcomePrices") or "[]")]
        if m.get("closed") and sorted(q) == [0.0, 1.0]:
            si[i] = int(q[0])
    y = r[r.id.isin(si)].assign(si=lambda z: z.id.map(si))
    print(f"{len(y)} de {len(r)} mercados ya tienen desenlace")
    return None if len(y) < 10 else pd.DataFrame([v.fila(c, y.si, y[c], y.mercado, y.evento) for c in ("mercado", "serie", "recalibracion", "logistica", "claude")])
