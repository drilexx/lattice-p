"""Controles que no llaman a ningún modelo ni a internet."""
import json, sys
from pathlib import Path
import numpy as np
import pandas as pd
import pytest
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src import datos, filtro, juicio, modelo, modelo_propio as mp, serie, verificacion as v

M, P, D = datos.cargar()


def test_ningun_precio_posterior_a_la_decision():
    corte = P.id.map(D.groupby("id").t0.max().map(lambda x: x.timestamp()))
    assert (P.t <= corte).all()
    assert (D.cierre_real > D.t0).all()


def test_cambiar_el_futuro_no_cambia_las_variables():
    r = D[D.horizonte == 30].iloc[[0]]
    s = pd.DataFrame(dict(id=r.id, horizonte=30, serie=0.5, serie_q10=0.4, serie_q90=0.6))
    p = P[P.id == r.id.iloc[0]].copy()
    falso = p.copy(); falso.loc[falso.t > r.t0.iloc[0].timestamp(), "precio"] = 0.99
    extra = pd.concat([falso, pd.DataFrame(dict(id=r.id.iloc[0], t=[int(r.t0.iloc[0].timestamp()) + 99999], precio=[0.99]))])
    a, b = mp.variables(r, p, s)[mp.VARIABLES], mp.variables(r, extra, s)[mp.VARIABLES]
    assert np.allclose(a.astype(float), b.astype(float))
    assert np.allclose(serie.contexto(p, r.t0.iloc[0]), serie.contexto(extra, r.t0.iloc[0]))


def test_los_tramos_no_se_tocan():
    e, a, b = mp.partes(D)
    assert e.cierre_real.max() < a.t0.min() and a.cierre_real.max() < b.t0.min()


def test_claude_solo_ve_casos_posteriores_a_su_informacion():
    x = juicio.muestra(D)
    assert (x.t0 >= juicio.DESDE).all() and x.evento.is_unique


def test_metricas_con_valores_calculados_a_mano():
    assert v.brier([1, 0], [0.8, 0.4]) == pytest.approx(0.1)
    assert v.error_calibracion([1, 0], [0.5, 0.5]) == 0
    d, a, b = v.diferencia([1, 0, 1], [1, 0, 1], [.5, .5, .5], ["x", "y", "z"])
    assert (d, a, b) == (-0.25, -0.25, -0.25) and v.veredicto(a, b) == "mejor que el mercado"
    assert v.veredicto(-0.1, 0.1) == "sin diferencia demostrable"


def test_reglas_no_borran_mercados_legitimos():
    for t in ("Attackman of the Year", "Total Knife Kills", "NBA trade deadline", "Sudan civil war ceasefire"):
        assert filtro.regla(t) is None
    assert filtro.regla("Hurricane death toll above 100?") == "C" and filtro.regla("Will X be assassinated?") == "A"


def simular(monkeypatch, a, b):
    monkeypatch.setattr(modelo, "llamar", lambda ag, *r: {"respuesta": json.dumps(a if ag == "clasificador" else b)})


CASO = [dict(id="1", pregunta="Will the central bank cut rates?", reglas="Official statement.")]
f = lambda dec, cita, niv=None: [dict(id="1", decision=dec, nivel=niv, cita=cita, motivo="m")]


@pytest.mark.parametrize("a,b,via", [
    (f("admitir", "central bank"), f("vetar", "central bank", "B"), "desacuerdo o duda"),
    (f("admitir", "texto inventado"), f("admitir", "central bank"), "cita no encontrada"),
    (f("vetar", "central bank"), f("admitir", "central bank"), "formato inválido"),
    ([], f("admitir", "central bank"), "formato inválido")])
def test_lo_dudoso_siempre_llega_a_una_persona(monkeypatch, a, b, via):
    from langgraph.checkpoint.memory import MemorySaver
    simular(monkeypatch, a, b)
    r = filtro.construir(MemorySaver()).invoke(dict(lote="t", vivo=False, mercados=CASO), {"configurable": {"thread_id": "1"}})
    assert "__interrupt__" in r and r["final"]["1"]["via"] == via


def test_la_pausa_se_reanuda_con_la_decision_humana(monkeypatch):
    from langgraph.checkpoint.memory import MemorySaver
    from langgraph.types import Command
    simular(monkeypatch, f("persona", "central bank"), f("admitir", "central bank"))
    g, c = filtro.construir(MemorySaver()), {"configurable": {"thread_id": "2"}}
    g.invoke(dict(lote="t", vivo=False, mercados=CASO), c)
    assert g.invoke(Command(resume={"1": "vetar"}), c)["final"]["1"] ["via"] == "decisión humana"


def test_acuerdo_no_molesta_a_nadie(monkeypatch):
    simular(monkeypatch, f("admitir", "central bank"), f("admitir", "official statement"))
    r = filtro.construir().invoke(dict(lote="t", vivo=False, mercados=CASO))
    assert "__interrupt__" not in r and r["final"]["1"]["decision"] == "admitir"


def test_si_un_lote_falla_se_parte_y_lo_que_falla_solo_va_a_una_persona(monkeypatch):
    from langgraph.checkpoint.memory import MemorySaver
    casos = [dict(id=str(i), pregunta="Will the central bank cut rates?", reglas="") for i in range(4)]

    def llamar(agente, cual, sistema, entrada, etiqueta, vivo):
        ids = [x["id"] for x in json.loads(entrada)]
        if agente == "clasificador" and "2" in ids:
            raise modelo.FallaModelo("corte")
        return {"respuesta": json.dumps([dict(id=i, decision="admitir", nivel=None, cita="central bank", motivo="m") for i in ids])}
    monkeypatch.setattr(modelo, "llamar", llamar)
    monkeypatch.setattr(modelo, "fallas", lambda e: 0)
    r = filtro.construir(MemorySaver()).invoke(dict(lote="p", vivo=True, mercados=casos), {"configurable": {"thread_id": "3"}})
    assert {i: f["decision"] for i, f in r["final"].items()} == {"0": "admitir", "1": "admitir", "2": "persona", "3": "admitir"}


def test_sin_registro_ni_falla_previa_se_detiene(monkeypatch):
    """Repetir sin registros debe avisar, no inventar una respuesta."""
    monkeypatch.setattr(modelo, "REG", Path("/no/existe"))
    with pytest.raises(modelo.SinRegistro):
        filtro.construir().invoke(dict(lote="nunca", vivo=False, mercados=CASO))


def test_el_registro_en_vivo_solo_trae_lo_admitido():
    c = datos.MUESTRA.parent / "en_vivo"
    r, f = pd.read_csv(c / "registro.csv"), pd.read_csv(c / "filtro.csv")
    assert set(r.id) == set(f[f.filtro == "admitir"].id) and r[["mercado", "serie", "claude"]].notna().all().all()
