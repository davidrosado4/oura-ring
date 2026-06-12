"""Servicio LLM usando Groq API para generar resúmenes y calcular alarmas."""

import json
import requests
from config import GROQ_API_KEY


def _call_llm(system_prompt: str, user_message: str) -> str:
    """Llama al LLM de Groq."""
    headers = {
        "Authorization": f"Bearer {GROQ_API_KEY}",
        "Content-Type": "application/json",
    }
    body = {
        "model": "llama-3.3-70b-versatile",
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_message},
        ],
        "temperature": 0.7,
    }
    resp = requests.post(
        "https://api.groq.com/openai/v1/chat/completions",
        headers=headers,
        json=body,
        timeout=60,
        verify=False,
    )
    if resp.status_code == 200:
        return resp.json()["choices"][0]["message"]["content"]
    raise Exception(f"Error LLM Groq: {resp.status_code} - {resp.text}")

DAILY_SUMMARY_PROMPT = """Eres mi asistente de salud. Analiza mis datos del Oura Ring y devuelve SOLO el siguiente bloque visual. No escribas párrafos ni explicaciones largas. Usa exactamente este formato:

━━━━━━━━━━━━━━━━━━━━━━
📊 *RESUMEN OURA — HOY*
━━━━━━━━━━━━━━━━━━━━━━

🛏️ *SUEÑO* — [score]/100 [barra_10_chars]
⏱ [Xh Ymin]  |  💤 Prof: [Xh]  |  🌀 REM: [Xh]  |  😶 Lig: [Xh]
✅ Efic: [X]%  |  💤 Latencia: [X]min  |  🫀 HRV: [X]

⚡ *DISPOSICIÓN* — [score]/100 [barra_10_chars]
🌡 Temp: [🟢/🟡/🔴]  |  💓 HRV: [🟢/🟡/🔴]  |  🔄 Recovery: [🟢/🟡/🔴]

🏃 *ACTIVIDAD* — [score]/100 [barra_10_chars]
👟 [X.XXX] pasos  |  🔥 [X] kcal  |  ⏱ [X]min activo

❤️ *FRECUENCIA CARDÍACA*
🔻 [X] bpm  |  🔺 [X] bpm  |  ➖ Media: [X] bpm

🧘 *RESILIENCIA* — [🟢 ÓPTIMA / 🟡 BUENA / 🔴 BAJA]

😤 *ESTRÉS* — [🟢 Bajo / 🟡 Moderado / 🔴 Alto]

━━━━━━━━━━━━━━━━━━━━━━
💡 *HOY:* [una frase de consejo accionable]

Para las barras usa: █ lleno, ░ vacío. Escala lineal de 0-100. Habla en español. Si falta un dato pon —"""

COMBINED_ANALYSIS_PROMPT = """Eres mi médico personal especialista en medicina del deporte y del sueño.
Ya tengo el dashboard con los números. Lo que necesito de ti es INTELIGENCIA: razona sobre mis datos, cruza métricas, dime el POR QUÉ y el QUÉ HACER.

Responde SOLO con este formato visual. Sin párrafos largos, máximo 2 líneas por sección:

━━━━━━━━━━━━━━━━━━━━━━
🧠 *ANÁLISIS — HOY*
━━━━━━━━━━━━━━━━━━━━━━

🩺 *ESTADO CORPORAL:* [Una etiqueta: ÓPTIMO / RECUPERADO / FATIGADO / EN DÉFICIT / SOBREENTRENADO / etc.]
↳ [1 frase explicando el POR QUÉ basándote en la correlación entre HRV, sueño y readiness]

🔗 *CORRELACIONES CLAVE*
[Detecta 2-3 patrones cruzados. Ej: "HRV bajo + temp elevada = inflamación leve" o "sueño profundo escaso → readiness caído". Sé específico con los números.]

🏐🏋️ *DEPORTE HOY*
Recomendación: [🔴 Descanso / 🟡 Técnica o cardio suave / 🟢 Entrena fuerte]
→ Vóley playa: [qué hacer exactamente: duración, intensidad, tipo de trabajo]
→ Gimnasio: [grupos musculares, % esfuerzo, evitar/priorizar]

⚠️ *ALERTA* _(omite si todo está bien)_
[Solo si hay algo que requiere atención: métrica muy fuera de rango, tendencia preocupante]

🌙 *OPTIMIZACIÓN NOCTURNA*
→ Acostarse: [HH:MM]
→ [1 acción concreta para mejorar el sueño de esta noche basada en los datos de hoy]

🎯 *PRIORIDAD DEL DÍA:* [Una frase. Lo más importante que debes hacer o evitar hoy.]
━━━━━━━━━━━━━━━━━━━━━━

Habla en español. Sé directo y específico con los números. No repitas los datos en bruto, INTERPRÈTALOS."""

ALARM_CALCULATION_PROMPT = """Eres un experto en ciclos de sueño y recuperación. Un ciclo completo dura ~90 minutos.
El usuario te da: hora de dormir, ventana de despertar, y su historial de sueño de los últimos 7 días con deuda acumulada.

Calcula la MEJOR hora para despertarse dentro de la ventana considerando:
1. Ciclos completos de 90 min desde el inicio real del sueño (~14 min de latencia)
2. Si hay DEUDA DE SUEÑO significativa (>2h acumulada), priorizar el final de la ventana para maximizar recuperación
3. Si está bien descansado, puede despertar en el ciclo más temprano de la ventana
4. Si ningún fin de ciclo cae en la ventana, elegir el momento más cercano

Responde SOLO con JSON válido (sin markdown) con este formato:
{
  "bedtime": "hora que se acostó",
  "sleep_onset_estimate": "hora estimada de inicio de sueño real",
  "wake_window": "ventana solicitada",
  "best_alarm": "HH:MM",
  "cycles_completed": N,
  "sleep_hours": X.X,
  "sleep_debt_considered": true/false,
  "explanation": "por qué esta es la mejor hora, mencionando la deuda de sueño si influyó"
}
"""


async def generate_daily_summary(oura_data: str) -> str:
    """Genera resumen diario con el LLM."""
    user_msg = f"Aquí están mis datos de Oura Ring de hoy:\n\n{oura_data}"
    return _call_llm(DAILY_SUMMARY_PROMPT, user_msg)


async def generate_analysis(summary_text: str) -> str:
    """Genera análisis médico basado en el resumen."""
    user_msg = f"Aquí está mi resumen de datos biométricos de hoy:\n\n{summary_text}"
    return _call_llm(ANALYSIS_PROMPT, user_msg)


async def generate_full_analysis(oura_data: str) -> str:
    """Genera resumen + análisis en una sola llamada LLM (más eficiente en tokens)."""
    user_msg = f"Mis datos del Oura Ring de hoy:\n\n{oura_data}"
    return _call_llm(COMBINED_ANALYSIS_PROMPT, user_msg)


async def calculate_optimal_alarm(bedtime: str, wake_min: str, wake_max: str, sleep_history: str = "") -> dict:
    """Calcula la hora óptima de alarma dentro de una ventana, considerando historial de sueño."""
    user_msg = (
        f"Me fui a dormir a las: {bedtime}\n"
        f"Ventana de despertar: entre {wake_min} y {wake_max}\n"
    )
    if sleep_history:
        user_msg += f"\n{sleep_history}"
    response_text = _call_llm(ALARM_CALCULATION_PROMPT, user_msg)
    return json.loads(response_text)
