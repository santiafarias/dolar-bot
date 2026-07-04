"""
database.py
Maneja el almacenamiento histórico en SQLite: cotizaciones, noticias, variables
macro y predicciones. Todo el "aprendizaje" del bot depende de que esta base
se vaya llenando con el tiempo, así que scheduler.py debe correr seguido.
"""

import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta

DB_PATH = "dolar_bot.db"


@contextmanager
def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db():
    with get_conn() as conn:
        c = conn.cursor()
        c.execute("""
            CREATE TABLE IF NOT EXISTS cotizaciones (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                tipo TEXT NOT NULL,      -- oficial, blue, mep, ccl, cripto, mayorista, tarjeta
                compra REAL,
                venta REAL
            )
        """)
        c.execute("""
            CREATE TABLE IF NOT EXISTS noticias (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                titulo TEXT NOT NULL,
                fuente TEXT,
                link TEXT UNIQUE,
                sentimiento REAL   -- -1 (muy negativo) a 1 (muy positivo)
            )
        """)
        c.execute("""
            CREATE TABLE IF NOT EXISTS macro (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                variable TEXT NOT NULL,  -- reservas, tasa_politica, base_monetaria, riesgo_pais
                valor REAL
            )
        """)
        c.execute("""
            CREATE TABLE IF NOT EXISTS predicciones (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                tipo TEXT NOT NULL,       -- blue, cripto
                horizonte_dias INTEGER,
                valor_actual REAL,
                valor_predicho REAL,
                factores TEXT
            )
        """)
        c.execute("""
            CREATE TABLE IF NOT EXISTS suscriptores (
                chat_id INTEGER PRIMARY KEY
            )
        """)


def guardar_cotizacion(tipo, compra, venta, ts=None):
    ts = ts or datetime.utcnow().isoformat()
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO cotizaciones (timestamp, tipo, compra, venta) VALUES (?,?,?,?)",
            (ts, tipo, compra, venta),
        )


def guardar_noticia(titulo, fuente, link, sentimiento, ts=None):
    ts = ts or datetime.utcnow().isoformat()
    with get_conn() as conn:
        try:
            conn.execute(
                "INSERT INTO noticias (timestamp, titulo, fuente, link, sentimiento) VALUES (?,?,?,?,?)",
                (ts, titulo, fuente, link, sentimiento),
            )
        except sqlite3.IntegrityError:
            pass  # noticia ya guardada (link duplicado)


def guardar_macro(variable, valor, ts=None):
    ts = ts or datetime.utcnow().isoformat()
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO macro (timestamp, variable, valor) VALUES (?,?,?)",
            (ts, variable, valor),
        )


def guardar_prediccion(tipo, horizonte_dias, valor_actual, valor_predicho, factores):
    with get_conn() as conn:
        conn.execute(
            """INSERT INTO predicciones
               (timestamp, tipo, horizonte_dias, valor_actual, valor_predicho, factores)
               VALUES (?,?,?,?,?,?)""",
            (datetime.utcnow().isoformat(), tipo, horizonte_dias, valor_actual, valor_predicho, factores),
        )


def historial_cotizacion(tipo, dias=30):
    desde = (datetime.utcnow() - timedelta(days=dias)).isoformat()
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT timestamp, venta FROM cotizaciones WHERE tipo=? AND timestamp>=? ORDER BY timestamp ASC",
            (tipo, desde),
        ).fetchall()
    return [(r["timestamp"], r["venta"]) for r in rows]


def noticias_recientes(horas=48, limit=15):
    desde = (datetime.utcnow() - timedelta(hours=horas)).isoformat()
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT titulo, fuente, link, sentimiento, timestamp FROM noticias WHERE timestamp>=? ORDER BY timestamp DESC LIMIT ?",
            (desde, limit),
        ).fetchall()
    return rows


def sentimiento_promedio(horas=72):
    desde = (datetime.utcnow() - timedelta(hours=horas)).isoformat()
    with get_conn() as conn:
        row = conn.execute(
            "SELECT AVG(sentimiento) as avg_s, COUNT(*) as n FROM noticias WHERE timestamp>=?",
            (desde,),
        ).fetchone()
    return (row["avg_s"] or 0.0, row["n"] or 0)


def macro_reciente(variable):
    with get_conn() as conn:
        row = conn.execute(
            "SELECT valor, timestamp FROM macro WHERE variable=? ORDER BY timestamp DESC LIMIT 1",
            (variable,),
        ).fetchone()
    return (row["valor"], row["timestamp"]) if row else (None, None)


def macro_variacion(variable, dias=30):
    """Devuelve % de variación de una variable macro en los últimos N días."""
    desde = (datetime.utcnow() - timedelta(days=dias)).isoformat()
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT valor FROM macro WHERE variable=? AND timestamp>=? ORDER BY timestamp ASC",
            (variable, desde),
        ).fetchall()
    if len(rows) < 2:
        return None
    primero, ultimo = rows[0]["valor"], rows[-1]["valor"]
    if primero in (None, 0):
        return None
    return (ultimo - primero) / abs(primero)


def agregar_suscriptor(chat_id):
    with get_conn() as conn:
        conn.execute("INSERT OR IGNORE INTO suscriptores (chat_id) VALUES (?)", (chat_id,))


def quitar_suscriptor(chat_id):
    with get_conn() as conn:
        conn.execute("DELETE FROM suscriptores WHERE chat_id=?", (chat_id,))


def listar_suscriptores():
    with get_conn() as conn:
        rows = conn.execute("SELECT chat_id FROM suscriptores").fetchall()
    return [r["chat_id"] for r in rows]
