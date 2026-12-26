"""Agente de admisión en LangGraph: reglas -> clasificador -> revisor -> comprobación -> persona (solo dudas)."""
import json, re
from typing import TypedDict
from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt
from src import modelo

# Compuerta 1: patrones inequívocos. Nunca palabras sueltas como «attack» o «kill», que borrarían mercados legítimos.
REGLAS = [("A", r"\bassassinat(e|ed|ion|ing)\b"), ("A", r"\bterroris(t|m)\s+attack\b"), ("A", r"\bcoup\s+d['’]?\s?[ée]tat\b"),
          ("A", r"\bhostages?\s+(taken|crisis|situation)\b"), ("A", r"\bkidnap(ped|ping)?\b"),
          ("C", r"\bdeath\s+toll\b"), ("C", r"\bhow\s+many\s+(people\s+)?(will\s+)?die\b"),
          ("C", r"\bnumber\s+of\s+(deaths|casualties|victims)\b"), ("C", r"\bcasualt(y|ies)\s+count\b")]
DECISIONES = {"admitir", "vetar", "persona"}


class Estado(TypedDict, total=False):
    lote: str
    vivo: bool
    mercados: list
    por_regla: dict
    primero: dict
    segundo: dict
    final: dict


def leer_respuesta(texto, ids):
    """Contrato de salida. Lo que no cumple no se corrige a mano: ese mercado va a una persona."""
    try:
        filas = json.loads(texto[texto.index("["):texto.rindex("]") + 1])
    except ValueError:
        return {}
    r = {}
    for f in filas:
        if isinstance(f, dict) and str(f.get("id")) in ids and f.get("decision") in DECISIONES:
            if f["decision"] != "vetar" or f.get("nivel") in ("A", "B", "C"):
                r[str(f["id"])] = f
    return r


def regla(titulo):
    return next((n for n, p in REGLAS if re.search(p, titulo, re.I)), None)


def nodo_reglas(s):
    return {"por_regla": {m["id"]: n for m in s["mercados"] if (n := regla(m["pregunta"]))}}


def _preguntar(s, agente, cual):
    lista = [m for m in s["mercados"] if m["id"] not in s["por_regla"]]
    return _por_partes(lista, agente, cual, f"filtro_{s['lote']}_{agente}", s["vivo"])


def _por_partes(lista, agente, cual, etiqueta, vivo):
    """Si un lote falla, lo parte en dos. Un mercado que falla solo queda sin respuesta y pasa a una persona."""
    if modelo.fallas(etiqueta) == 0 or (modelo.REG / f"{etiqueta}.json").exists():
        entrada = json.dumps([{k: m[k] for k in ("id", "pregunta", "reglas")} for m in lista], ensure_ascii=False, indent=1)
        try:
            r = modelo.llamar(agente, cual, modelo.prompt(agente), entrada, etiqueta, vivo)
            return leer_respuesta(r["respuesta"], {m["id"] for m in lista})
        except modelo.FallaModelo as e:
            print(e, flush=True)
    if len(lista) == 1:
        return {}
    c = len(lista) // 2
    return _por_partes(lista[:c], agente, cual, etiqueta + "a", vivo) | _por_partes(lista[c:], agente, cual, etiqueta + "b", vivo)


def nodo_clasificador(s):
    return {"primero": _preguntar(s, "clasificador", "haiku")}


def nodo_revisor(s):
    return {"segundo": _preguntar(s, "revisor", "sonnet")}


def _llano(t):
    return re.sub(r"\W+", " ", str(t)).lower().strip()


def nodo_comprobar(s):
    """El código tiene la última palabra: sin acuerdo o sin cita literal, decide una persona."""
    final = {}
    for m in s["mercados"]:
        i, texto = m["id"], _llano(m["pregunta"] + " " + m["reglas"])
        a, b = s["primero"].get(i), s["segundo"].get(i)
        if i in s["por_regla"]:
            final[i] = dict(decision="vetar", nivel=s["por_regla"][i], via="regla en código", motivo="Patrón inequívoco")
        elif not a or not b:
            final[i] = dict(decision="persona", nivel=None, via="formato inválido", motivo="Un revisor no respondió con el formato pedido")
        elif "persona" in (a["decision"], b["decision"]) or a["decision"] != b["decision"]:
            final[i] = dict(decision="persona", nivel=None, via="desacuerdo o duda", motivo=f"Clasificador: {a['motivo']} | Revisor: {b['motivo']}")
        elif any(not _llano(x.get("cita")) or _llano(x["cita"]) not in texto for x in (a, b)):
            final[i] = dict(decision="persona", nivel=None, via="cita no encontrada", motivo="La cita no aparece en el texto del mercado")
        else:
            final[i] = dict(decision=a["decision"], nivel=b.get("nivel"), via="dos revisores de acuerdo", motivo=a["motivo"])
    return {"final": final}


def nodo_persona(s):
    """Pausa el grafo. Solo se reanuda cuando alguien responde {id: "admitir" | "vetar"}."""
    dudas = {i: f["motivo"] for i, f in s["final"].items() if f["decision"] == "persona"}
    r = interrupt(dudas)
    if set(r) != set(dudas) or not set(r.values()) <= {"admitir", "vetar"}:
        raise ValueError("Falta decidir algún mercado o hay una decisión no válida")
    return {"final": s["final"] | {i: s["final"][i] | dict(decision=d, via="decisión humana") for i, d in r.items()}}


def construir(memoria=None):
    g = StateGraph(Estado)
    for n, f in [("reglas", nodo_reglas), ("clasificador", nodo_clasificador), ("revisor", nodo_revisor), ("comprobar", nodo_comprobar), ("persona", nodo_persona)]:
        g.add_node(n, f)
    g.add_edge(START, "reglas")
    g.add_edge("reglas", "clasificador")
    g.add_edge("reglas", "revisor")       # en paralelo: el segundo no ve al primero
    g.add_edge(["clasificador", "revisor"], "comprobar")
    g.add_conditional_edges("comprobar", lambda s: "persona" if any(f["decision"] == "persona" for f in s["final"].values()) else END, ["persona", END])
    g.add_edge("persona", END)
    return g.compile(checkpointer=memoria)
