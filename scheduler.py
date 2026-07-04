"""
scheduler.py
Tareas periódicas con APScheduler:
- Cada 30 min: guarda cotizaciones actuales.
- Cada 2 horas: guarda noticias nuevas con su sentimiento.
- 1 vez al día: guarda variables macro del BCRA (no cambian tan seguido) y
  envía la predicción diaria a los suscriptores.
"""

import logging
from apscheduler.schedulers.asyncio import AsyncIOScheduler

import database as db
import data_sources as ds
import sentiment as sent
import predictor

logger = logging.getLogger(__name__)


def job_actualizar_cotizaciones():
    cot = ds.get_todas_las_cotizaciones()
    for tipo, valores in cot.items():
        if valores.get("venta") is not None:
            db.guardar_cotizacion(tipo, valores.get("compra"), valores.get("venta"))
    logger.info(f"Cotizaciones actualizadas: {list(cot.keys())}")


def job_actualizar_noticias():
    noticias = ds.get_noticias_relevantes()
    for n in noticias:
        score = sent.analizar_sentimiento(n["titulo"] + " " + n.get("resumen", ""))
        db.guardar_noticia(n["titulo"], n["fuente"], n["link"], score, n.get("fecha"))
    logger.info(f"Noticias procesadas: {len(noticias)}")


def job_actualizar_macro():
    macro = ds.get_variables_bcra()
    for variable, valor in macro.items():
        if valor is not None:
            db.guardar_macro(variable, valor)
    logger.info(f"Variables macro actualizadas: {macro}")


async def job_prediccion_diaria(bot):
    suscriptores = db.listar_suscriptores()
    if not suscriptores:
        return
    mensajes = []
    for tipo in ("blue", "cripto"):
        r = predictor.predecir(tipo, horizonte_dias=3)
        if "error" in r:
            continue
        mensajes.append(
            f"*Dólar {tipo.upper()}* (a 3 días)\n"
            f"Actual: ${r['valor_actual']}\n"
            f"Estimado: ${r['valor_predicho']} "
            f"(rango ${r['rango_min']}–${r['rango_max']})\n"
            f"Confiabilidad: {r['confiabilidad']}"
        )
    if not mensajes:
        return
    texto = "🔮 *Predicción diaria*\n\n" + "\n\n".join(mensajes)
    for chat_id in suscriptores:
        try:
            await bot.send_message(chat_id=chat_id, text=texto, parse_mode="Markdown")
        except Exception as e:
            logger.error(f"No se pudo notificar a {chat_id}: {e}")


def iniciar_scheduler(application):
    scheduler = AsyncIOScheduler()
    scheduler.add_job(job_actualizar_cotizaciones, "interval", minutes=30, next_run_time=None)
    scheduler.add_job(job_actualizar_noticias, "interval", hours=2)
    scheduler.add_job(job_actualizar_macro, "interval", hours=24)
    scheduler.add_job(
        lambda: application.create_task(job_prediccion_diaria(application.bot)),
        "cron", hour=9, minute=0,  # 9am hora del servidor; ajustar timezone si hace falta
    )
    scheduler.start()

    # corrida inicial inmediata para no esperar 30 min al levantar el bot
    job_actualizar_cotizaciones()
    job_actualizar_noticias()
    job_actualizar_macro()

    return scheduler
