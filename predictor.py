"""
predictor.py
Modelo híbrido y EXPLICABLE (no una caja negra). Combina:

1. Tendencia estadística: regresión lineal sobre los últimos N días de la
   cotización (numpy.polyfit) -> hacia dónde venía yendo el precio "por
   inercia".
2. Ajuste por sentimiento de noticias: el promedio de sentimiento de las
   noticias de las últimas 72hs empuja la predicción hacia arriba o abajo.
3. Ajuste por variables macro: variación de reservas del BCRA y de la tasa
   de política monetaria en el último mes.

IMPORTANTE (léelo, es honesto): el dólar blue/cripto en Argentina depende
mucho de expectativas, rumores y decisiones políticas puntuales que ningún
modelo estadístico simple puede anticipar con precisión. Este predictor da
una ESTIMACIÓN RAZONADA, no una certeza. Cuanta más historia acumule la base
de datos, mejor va a ser la tendencia (el resto son ajustes secundarios).
"""

import numpy as np
from datetime import datetime
import database as db


def _regresion_tendencia(historial):
    """historial: lista de (timestamp_iso, valor). Devuelve (pendiente_diaria, valor_actual)."""
    if len(historial) < 3:
        return 0.0, historial[-1][1] if historial else None

    valores = np.array([v for _, v in historial], dtype=float)
    x = np.arange(len(valores))
    pendiente, ordenada = np.polyfit(x, valores, 1)
    return pendiente, valores[-1]


def predecir(tipo: str, horizonte_dias: int = 3):
    """
    tipo: 'blue' o 'cripto'
    Devuelve dict con valor_actual, valor_predicho, rango_estimado y la
    explicación de qué factores influyeron (para que el usuario entienda
    el porqué, no reciba un número mágico).
    """
    historial = db.historial_cotizacion(tipo, dias=30)
    if not historial or len(historial) < 3:
        return {
            "error": (
                "Todavía no hay suficiente historial guardado para este tipo "
                "de cambio. Dejá que el bot recolecte datos unos días más."
            )
        }

    pendiente, valor_actual = _regresion_tendencia(historial)
    prediccion_tendencia = valor_actual + pendiente * horizonte_dias

    # --- ajuste por sentimiento de noticias ---
    sent_prom, n_noticias = db.sentimiento_promedio(horas=72)
    # score negativo = malas noticias = presión alcista sobre el dólar
    # convertimos a un % de ajuste sobre el valor actual, acotado
    ajuste_sentimiento_pct = max(-0.03, min(0.03, -sent_prom * 0.01))
    ajuste_sentimiento = valor_actual * ajuste_sentimiento_pct

    # --- ajuste por variables macro ---
    var_reservas = db.macro_variacion("reservas", dias=30)  # % variación
    var_tasa = db.macro_variacion("tasa_politica", dias=30)

    ajuste_macro_pct = 0.0
    factores_macro = []
    if var_reservas is not None:
        # si las reservas caen, presión alcista sobre el dólar (y viceversa)
        ajuste_macro_pct += max(-0.02, min(0.02, -var_reservas * 0.15))
        factores_macro.append(
            f"reservas BCRA {'subieron' if var_reservas > 0 else 'bajaron'} "
            f"{abs(var_reservas)*100:.1f}% en 30 días"
        )
    if var_tasa is not None and abs(var_tasa) > 0.001:
        # suba de tasa suele frenar al dólar (más rendimiento en pesos)
        ajuste_macro_pct += max(-0.015, min(0.015, -var_tasa * 0.05))
        factores_macro.append(
            f"tasa de política monetaria {'subió' if var_tasa > 0 else 'bajó'} "
            f"{abs(var_tasa)*100:.1f}% en 30 días"
        )
    ajuste_macro = valor_actual * ajuste_macro_pct

    valor_predicho = prediccion_tendencia + ajuste_sentimiento + ajuste_macro

    # Rango de incertidumbre: más ancho cuanto mayor el horizonte y menor el historial
    incertidumbre_pct = 0.02 + 0.01 * horizonte_dias + (0.02 if len(historial) < 15 else 0)
    rango = valor_predicho * incertidumbre_pct

    factores = []
    tendencia_desc = "alcista" if pendiente > 0 else ("bajista" if pendiente < 0 else "estable")
    factores.append(f"tendencia histórica de los últimos 30 días: {tendencia_desc} "
                     f"({pendiente:+.2f}/día)")
    if n_noticias > 0:
        clima = "negativo (presiona al alza)" if sent_prom < -0.2 else (
            "positivo (presiona a la baja)" if sent_prom > 0.2 else "neutro")
        factores.append(f"clima de noticias económicas ({n_noticias} noticias, últimas 72hs): {clima}")
    factores.extend(factores_macro)

    resultado = {
        "tipo": tipo,
        "valor_actual": round(valor_actual, 2),
        "valor_predicho": round(valor_predicho, 2),
        "rango_min": round(valor_predicho - rango, 2),
        "rango_max": round(valor_predicho + rango, 2),
        "horizonte_dias": horizonte_dias,
        "factores": factores,
        "confiabilidad": "baja" if len(historial) < 15 else ("media" if len(historial) < 25 else "media-alta"),
    }

    db.guardar_prediccion(
        tipo, horizonte_dias, resultado["valor_actual"], resultado["valor_predicho"],
        "; ".join(factores),
    )
    return resultado


def evaluar_precision_historica(tipo: str):
    """
    Compara predicciones pasadas contra lo que efectivamente pasó, para que
    el usuario (y vos) puedan ver si el modelo viene funcionando bien o no.
    Placeholder simple: se puede expandir cruzando `predicciones` con
    `cotizaciones` por fecha+horizonte.
    """
    # Dejado como próximo paso: requiere cruzar timestamp de la predicción +
    # horizonte_dias contra la cotización real en esa fecha futura.
    raise NotImplementedError("Pendiente: cruzar predicciones vs cotizaciones reales")
