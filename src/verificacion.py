"""Mide pronósticos contra el precio del mercado. Un modelo solo «gana» si la ventaja no se explica por azar."""
import numpy as np
import pandas as pd


def brier(y, p):
    return float(np.mean((np.asarray(p) - np.asarray(y)) ** 2))


def log_loss(y, p):
    y, p = np.asarray(y), np.clip(p, 1e-3, 1 - 1e-3)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def error_calibracion(y, p, tramos=10):
    d = pd.DataFrame({"y": np.asarray(y), "p": np.asarray(p)})
    d["b"] = np.minimum((d.p * tramos).astype(int), tramos - 1)
    g = d.groupby("b").agg(y=("y", "mean"), p=("p", "mean"), n=("y", "size"))
    return float((g.n * (g.y - g.p).abs()).sum() / g.n.sum())


def diferencia(y, p, base, evento, n=2000, semilla=7):
    """Brier(modelo) - Brier(mercado), negativo = mejor. Remuestrea EVENTOS: sus mercados se mueven juntos."""
    y, p, base = map(np.asarray, (y, p, base))
    d = pd.DataFrame({"e": np.asarray(evento), "d": (p - y) ** 2 - (base - y) ** 2}).groupby("e").d.agg(["sum", "size"]).to_numpy()
    i = np.random.default_rng(semilla).integers(0, len(d), (n, len(d)))
    m = d[i, 0].sum(1) / d[i, 1].sum(1)
    return float(d[:, 0].sum() / d[:, 1].sum()), *map(float, np.percentile(m, [2.5, 97.5]))


def veredicto(bajo, alto):
    return "mejor que el mercado" if alto < 0 else "peor que el mercado" if bajo > 0 else "sin diferencia demostrable"


def fila(nombre, y, p, base, evento):
    d, a, b = diferencia(y, p, base, evento)
    igual = np.array_equal(np.asarray(p), np.asarray(base))
    return dict(modelo=nombre, n=len(y), eventos=int(pd.Series(np.asarray(evento)).nunique()), brier=round(brier(y, p), 4), log_loss=round(log_loss(y, p), 4),
                calibracion=round(error_calibracion(y, p), 4), dif=round(d, 4), dif_bajo=round(a, 4), dif_alto=round(b, 4),
                veredicto="referencia" if igual else veredicto(a, b))
