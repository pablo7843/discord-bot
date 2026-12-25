"""Fechas en español («el viernes a las 3pm») o en inglés («friday at 3pm») y repeticiones. Sin Discord ni base de datos."""
import re
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import dateparser
from dateutil.rrule import DAILY, MONTHLY, WEEKLY, rrule

ZONA = ZoneInfo("Europe/Madrid")
HORA_POR_DEFECTO = (9, 0)  # si solo se dice el día
DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
REPETIR = {
    "diario": {"freq": DAILY},
    "laborables": {"freq": DAILY, "byweekday": range(5)},
    "semanal": {"freq": WEEKLY},
    "mensual": {"freq": MONTHLY},  # como en cualquier calendario, salta los meses sin ese día
}

_FRANJA = r"(?:\s*(am|pm)\b|\s+de la (mañana|madrugada|tarde|noche)\b)"
_HORA = re.compile(
    rf"\ba las? (\d{{1,2}})(?:[:.h](\d{{2}}))?h?(?!\d)(?: (y media|y cuarto|menos cuarto))?{_FRANJA}?"
    rf"|\b(\d{{1,2}}):(\d{{2}})h?(?!\d){_FRANJA}?"
    rf"|\b(\d{{1,2}})(?:h\b|{_FRANJA})"
)
_DURACION = re.compile(r"(\d+) ?(minutos?|mins?|m|horas?|h)\b")


class Aviso(Exception):
    """Error que se le puede enseñar tal cual al usuario: Aviso(en español, en inglés)."""


NO_ENTIENDO = Aviso(
    "No he entendido la fecha. Prueba: «mañana a las 10», «el viernes a las 3pm», "
    "«en 2 horas» o «5 de enero a las 9:00».",
    "I did not understand the date. Try “tomorrow at 10”, “friday at 3pm”, "
    "“in 2 hours” or “january 5 at 9:00”.",
)

# ── Inglés: se pasa a español y lo entiende el mismo analizador ──
_MESES = dict(zip(
    "jan feb mar apr may jun jul aug sep oct nov dec".split(),
    "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split()))
_MES = (r"(january|february|march|april|may|june|july|august|september|october|november|december"
        r"|jan|feb|mar|apr|jun|jul|aug|sept?|oct|nov|dec)\b\.?")
_DIAS_EN = dict(zip("mon tue wed thu fri sat sun".split(), DIAS))
_INGLES = [(re.compile(patron), cambio) for patron, cambio in (
    (r"^(.+) from now$", r"in \1"),
    (r"\b(minute|hour|day|week|month|year)s? ago\b", "ayer"),
    (r"\b(?:the )?day after tomorrow\b", "pasado mañana"),
    (r"\btomorrow\b", "mañana"),
    (r"\btoday\b", "hoy"),
    (r"\bo'?clock\b", ""),
    (r"\bhalf an hour\b", "30 minutos"),
    (r"\b(?:an|one|1) hour and a half\b", "90 minutos"),
    (r"\b(\d+) hours and a half\b|\b(\d+) and a half hours\b", r"\1\2 horas y 30 minutos"),
    (r"\b(?:an?|one) (?=(?:minute|hour|day|week|month|year)\b)", "1 "),
    (r"\bnext (?=(?:week|month|year)\b)", "in 1 "),
    (r"\bnext (?=(?:mon|tue|wed|thu|fri|sat|sun))", "próximo "),
    (r"\bhalf past (\d{1,2})\b", r"\1:30"),
    (r"\b(?:a )?quarter past (\d{1,2})\b", r"\1:15"),
    (r"\b(?:a )?quarter to (\d{1,2})\b", r"\1 menos cuarto"),
    # «tomorrow morning at 9» y «tonight at 9»
    (r"\btonight\b", "hoy night"),
    (r"\b(?:morning|afternoon|evening|night) (?:at )?(\S+ ?[ap]m)\b", r"at \1"),
    (r"\b(morning|afternoon|evening|night) (?:at )?(\d\S*)", r"at \2 in the \1"),
    (r"\bin the morning\b", "de la mañana"),
    (r"\bin the (?:afternoon|evening)\b", "de la tarde"),
    (r"\b(?:at|in the) night\b", "de la noche"),
    (r"\b(?:at )?noon\b", "a las 12:00"),
    (r"\b(?:at )?midnight\b", "a las 12 de la noche"),
    (r"\bat (?=\d)", "a las "),
    (r"\bin (?=\d)", "en "),
    (r"\b(?:on|this|the)\b", ""),
    (r"\band\b", "y"),
    (r"\bminutes?\b", "minutos"),
    (r"\b(?:hours?|hrs?)\b", "horas"),
    (r"\bdays?\b", "días"),
    (r"\bweeks?\b", "semanas"),
    (r"\bmonths?\b", "meses"),
    (r"\byears?\b", "años"),
    (r"\b(\d{1,2})(?:st|nd|rd|th)\b", r"\1"),
    (rf"\b(\d{{1,2}}) (?:of )?{_MES}", lambda m: f"{m[1]} de {_MESES[m[2][:3]]}"),
    (rf"\b{_MES} (\d{{1,2}})(?![\d:]| ?[ap]m)", lambda m: f"{m[2]} de {_MESES[m[1][:3]]}"),
    (r"\b(mon|tue|wed|thu|fri|sat|sun)(?:day|s|sday|nesday|rs|rsday|urday)?\b", lambda m: _DIAS_EN[m[1]]),
)]


def _limpiar(texto: str) -> str:
    t = " ".join(texto.lower().replace("’", "'").replace("a.m.", "am").replace("p.m.", "pm").split())
    for patron, cambio in _INGLES:
        t = patron.sub(cambio, t)
    t = " ".join(t.split())
    for patron, cambio in (
        (r"\b(?:una |1 )?hora y media\b", "90 minutos"),
        (r"\b(\d+) horas y media\b", r"\1 horas y 30 minutos"),
        (r"\bmedia hora\b", "30 minutos"),
        (r"\bun(?:a)?\b", "1"),
        (r"\b(?:al|a) mediod[ií]a\b", "a las 12:00"),
        (r"\bproxim", "próxim"),
        (r"\bmiercoles\b", "miércoles"),
        (r"\bsabado\b", "sábado"),
        (r"\bpasado manana\b", "pasado mañana"),
        (r"\bmanana\b", "mañana"),
    ):
        t = re.sub(patron, cambio, t)
    return t


def _extraer_hora(t: str) -> tuple[str, tuple[int, int] | None]:
    """Separa «el viernes a las 3pm» en («el viernes», (15, 0)). La hora 24 es la medianoche final."""
    m = _HORA.search(t)
    if not m:
        return t, None
    g = m.groups()
    h = int(g[0] or g[5] or g[9])
    minuto = int(g[1] or g[6] or 0)
    franja = next((x for x in (g[3], g[4], g[7], g[8], g[10], g[11]) if x), None)
    if h > 23 or minuto > 59 or (franja and h > 12):
        raise NO_ENTIENDO
    if franja in ("pm", "tarde") and h < 12:
        h += 12
    elif franja == "noche":
        h = 24 if h == 12 else h + 12 if h >= 6 else h
    elif franja in ("am", "madrugada") and h == 12:
        h = 0
    total = h * 60 + minuto + {"y media": 30, "y cuarto": 15, "menos cuarto": -15}.get(g[2], 0)
    return " ".join((t[:m.start()] + t[m.end():]).split()), divmod(total, 60)


def parsear_fecha(texto: str, ahora: datetime | None = None, mes_primero: bool = False) -> datetime:
    """Devuelve la fecha en UTC, siempre futura. Lanza Aviso si no la entiende o ya ha pasado.

    `mes_primero`: 01/05 es el 5 de enero, como en Estados Unidos.
    """
    ahora = (ahora or datetime.now(timezone.utc)).astimezone(timezone.utc)
    local = ahora.astimezone(ZONA)
    t = _limpiar(texto)
    if mes_primero:
        t = re.sub(r"\b(\d{1,2})/(\d{1,2})\b", r"\2/\1", t)

    # Duraciones exactas («en 2 horas»): se suman en UTC, así el cambio de hora no las altera.
    relativo = re.match(r"(?:en|dentro de) ", t)
    if relativo and _DURACION.search(t):
        if re.sub(r"[\s,y]+", "", _DURACION.sub("", t[relativo.end():])):
            raise NO_ENTIENDO
        minutos = sum(int(n) * (60 if u[0] == "h" else 1) for n, u in _DURACION.findall(t))
        try:
            fecha = ahora + timedelta(minutes=minutos)
        except OverflowError:
            raise NO_ENTIENDO from None
        return _futura(fecha, ahora)

    resto, hora = _extraer_hora(t)
    resto = re.sub(r"^(?:para )?(?:(?:el|este|día) )*", "", resto.strip(" ,"))
    dia_semana = re.fullmatch(rf"(próximo )?({'|'.join(DIAS)})( que viene| próximo)?", resto)

    if not resto and not hora:
        raise NO_ENTIENDO
    h, minuto = hora or HORA_POR_DEFECTO

    def con_hora(dia) -> datetime:
        naive = datetime(dia.year, dia.month, dia.day) + timedelta(hours=h, minutes=minuto)
        return naive.replace(tzinfo=ZONA).astimezone(timezone.utc)

    if not resto:
        fecha = con_hora(local)
        if fecha <= ahora:
            fecha = con_hora(local + timedelta(days=1))
    elif resto in ("hoy", "mañana", "pasado mañana"):
        fecha = con_hora(local + timedelta(days=("hoy", "mañana", "pasado mañana").index(resto)))
    elif dia_semana:
        faltan = (DIAS.index(dia_semana[2]) - local.weekday()) % 7
        fecha = con_hora(local + timedelta(days=faltan))
        if fecha <= ahora or (faltan == 0 and (dia_semana[1] or dia_semana[3])):
            fecha = con_hora(local + timedelta(days=faltan + 7))
    else:
        # dateparser adivina a partir de palabras sueltas («mañana 10»): en la duda, mejor preguntar.
        if not re.search(r"\d", resto) or re.search(r"\b(hoy|mañana|ayer)\b", resto):
            raise NO_ENTIENDO
        con_dia = re.match(rf"({'|'.join(DIAS)}),? (?:día )?", resto)
        resto = resto[con_dia.end():] if con_dia else resto
        if re.fullmatch(r"\d{1,2}", resto):  # «el 15»: el próximo día 15
            medianoche = datetime(local.year, local.month, local.day)
            dias = rrule(MONTHLY, dtstart=medianoche, bymonthday=int(resto), count=2) if 1 <= int(resto) <= 31 else ()
            dia = next((d for d in dias if con_hora(d) > ahora), None)
        else:
            dia = dateparser.parse(resto, languages=["es"], settings={
                "PREFER_DATES_FROM": "future",
                "DATE_ORDER": "DMY",
                "RELATIVE_BASE": local.replace(tzinfo=None),
            })
        if not dia or (con_dia and DIAS[dia.weekday()] != con_dia[1]):
            raise NO_ENTIENDO
        if relativo and not hora:
            h, minuto = local.hour, local.minute
        fecha = con_hora(dia)
    return _futura(fecha, ahora)


def _futura(fecha: datetime, ahora: datetime) -> datetime:
    if fecha <= ahora:
        local = fecha.astimezone(ZONA)
        raise Aviso(f"Esa fecha ya ha pasado ({local:%d/%m/%Y %H:%M}).",
                    f"That date has already passed ({local:%d %b %Y %H:%M}).")
    return fecha


def siguiente(fecha: datetime, repetir: str, ahora: datetime) -> datetime:
    """Próxima repetición posterior a `fecha` y a `ahora`, a la misma hora de reloj en España."""
    inicio = fecha.astimezone(ZONA).replace(tzinfo=None)
    desde = max(fecha, ahora).astimezone(ZONA).replace(tzinfo=None)
    proxima = rrule(dtstart=inicio, **REPETIR[repetir]).after(desde)
    return proxima.replace(tzinfo=ZONA).astimezone(timezone.utc)
