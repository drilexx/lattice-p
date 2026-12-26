"""El modelo propio no reemplaza al mercado: aprende cuándo corregirlo y cuánto."""
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier, IsolationForest, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.neighbors import KNeighborsClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from src.verificacion import brier

FIN_ENTRENO, FIN_VALIDACION = pd.Timestamp("2026-04-01", tz="UTC"), pd.Timestamp("2026-08-01", tz="UTC")
# El nicho NO es una variable: un modelo que depende del nombre del nicho no sirve cuando se abre uno nuevo.
VARIABLES = ["logit_mercado", "ajuste_serie", "rango_serie", "cambio_3d", "cambio_7d", "volatilidad", "horizonte"]
CANDIDATOS = {
    "Recalibración (logística, solo precio)": (["logit_mercado"], lambda: LogisticRegression(C=1.0)),
    "Regresión logística": (VARIABLES, lambda: make_pipeline(StandardScaler(), LogisticRegression(C=0.1, max_iter=1000))),
    "Vecinos cercanos (k = 50)": (VARIABLES, lambda: make_pipeline(StandardScaler(), KNeighborsClassifier(50))),
    "Bosque aleatorio": (VARIABLES, lambda: RandomForestClassifier(400, min_samples_leaf=25, random_state=7, n_jobs=4)),
    "Árboles potenciados": (VARIABLES, lambda: HistGradientBoostingClassifier(max_iter=80, learning_rate=0.04, max_leaf_nodes=6, min_samples_leaf=40, l2_regularization=5, random_state=7)),
}


def logit(p):
    p = np.clip(p, 0.01, 0.99)
    return np.log(p / (1 - p))


def variables(d, precios, serie):
    d = d.merge(serie, on=["id", "horizonte"], validate="one_to_one")
    por_id = {k: (g.t.to_numpy(), logit(g.precio.to_numpy())) for k, g in precios.sort_values("t").groupby("id")}
    v = []
    for r in d.itertuples():
        t, x = por_id[r.id]
        x = x[t <= int(r.t0.timestamp())]  # nada posterior al momento de decidir
        v.append((x[-1] - x[-7], x[-1] - x[-15], np.diff(x[-29:]).std()))
    d[["cambio_3d", "cambio_7d", "volatilidad"]] = v
    d["logit_mercado"] = logit(d.mercado)
    d["ajuste_serie"] = logit(d.serie) - d.logit_mercado
    d["rango_serie"] = d.serie_q90 - d.serie_q10
    return d


def partes(d):
    """Entrena con mercados YA CERRADOS antes de cada corte; así ningún desenlace cruza la frontera."""
    return (d[d.cierre_real < FIN_ENTRENO], d[(d.t0 >= FIN_ENTRENO) & (d.cierre_real < FIN_VALIDACION)], d[d.t0 >= FIN_VALIDACION])


def ajustar(nombre, d):
    cols, crear = CANDIDATOS[nombre]
    peso = 1 / d.groupby("evento").id.transform("size")  # cada evento pesa lo mismo
    m = crear()
    if "Vecinos" in nombre:
        m.fit(d[cols], d.si)  # kNN no admite pesos
    else:
        m.fit(d[cols], d.si, **{(m.steps[-1][0] + "__" if hasattr(m, "steps") else "") + "sample_weight": peso})
    return lambda z: m.predict_proba(z[cols])[:, 1]


def elegir(entreno, validacion):
    """Compite también «no tocar el precio»: si ningún modelo lo mejora, gana el mercado."""
    t = {"Mercado sin cambios": brier(validacion.si, validacion.mercado)}
    t |= {n: brier(validacion.si, ajustar(n, entreno)(validacion)) for n in CANDIDATOS}
    return min(t, key=t.get), t


def guardia(entreno):
    """Isolation Forest: marca casos que no se parecen a lo aprendido; ahí se usa el precio del mercado."""
    m = IsolationForest(n_estimators=300, contamination=0.05, random_state=7).fit(entreno[VARIABLES])
    return lambda z: m.predict(z[VARIABLES]) == -1
