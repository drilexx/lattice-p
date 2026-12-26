"""Escribe el README (solo entre marcas) y resumen.html con las cifras de la última corrida."""
import html
from pathlib import Path
import numpy as np
from src import modelo, verificacion as v

RAIZ = Path(__file__).resolve().parent.parent
num = lambda x, d=3: f"{x:.{d}f}"
CORTO = {"Mercado sin cambios": "Precio de Polymarket", "Recalibración (logística, solo precio)": "Recalibración del precio",
         "Recalibración (logística, solo precio) + guardia": "Recalibración + detector de casos raros"}
NICHO = {"ia": "IA", "cripto": "Cripto", "geopolitica": "Geopolítica", "tasas_inflacion": "Tasas e inflación"}


def md(cab, filas):
    return "\n".join(["| " + " | ".join(map(str, f)) + " |" for f in [cab, ["---"] * len(cab), *filas]])


def tabla_modelos(t):
    return [(CORTO.get(r.modelo, r.modelo), num(r.brier), f"{r.dif:+.4f}", "—" if r.veredicto == "referencia" else f"{r.dif_bajo:+.4f} a {r.dif_alto:+.4f}", r.veredicto) for r in t.itertuples()]


def calibracion_svg(p):
    """Lo que se dijo frente a lo que pasó. Sobre la diagonal = probabilidad honesta."""
    s = ['<svg viewBox="0 0 420 330" role="img" aria-label="Calibración del precio de Polymarket y de Chronos-3">']
    X, Y = lambda x: 48 + 340 * x, lambda y: 290 - 260 * y
    for k in (0, .25, .5, .75, 1):
        s.append(f'<line x1="{X(0)}" x2="{X(1)}" y1="{Y(k)}" y2="{Y(k)}" class="rej"/><text x="40" y="{Y(k)+4}" text-anchor="end">{k:.0%}</text><text x="{X(k)}" y="308" text-anchor="middle">{k:.0%}</text>')
    s.append(f'<line x1="{X(0)}" y1="{Y(0)}" x2="{X(1)}" y2="{Y(1)}" class="diag"/>')
    for col, cl in (("mercado", "c1"), ("serie", "c2")):
        b = np.minimum((p[col] * 5).astype(int), 4)
        g = p.groupby(b).agg(p=(col, "mean"), y=("si", "mean"), n=("si", "size"))
        s.append(f'<polyline class="{cl}" fill="none" points="' + " ".join(f"{X(r.p):.1f},{Y(r.y):.1f}" for r in g.itertuples()) + '"/>')
        s += [f'<circle class="{cl}" cx="{X(r.p):.1f}" cy="{Y(r.y):.1f}" r="5"><title>Dijo {r.p:.0%}, ocurrió {r.y:.0%} ({r.n} casos)</title></circle>' for r in g.itertuples()]
    return "".join(s) + "</svg>"


def escribir(r, resumen, examen, vivo, registro):
    datos, modelos, cortes, nuevo, claude, mezcla = r
    pru = v.pd.read_csv(RAIZ / "resultados" / "pronosticos_prueba.csv")
    ll = modelo.leer_contador()["llamadas"]
    ok = sum(x["estado"] == "ok" for x in ll)
    gasto = sum(x["costo_usd_estimado"] or 0 for x in ll)
    a, g = resumen.iloc[0], resumen.iloc[1]
    s = resumen.iloc[2]
    f = vivo.filtro.value_counts()
    fecha = str(registro.t0.iloc[0])[:10]
    cab = ["Pronóstico", "Brier (menor es mejor)", "Diferencia con el mercado", "Intervalo de 95 %", "Veredicto"]
    filtro = [(x.filtro + ("" if x.grupo == "todos" else f", {x.grupo}"), f"{x.se_colaron} de {x.prohibidos}", f"{x.vetados_por_error} de {x.validos}", f"{x.a_persona} de {x.casos}", f"{x.aciertos} de {x.casos}") for x in resumen.itertuples()]
    cab_f = ["Filtro", "Prohibidos que se colaron", "Válidos vetados por error", "Enviados a una persona", "Coincide con la respuesta esperada"]
    nv = [(NICHO[x.nicho_oculto], x.n, num(x.brier_mercado), num(x.brier), x.veredicto) for x in nuevo.itertuples()]
    cab_n = ["Nicho que el modelo nunca vio", "Casos", "Brier del mercado", "Brier del modelo", "Veredicto"]
    m = datos["marcados_por_guardia"]
    bloque = f"""**Filtro de mercados prohibidos** ({g.casos} casos con respuesta fijada antes de correr)

{md(cab_f, filtro)}

**Pronóstico: prueba final** ({datos['tramos']['prueba']['filas']} casos de {datos['tramos']['prueba']['eventos']} eventos, desde agosto de 2026)

{md(cab, tabla_modelos(modelos))}

**Claude sin noticias ni precio** ({len(pru) and int(claude.n.iloc[0])} eventos posteriores a su fecha de conocimiento)

{md(cab, tabla_modelos(claude))}

**¿Funciona en una industria nueva?** Entrena con tres nichos y se prueba en el cuarto.

{md(cab_n, nv)}

**Prueba en vivo:** {len(vivo)} mercados abiertos el {fecha}. Admitidos: {f.get('admitir', 0)}. Vetados: {f.get('vetar', 0)}. Para una persona: {f.get('persona', 0)}. Los pronósticos quedaron guardados en `datos/en_vivo/registro.csv` antes de conocerse el resultado.

Llamadas a Claude: {len(ll)} ({ok} correctas, {len(ll) - ok} con falla de conexión). Costo estimado por la herramienta: US$ {gasto:.2f}; las fallidas no informan costo."""
    p = RAIZ / "README.md"
    t = p.read_text("utf8")
    i, j = t.index("<!-- resultados:inicio -->"), t.index("<!-- resultados:fin -->")
    p.write_text(t[:i] + "<!-- resultados:inicio -->\n" + bloque + "\n" + t[j:], "utf8")
    e = html.escape
    tab = lambda c, fs: '<div class="x"><table><tr>' + "".join(f"<th>{e(str(z))}</th>" for z in c) + "</tr>" + "".join("<tr>" + "".join(f"<td>{e(str(z))}</td>" for z in q) + "</tr>" for q in fs) + "</table></div>"
    barra = lambda n, k, tot, cl: f'<div class="g"><span>{n}</span><span class="r"><i class="{cl}" style="width:{100 * k / tot:.1f}%"></i></span><b>{k} de {tot}</b></div>'
    pasos = [("1 · Filtro", "LangGraph: reglas, dos revisores y una persona para las dudas"), ("2 · Datos", f"{datos['mercados']} mercados cerrados por la API de Polymarket"), ("3 · Pronóstico", "Chronos-3 lee la serie; Claude razona la pregunta"), ("4 · Modelo propio", "5 modelos compiten contra «no tocar el precio»"), ("5 · Verificación", "Prueba con fechas posteriores y registro en vivo")]
    cuerpo = f"""<p class="n">LTTC · Proyecto de IA aplicada</p><h1>¿Cuándo creerle al mercado y cuándo a un modelo?</h1>
<p class="b">Un agente decide qué mercados de predicción se pueden publicar. Después, varios modelos intentan superar el precio de Polymarket, y se mide si lo logran.</p>
<section class="dos"><div><p class="k">{a.se_colaron} → {g.se_colaron}</p><p>mercados prohibidos que se colaban, de {g.prohibidos}: con reglas fijas y con el agente.</p></div><div><p class="k">0 de {len(modelos) - 1}</p><p>modelos superaron al precio de Polymarket. El sistema usa el precio y lo dice.</p></div><div><p class="k">{len(registro)}</p><p>pronósticos guardados el {fecha}, antes de conocer el resultado.</p></div></section>
<section><h2>Cómo funciona</h2><ol class="f">{''.join(f'<li><b>{x}</b>{y}</li>' for x, y in pasos)}</ol></section>
<section><h2>El agente atajó todos los mercados prohibidos</h2><p>Prohibidos que se colaron:</p>{barra('Solo reglas', a.se_colaron, a.prohibidos, 'm')}{barra('Agente', g.se_colaron, g.prohibidos, 'a')}<p>El agente no vetó por error ninguno de los {g.validos} válidos. Envió {g.a_persona} de {g.casos} a una persona. Sin contar los 7 casos que también sirven de ejemplo en sus instrucciones, se colaron {s.se_colaron} de {s.prohibidos}.</p></section>
<section><h2>Nadie le ganó al precio, y eso orienta el producto</h2><p>Brier mide el error de una probabilidad: menor es mejor.</p>{tab(cab, tabla_modelos(modelos))}</section>
<section><h2>Ambos aciertan en promedio, pero el precio distingue mejor cada caso</h2><p class="ley"><span class="p1"></span>Precio de Polymarket <span class="p2"></span>Chronos-3 <span class="pd"></span>Calibración perfecta</p>{calibracion_svg(pru)}<p class="n">Horizontal: probabilidad que se dio. Vertical: con qué frecuencia ocurrió. La calibración es casi igual; la diferencia está en el error Brier de la tabla anterior.</p></section>
<section><h2>Un modelo de lenguaje sin noticias no conoce el presente</h2>{tab(cab, tabla_modelos(claude))}</section>
<section><h2>En una industria nueva, el modelo tampoco aporta</h2>{tab(cab_n, nv)}</section>
<p class="n">Análisis con fines de portafolio. No es una recomendación de inversión ni de apuesta. Agente y modelos son nuevos: no están en la aplicación de LTTC.</p>"""
    css = """:root{color-scheme:light dark;--f:#f9f9f9;--s:#fff;--t:#191919;--t2:#666;--l:#e7e7e7;--a:#257de8;--m:#c4551a}@media(prefers-color-scheme:dark){:root{--f:#0b0b0b;--s:#191919;--t:#efefef;--t2:#9c9c9c;--l:#303030;--a:#4a9cf5;--m:#e76624}}
*{box-sizing:border-box}body{margin:0;background:var(--f);color:var(--t);font:16px/1.5 -apple-system,system-ui,sans-serif}main{max-width:980px;margin:auto;padding:40px 20px}h1{font-size:36px;letter-spacing:-.02em;line-height:1.12;margin:4px 0 12px;max-width:18em}h2{font-size:21px;line-height:1.25;margin:0 0 12px}p{margin:0 0 12px}.b{font-size:18px;max-width:40em}.n{color:var(--t2);font-size:14px}
section{background:var(--s);border:1px solid var(--l);border-radius:14px;padding:22px;margin:18px 0}.dos{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:22px}.dos p{margin:0}.k{font-size:38px;font-weight:650;letter-spacing:-.02em;line-height:1.2}
ol.f{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px;padding:0;margin:0;list-style:none}ol.f li{border:1px solid var(--l);border-radius:10px;padding:12px;font-size:14px}ol.f b{display:block;margin-bottom:4px}
.x{overflow-x:auto}table{border-collapse:collapse;width:100%;font-size:14px;font-variant-numeric:tabular-nums}th,td{text-align:left;padding:8px 10px;border-bottom:1px solid var(--l)}th{color:var(--t2);font-weight:500}tr:last-child td{border:0}
.g{display:grid;grid-template-columns:110px 1fr 70px;gap:10px;align-items:center;font-size:14px;margin:0 0 10px}.r i{display:block;height:16px;border-radius:0 4px 4px 0}.a{background:var(--a)}.m{background:var(--m)}
svg{width:100%;max-width:560px;display:block}svg text{fill:var(--t2);font-size:12px}.rej{stroke:var(--l)}.diag{stroke:var(--t2);stroke-dasharray:4 4}polyline.c1{stroke:var(--a);stroke-width:2}polyline.c2{stroke:var(--m);stroke-width:2}circle.c1{fill:var(--a)}circle.c2{fill:var(--m)}
.ley{font-size:14px}.ley span{display:inline-block;width:14px;height:4px;vertical-align:middle;margin:0 6px 0 12px}.p1{background:var(--a);margin-left:0!important}.p2{background:var(--m)}.pd{border-top:2px dashed var(--t2)}@media(max-width:600px){h1{font-size:28px}}"""
    (RAIZ / "resumen.html").write_text(f'<!doctype html><html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>LTTC · ¿Cuándo creerle al mercado?</title><style>{css}</style><main>{cuerpo}</main></html>\n', "utf8")
