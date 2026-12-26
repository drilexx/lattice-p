"""Arma la muestra: mercados cerrados de 4 nichos y su precio ANTES del desenlace."""
import hashlib, json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import pandas as pd
from src import polymarket as pm

MUESTRA = Path(__file__).resolve().parent.parent / "datos" / "muestra"
NICHOS = {"tasas_inflacion": ["fed-rates", "inflation"], "ia": ["ai"], "cripto": ["crypto"], "geopolitica": ["geopolitics"]}
MESES = pd.date_range("2025-07-01", "2026-12-01", freq="MS", tz="UTC")
EVENTOS_POR_MES, CANDIDATOS_POR_EVENTO, MERCADOS_POR_EVENTO = 20, 6, 3
VOLUMEN_MIN, DIAS_MIN = 10_000, 20
HORIZONTES = (30, 14, 7)          # días antes del cierre PROGRAMADO, que se conoce de antemano
PUNTOS_MIN, PRECIO_MIN = 20, 0.05  # 10 días de historia; fuera de 5 %-95 % el mercado ya decidió


def orden(texto):
    return hashlib.sha256(("lttc" + texto).encode()).hexdigest()


def _fecha(t):
    return pd.to_datetime(t, utc=True, format="ISO8601") if t else None


def leer_mercado(m, evento, nicho):
    """Devuelve None si el mercado no es Sí/No con desenlace limpio."""
    try:
        precios = [float(x) for x in json.loads(m["outcomePrices"])]
        if json.loads(m["outcomes"]) != ["Yes", "No"] or sorted(precios) != [0.0, 1.0]:
            return None
        inicio, fin, cierre = _fecha(m["startDate"]), _fecha(m["endDate"]), _fecha(m["closedTime"])
        volumen = float(m.get("volumeNum") or 0)
        if volumen < VOLUMEN_MIN or (fin - inicio).days < DIAS_MIN:
            return None
        return dict(id=m["id"], nicho=nicho, evento=evento["slug"], pregunta=m["question"].strip(), reglas=(m.get("description") or "")[:900],
                    inicio=inicio, fin_programado=fin, cierre_real=cierre, volumen_usd=round(volumen), si=int(precios[0]),
                    token=json.loads(m["clobTokenIds"])[0])
    except (KeyError, TypeError, ValueError):
        return None


def descargar():
    tareas = []
    for nicho, etiquetas in NICHOS.items():
        for e in etiquetas:
            tid = pm.pedir(f"{pm.GAMMA}/tags/slug/{e}")["id"]
            tareas += [(nicho, tid, a, a + pd.offsets.MonthBegin(1)) for a in MESES]
    iso = "%Y-%m-%dT%H:%M:%SZ"
    with ThreadPoolExecutor(8) as ex:
        paginas = list(ex.map(lambda t: (t[0], pm.eventos(t[1], t[2].strftime(iso), t[3].strftime(iso), EVENTOS_POR_MES)), tareas))
    mercados, vistos = [], set()
    for nicho, evs in paginas:
        for ev in evs:
            if ev["slug"] in vistos:  # un evento con dos etiquetas queda en un solo nicho
                continue
            vistos.add(ev["slug"])
            ms = [x for x in (leer_mercado(m, ev, nicho) for m in ev.get("markets", [])) if x]
            mercados += sorted(ms, key=lambda x: orden(x["id"]))[:CANDIDATOS_POR_EVENTO]
    print(f"{len(vistos)} eventos, {len(mercados)} mercados candidatos", flush=True)

    def bajar(m):
        try:
            return m["id"], pm.historial(m["token"])
        except RuntimeError as e:
            return m["id"], str(e)
    with ThreadPoolExecutor(12) as ex:
        series = dict(ex.map(bajar, mercados))
    fallas = [k for k, v in series.items() if isinstance(v, str)]
    print(f"historiales: {len(series) - len(fallas)} bien, {len(fallas)} con falla", *[series[k] for k in fallas[:3]], flush=True)
    m = pd.DataFrame(mercados)
    p = pd.DataFrame([(k, t, q) for k, v in series.items() if not isinstance(v, str) for t, q in v], columns=["id", "t", "precio"])
    return m, p


def decisiones(mercados, precios):
    """Una fila por mercado y horizonte, solo con lo que se sabía en ese momento."""
    por_id = {k: g.sort_values("t") for k, g in precios.groupby("id")}
    filas = []
    for m in mercados.itertuples():
        g = por_id.get(m.id)
        if g is None:
            continue
        for h in HORIZONTES:
            t0 = m.fin_programado - pd.Timedelta(days=h)
            if m.cierre_real <= t0 + pd.Timedelta(days=1):
                continue
            s = int(t0.timestamp())
            x = g[g.t <= s]
            if len(x) < PUNTOS_MIN or s - x.t.iloc[-1] > 2 * 86400:
                continue
            if PRECIO_MIN <= x.precio.iloc[-1] <= 1 - PRECIO_MIN:
                filas.append(dict(id=m.id, nicho=m.nicho, evento=m.evento, t0=t0, horizonte=h, cierre_real=m.cierre_real,
                                  mercado=x.precio.iloc[-1], si=m.si))
    d = pd.DataFrame(filas)
    # Como máximo 3 mercados por evento, elegidos por un orden fijo que no mira el desenlace.
    elegidos = d.drop_duplicates("id").assign(o=lambda z: z.id.map(orden)).sort_values("o").groupby("evento").head(MERCADOS_POR_EVENTO).id
    return d[d.id.isin(elegidos)].sort_values(["t0", "id"]).reset_index(drop=True)


def guardar():
    MUESTRA.mkdir(parents=True, exist_ok=True)
    m, p = descargar()
    d = decisiones(m, p)
    m, p = m[m.id.isin(d.id)], p[p.id.isin(d.id)]
    corte = d.groupby("id").t0.max().map(lambda x: int(x.timestamp()))
    p = p[p.t <= p.id.map(corte)]  # no se guarda ningún precio posterior a la última decisión
    m.drop(columns="token").to_csv(MUESTRA / "mercados.csv", index=False)
    p.to_csv(MUESTRA / "precios.csv.gz", index=False, compression={"method": "gzip", "mtime": 0})
    d.to_csv(MUESTRA / "decisiones.csv", index=False)
    print(d.groupby("nicho").agg(filas=("id", "size"), mercados=("id", "nunique"), eventos=("evento", "nunique"), si=("si", "mean")))


def cargar():
    def leer(nombre, fechas=()):
        x = pd.read_csv(MUESTRA / nombre, dtype={"id": str})
        for f in fechas:
            x[f] = pd.to_datetime(x[f], utc=True, format="ISO8601")
        return x
    return (leer("mercados.csv", ["inicio", "fin_programado", "cierre_real"]), leer("precios.csv.gz"), leer("decisiones.csv", ["t0", "cierre_real"]))
