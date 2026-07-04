"""
sentiment.py
Analizador de sentimiento basado en léxico (no en un modelo de lenguaje) para
titulares económicos en español. Es simple a propósito: corre rápido, no
necesita GPU ni tokens de API extra, y es fácil de auditar/ajustar.

Si más adelante querés más precisión, se puede reemplazar la función
`analizar_sentimiento` por una llamada a la API de Claude (quedó comentado
un ejemplo abajo) sin tocar el resto del bot.
"""

import re

PALABRAS_NEGATIVAS = {
    "devaluacion": -2, "devaluación": -2, "devalua": -1.5,
    "cepo": -1, "brecha": -1, "corrida": -2, "crisis": -1.5,
    "default": -2, "recesion": -1, "recesión": -1,
    "sube": -0.7, "suben": -0.7, "subio": -0.7, "subió": -0.7,
    "dispara": -1.2, "disparo": -1.2, "disparó": -1.2,
    "cae": 0,  # ambiguo sin contexto, se maneja aparte según la variable
    "riesgo pais sube": -1.5, "riesgo país sube": -1.5,
    "inflacion alta": -1, "inflación alta": -1,
    "tension cambiaria": -1.5, "tensión cambiaria": -1.5,
    "restriccion": -1, "restricción": -1,
    "incertidumbre": -1, "desconfianza": -1.3,
    "salida de dolares": -1.5, "fuga": -1.3,
}

PALABRAS_POSITIVAS = {
    "superavit": 1.5, "superávit": 1.5,
    "acuerdo": 1, "acuerdo con el fmi": 2, "desembolso": 1.2,
    "baja": 0.7, "bajo": 0.7, "bajó": 0.7, "cae": 0.7,  # se resuelve por contexto abajo
    "estabiliza": 1, "estabilidad": 1,
    "ingreso de dolares": 1.5, "ingreso de dólares": 1.5,
    "confianza": 1, "recuperacion": 1, "recuperación": 1,
    "suba de reservas": 1.5, "acumulacion de reservas": 1.5,
    "acumulación de reservas": 1.5, "baja la brecha": 1.3,
    "baja la inflacion": 1.2, "baja la inflación": 1.2,
    "levanta el cepo": 1.5, "eliminacion del cepo": 1.3,
    "eliminación del cepo": 1.3,
}

# Contexto: "sube/cae" cambian de signo según de qué estén hablando
PATRONES_NEGATIVOS_CONTEXTO = [
    r"(dolar|dólar|blue|brecha|riesgo pa[ií]s|inflaci[oó]n).{0,15}(sube|subi[oó]|dispara|escala)",
]
PATRONES_POSITIVOS_CONTEXTO = [
    r"(dolar|dólar|blue|brecha|riesgo pa[ií]s|inflaci[oó]n).{0,15}(baja|cae|retrocede|se desploma)",
    r"(reservas).{0,15}(suben|acumul|crecen|mejoran)",
]


def analizar_sentimiento(texto: str) -> float:
    """
    Devuelve un score de -2 (muy negativo para el peso/muy alcista para el
    dólar) a +2 (muy positivo para el peso/bajista para el dólar).
    Nota de convención: score NEGATIVO = malas noticias = presión ALCISTA
    sobre el dólar. Score POSITIVO = presión BAJISTA sobre el dólar.
    """
    t = texto.lower()
    score = 0.0
    matches = 0

    for patron in PATRONES_NEGATIVOS_CONTEXTO:
        if re.search(patron, t):
            score -= 1.5
            matches += 1
    for patron in PATRONES_POSITIVOS_CONTEXTO:
        if re.search(patron, t):
            score += 1.5
            matches += 1

    for palabra, peso in PALABRAS_NEGATIVAS.items():
        if palabra in t and peso < 0:
            score += peso
            matches += 1
    for palabra, peso in PALABRAS_POSITIVAS.items():
        if palabra in t and peso > 0 and palabra not in ("baja", "bajo", "bajó", "cae"):
            score += peso
            matches += 1

    if matches == 0:
        return 0.0
    # normalizamos a un rango razonable [-2, 2] y evitamos que un solo
    # titular con muchas palabras clave se dispare a un extremo absurdo
    score = max(-2.0, min(2.0, score))
    return round(score, 2)


# ---------------------------------------------------------------------------
# Alternativa (opcional): usar la API de Claude para sentimiento más preciso.
# Descomentar y usar en vez de analizar_sentimiento() si tenés API key propia.
# ---------------------------------------------------------------------------
#
# import os, json, requests as req
#
# def analizar_sentimiento_claude(texto: str) -> float:
#     resp = req.post(
#         "https://api.anthropic.com/v1/messages",
#         headers={
#             "x-api-key": os.environ["ANTHROPIC_API_KEY"],
#             "anthropic-version": "2023-06-01",
#             "content-type": "application/json",
#         },
#         json={
#             "model": "claude-sonnet-4-6",
#             "max_tokens": 20,
#             "messages": [{
#                 "role": "user",
#                 "content": (
#                     "Analiza este titular economico argentino y responde "
#                     "SOLO con un numero entre -2 (muy negativo/alcista para "
#                     "el dolar) y 2 (muy positivo/bajista para el dolar). "
#                     f"Titular: {texto}"
#                 ),
#             }],
#         },
#     )
#     texto_resp = resp.json()["content"][0]["text"].strip()
#     try:
#         return max(-2.0, min(2.0, float(texto_resp)))
#     except ValueError:
#         return 0.0
