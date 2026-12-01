"""Nivel 2 sobre MDB-Drums, con el mismo protocolo que evaluar.py.

El nivel 2 conservó los pesos de ADTOF (época 0) y solo cambió los umbrales, recalibrados en validación.
Este script reutiliza el modelo, el pre-proceso, la detección de picos y la métrica de evaluar.py, y
cambia solo los umbrales. Se corre en el contenedor, después de evaluar.py:
    python docs/report/experimento/evaluar_nivel2.py
"""
import json, time
from pathlib import Path

import numpy as np
import pandas as pd

# Definiciones de evaluar.py (todo lo anterior al bucle principal), sin volver a correr la evaluación
fuente = Path(__file__).with_name("evaluar.py").read_text()
exec(fuente.split("canciones = sorted(")[0])

UMBRALES_N2 = {"BD": 0.10, "SD": 0.10, "TT": 0.52, "HH": 0.12, "CY": 0.32}
CACHE_N2 = EVAL / "nivel2"
CACHE_N2.mkdir(parents=True, exist_ok=True)


def nivel2(cancion, cond):
    cache = CACHE_N2 / f"{cancion}_{cond}.json"
    if cache.exists():
        return json.loads(cache.read_text())
    ruta = audio_de(cancion, cond)
    if not ruta.exists():
        return None
    y, _ = librosa.load(str(ruta), sr=SR, mono=True)
    inicio = time.perf_counter()
    with torch.no_grad():
        act = modelo(torch.from_numpy(espectrograma(y))[None])[0].numpy()
    golpes = {c: detectar_picos(act[:, i], UMBRALES_N2[c]).tolist() for i, c in enumerate(CLASES)}
    salida = {"golpes": golpes, "segundos": time.perf_counter() - inicio, "duracion": len(y) / SR}
    cache.write_text(json.dumps(salida))
    return salida


canciones = sorted(p.stem.replace("_class", "").replace("MusicDelta_", "")
                   for p in (RAIZ / "annotations" / "class").glob("*_class.txt"))
filas = []
for cancion in canciones:
    ref = anotaciones(cancion)
    for cond in ("drum", "stem", "mix"):
        pred = nivel2(cancion, cond)
        if pred is None:
            continue
        for c in CLASES:
            tp = len(emparejar(ref[c], pred["golpes"][c]))
            filas.append({"modelo": "Nivel2", "cond": cond, "cancion": cancion, "prueba": cancion in PRUEBA,
                          "clase": c, "tp": tp, "fp": len(pred["golpes"][c]) - tp, "fn": len(ref[c]) - tp})

res = pd.DataFrame(filas)
res.to_csv(SALIDA / "resultados_nivel2_por_cancion.csv", index=False)


def resumen(df, por):
    t = df.groupby(por)[["tp", "fp", "fn"]].sum()
    t[["P", "R", "F1"]] = [prf(*f) for f in t[["tp", "fp", "fn"]].to_numpy()]
    return t


for nombre, sub in (("prueba", res[res["prueba"]]), ("todas", res)):
    micro = resumen(sub, ["modelo", "cond"])
    por_clase = resumen(sub, ["modelo", "cond", "clase"])["F1"].unstack()[CLASES]
    micro["F1 macro"] = por_clase.mean(axis=1)
    micro["canciones"] = sub.groupby(["modelo", "cond"])["cancion"].nunique()
    tabla = micro.join(por_clase)
    tabla.round(4).to_csv(SALIDA / f"resumen_nivel2_{nombre}.csv")
    print(f"\n=== {nombre} ===")
    print(tabla.round(3).to_string())
