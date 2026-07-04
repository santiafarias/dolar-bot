"""
bot.py
Bot de Telegram: cotizaciones, predicción, noticias y suscripción a alertas
diarias. Punto de entrada del programa.

Uso:
    1. Crear archivo .env (copiar .env.example) con tu TELEGRAM_BOT_TOKEN
    2. pip install -r requirements.txt
    3. python bot.py
"""

import logging
import os
from dotenv import load_dotenv

from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes

import database as db
import data_sources as ds
import predictor
import scheduler as sch

load_dotenv()
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN")

NOMBRES_LEGIBLES = {
    "oficial": "Oficial", "blue": "Blue", "bolsa": "MEP",
    "mep": "MEP", "contadoconliqui": "CCL", "ccl": "CCL",
    "mayorista": "Mayorista", "tarjeta": "Tarjeta", "cripto": "Cripto (USDT)",
}


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "👋 Hola! Soy tu bot de dólar argentino.\n\n"
        "Comandos disponibles:\n"
        "/dolar - cotizaciones actuales\n"
        "/prediccion - estimación de blue y cripto a 3 días\n"
        "/noticias - últimas noticias que pueden afectar al dólar\n"
        "/suscribir - recibir un resumen diario\n"
        "/desuscribir - dejar de recibirlo\n\n"
        "⚠️ Esto es una estimación estadística, NO asesoramiento financiero. "
        "El mercado informal argentino es muy sensible a rumores y decisiones "
        "políticas que ningún modelo puede prever con certeza."
    )


async def dolar(update: Update, context: ContextTypes.DEFAULT_TYPE):
    cot = ds.get_todas_las_cotizaciones()
    if not cot:
        await update.message.reply_text("No pude obtener las cotizaciones ahora mismo, probá de nuevo en un rato.")
        return
    lineas = ["💵 *Cotizaciones actuales*\n"]
    for tipo, valores in cot.items():
        nombre = NOMBRES_LEGIBLES.get(tipo, tipo.capitalize())
        compra = valores.get("compra")
        venta = valores.get("venta")
        if venta is None:
            continue
        compra_str = f"${compra}" if compra else "-"
        lineas.append(f"*{nombre}*: compra {compra_str} / venta ${venta}")
    await update.message.reply_text("\n".join(lineas), parse_mode="Markdown")


async def prediccion(update: Update, context: ContextTypes.DEFAULT_TYPE):
    horizonte = 3
    if context.args:
        try:
            horizonte = max(1, min(14, int(context.args[0])))
        except ValueError:
            pass

    await update.message.reply_text("Calculando... 🧮")
    respuestas = []
    for tipo in ("blue", "cripto"):
        r = predictor.predecir(tipo, horizonte_dias=horizonte)
        if "error" in r:
            respuestas.append(f"*{tipo.upper()}*: {r['error']}")
            continue
        factores_texto = "\n".join(f"  • {f}" for f in r["factores"])
        respuestas.append(
            f"*Dólar {tipo.upper()}* (a {horizonte} días)\n"
            f"Actual: ${r['valor_actual']}\n"
            f"Estimado: ${r['valor_predicho']} "
            f"(rango ${r['rango_min']}–${r['rango_max']})\n"
            f"Confiabilidad del modelo: {r['confiabilidad']}\n"
            f"Factores considerados:\n{factores_texto}"
        )
    texto = "\n\n".join(respuestas)
    texto += "\n\n⚠️ Estimación estadística, no garantiza el valor real."
    await update.message.reply_text(texto, parse_mode="Markdown")


async def noticias(update: Update, context: ContextTypes.DEFAULT_TYPE):
    rows = db.noticias_recientes(horas=48, limit=10)
    if not rows:
        await update.message.reply_text("No hay noticias relevantes guardadas todavía.")
        return
    lineas = ["📰 *Noticias que pueden afectar al dólar (últimas 48hs)*\n"]
    for r in rows:
        emoji = "🔴" if r["sentimiento"] < -0.3 else ("🟢" if r["sentimiento"] > 0.3 else "⚪")
        lineas.append(f"{emoji} {r['titulo']} _({r['fuente']})_")
    await update.message.reply_text("\n".join(lineas), parse_mode="Markdown", disable_web_page_preview=True)


async def suscribir(update: Update, context: ContextTypes.DEFAULT_TYPE):
    db.agregar_suscriptor(update.effective_chat.id)
    await update.message.reply_text("✅ Listo, vas a recibir un resumen diario con la predicción.")


async def desuscribir(update: Update, context: ContextTypes.DEFAULT_TYPE):
    db.quitar_suscriptor(update.effective_chat.id)
    await update.message.reply_text("Listo, no vas a recibir más el resumen diario.")


def main():
    if not TOKEN:
        raise RuntimeError(
            "Falta TELEGRAM_BOT_TOKEN. Creá un archivo .env con "
            "TELEGRAM_BOT_TOKEN=tu_token (lo obtenés hablando con @BotFather en Telegram)."
        )

    db.init_db()

    application = Application.builder().token(TOKEN).build()
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("dolar", dolar))
    application.add_handler(CommandHandler("prediccion", prediccion))
    application.add_handler(CommandHandler("noticias", noticias))
    application.add_handler(CommandHandler("suscribir", suscribir))
    application.add_handler(CommandHandler("desuscribir", desuscribir))

    sch.iniciar_scheduler(application)

    logger.info("Bot iniciado, esperando mensajes...")
    application.run_polling()


if __name__ == "__main__":
    main()
