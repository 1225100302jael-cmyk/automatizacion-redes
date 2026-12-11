"""Validación de direcciones IPv4 antes de configurarlas."""

import ipaddress


def ip_valida(ip):
    """Devuelve True si 'ip' es una dirección IPv4 válida."""
    try:
        ipaddress.IPv4Address(ip)
        return True
    except ValueError:
        # Cubre números fuera de rango y cadenas sin formato de IP
        return False
