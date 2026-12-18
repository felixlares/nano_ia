"""
Exporta los cerebros PyTorch (.pth) de `cerebros_guardados/` a un formato
compacto (binario Int16 + catalogo.json) dentro de `docs/cerebros/` para
ejecutarlos directamente en cualquier celular vía GitHub Pages (PWA).
"""

import glob
import json
import os
import numpy as np
import torch


CARPETA_ORIGEN = "cerebros_guardados"
CARPETA_DESTINO = os.path.join("docs", "cerebros")
CARPETA_ORIGEN_COM = "cerebros_guardados_com"
CARPETA_DESTINO_COM = os.path.join("docs", "cerebros_com")
CARPETA_ORIGEN_V3 = "cerebros_guardados_v3"
CARPETA_DESTINO_V3 = os.path.join("docs", "cerebros_v3")
CAPAS_ORDEN = ["capa_entrada", "capa_oculta_1", "capa_oculta_2", "capa_salida"]
CAPA_SENAL = "capa_senal"


def _cuantizar_int16(tensor):
    arr = tensor.detach().cpu().numpy().astype(np.float32).reshape(-1)
    max_abs = float(np.max(np.abs(arr))) if arr.size > 0 else 0.0
    escala = (max_abs / 32767.0) if max_abs > 0.0 else 1.0
    q = np.clip(np.round(arr / escala), -32767, 32767).astype("<i2")
    return q, escala


def _etiqueta_amigable(nombre_base, info_ranking):
    if nombre_base in info_ranking:
        r = info_ranking[nombre_base]
        icono = "🏆" if r["cat"] == "campeon" else "⭐"
        tipo = "Campeón" if r["cat"] == "campeon" else "Élite"
        return f"{icono} {tipo} Top #{r['puesto']} ({r['agente']} · {r['puntuacion']} pts)"
    if "heroe_h0" in nombre_base:
        return "🗡️ Héroe h0 Final"
    if "heroe_h1" in nombre_base:
        return "🗡️ Héroe h1 Final"
    if "bestia_b0" in nombre_base:
        return "🐉 Dragón b0 Final"
    if "bestia_b1" in nombre_base:
        return "🐉 Dragón b1 Final"
    return nombre_base


def exportar_carpeta(carpeta_origen, carpeta_destino, etiqueta_modo="base"):
    if not os.path.isdir(carpeta_origen):
        print(f"[!] Carpeta no encontrada ({etiqueta_modo}): {carpeta_origen}/ (se omite)")
        return

    os.makedirs(carpeta_destino, exist_ok=True)

    # Limpiar .bin previos para no dejar archivos huérfanos
    for viejo in glob.glob(os.path.join(carpeta_destino, "*.bin")):
        os.remove(viejo)

    # Leer Hall of Fame si existe
    ruta_ranking = os.path.join(carpeta_origen, "ranking_cerebros.json")
    ranking_raw = {"campeon": [], "elite": []}
    info_ranking = {}
    if os.path.exists(ruta_ranking):
        with open(ruta_ranking, mode="r", encoding="utf-8") as fh:
            ranking_raw = json.load(fh)
        for cat in ("campeon", "elite"):
            for e in ranking_raw.get(cat, []):
                base = os.path.splitext(e["archivo"])[0]
                info_ranking[base] = {
                    "cat": cat,
                    "puesto": e["puesto"],
                    "agente": e["agente"],
                    "episodio": e["episodio"],
                    "puntuacion": e["puntuacion"],
                }

    record_top1 = float(ranking_raw["campeon"][0]["puntuacion"]) if ranking_raw.get("campeon") else 0.0

    # Leer diccionario de lenguaje emergente si fue generado por analizar_lenguaje.py
    ruta_dicc = os.path.join(carpeta_origen, "diccionario_lenguaje.json")
    diccionario_lenguaje = None
    if os.path.exists(ruta_dicc):
        with open(ruta_dicc, mode="r", encoding="utf-8") as fd:
            diccionario_lenguaje = json.load(fd)

    catalogo = {
        "version": 2,
        "modo": etiqueta_modo,
        "record_top1": record_top1,
        "ranking": ranking_raw,
        "heroes": [],
        "bestias": [],
    }
    if diccionario_lenguaje is not None:
        catalogo["diccionario_lenguaje"] = diccionario_lenguaje

    archivos_pth = sorted(glob.glob(os.path.join(carpeta_origen, "*.pth")))
    if not archivos_pth:
        print(f"[!] No se encontraron archivos .pth en {carpeta_origen}/")
        return

    print(f"\n[*] Exportando cerebros ({etiqueta_modo}): {carpeta_origen}/ -> {carpeta_destino}/")
    for ruta_pth in archivos_pth:
        nombre_archivo = os.path.basename(ruta_pth)
        nombre_base = os.path.splitext(nombre_archivo)[0]
        sd = torch.load(ruta_pth, weights_only=True, map_location="cpu")

        bloques = []
        capas_meta = []
        offset = 0

        def _empaquetar_capa(nombre_capa):
            nonlocal offset
            w = sd[f"{nombre_capa}.weight"]
            b = sd[f"{nombre_capa}.bias"]
            out_dim, in_dim = int(w.shape[0]), int(w.shape[1])

            wq, w_esc = _cuantizar_int16(w)
            bq, b_esc = _cuantizar_int16(b)

            bloques.append(wq.tobytes())
            w_offset = offset
            offset += wq.size

            bloques.append(bq.tobytes())
            b_offset = offset
            offset += bq.size

            return {
                "in": in_dim,
                "out": out_dim,
                "w_offset": w_offset,
                "w_scale": round(w_esc, 10),
                "b_offset": b_offset,
                "b_scale": round(b_esc, 10),
            }

        for nombre_capa in CAPAS_ORDEN:
            capas_meta.append(_empaquetar_capa(nombre_capa))

        tiene_com = f"{CAPA_SENAL}.weight" in sd
        capa_senal_meta = _empaquetar_capa(CAPA_SENAL) if tiene_com else None

        nombre_bin = f"{nombre_base}.bin"
        ruta_bin = os.path.join(carpeta_destino, nombre_bin)
        with open(ruta_bin, "wb") as fb:
            for bloque in bloques:
                fb.write(bloque)

        tam_kb = round(os.path.getsize(ruta_bin) / 1024.0, 1)
        rol = "bestia" if "bestia" in nombre_base else "heroe"
        entrada = {
            "id": nombre_base,
            "etiqueta": _etiqueta_amigable(nombre_base, info_ranking),
            "archivo": nombre_bin,
            "num_entradas": capas_meta[0]["in"],
            "tiene_comunicacion": tiene_com,
            "tamano_kb": tam_kb,
            "capas": capas_meta,
        }
        if capa_senal_meta is not None:
            entrada["capa_senal"] = capa_senal_meta

        if rol == "bestia":
            catalogo["bestias"].append(entrada)
        else:
            catalogo["heroes"].append(entrada)

        com_tag = " + señales α/β/γ" if tiene_com else ""
        print(
            f"  [OK] {nombre_archivo} -> {carpeta_destino}/{nombre_bin} "
            f"({tam_kb} KB, {capas_meta[0]['in']} entradas{com_tag})"
        )

    # Ordenar héroes poniendo primero Top 1..3, Élites 1..2 y luego Finales
    def orden_heroe(item):
        i = item["id"]
        if "campeon_top" in i:
            return (0, i)
        if "elite_top" in i:
            return (1, i)
        return (2, i)

    catalogo["heroes"].sort(key=orden_heroe)
    catalogo["bestias"].sort(key=lambda x: x["id"])

    ruta_catalogo = os.path.join(carpeta_destino, "catalogo.json")
    with open(ruta_catalogo, "w", encoding="utf-8") as fc:
        json.dump(catalogo, fc, indent=2, ensure_ascii=False)

    print(
        f"[*] Exportación ({etiqueta_modo}) lista: {len(catalogo['heroes'])} héroes y "
        f"{len(catalogo['bestias'])} bestias en {carpeta_destino}/"
    )


def exportar_todos():
    exportar_carpeta(CARPETA_ORIGEN, CARPETA_DESTINO, etiqueta_modo="clasico")
    exportar_carpeta(CARPETA_ORIGEN_COM, CARPETA_DESTINO_COM, etiqueta_modo="comunicacion")
    exportar_carpeta(CARPETA_ORIGEN_V3, CARPETA_DESTINO_V3, etiqueta_modo="mision_v3")


if __name__ == "__main__":
    exportar_todos()
