"""
data_sources.py
Todas las llamadas a APIs/RSS externas viven acá, separadas del resto de la
lógica. Si una API cambia de formato o se cae, solo hay que tocar este archivo.

IMPORTANTE: estas URLs/formatos están basados en documentación pública al
momento de escribir esto. Las APIs de "dólar informal" en Argentina cambian
con frecuencia (a veces desaparecen). Antes de poner esto en producción,
probá cada endpoint a mano (con curl o el navegador) y ajustá los parsers
si hace falta. Dejé todo en funciones chicas para que sea fácil de arreglar.
"""

import logging
import requests
import feedparser
from datetime import datetime

logger = logging.getLogger(__name__)

TIMEOUT = 10

# ---------------------------------------------------------------------------
# Cotizaciones
# ---------------------------------------------------------------------------

def get_cotizaciones_dolarapi():
    """
    dolarapi.com expone oficial, blue, bolsa (MEP), contadoconliqui (CCL),
    mayorista, tarjeta y cripto en un solo endpoint.
    Doc pública: https://dolarapi.com/docs/
    """
    url = "https://dolarapi.com/v1/dolares"
    try:
        r = requests.get(url, timeout=TIMEOUT)
        r.raise_for_status()
        data = r.json()
        out = {}
        for item in data:
            # cada item trae algo como {"casa": "blue", "compra": ..., "venta": ...}
            casa = item.get("casa") or item.get("nombre", "").lower()
            out[casa] = {
                "compra": item.get("compra"),
                "venta": item.get("venta"),
            }
        return out
    except Exception as e:
        logger.error(f"Error obteniendo dolarapi: {e}")
        return {}


def get_cotizacion_cripto_criptoya():
    """
    criptoya.com/api/dolar da el 'dólar cripto' (USDT contra ARS) promediado
    entre varios exchanges. Doc: https://criptoya.com/api
    """
    url = "https://criptoya.com/api/dolar"
    try:
        r = requests.get(url, timeout=TIMEOUT)
        r.raise_for_status()
        data = r.json()
        # la respuesta trae varias fuentes tipo {"ripio": {...}, "binancep2p": {...}, ...}
        # promediamos venta entre las que tengan datos
        ventas = [v["totalAsk"] for v in data.values() if isinstance(v, dict) and v.get("totalAsk")]
        compras = [v["totalBid"] for v in data.values() if isinstance(v, dict) and v.get("totalBid")]
        if not ventas:
            return None
        return {
            "compra": sum(compras) / len(compras) if compras else None,
            "venta": sum(ventas) / len(ventas),
        }
    except Exception as e:
        logger.error(f"Error obteniendo criptoya: {e}")
        return None


def get_todas_las_cotizaciones():
    """Combina dolarapi (todos los tipos oficiales/informales) + cripto de criptoya."""
    cot = get_cotizaciones_dolarapi()
    cripto = get_cotizacion_cripto_criptoya()
    if cripto:
        cot["cripto"] = cripto
    return cot


# ---------------------------------------------------------------------------
# Variables macro (BCRA)
# ---------------------------------------------------------------------------

def get_variables_bcra():
    """
    La API pública del BCRA (Estadísticas Cambiarias/Monetarias) expone series
    con IDs numéricos por variable (reservas, base monetaria, tasa de política
    monetaria, etc). Doc: https://www.bcra.gob.ar/BCRAyVos/catalogo-de-datos-y-series-estadisticas.asp

    Los IDs pueden cambiar. Te dejo la estructura general; conviene correr
    GET https://api.bcra.gob.ar/estadisticas/v3.0/monetarias
    una vez para confirmar los idVariable actuales y ajustarlos acá.
    """
    url = "https://api.bcra.gob.ar/estadisticas/v3.0/monetarias"
    ids_de_interes = {
        1: "reservas",            # Reservas Internacionales del BCRA (USD)
        6: "tasa_politica",        # Tasa de Política Monetaria
        15: "base_monetaria",      # Base monetaria
    }
    resultados = {}
    try:
        r = requests.get(url, timeout=TIMEOUT, verify=True)
        r.raise_for_status()
        data = r.json().get("results", [])
        for serie in data:
            id_var = serie.get("idVariable")
            if id_var in ids_de_interes:
                valor = serie.get("valor")
                resultados[ids_de_interes[id_var]] = valor
    except Exception as e:
        logger.error(f"Error obteniendo variables BCRA: {e}")
    return resultados


# ---------------------------------------------------------------------------
# Noticias (RSS de medios económicos argentinos)
# ---------------------------------------------------------------------------

FEEDS = {
    "Ambito": "https://www.ambito.com/rss/pages/economia.xml",
    "Cronista": "https://www.cronista.com/files/rss/economia.xml",
    "Infobae Economia": "https://www.infobae.com/economia/rss.xml",
    "La Nacion Economia": "https://www.lanacion.com.ar/economia/rss/",
}

PALABRAS_CLAVE = [
    "dolar", "dólar", "blue", "cripto", "cepo", "brecha", "devaluacion",
    "devaluación", "reservas", "bcra", "inflacion", "inflación", "fmi",
    "riesgo pais", "riesgo país", "tipo de cambio", "mep", "ccl",
]


def get_noticias_relevantes(max_por_feed=15):
    """Trae noticias de RSS y filtra por palabras clave relacionadas al dólar."""
    noticias = []
    for fuente, url in FEEDS.items():
        try:
            feed = feedparser.parse(url)
            for entry in feed.entries[:max_por_feed]:
                titulo = entry.get("title", "")
                titulo_low = titulo.lower()
                if any(p in titulo_low for p in PALABRAS_CLAVE):
                    noticias.append({
                        "titulo": titulo,
                        "fuente": fuente,
                        "link": entry.get("link", ""),
                        "resumen": entry.get("summary", ""),
                        "fecha": entry.get("published", datetime.utcnow().isoformat()),
                    })
        except Exception as e:
            logger.error(f"Error leyendo feed {fuente}: {e}")
    return noticias
