# Bot de Telegram — Predicción Dólar Blue / Cripto Argentina

Bot que junta cotizaciones (oficial, blue, MEP, CCL, cripto), noticias
económicas y variables del BCRA para dar una **estimación explicable** de
hacia dónde puede moverse el dólar blue y el dólar cripto.

## ⚠️ Antes que nada, léelo

Esto **no es un oráculo**. El dólar blue/cripto argentino se mueve mucho por
rumores, anuncios políticos puntuales y psicología de mercado — cosas que
ningún modelo estadístico simple puede prever. Lo que hace este bot es:

1. Mirar la tendencia reciente (regresión lineal sobre el historial).
2. Ajustarla un poco según qué tan buenas/malas son las noticias económicas
   recientes.
3. Ajustarla un poco más según si suben o bajan las reservas del BCRA y la
   tasa de interés.

Es una **estimación razonada y transparente** (te dice qué factores usó),
no una predicción financiera garantizada. Además necesita que la base de
datos acumule varias semanas de historial para que la tendencia tenga
sentido — al principio va a tener poca "confiabilidad".

## Estructura del proyecto

```
dolar-bot/
├── bot.py            # Punto de entrada, comandos de Telegram
├── database.py        # SQLite: cotizaciones, noticias, macro, predicciones
├── data_sources.py     # Llamadas a APIs externas (dolarapi, criptoya, BCRA, RSS)
├── sentiment.py        # Análisis de sentimiento de titulares (léxico en español)
├── predictor.py         # El modelo híbrido de predicción
├── scheduler.py         # Tareas periódicas (recolectar datos, avisar a diario)
├── requirements.txt
├── Procfile             # Para deploy en Railway/Heroku-like
└── .env.example
```

## 1. Conseguir el token de Telegram

1. Hablá con [@BotFather](https://t.me/BotFather) en Telegram.
2. `/newbot`, elegí nombre y username.
3. Te da un token tipo `123456:ABC-DEF...`. Guardalo.

## 2. Correrlo en local (para probar)

```bash
git clone <tu-repo>   # o simplemente copiá esta carpeta
cd dolar-bot
python -m venv venv
source venv/bin/activate     # en Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
# editá .env y poné tu TELEGRAM_BOT_TOKEN
python bot.py
```

Hablale a tu bot en Telegram con `/start`.

## 3. Deploy recomendado: Railway

Elegí Railway porque no tenés que administrar nada, tiene capa gratuita para
empezar, y el deploy es literalmente conectar el repo de GitHub:

1. Subí esta carpeta a un repo de GitHub.
2. Entrá a [railway.app](https://railway.app) → **New Project** → **Deploy from GitHub repo**.
3. Seleccioná el repo. Railway va a detectar el `Procfile` automáticamente.
4. En **Variables**, agregá `TELEGRAM_BOT_TOKEN` con tu token.
5. Como el bot usa SQLite (un archivo local), agregá un **Volume** en Railway
   montado en la carpeta del proyecto para que `dolar_bot.db` no se borre en
   cada redeploy (si no, perdés el historial acumulado cada vez que
   redeployás).
6. Deploy. Listo, corre 24/7.

**Alternativas** igual de válidas: Render.com (similar a Railway) o Fly.io
(más control, capa gratuita más chica). Si en algún momento querés algo más
serio con más tráfico, ahí sí conviene un VPS (DigitalOcean, Hetzner) con
`systemd` para mantener el proceso vivo.

## 4. Cosas para revisar/ajustar (importante)

Las APIs de dólar informal en Argentina cambian bastante seguido. Antes de
confiar en el bot:

- **Probá cada endpoint a mano** (`curl https://dolarapi.com/v1/dolares`,
  `curl https://criptoya.com/api/dolar`) para confirmar que el formato de
  respuesta sigue siendo el mismo que asumió el código en `data_sources.py`.
- **BCRA**: los `idVariable` en `get_variables_bcra()` (reservas, tasa,
  base monetaria) pueden haber cambiado. Corré
  `curl https://api.bcra.gob.ar/estadisticas/v3.0/monetarias` una vez y
  fijate los IDs actuales en la respuesta.
- **Feeds RSS**: si alguno de Ámbito/Cronista/Infobae/La Nación cambió de
  URL, el scraping de esa fuente simplemente no traerá nada (no rompe el
  bot, pero conviene revisar cada tanto).

## 5. Comandos del bot

| Comando | Qué hace |
|---|---|
| `/start` | Bienvenida y ayuda |
| `/dolar` | Cotizaciones actuales de todos los tipos |
| `/prediccion [dias]` | Estimación a N días (default 3) de blue y cripto, con los factores usados |
| `/noticias` | Últimas noticias relevantes con indicador de sentimiento |
| `/suscribir` | Recibir un resumen diario automático (9am hora del servidor) |
| `/desuscribir` | Dejar de recibirlo |

## 6. Cómo mejorar esto a futuro

- **Más historial = mejor tendencia.** El modelo mejora solo con el tiempo
  a medida que `cotizaciones` acumula semanas/meses de datos.
- **Evaluar precisión**: hay un placeholder en `predictor.py`
  (`evaluar_precision_historica`) para en algún momento cruzar predicciones
  pasadas contra lo que realmente pasó, y así ajustar los pesos del modelo.
- **Sentimiento con IA**: `sentiment.py` tiene comentado un ejemplo de cómo
  reemplazar el análisis por léxico con una llamada a la API de Claude para
  mayor precisión (necesitarías tu propia API key de Anthropic).
- **Más señales**: se podría sumar riesgo país (ámbito/rava), volumen de
  operaciones en exchanges de cripto locales, o búsquedas de Google Trends
  para "dólar blue" como proxy de ansiedad del mercado.
