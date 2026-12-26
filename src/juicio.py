"""Pronóstico por razonamiento con Claude, sin ver el precio y solo donde no puede conocer el resultado."""
import json
import pandas as pd
from src import modelo
from src.datos import orden

DESDE = pd.Timestamp("2026-07-01", tz="UTC")  # Haiku 5.5: datos de entrenamiento hasta junio de 2026
CASOS, LOTE = 160, 16


def muestra(d):
    """Un caso por evento, con un orden fijo que no mira ni el desenlace ni el precio."""
    x = d[d.t0 >= DESDE].assign(o=lambda z: (z.id + "_" + z.horizonte.astype(str)).map(orden)).sort_values("o")
    return x.drop_duplicates("evento").head(CASOS).drop(columns="o").reset_index(drop=True)


def pronosticar(d, mercados, vivo):
    x, m, r = muestra(d), mercados.set_index("id"), {}
    for i in range(0, len(x), LOTE):
        g = x.iloc[i:i + LOTE]
        entrada = json.dumps([dict(id=f.id, pregunta=m.pregunta[f.id], reglas=str(m.reglas[f.id]), hoy=str(f.t0.date()),
                                   fecha_limite=str(m.fin_programado[f.id].date())) for f in g.itertuples()], ensure_ascii=False, indent=1)
        t = modelo.llamar("pronosticador", "haiku", modelo.prompt("pronosticador"), entrada, f"juicio_{i // LOTE + 1:02d}", vivo)["respuesta"]
        for f in json.loads(t[t.index("["):t.rindex("]") + 1]):
            r[str(f["id"])] = min(0.99, max(0.01, float(f["probabilidad"])))
    x["claude"] = x.id.map(r)
    return x  # lo que Claude no respondió queda vacío y se informa
