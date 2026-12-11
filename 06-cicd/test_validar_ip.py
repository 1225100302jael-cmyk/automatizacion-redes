"""Pruebas unitarias de la función ip_valida."""

from validar_ip import ip_valida


def test_ip_bien_formada():
    # Cuatro octetos entre 0 y 255: debe aceptarse
    assert ip_valida("192.168.10.1") is True


def test_ip_fuera_de_rango():
    # El octeto 260 supera el máximo de 255: debe rechazarse
    assert ip_valida("10.0.12.260") is False


def test_cadena_sin_formato_de_ip():
    # Texto que no tiene estructura de IP: debe rechazarse
    assert ip_valida("hola") is False
