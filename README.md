# Oura Ring Telegram Bot

Bot de Telegram que analiza tus datos del Oura Ring mediante IA y programa alarmas inteligentes basadas en ciclos de sueño.

## Funcionalidades

### Comandos del bot

| Comando | Descripción |
|---------|-------------|
| `/start` | Muestra los comandos disponibles |
| `/resumen` | Resumen de los datos de Oura de hoy: sueño, readiness, actividad, frecuencia cardíaca, resiliencia y estrés |
| `/analisis` | Análisis médico profundo con recomendaciones personalizadas para el día (ejercicio, siesta, hora de acostarse) |
| `/alarma 7:00 8:30` | Alarma inteligente: monitorea cuándo te duermes y programa la alarma óptima dentro de la ventana indicada |

### Resumen diario automático

Cada mañana a las **9:00** el bot envía automáticamente el resumen de tus datos biométricos sin necesidad de pedirlo.

### Alarma inteligente (detalles)

Al ejecutar `/alarma HH:MM HH:MM`:
1. El bot queda monitoreando la API de Oura cada 5 minutos (hasta 5 horas).
2. En cuanto detecta que te has dormido, calcula la mejor hora de despertar dentro de tu ventana usando ciclos de 90 minutos + ~14 min de latencia de sueño.
3. Envía un mensaje con los detalles del cálculo y activa la alarma en tu iPhone vía Pushcut.

### Datos obtenidos de Oura API v2

- Sueño (fases: profundo, REM, ligero; eficiencia, latencia, duración)
- Puntuación diaria de sueño y readiness
- Actividad (calorías, pasos, tiempo activo)
- Frecuencia cardíaca nocturna y en reposo
- Resiliencia diaria
- Nivel de estrés

## Setup

### Variables de entorno

Crea un archivo `.env` con las siguientes variables:

```env
OURA_ACCESS_TOKEN=       # Token personal de Oura (https://cloud.ouraring.com/personal-access-tokens)
TELEGRAM_BOT_TOKEN=      # Token del bot (@BotFather en Telegram)
TELEGRAM_CHAT_ID=        # Tu chat ID (@userinfobot en Telegram)
PUSHCUT_WEBHOOK_URL=     # URL del webhook de Pushcut

# Veolia Secure GPT (LLM)
VEOLIA_USER_EMAIL=
VEOLIA_CLIENT_ID=
VEOLIA_CLIENT_SECRET=
```

### LLM: Veolia Secure GPT

El bot usa **Veolia Secure GPT** (modelo GPT-4) como motor de IA para generar los resúmenes, análisis médicos y calcular la alarma óptima. Requiere credenciales de cliente OAuth2 de Veolia.

### Pushcut (alarmas en iPhone)

1. Instala [Pushcut](https://apps.apple.com/app/pushcut/id1450936447) en tu iPhone.
2. Crea un Shortcut de iOS llamado `SetAlarm` que:
   - Reciba un parámetro `input` (texto con formato `HH:MM`)
   - Cree/active una alarma a esa hora
3. En Pushcut, crea una notificación que ejecute ese Shortcut y copia su URL de webhook.

### Instalación y ejecución local

```bash
pip install -r requirements.txt
python bot.py
```

## Despliegue

El proyecto incluye `render.yaml` configurado como **worker** de [Render](https://render.com):

```bash
# Render detecta render.yaml automáticamente
# Solo hay que añadir las variables de entorno en el dashboard
```

También puede desplegarse en cualquier servidor con Python (VPS, Raspberry Pi, etc.).
