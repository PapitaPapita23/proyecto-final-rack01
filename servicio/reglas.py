"""Regla de alerta del caso 1. Vive aparte para poder probarla sola."""
import os

UMBRAL_C = float(os.getenv("UMBRAL_TEMPERATURA_C", "30"))


def es_alerta(temperatura_c: float, umbral_c: float = UMBRAL_C) -> bool:
    """Solo hay alerta si la temperatura SUPERA el umbral: 30,0 queda en el historial."""
    return temperatura_c >= umbral_c
