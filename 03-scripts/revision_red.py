#!/usr/bin/env python3
"""Revisión matutina de equipos de red (SSH con Netmiko + RESTCONF con Requests)."""

import os
import json
import ipaddress
from datetime import datetime

import requests
import urllib3
from requests.auth import HTTPBasicAuth
from netmiko import ConnectHandler
from dotenv import load_dotenv

# ---------- 1. Credenciales desde variables de entorno ----------
load_dotenv()  # lee el archivo .env (no se sube al repositorio)
SSH_USER = os.getenv("SSH_USER")
SSH_PASS = os.getenv("SSH_PASS")
API_USER = os.getenv("API_USER")
API_PASS = os.getenv("API_PASS")

if not all([SSH_USER, SSH_PASS, API_USER, API_PASS]):
    raise SystemExit("Faltan credenciales en las variables de entorno (.env)")

# El sandbox usa certificado autofirmado: silenciamos el aviso (solo laboratorio)
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

TIMEOUT = 10  # segundos máximos de espera por dispositivo


def revisar_ssh(ip):
    """Entra por SSH con Netmiko, ejecuta show ip interface brief y resume el estado."""
    equipo = {
        "device_type": "cisco_ios",
        "host": ip,
        "username": SSH_USER,
        "password": SSH_PASS,
        "conn_timeout": TIMEOUT,
    }
    with ConnectHandler(**equipo) as conexion:
        salida = conexion.send_command("show ip interface brief")

    activas, caidas = [], []
    for linea in salida.splitlines()[1:]:      # se omite el encabezado
        partes = linea.split()
        if len(partes) >= 6:
            nombre, status, protocolo = partes[0], partes[-2], partes[-1]
            if status == "up" and protocolo == "up":
                activas.append(nombre)
            else:
                caidas.append(nombre)
    return {"activas": activas, "caidas": caidas}


def revisar_restconf(host):
    """Consulta la API RESTCONF del IOS XE y devuelve el estado de las interfaces."""
    url = f"https://{host}/restconf/data/ietf-interfaces:interfaces"
    cabeceras = {"Accept": "application/yang-data+json"}
    r = requests.get(
        url,
        headers=cabeceras,
        auth=HTTPBasicAuth(API_USER, API_PASS),
        verify=False,
        timeout=TIMEOUT,
    )
    # Se verifica el código HTTP ANTES de procesar la respuesta
    if r.status_code == 401:
        raise PermissionError("HTTP 401: credenciales RESTCONF incorrectas o ausentes")
    if r.status_code == 406:
        raise RuntimeError("HTTP 406: cabecera Accept no aceptable, debe ser application/yang-data+json")
    if r.status_code != 200:
        raise RuntimeError(f"RESTCONF respondió HTTP {r.status_code}")

    interfaces = r.json()["ietf-interfaces:interfaces"]["interface"]
    return [{"nombre": i["name"], "habilitada": i.get("enabled")} for i in interfaces]


def main():
    # ---------- 2. Leer inventario (ningún host fijo en el código) ----------
    with open("inventario.json", encoding="utf-8") as f:
        inventario = json.load(f)

    reporte = []

    # ---------- 3. Iterar equipo por equipo ----------
    for disp in inventario:
        entrada = {
            "fecha_hora": datetime.now().isoformat(timespec="seconds"),
            "host": disp.get("ip"),
            "nombre": disp.get("nombre"),
            "sucursal": disp.get("sucursal"),
            "estado_ssh": None,
            "estado_interfaces": None,
        }
        # ---------- 4. try/except DENTRO del ciclo: si falla, se salta ----------
        try:
            ipaddress.ip_address(disp["ip"])           # IP inválida -> ValueError
            resumen = revisar_ssh(disp["ip"])
            entrada["estado_ssh"] = "OK"
            entrada["estado_interfaces"] = resumen

            if disp.get("restconf_host"):
                try:
                    entrada["restconf"] = revisar_restconf(disp["restconf_host"])
                except PermissionError as e:       # 401: se registra y el ciclo sigue
                    entrada["restconf"] = f"ERROR: {e}"
                except Exception as e:             # otros fallos de la API
                    entrada["restconf"] = f"ERROR: {type(e).__name__}: {e}"

        except ValueError:
            entrada["estado_ssh"] = "ERROR: IP inválida en el inventario"
        except Exception as e:                         # timeout, autenticación SSH, etc.
            entrada["estado_ssh"] = f"ERROR: {type(e).__name__}: {e}"
        finally:
            reporte.append(entrada)                    # siempre queda constancia

    # ---------- 5. Guardar reporte JSON ----------
    archivo = f"reporte_{datetime.now():%Y%m%d_%H%M%S}.json"
    with open(archivo, "w", encoding="utf-8") as f:
        json.dump(reporte, f, indent=2, ensure_ascii=False)
    print(f"Reporte guardado en {archivo}")


if __name__ == "__main__":
    main()