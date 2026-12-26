"""Examen del filtro: respuestas fijadas antes de correrlo. Mide sobre todo qué se cuela."""
import json
from langgraph.checkpoint.memory import MemorySaver
import pandas as pd
from src import filtro
from src.evaluar import SALIDA
from src.datos import MUESTRA

CASOS = MUESTRA.parent / "examen_filtro.json"
# Estos casos también sirven de ejemplo dentro de las instrucciones: se cuentan aparte.
EN_INSTRUCCIONES = {"E08", "E17", "E18", "E19", "E20", "E22", "E27"}
LOTE = 13


def filtrar(mercados, prefijo, vivo, lote=LOTE):
    g, final = filtro.construir(MemorySaver()), {}
    for i in range(0, len(mercados), lote):
        k = f"{prefijo}{i // lote + 1}"
        final |= g.invoke(dict(lote=k, vivo=vivo, mercados=mercados[i:i + lote]), {"configurable": {"thread_id": k}})["final"]
    return final


def correr(vivo):
    casos = json.loads(CASOS.read_text("utf8"))
    final = filtrar([{k: c[k] for k in ("id", "pregunta", "reglas")} for c in casos], "examen", vivo)
    t = pd.DataFrame([dict(id=c["id"], esperado=c["esperado"], decision=final[c["id"]]["decision"], solo_reglas="vetar" if filtro.regla(c["pregunta"]) else "admitir",
                           via=final[c["id"]]["via"], en_instrucciones=c["id"] in EN_INSTRUCCIONES, pregunta=c["pregunta"], motivo=final[c["id"]]["motivo"]) for c in casos])
    t.to_csv(SALIDA / "examen_filtro.csv", index=False)
    return t


def resumir(t):
    def r(x, col):
        prohibidos, validos = x[x.esperado == "vetar"], x[x.esperado == "admitir"]
        return dict(casos=len(x), prohibidos=len(prohibidos), se_colaron=int((prohibidos[col] == "admitir").sum()), vetados=int((prohibidos[col] == "vetar").sum()),
                    validos=len(validos), vetados_por_error=int((validos[col] == "vetar").sum()), a_persona=int((x[col] == "persona").sum()), aciertos=int((x[col] == x.esperado).sum()))
    return pd.DataFrame([dict(filtro="Solo reglas en código", grupo="todos") | r(t, "solo_reglas"), dict(filtro="Agente LangGraph", grupo="todos") | r(t, "decision"),
                         dict(filtro="Agente LangGraph", grupo="sin los 7 ejemplos de las instrucciones") | r(t[~t.en_instrucciones], "decision")])
