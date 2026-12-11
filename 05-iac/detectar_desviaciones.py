#!/usr/bin/env python3
"""Detección de desviaciones (drift): compara el estado deseado (YAML)
contra el estado real (JSON) y reporta las diferencias."""

import sys
import json
import yaml


def cargar_yaml(ruta):
    """Lee y VALIDA el YAML antes de comparar. Si es inválido, se detiene."""
    try:
        with open(ruta, encoding="utf-8") as f:
            datos = yaml.safe_load(f)
    except FileNotFoundError:
        print(f"ERROR: no existe el archivo {ruta}")
        sys.exit(1)
    except yaml.YAMLError as e:
        print(f"ERROR: el YAML es inválido, NO se compara el estado.\n{e}")
        sys.exit(1)

    # Un YAML vacío o sin las claves esperadas tampoco sirve
    if not isinstance(datos, dict) or "vlans" not in datos or "interfaces" not in datos:
        print("ERROR: el YAML no tiene la estructura esperada (vlans, interfaces).")
        sys.exit(1)
    return datos


def comparar(deseado, real):
    """Compara VLANs e interfaces elemento por elemento."""
    difs = []

    # ---------- VLANs ----------
    des_v = {v["id"]: v for v in deseado["vlans"]}
    real_v = {v["id"]: v for v in real["vlans"]}

    for id_, v in des_v.items():
        if id_ not in real_v:
            difs.append({"tipo": "faltante", "elemento": f"VLAN {id_}",
                         "esperado": f"existe ({v['nombre']})", "encontrado": "no existe"})
        elif real_v[id_]["nombre"] != v["nombre"]:
            difs.append({"tipo": "valor", "elemento": f"VLAN {id_} nombre",
                         "esperado": v["nombre"], "encontrado": real_v[id_]["nombre"]})
    for id_, v in real_v.items():
        if id_ not in des_v:   # elemento extra: existe en la red pero no en el YAML
            difs.append({"tipo": "extra", "elemento": f"VLAN {id_}",
                         "esperado": "no existe", "encontrado": f"existe ({v['nombre']})"})

    # ---------- Interfaces ----------
    des_i = {i["nombre"]: i for i in deseado["interfaces"]}
    real_i = {i["nombre"]: i for i in real["interfaces"]}

    for nombre, i in des_i.items():
        if nombre not in real_i:
            difs.append({"tipo": "faltante", "elemento": nombre,
                         "esperado": "existe", "encontrado": "no existe"})
            continue
        for campo, esperado in i.items():       # compara cada atributo definido en el YAML
            if campo == "nombre":
                continue
            encontrado = real_i[nombre].get(campo)
            if esperado != encontrado:
                difs.append({"tipo": "valor", "elemento": f"{nombre} {campo}",
                             "esperado": esperado, "encontrado": encontrado})
    for nombre, i in real_i.items():
        if nombre not in des_i:
            difs.append({"tipo": "extra", "elemento": nombre,
                         "esperado": "no aparece en el YAML",
                         "encontrado": f"existe, {i.get('estado', 'activa')}"})
    return difs


def main():
    ruta_yaml = sys.argv[1] if len(sys.argv) > 1 else "estado_deseado.yaml"

    deseado = cargar_yaml(ruta_yaml)                 # 1. leer estado deseado
    with open("estado_real.json", encoding="utf-8") as f:
        real = json.load(f)                          # 2. consultar estado real
    difs = comparar(deseado, real)                   # 3. comparar elemento por elemento

    # 4. reportar cada diferencia
    print(f"Desviaciones encontradas: {len(difs)}\n")
    for d in difs:
        print(f"[{d['tipo'].upper()}] {d['elemento']}")
        print(f"    esperado:   {d['esperado']}")
        print(f"    encontrado: {d['encontrado']}")
    with open("reporte_desviaciones.json", "w", encoding="utf-8") as f:
        json.dump(difs, f, indent=2, ensure_ascii=False)
    print("\nReporte guardado en reporte_desviaciones.json")


if __name__ == "__main__":
    main()