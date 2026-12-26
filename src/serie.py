"""Pronóstico de series con Chronos-3 (Amazon, Apache-2.0). Su entrenamiento terminó el 2025-01-15: no vio estos mercados."""
import numpy as np
import pandas as pd
from src.datos import MUESTRA

MODELO, REVISION = "amazon/chronos-3-small", "970fce788f2d59b637d65c748afc6e6ee580a14c"
CUANTILES = [round(x, 2) for x in np.arange(0.05, 0.96, 0.05)]
PASO, CONTEXTO, LOTE = 43200, 256, 64
ARCHIVO = MUESTRA / "pronostico_serie.csv"


def contexto(precios, t0):
    """Precio cada 12 h hasta t0. Los huecos repiten el último precio conocido."""
    x = precios[precios.t <= int(t0.timestamp())].sort_values("t")
    s = pd.Series(x.precio.to_numpy(), index=(x.t // PASO))
    s = s[~s.index.duplicated(keep="last")]
    return s.reindex(range(s.index[0], s.index[-1] + 1)).ffill().to_numpy()[-CONTEXTO:]


def pronosticar(d, precios, archivo=ARCHIVO):
    import torch
    from chronos import Chronos3Pipeline
    torch.set_num_threads(4)
    tubo = Chronos3Pipeline.from_pretrained(MODELO, revision=REVISION, device_map="cpu")
    por_id, partes = dict(tuple(precios.groupby("id"))), []
    for h, g in d.groupby("horizonte"):
        filas = list(g.itertuples())
        for i in range(0, len(filas), LOTE):
            grupo = filas[i:i + LOTE]
            ctx = pd.concat([pd.DataFrame({"id": r.id, "precio": (x := contexto(por_id[r.id], r.t0)),
                                           "fecha": pd.date_range("2025-01-01", periods=len(x), freq="12h")}) for r in grupo])
            q = tubo.predict_df(ctx, prediction_length=h * 2, quantile_levels=CUANTILES, id_column="id", timestamp_column="fecha", target="precio")
            u = q.groupby("id").tail(1).set_index("id")[[str(c) for c in CUANTILES]].clip(0, 1)
            # El mercado paga 1 o 0: el valor esperado del precio final es la probabilidad de «Sí».
            partes.append(pd.DataFrame({"id": u.index, "horizonte": h, "serie": u.mean(axis=1).clip(0.01, 0.99).round(5).to_numpy(),
                                        "serie_q10": u["0.1"].round(5).to_numpy(), "serie_q90": u["0.9"].round(5).to_numpy()}))
    r = pd.concat(partes).sort_values(["id", "horizonte"])
    r.to_csv(archivo, index=False)
    return r


def cargar():
    return pd.read_csv(ARCHIVO, dtype={"id": str})
