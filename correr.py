"""Uso: python correr.py [verificar | examen | vivo | puntuar | datos | serie | persona]
Sin argumentos recalcula todo desde los registros guardados: no usa internet ni llama a Claude."""
import sys, warnings
warnings.filterwarnings("ignore")
from src import datos

NUEVO = "--nuevo" in sys.argv  # solo con --nuevo se llama a Claude
orden = next((a for a in sys.argv[1:] if not a.startswith("-")), "verificar")

if orden == "datos":        # vuelve a bajar la muestra de Polymarket (~5 min)
    datos.guardar()
elif orden == "serie":      # vuelve a pronosticar con Chronos-3 (~2 min en CPU)
    from src import serie
    m, p, d = datos.cargar()
    serie.pronosticar(d, p)
elif orden == "puntuar":    # compara el registro en vivo con lo que ya se resolvió
    from src import en_vivo
    t = en_vivo.puntuar()
    print("Faltan desenlaces: se necesitan al menos 10" if t is None else t.to_string(index=False))
elif orden == "persona":    # muestra la cola de dudas del filtro
    from src import en_vivo
    import pandas as pd
    x = pd.read_csv(en_vivo.CARPETA / "filtro.csv")
    for r in x[x.filtro == "persona"].itertuples():
        print(f"- {r.pregunta}\n  {r.motivo}\n")
else:
    from src import en_vivo, evaluar, examen, informe
    m, p, d = datos.cargar()
    if orden == "vivo" and NUEVO:
        print("mercados capturados:", en_vivo.capturar())
        for f in ("serie.csv",):
            (en_vivo.CARPETA / f).unlink(missing_ok=True)
    r = evaluar.correr(d, m, p)
    t = examen.correr(NUEVO and orden == "examen")
    x, reg = en_vivo.pronosticar(NUEVO and orden == "vivo")
    informe.escribir(r, examen.resumir(t), t, x, reg)
    print("Listo: README.md, resumen.html y resultados/")
