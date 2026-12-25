import base64
import json
import logging
import os
import re
import time
from contextvars import ContextVar
from datetime import datetime, timedelta, timezone

import discord
from aiohttp import web
from discord import app_commands
from discord.ext import tasks
from dotenv import load_dotenv
from supabase import AsyncClient, PostgrestAPIError, acreate_client

from fechas import DIAS, REPETIR, ZONA, Aviso, parsear_fecha, siguiente

log = logging.getLogger("bot")
# Idioma de Discord de quien usa el comando o recibe el aviso («es-ES», «en-US»…).
IDIOMA: ContextVar[str] = ContextVar("idioma", default="es")
PREAVISO = timedelta(minutes=30)
POR_PAGINA = 8  # con los textos al máximo cabe en los 4096 caracteres de un embed

Tarea = app_commands.Range[str, 1, 200]
Descripcion = app_commands.Range[str, 1, 1000]
OPCIONES_REPETIR = [
    app_commands.Choice(name=n, value=v) for n, v in (
        ("Cada día", "diario"), ("De lunes a viernes", "laborables"),
        ("Cada semana", "semanal"), ("Cada mes", "mensual"),
    )
]

# ── Idiomas ───────────────────────────────────────────────────────────────────
# Lo que Discord enseña de los comandos: en español, y en inglés para el resto de idiomas.
COMANDOS_EN = {
    "nuevo": "new", "Añade un recordatorio": "Add a reminder",
    "listar": "list", "Muestra todos tus recordatorios pendientes": "Show all your pending reminders",
    "hoy": "today", "Tareas programadas para hoy": "Tasks scheduled for today",
    "semana": "week", "Agenda de los próximos 7 días": "Agenda for the next 7 days",
    "buscar": "search", "Busca entre tus recordatorios pendientes": "Search your pending reminders",
    "editar": "edit", "Cambia un recordatorio": "Change a reminder",
    "posponer": "snooze", "Pospone un recordatorio": "Snooze a reminder",
    "completar": "done", "Marca un recordatorio como hecho": "Mark a reminder as done",
    "eliminar": "delete", "Elimina un recordatorio (y todas sus repeticiones)": "Delete a reminder (and all its repeats)",
    "tarea": "task", "¿Qué hay que hacer?": "What needs doing?",
    "cuando": "when", "descripcion": "description", "repetir": "repeat", "texto": "text", "recordatorio": "reminder",
    "Ej.: mañana a las 10, el viernes a las 3pm, en 2 horas, 5 de enero a las 9:00":
        "E.g. tomorrow at 10, friday at 3pm, in 2 hours, january 5 at 9:00",
    "Detalles extra (opcional)": "Extra details (optional)",
    "Cada cuánto se repite (opcional)": "How often it repeats (optional)",
    "Texto del título o de la descripción": "Text from the title or the description",
    "Empieza a escribir y elígelo de la lista": "Start typing and pick it from the list",
    "Nuevo título (opcional)": "New title (optional)",
    "Nueva fecha (opcional): el lunes a las 10, en 3 horas": "New date (optional): monday at 10, in 3 hours",
    "Nuevos detalles (opcional)": "New details (optional)",
    "Ej.: en 30 minutos, mañana a las 10": "E.g. in 30 minutes, tomorrow at 10",
    "Cada día": "Every day", "De lunes a viernes": "Monday to Friday",
    "Cada semana": "Every week", "Cada mes": "Every month", "No se repite": "Does not repeat",
}


class Traductor(app_commands.Translator):
    async def translate(self, string, locale, context):
        return None if locale.value.startswith("es") else COMANDOS_EN[string.message]


def t(es: str, en: str) -> str:
    return es if IDIOMA.get().startswith("es") else en


def nombre_repetir(valor: str) -> str:
    nombre = next(o.name for o in OPCIONES_REPETIR if o.value == valor)
    return t(nombre.lower(), COMANDOS_EN[nombre][0].lower() + COMANDOS_EN[nombre][1:])


class Arbol(app_commands.CommandTree):
    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        IDIOMA.set(interaction.locale.value)
        return True


# ── Utilidades ────────────────────────────────────────────────────────────────
def ahora() -> datetime:
    return datetime.now(timezone.utc)


def fecha_de(r: dict) -> datetime:
    f = datetime.fromisoformat(r["fecha_ejecucion"])
    return f if f.tzinfo else f.replace(tzinfo=timezone.utc)


def programar(fecha: datetime) -> dict:
    """Campos para (re)programar un aviso, que llegará en el idioma actual. Si falta menos que el preaviso, no se manda."""
    return {
        "fecha_ejecucion": fecha.isoformat(),
        **({"idioma": IDIOMA.get()} if client.guarda_idioma else {}),
        "completado": False,
        "avisado": False,
        "preaviso_enviado": fecha - ahora() <= PREAVISO,
    }


def recortar(texto: str, n: int) -> str:
    return texto if len(texto) <= n else texto[:n - 1] + "…"


def cuando_es(fecha: datetime) -> str:
    """Marca de tiempo de Discord: cada persona la ve en su idioma y zona horaria."""
    return f"{discord.utils.format_dt(fecha, 'f')} ({discord.utils.format_dt(fecha, 'R')})"


def linea(r: dict) -> str:
    icono = "✅" if r["completado"] else "⚠️" if r["avisado"] else "⏳"
    texto = f"{icono} **{recortar(r['tarea'], 200)}** · `#{r['id']}`\n🕒 {cuando_es(fecha_de(r))}"
    if r.get("repetir"):
        texto += f" · 🔁 {nombre_repetir(r['repetir'])}"
    if r.get("descripcion"):
        texto += f"\n> {recortar(r['descripcion'], 120)}"
    return texto


def ficha(titulo: str, r: dict, color: discord.Color) -> discord.Embed:
    e = discord.Embed(title=titulo, description=f"**{recortar(r['tarea'], 1000)}**", color=color)
    e.add_field(name=t("Cuándo", "When"), value=cuando_es(fecha_de(r)), inline=False)
    if r.get("repetir"):
        e.add_field(name=t("Se repite", "Repeats"), value=nombre_repetir(r["repetir"]), inline=False)
    if r.get("descripcion"):
        e.add_field(name=t("Detalles", "Details"), value=recortar(r["descripcion"], 1024), inline=False)
    return e


def es_clave_publica(clave: str) -> bool:
    """La clave pública de Supabase no pasa el RLS: las consultas saldrían vacías sin dar error."""
    if clave.startswith("sb_publishable_"):
        return True
    try:
        datos = clave.split(".")[1]
        return json.loads(base64.urlsafe_b64decode(datos + "=" * (-len(datos) % 4)))["role"] == "anon"
    except (IndexError, ValueError, KeyError):
        return False


# ── Bot ───────────────────────────────────────────────────────────────────────
class Bot(discord.Client):
    db: AsyncClient
    guarda_idioma = True

    def __init__(self):
        super().__init__(intents=discord.Intents.default())
        self.tree = Arbol(self)
        self.tree.error(al_fallar)
        self.ultima_revision = float("-inf")

    async def setup_hook(self):
        self.db = await acreate_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_KEY"])
        try:
            try:
                await self.tabla.select("id,repetir,avisado,idioma").limit(1).execute()
            except PostgrestAPIError:
                # Tabla anterior a los idiomas: el bot funciona, pero los avisos salen en español.
                await self.tabla.select("id,repetir,avisado").limit(1).execute()
                self.guarda_idioma = False
                log.warning("Falta la columna idioma: ejecuta schema.sql en Supabase para avisar en inglés.")
        except PostgrestAPIError as e:
            raise SystemExit(f"La tabla no está al día. Ejecuta schema.sql en Supabase. ({e.message})")
        self.add_dynamic_items(BotonAviso)
        await self.abrir_web()
        await self.tree.set_translator(Traductor())
        await self.tree.sync()
        self.revisar.start()

    @property
    def tabla(self):
        return self.db.table("recordatorios")

    # ── Datos: todas las consultas de usuario filtran por usuario_id ──────────
    async def pendientes(self, usuario: int) -> list[dict]:
        return (await self.tabla.select("*").eq("usuario_id", usuario).eq("completado", False)
                .order("fecha_ejecucion").execute()).data

    async def uno(self, usuario: int, id_: str) -> dict:
        filas = []
        if re.fullmatch(r"#?[0-9]{1,18}", id_.strip()):
            filas = (await self.tabla.select("*").eq("usuario_id", usuario)
                     .eq("id", int(id_.strip().lstrip("#"))).execute()).data
        if not filas:
            raise Aviso("No encuentro ese recordatorio. Elígelo de la lista que aparece al escribir.",
                        "I cannot find that reminder. Pick it from the list that appears as you type.")
        return filas[0]

    async def crear(self, usuario: int, tarea: str, descripcion: str, fecha: datetime, repetir=None) -> dict:
        return (await self.tabla.insert({
            "usuario_id": usuario, "tarea": tarea, "descripcion": descripcion,
            "repetir": repetir, **programar(fecha),
        }).execute()).data[0]

    async def cambiar(self, r: dict, cambios: dict) -> dict | None:
        """Aplica cambios solo si la fila sigue como se leyó; si no, devuelve None."""
        filas = (await self.tabla.update(cambios).eq("id", r["id"]).eq("usuario_id", r["usuario_id"])
                 .eq("fecha_ejecucion", r["fecha_ejecucion"]).eq("avisado", r["avisado"])
                 .eq("preaviso_enviado", r["preaviso_enviado"]).execute()).data
        return filas[0] if filas else None

    async def cambiar_o_avisar(self, r: dict, cambios: dict) -> dict:
        nuevo = await self.cambiar(r, cambios)
        if not nuevo:
            raise Aviso("El recordatorio acaba de cambiar. Inténtalo de nuevo.",
                        "The reminder has just changed. Try again.")
        return nuevo

    # ── Avisos ────────────────────────────────────────────────────────────────
    @tasks.loop(minutes=1)
    async def revisar(self):
        try:
            t = ahora()

            def activos():
                return self.tabla.select("*").eq("completado", False).eq("avisado", False)

            vencidos = (await activos().lte("fecha_ejecucion", t.isoformat())
                        .order("fecha_ejecucion").execute()).data
            proximos = (await activos().eq("preaviso_enviado", False).gt("fecha_ejecucion", t.isoformat())
                        .lte("fecha_ejecucion", (t + PREAVISO).isoformat()).execute()).data
            for r, previo in [(r, False) for r in vencidos] + [(r, True) for r in proximos]:
                try:
                    await self.avisar(r, previo)
                except Exception:  # que uno falle no deja sin aviso a los demás
                    log.exception("Fallo con el recordatorio %s", r["id"])
            self.ultima_revision = time.monotonic()
        except Exception:  # si una excepción sale de aquí, el bucle se para para siempre
            log.exception("Fallo al revisar los avisos; se reintenta en un minuto")

    @revisar.before_loop
    async def esperar(self):
        await self.wait_until_ready()

    async def avisar(self, r: dict, previo: bool = False):
        IDIOMA.set(r.get("idioma", "es"))
        # Se reserva antes de enviar: con dos instancias (p. ej. en un despliegue) solo avisa una.
        if previo:
            cambios = {"preaviso_enviado": True}
        elif r.get("repetir"):
            cambios = programar(siguiente(fecha_de(r), r["repetir"], ahora()))
        else:
            cambios = {"avisado": True}
        reservado = await self.cambiar(r, cambios)
        if not reservado:
            return
        try:
            canal = await self.create_dm(discord.Object(int(r["usuario_id"])))
            if previo:
                await canal.send(embed=ficha(t("🔔 Dentro de poco", "🔔 Coming up"), r, discord.Color.gold()))
            else:
                await canal.send(embed=ficha(t("⏰ ¡Recordatorio!", "⏰ Reminder!"), r, discord.Color.red()),
                                 view=botones_aviso(r["id"]))
        except Exception as e:
            if isinstance(e, discord.HTTPException) and 400 <= e.status < 500 and e.status != 429:
                # Mensajes directos cerrados o cuenta borrada: reintentar no sirve. Sigue en /listar.
                log.warning("No se puede escribir al usuario del recordatorio %s: %s", r["id"], e)
                return
            log.exception("Aviso %s sin enviar; se reintenta en un minuto", r["id"])
            await self.cambiar(reservado, {k: r[k] for k in cambios})

    # ── Web para el hosting ───────────────────────────────────────────────────
    async def abrir_web(self):
        async def inicio(_):
            return web.Response(text="Bot está vivo!")

        async def salud(_):
            bien = self.is_ready() and time.monotonic() - self.ultima_revision < 180
            return web.json_response({"ok": bien}, status=200 if bien else 503)

        app = web.Application()
        app.add_routes([web.get("/", inicio), web.get("/health", salud)])
        runner = web.AppRunner(app, access_log=None)
        await runner.setup()
        await web.TCPSite(runner, "0.0.0.0", int(os.getenv("PORT", "8080"))).start()


async def al_fallar(interaction: discord.Interaction, error: app_commands.AppCommandError):
    original = getattr(error, "original", error)
    if isinstance(original, Aviso):
        texto = f"❌ {t(*original.args)}"
    else:
        log.error("Fallo en /%s", interaction.command and interaction.command.name, exc_info=original)
        texto = t("❌ Algo ha fallado. Inténtalo de nuevo en un momento.",
                  "❌ Something went wrong. Try again in a moment.")
    if interaction.response.is_done():
        await interaction.followup.send(texto, ephemeral=True)
    else:
        await interaction.response.send_message(texto, ephemeral=True)


client = Bot()


# ── Botones ───────────────────────────────────────────────────────────────────
ACCIONES = {
    "hecho": (("Hecho", "Done"), "✅", discord.ButtonStyle.success),
    "10": (("10 min", "10 min"), "💤", discord.ButtonStyle.secondary),
    "60": (("1 hora", "1 hour"), "💤", discord.ButtonStyle.secondary),
    "manana": (("Mañana", "Tomorrow"), "📅", discord.ButtonStyle.secondary),
}


class BotonAviso(discord.ui.DynamicItem[discord.ui.Button],
                 template=r"aviso:(?P<accion>hecho|10|60|manana):(?P<id>[0-9]+)"):
    """La acción y el ID van en el custom_id, así el botón funciona aunque el bot se reinicie."""

    def __init__(self, accion: str, id_: str):
        self.accion, self.id_ = accion, id_
        texto, emoji, estilo = ACCIONES[accion]
        super().__init__(discord.ui.Button(label=t(*texto), emoji=emoji, style=estilo,
                                           custom_id=f"aviso:{accion}:{id_}"))

    @classmethod
    async def from_custom_id(cls, interaction, item, match):
        return cls(match["accion"], match["id"])

    async def callback(self, interaction: discord.Interaction):
        IDIOMA.set(interaction.locale.value)
        await interaction.response.defer()
        try:
            r = await client.uno(interaction.user.id, self.id_)
            embed = await self.aplicar(r)
        except Exception as e:
            return await al_fallar(interaction, e)
        await interaction.edit_original_response(embed=embed, view=None)

    async def aplicar(self, r: dict) -> discord.Embed:
        # Una serie ya saltó a su próxima fecha al avisar: no se toca, y posponer crea un aviso suelto.
        if self.accion == "hecho":
            if not r.get("repetir"):
                await client.cambiar_o_avisar(r, {"completado": True})
                return discord.Embed(title=t("✅ Hecho", "✅ Done"), description=f"~~{r['tarea']}~~", color=discord.Color.green())
            return ficha(t("✅ Hecho · próxima vez", "✅ Done · next time"), r, discord.Color.green())
        if self.accion == "manana":
            hora = fecha_de(r).astimezone(ZONA)
            fecha = (datetime.now(ZONA) + timedelta(days=1)).replace(
                hour=hora.hour, minute=hora.minute, second=0, microsecond=0).astimezone(timezone.utc)
        else:
            fecha = ahora() + timedelta(minutes=int(self.accion))
        if r.get("repetir"):
            r = await client.crear(r["usuario_id"], r["tarea"], r["descripcion"], fecha)
        else:
            r = await client.cambiar_o_avisar(r, programar(fecha))
        return ficha(t("💤 Pospuesto", "💤 Snoozed"), r, discord.Color.blurple())


def botones_aviso(id_) -> discord.ui.View:
    vista = discord.ui.View(timeout=None)
    for accion in ACCIONES:
        vista.add_item(BotonAviso(accion, str(id_)))
    return vista


class Paginas(discord.ui.View):
    def __init__(self, titulo: str, filas: list[dict], color: discord.Color):
        super().__init__(timeout=600)
        self.titulo, self.filas, self.color, self.n = titulo, filas, color, 0
        self.total = -(-len(filas) // POR_PAGINA)
        self.atras.label, self.adelante.label = t("Anterior", "Previous"), t("Siguiente", "Next")
        self.ajustar()

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        IDIOMA.set(interaction.locale.value)
        return True

    def ajustar(self):
        self.atras.disabled = self.n == 0
        self.adelante.disabled = self.n >= self.total - 1

    def embed(self) -> discord.Embed:
        trozo = self.filas[self.n * POR_PAGINA:(self.n + 1) * POR_PAGINA]
        e = discord.Embed(title=self.titulo, description="\n\n".join(map(linea, trozo)), color=self.color)
        return e.set_footer(text=t(f"{len(self.filas)} en total · página {self.n + 1} de {self.total}",
                                   f"{len(self.filas)} in total · page {self.n + 1} of {self.total}"))

    async def ir(self, interaction: discord.Interaction, paso: int):
        self.n += paso
        self.ajustar()
        await interaction.response.edit_message(embed=self.embed(), view=self)

    @discord.ui.button(emoji="◀️")
    async def atras(self, interaction: discord.Interaction, _):
        await self.ir(interaction, -1)

    @discord.ui.button(emoji="▶️")
    async def adelante(self, interaction: discord.Interaction, _):
        await self.ir(interaction, 1)


async def mostrar(interaction, titulo: str, filas: list[dict], vacio: str, color: discord.Color):
    if not filas:
        return await interaction.followup.send(embed=discord.Embed(title=titulo, description=vacio, color=color))
    paginas = Paginas(titulo, filas, color)
    extra = {"view": paginas} if paginas.total > 1 else {}
    await interaction.followup.send(embed=paginas.embed(), **extra)


# ── Comandos ──────────────────────────────────────────────────────────────────
# Todas las respuestas son privadas: la agenda de cada uno no se publica en el canal.
async def sugerir(interaction: discord.Interaction, texto: str) -> list[app_commands.Choice[str]]:
    texto = texto.casefold()
    formato = t("%d/%m %H:%M", "%d %b %H:%M")
    return [
        app_commands.Choice(
            name=recortar(f"{fecha_de(r).astimezone(ZONA):{formato}} · {r['tarea']}", 100), value=str(r["id"]))
        for r in await client.pendientes(interaction.user.id)
        if texto in r["tarea"].casefold() or texto.lstrip("#") == str(r["id"])
    ][:25]


def leer_fecha(cuando: str) -> datetime:
    return parsear_fecha(cuando, mes_primero=IDIOMA.get() == "en-US")


def primera_fecha(cuando: str, repetir: str | None) -> datetime:
    fecha = leer_fecha(cuando)
    if repetir == "laborables" and fecha.astimezone(ZONA).weekday() > 4:
        fecha = siguiente(fecha, repetir, ahora())
    return fecha


@client.tree.command(name="nuevo", description="Añade un recordatorio")
@app_commands.describe(
    tarea="¿Qué hay que hacer?",
    cuando="Ej.: mañana a las 10, el viernes a las 3pm, en 2 horas, 5 de enero a las 9:00",
    descripcion="Detalles extra (opcional)",
    repetir="Cada cuánto se repite (opcional)",
)
@app_commands.choices(repetir=OPCIONES_REPETIR)
async def nuevo(interaction: discord.Interaction, tarea: Tarea, cuando: str,
                descripcion: Descripcion = "", repetir: str | None = None):
    await interaction.response.defer(ephemeral=True)
    fecha = primera_fecha(cuando, repetir)
    r = await client.crear(interaction.user.id, tarea, descripcion, fecha, repetir)
    embed = ficha(t("✅ Recordatorio guardado", "✅ Reminder saved"), r, discord.Color.green())
    dia = fecha.astimezone(ZONA).day
    if repetir == "mensual" and dia > 28:
        embed.set_footer(text=t(f"En los meses sin día {dia} no habrá aviso.",
                                f"There will be no reminder in months without a day {dia}."))
    await interaction.followup.send(embed=embed)


@client.tree.command(name="listar", description="Muestra todos tus recordatorios pendientes")
async def listar(interaction: discord.Interaction):
    await interaction.response.defer(ephemeral=True)
    await mostrar(interaction, t("📅 Tus recordatorios pendientes", "📅 Your pending reminders"),
                  await client.pendientes(interaction.user.id),
                  t("No tienes recordatorios pendientes. Crea uno con `/nuevo`.",
                    "You have no pending reminders. Create one with `/new`."), discord.Color.blue())


def entre_dias(usuario: int, dias: int):
    """Consulta desde las 00:00 de hoy, hora de España, hasta dentro de `dias` días."""
    hoy_es = datetime.now(ZONA).replace(hour=0, minute=0, second=0, microsecond=0)
    limites = [(hoy_es + timedelta(days=d)).astimezone(timezone.utc).isoformat() for d in (0, dias)]
    return (client.tabla.select("*").eq("usuario_id", usuario)
            .gte("fecha_ejecucion", limites[0]).lt("fecha_ejecucion", limites[1]).order("fecha_ejecucion"))


@client.tree.command(name="hoy", description="Tareas programadas para hoy")
async def hoy(interaction: discord.Interaction):
    await interaction.response.defer(ephemeral=True)
    filas = (await entre_dias(interaction.user.id, 1).execute()).data
    d = datetime.now(ZONA)
    await mostrar(interaction, t(f"📌 {DIAS[d.weekday()].capitalize()} {d:%d/%m/%Y}", f"📌 {d:%A, %d %b %Y}"), filas,
                  t("No tienes nada programado para hoy. 🎉", "You have nothing scheduled for today. 🎉"), discord.Color.orange())


@client.tree.command(name="semana", description="Agenda de los próximos 7 días")
async def semana(interaction: discord.Interaction):
    await interaction.response.defer(ephemeral=True)
    filas = (await entre_dias(interaction.user.id, 7).eq("completado", False).execute()).data
    await mostrar(interaction, t("📆 Próximos 7 días", "📆 Next 7 days"), filas,
                  t("No tienes nada para esta semana. ✨", "You have nothing this week. ✨"), discord.Color.purple())


@client.tree.command(name="buscar", description="Busca entre tus recordatorios pendientes")
@app_commands.describe(texto="Texto del título o de la descripción")
async def buscar(interaction: discord.Interaction, texto: app_commands.Range[str, 1, 100]):
    await interaction.response.defer(ephemeral=True)
    filas = [r for r in await client.pendientes(interaction.user.id)
             if texto.casefold() in f"{r['tarea']}\n{r.get('descripcion') or ''}".casefold()]
    await mostrar(interaction, t(f"🔍 Resultados para «{texto}»", f"🔍 Results for “{texto}”"), filas,
                  t("No hay ningún recordatorio pendiente con ese texto.", "No pending reminder has that text."), discord.Color.teal())


@client.tree.command(name="editar", description="Cambia un recordatorio")
@app_commands.describe(
    recordatorio="Empieza a escribir y elígelo de la lista",
    tarea="Nuevo título (opcional)",
    cuando="Nueva fecha (opcional): el lunes a las 10, en 3 horas",
    descripcion="Nuevos detalles (opcional)",
    repetir="Cada cuánto se repite (opcional)",
)
@app_commands.choices(repetir=[app_commands.Choice(name="No se repite", value="no"), *OPCIONES_REPETIR])
@app_commands.autocomplete(recordatorio=sugerir)
async def editar(interaction: discord.Interaction, recordatorio: str, tarea: Tarea | None = None,
                 cuando: str | None = None, descripcion: Descripcion | None = None, repetir: str | None = None):
    await interaction.response.defer(ephemeral=True)
    cambios = {k: v for k, v in (("tarea", tarea), ("descripcion", descripcion)) if v}
    if not (cambios or cuando or repetir):
        raise Aviso("Indica al menos una cosa que cambiar.", "Give at least one thing to change.")
    r = await client.uno(interaction.user.id, recordatorio)
    if repetir:
        cambios["repetir"] = None if repetir == "no" else repetir
    serie = cambios.get("repetir", r["repetir"])
    if cuando:
        cambios |= programar(primera_fecha(cuando, serie))
    elif serie and (r["avisado"] or r["completado"]):  # ya sonó: la serie arranca en su próxima fecha
        cambios |= programar(siguiente(fecha_de(r), serie, ahora()))
    await guardar(interaction, t("✏️ Recordatorio actualizado", "✏️ Reminder updated"), r, cambios)


@client.tree.command(name="posponer", description="Pospone un recordatorio")
@app_commands.describe(recordatorio="Empieza a escribir y elígelo de la lista",
                       cuando="Ej.: en 30 minutos, mañana a las 10")
@app_commands.autocomplete(recordatorio=sugerir)
async def posponer(interaction: discord.Interaction, recordatorio: str, cuando: str):
    await interaction.response.defer(ephemeral=True)
    r = await client.uno(interaction.user.id, recordatorio)
    await guardar(interaction, t("💤 Recordatorio pospuesto", "💤 Reminder snoozed"), r, programar(leer_fecha(cuando)))


async def guardar(interaction, titulo: str, r: dict, cambios: dict):
    r = await client.cambiar_o_avisar(r, cambios)
    await interaction.followup.send(embed=ficha(titulo, r, discord.Color.green()))


@client.tree.command(name="completar", description="Marca un recordatorio como hecho")
@app_commands.describe(recordatorio="Empieza a escribir y elígelo de la lista")
@app_commands.autocomplete(recordatorio=sugerir)
async def completar(interaction: discord.Interaction, recordatorio: str):
    await interaction.response.defer(ephemeral=True)
    r = await client.uno(interaction.user.id, recordatorio)
    if not r.get("repetir"):
        return await guardar(interaction, t("✅ Hecho", "✅ Done"), r, {"completado": True})
    # Si el de hoy ya sonó, la serie ya apunta a otro día y no hay que saltárselo.
    es_de_hoy = fecha_de(r).astimezone(ZONA).date() <= datetime.now(ZONA).date()
    cambios = programar(siguiente(fecha_de(r), r["repetir"], ahora()) if es_de_hoy else fecha_de(r))
    await guardar(interaction, t("✅ Hecho · próxima vez", "✅ Done · next time"), r, cambios)


@client.tree.command(name="eliminar", description="Elimina un recordatorio (y todas sus repeticiones)")
@app_commands.describe(recordatorio="Empieza a escribir y elígelo de la lista")
@app_commands.autocomplete(recordatorio=sugerir)
async def eliminar(interaction: discord.Interaction, recordatorio: str):
    await interaction.response.defer(ephemeral=True)
    r = await client.uno(interaction.user.id, recordatorio)
    await client.tabla.delete().eq("id", r["id"]).eq("usuario_id", interaction.user.id).execute()
    await interaction.followup.send(f"🗑️ {t('Eliminado', 'Deleted')}: **{recortar(r['tarea'], 200)}**")


# ── Arranque ──────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    load_dotenv()
    faltan = [v for v in ("DISCORD_TOKEN", "SUPABASE_URL", "SUPABASE_KEY") if not os.getenv(v)]
    if faltan:
        raise SystemExit(f"Faltan variables de entorno: {', '.join(faltan)}. Mira .env.example.")
    if es_clave_publica(os.environ["SUPABASE_KEY"]):
        raise SystemExit("SUPABASE_KEY es la clave pública. Usa la secreta (service_role o sb_secret_…).")
    client.run(os.environ["DISCORD_TOKEN"], root_logger=True)
