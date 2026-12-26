"""Une todo y escribe resultados/. Cada cifra del README sale de aquí."""
import json
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from src import juicio, modelo_propio as mp, serie, verificacion as v

SALIDA = Path(__file__).resolve().parent.parent / "resultados"


def preparar(d, precios):
    return mp.variables(d, precios, serie.cargar())


def comparar_modelos(d):
    ent, val, pru = mp.partes(d)
    elegido, puntajes = mp.elegir(ent, val)
    previo = d[d.cierre_real < mp.FIN_VALIDACION]  # ya elegido, reentrena con todo lo cerrado antes de la prueba
    rara = mp.guardia(previo)(pru)
    p = {"Mercado sin cambios": pru.mercado.to_numpy(), "Chronos-3 (serie)": pru.serie.to_numpy()}
    p |= {n: mp.ajustar(n, previo)(pru) for n in mp.CANDIDATOS}
    # Si gana «no tocar el precio», se informa además cómo le habría ido al mejor modelo entrenado.
    propio = min(mp.CANDIDATOS, key=puntajes.get)
    p[f"{propio} + guardia"] = np.where(rara, pru.mercado, p[propio])
    tabla = pd.DataFrame([v.fila(n, pru.si, q, pru.mercado, pru.evento) for n, q in p.items()])
    por = []
    for col in ("nicho", "horizonte"):
        for k, g in pru.assign(q=p[propio]).groupby(col):
            por.append(dict(corte=col, valor=k) | v.fila(propio, g.si, g.q, g.mercado, g.evento) | dict(brier_mercado=round(v.brier(g.si, g.mercado), 4)))
    return elegido, propio, puntajes, tabla, pd.DataFrame(por), pru.assign(propio=p[propio], fuera_de_lo_conocido=rara), dict(entreno=ent, validacion=val, prueba=pru)


def nicho_nuevo(d, elegido):
    """¿Sirve en una industria que nunca vio? Entrena con tres nichos y prueba en el cuarto."""
    previo, pru, r = d[d.cierre_real < mp.FIN_VALIDACION], d[d.t0 >= mp.FIN_VALIDACION], []
    for n in sorted(d.nicho.unique()):
        a, b = previo[previo.nicho != n], pru[pru.nicho == n]
        q = mp.ajustar(elegido, a)(b)
        r.append(dict(nicho_oculto=n) | v.fila(elegido, b.si, q, b.mercado, b.evento) | dict(brier_mercado=round(v.brier(b.si, b.mercado), 4)))
    return pd.DataFrame(r)


def claude_y_mezcla(d, mercados):
    x = juicio.pronosticar(d, mercados, vivo=False).dropna(subset=["claude"])
    base = d[d.cierre_real < juicio.DESDE].drop_duplicates("id").si.mean()
    filas = [v.fila(n, x.si, q, x.mercado, x.evento) for n, q in [("Mercado sin cambios", x.mercado), ("Tasa base (sin mirar el caso)", np.full(len(x), base)), ("Claude Haiku 5.5, sin noticias", x.claude), ("Mitad mercado, mitad Claude", (x.mercado + x.claude) / 2)]]
    # Peso aprendido: ajusta con lo cerrado antes de octubre y mide en lo decidido después.
    corte = pd.Timestamp("2026-10-01", tz="UTC")
    a, b = x[x.cierre_real < corte], x[x.t0 >= corte]
    X = lambda z: np.column_stack([mp.logit(z.mercado), mp.logit(z.claude)])
    m = LogisticRegression(C=1.0).fit(X(a), a.si)
    aparte = [v.fila("Mercado sin cambios", b.si, b.mercado, b.mercado, b.evento), v.fila("Mezcla con peso aprendido", b.si, m.predict_proba(X(b))[:, 1], b.mercado, b.evento)]
    return x, pd.DataFrame(filas), pd.DataFrame(aparte), dict(peso_mercado=round(float(m.coef_[0][0]), 3), peso_claude=round(float(m.coef_[0][1]), 3), n_ajuste=len(a), n_medicion=len(b))


def correr(d, mercados, precios):
    SALIDA.mkdir(exist_ok=True)
    d = preparar(d, precios)
    elegido, propio, puntajes, tabla, cortes, prueba, tr = comparar_modelos(d)
    nuevo = nicho_nuevo(d, propio)
    x, tc, ta, pesos = claude_y_mezcla(d, mercados)
    for n, t in dict(modelos=tabla, cortes=cortes, nicho_nuevo=nuevo, claude=tc, mezcla=ta).items():
        t.to_csv(SALIDA / f"{n}.csv", index=False)
    prueba[["id", "nicho", "evento", "t0", "horizonte", "mercado", "serie", "propio", "fuera_de_lo_conocido", "si"]].round(4).to_csv(SALIDA / "pronosticos_prueba.csv", index=False)
    r = dict(mercados=int(d.id.nunique()), decisiones=len(d), eventos=int(d.evento.nunique()), elegido=elegido, mejor_entrenado=propio,
             tramos={k: dict(filas=len(z), eventos=int(z.evento.nunique())) for k, z in tr.items()},
             validacion_brier={k: round(q, 4) for k, q in puntajes.items()}, pesos_mezcla=pesos, marcados_por_guardia=int(prueba.fuera_de_lo_conocido.sum()))
    (SALIDA / "resumen.json").write_text(json.dumps(r, ensure_ascii=False, indent=1) + "\n", "utf8")
    return r, tabla, cortes, nuevo, tc, ta
