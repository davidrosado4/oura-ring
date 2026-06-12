"""Cliente para la API de Oura Ring v2."""

import httpx
from datetime import date, timedelta
from config import OURA_ACCESS_TOKEN

BASE_URL = "https://api.ouraring.com/v2/usercollection"
HEADERS = {"Authorization": f"Bearer {OURA_ACCESS_TOKEN}"}


async def _get(endpoint: str, params: dict) -> dict:
    """Helper para hacer GET a la API de Oura."""
    async with httpx.AsyncClient(verify=False, timeout=30) as client:
        resp = await client.get(f"{BASE_URL}/{endpoint}", headers=HEADERS, params=params)
        resp.raise_for_status()
        return resp.json()


def _date_range(target_date: date = None, days_back: int = 1) -> dict:
    """Genera params de rango de fecha. Por defecto busca hoy (sueño de anoche)."""
    if target_date is None:
        target_date = date.today()
    start = target_date - timedelta(days=days_back)
    return {
        "start_date": start.isoformat(),
        "end_date": target_date.isoformat(),
    }


async def get_sleep_data(target_date: date = None) -> dict:
    """Obtiene datos de sueño. Busca hoy y ayer para capturar la noche pasada."""
    params = _date_range(target_date, days_back=1)
    return await _get("sleep", params)


async def get_sleep_history_summary(days: int = 7) -> str:
    """Devuelve un resumen compacto del historial de sueño de los últimos N días.
    Incluye deuda de sueño acumulada vs objetivo de 8h."""
    today = date.today()
    start = today - timedelta(days=days)
    data = await _get("daily_sleep", {
        "start_date": start.isoformat(),
        "end_date": today.isoformat(),
    })
    sleep_raw = await _get("sleep", {
        "start_date": start.isoformat(),
        "end_date": today.isoformat(),
    })

    # Mapear duración total por fecha
    duration_by_date: dict[str, float] = {}
    for s in sleep_raw.get("data", []):
        d = (s.get("day") or "")[:10]
        duration_by_date[d] = duration_by_date.get(d, 0) + (s.get("total_sleep_duration") or 0)

    TARGET_H = 8.0
    lines = []
    total_debt = 0.0
    for entry in data.get("data", []):
        day = entry.get("day", "")[:10]
        score = entry.get("score", "?")
        hours = round(duration_by_date.get(day, 0) / 3600, 1)
        debt = round(TARGET_H - hours, 1)
        total_debt += max(debt, 0)
        lines.append(f"  {day}: {hours}h (score={score}, déficit={max(debt,0):.1f}h)")

    summary = f"Historial últimos {days} días (objetivo {TARGET_H}h/noche):\n"
    summary += "\n".join(lines) if lines else "  Sin datos"
    summary += f"\nDEUDA DE SUEÑO ACUMULADA: {total_debt:.1f}h"
    return summary


async def get_daily_sleep_score(target_date: date = None) -> dict:
    """Obtiene el daily sleep score."""
    params = _date_range(target_date, days_back=1)
    return await _get("daily_sleep", params)


async def get_daily_readiness(target_date: date = None) -> dict:
    """Obtiene el readiness/disposición score."""
    params = _date_range(target_date, days_back=1)
    return await _get("daily_readiness", params)


async def get_daily_activity(target_date: date = None) -> dict:
    """Obtiene datos de actividad."""
    params = _date_range(target_date, days_back=1)
    return await _get("daily_activity", params)


async def get_heart_rate(target_date: date = None) -> dict:
    """Obtiene frecuencia cardíaca."""
    if target_date is None:
        target_date = date.today()
    params = {
        "start_datetime": f"{(target_date - timedelta(days=1)).isoformat()}T00:00:00+00:00",
        "end_datetime": f"{target_date.isoformat()}T23:59:59+00:00",
    }
    return await _get("heartrate", params)


async def get_daily_resilience(target_date: date = None) -> dict:
    """Obtiene datos de resiliencia."""
    params = _date_range(target_date, days_back=1)
    return await _get("daily_resilience", params)


async def get_daily_stress(target_date: date = None) -> dict:
    """Obtiene datos de estrés."""
    params = _date_range(target_date, days_back=1)
    return await _get("daily_stress", params)


async def get_bedtime_start(after_iso: str = None) -> str | None:
    """Obtiene la hora a la que te fuiste a dormir.
    
    Args:
        after_iso: Si se indica, solo devuelve sueño que empezó DESPUÉS de este timestamp ISO.
    """
    today = date.today()
    tomorrow = today + timedelta(days=1)
    params = {
        "start_date": today.isoformat(),
        "end_date": tomorrow.isoformat(),
    }
    data = await _get("sleep", params)
    if data.get("data"):
        for session in reversed(data["data"]):
            bedtime = session.get("bedtime_start")
            if bedtime and after_iso:
                # Solo aceptar si el bedtime es posterior al comando
                if bedtime > after_iso:
                    return bedtime
            elif bedtime:
                return bedtime
    return None


_SLEEP_LARGE_FIELDS = {
    "sleep_phase_5_min", "hrv_5_min", "heart_rate_5_min",
    "movement_30_sec", "awake_time", "hypnogram_5_min",
    "readiness", "sleep_algorithm_version", "id", "type",
}


def _summarize_heart_rate(hr_data: dict) -> dict:
    """Reduce los datos de FC minuto-a-minuto a estadísticas resumidas."""
    items = hr_data.get("data", [])
    if not items:
        return {"summary": "sin datos"}
    bpms = [i["bpm"] for i in items if i.get("bpm")]
    if not bpms:
        return {"summary": "sin datos"}
    return {
        "min_bpm": min(bpms),
        "max_bpm": max(bpms),
        "avg_bpm": round(sum(bpms) / len(bpms), 1),
    }


def _trim_sleep(sleep_data: dict) -> dict:
    """Elimina arrays y campos grandes de los datos de sueño."""
    trimmed_sessions = []
    for session in sleep_data.get("data", []):
        trimmed_sessions.append(
            {k: v for k, v in session.items() if k not in _SLEEP_LARGE_FIELDS}
        )
    return {"data": trimmed_sessions}


def _extract_key_metrics(sleep, sleep_score, readiness, activity, heart_rate, resilience, stress) -> str:
    """Extrae solo las métricas clave en texto compacto para reducir tokens."""
    lines = []

    # Sueño
    s = (sleep.get("data") or [{}])[-1]
    ds = (sleep_score.get("data") or [{}])[-1]
    lines.append(f"SUEÑO: score={ds.get('score','?')}, total={round((s.get('total_sleep_duration') or 0)/3600,1)}h, "
                 f"profundo={round((s.get('deep_sleep_duration') or 0)/3600,1)}h, "
                 f"REM={round((s.get('rem_sleep_duration') or 0)/3600,1)}h, "
                 f"ligero={round((s.get('light_sleep_duration') or 0)/3600,1)}h, "
                 f"eficiencia={s.get('efficiency','?')}%, latencia={s.get('sleep_latency','?')}s, "
                 f"HRV_avg={s.get('average_hrv','?')}, temp_desv={s.get('temperature_deviation','?')}")

    # Disposición
    r = (readiness.get("data") or [{}])[-1]
    rc = r.get("contributors", {})
    lines.append(f"DISPOSICION: score={r.get('score','?')}, temp={rc.get('body_temperature','?')}, "
                 f"HRV_balance={rc.get('hrv_balance','?')}, recovery_index={rc.get('recovery_index','?')}, "
                 f"sleep_balance={rc.get('sleep_balance','?')}, activity_balance={rc.get('activity_balance','?')}")

    # Actividad
    a = (activity.get("data") or [{}])[-1]
    lines.append(f"ACTIVIDAD: score={a.get('score','?')}, pasos={a.get('steps','?')}, "
                 f"cal_activas={a.get('active_calories','?')}, cal_total={a.get('total_calories','?')}, "
                 f"tiempo_activo={a.get('high_activity_time','?')}s+{a.get('medium_activity_time','?')}s")

    # FC
    lines.append(f"FRECUENCIA_CARDIACA: min={heart_rate.get('min_bpm','?')}, "
                 f"max={heart_rate.get('max_bpm','?')}, avg={heart_rate.get('avg_bpm','?')}")

    # Resiliencia
    res = (resilience.get("data") or [{}])[-1]
    lines.append(f"RESILIENCIA: level={res.get('level','?')}, "
                 f"sleep_recovery={res.get('contributors',{}).get('sleep_recovery','?')}, "
                 f"daytime_recovery={res.get('contributors',{}).get('daytime_recovery','?')}")

    # Estrés
    st = (stress.get("data") or [{}])[-1]
    lines.append(f"ESTRES: stress_high={st.get('stress_high','?')}, recovery_high={st.get('recovery_high','?')}, "
                 f"day_summary={st.get('day_summary','?')}")

    return "\n".join(lines)


async def get_all_daily_data(target_date: date = None) -> str:
    """Obtiene todos los datos del día y los devuelve como texto compacto de métricas clave."""
    sleep = await get_sleep_data(target_date)
    sleep_score = await get_daily_sleep_score(target_date)
    readiness = await get_daily_readiness(target_date)
    activity = await get_daily_activity(target_date)
    heart_rate = await get_heart_rate(target_date)
    resilience = await get_daily_resilience(target_date)
    stress = await get_daily_stress(target_date)

    hr_summary = _summarize_heart_rate(heart_rate)
    return _extract_key_metrics(sleep, sleep_score, readiness, activity, hr_summary, resilience, stress)
