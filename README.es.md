<div align="center">
<a href="https://pcliment.is-a.dev/es/"><img src=".github/banner.svg" alt="Calendar Bot: una campana de notificacion con un recordatorio en Discord" width="100%"></a>
</div>

<div align="center">

[English](README.md) · **Español**

# 🤖 Discord Calendar Bot

### `> REMINDER_SCHEDULER_ONLINE`

[![Python](https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://python.org/)
[![discord.py](https://img.shields.io/badge/discord.py-5865F2?style=for-the-badge&logo=discord&logoColor=white)](https://discordpy.readthedocs.io/)
[![Supabase](https://img.shields.io/badge/Supabase-3ECF8E?style=for-the-badge&logo=supabase&logoColor=white)](https://supabase.com/)
[![Tests](https://img.shields.io/github/actions/workflow/status/pablo7843/discord-bot/tests.yml?branch=main&style=for-the-badge&label=tests)](https://github.com/pablo7843/discord-bot/actions/workflows/tests.yml)

**Tu agenda dentro de Discord: recordatorios puntuales o repetidos, con fechas en lenguaje natural. Te avisa por mensaje directo y desde el propio aviso lo marcas como hecho o lo pospones.**

[🐛 Reportar Bug](https://github.com/pablo7843/discord-bot/issues)

</div>

---

## 📖 Qué hace

- **Entiende fechas en español y en inglés**: «mañana a las 10», «el viernes a las 3pm», «en 2 horas y media», «el 5 de enero a las 9:00», “friday at 3pm”. Si algo es ambiguo, pregunta en vez de adivinar.
- **Habla tu idioma**: comandos, respuestas y avisos salen en español si tu Discord está en español, y en inglés en los demás casos.
- **Repite** recordatorios cada día, de lunes a viernes, cada semana o cada mes, a la misma hora aunque cambie el horario de verano.
- **Avisa por mensaje directo** a la hora y hasta 30 minutos antes, con botones: ✅ Hecho · 💤 10 min · 💤 1 hora · 📅 Mañana.
- **No pierde avisos**: si Discord falla, lo reintenta al minuto siguiente. Lo avisado y no hecho sigue en `/listar` con ⚠️.
- **Es privado**: las respuestas solo las ve quien usa el comando, y nadie puede tocar los recordatorios de otro.

Las fechas se interpretan en la hora de España y cada persona las ve en su zona horaria. Con Discord en inglés de Estados Unidos, `1/5` es el 5 de enero; en cualquier otro idioma, el 1 de mayo.

---

## ✨ Comandos

| Comando | En inglés | Descripción |
|---------|-----------|-------------|
| `/nuevo` | `/new` | Añade un recordatorio (`tarea`, `cuando`, y opcionales `descripcion` y `repetir`) |
| `/listar` | `/list` | Todos tus recordatorios pendientes |
| `/hoy` | `/today` | Lo de hoy, hecho y por hacer |
| `/semana` | `/week` | Los próximos 7 días |
| `/buscar` | `/search` | Busca en título y descripción |
| `/editar` | `/edit` | Cambia título, fecha, descripción o repetición |
| `/posponer` | `/snooze` | Lo mueve a otra fecha |
| `/completar` | `/done` | Lo marca como hecho; si se repite, pasa al siguiente |
| `/eliminar` | `/delete` | Lo borra, con todas sus repeticiones |

No hace falta saberse los ID: al escribir, Discord sugiere tus recordatorios.

---

## 🚀 Instalación

Necesitas un [bot de Discord](https://discord.com/developers/applications) y un proyecto de [Supabase](https://supabase.com/).

1. En Supabase → **SQL Editor**, ejecuta [`schema.sql`](schema.sql).
2. Copia `.env.example` como `.env` y rellénalo:

| Variable | Descripción |
|----------|-------------|
| `DISCORD_TOKEN` | Token del bot |
| `SUPABASE_URL` | URL del proyecto |
| `SUPABASE_KEY` | Clave **secreta** (`service_role` o `sb_secret_…`). Con la pública el bot no arranca |
| `PORT` | Puerto de la web de estado (opcional, `8080`) |

3. Arranca con Docker:

```bash
docker compose up -d --build
```

o con Python 3.11 o superior:

```bash
pip install -r requirements.txt
python main.py
```

### Actualizar desde una versión anterior

Ejecuta `schema.sql` **antes** de desplegar: añade las columnas `avisado`, `repetir` e `idioma`, conserva los datos y activa RLS. Si usabas la clave pública, cámbiala por la secreta.

---

## 🛠️ Cómo funciona

| Archivo | Contenido |
|---------|-----------|
| `main.py` | Bot: comandos, traducciones, botones, avisos y web de estado |
| `fechas.py` | Fechas en español e inglés y repeticiones, sin depender de Discord |
| `schema.sql` | Tabla, índices y RLS; sirve para instalar y para actualizar |
| `test_*.py` | Pruebas: `python -m unittest` |

- Cada minuto se buscan los avisos pendientes. Cada uno se **reserva en la base de datos antes de enviarse**, así dos instancias a la vez no lo mandan dos veces.
- Cada recordatorio guarda el idioma de su dueño, porque Discord no lo dice cuando es el bot quien escribe primero.
- Los botones llevan la acción y el ID dentro, por lo que siguen funcionando si el bot se reinicia.
- `GET /` responde siempre, para los *pings* del hosting; `GET /health` da `503` si el bot no está conectado o lleva más de 3 minutos sin revisar avisos.
- Un recordatorio mensual del día 31 no suena en los meses que no lo tienen; el bot lo avisa al crearlo.

**Stack:** `discord.py` · Supabase (PostgreSQL) · `dateparser` · Docker · GitHub Actions

---

## 👤 Autor

**Pablo Climent**

[![Portfolio](https://img.shields.io/badge/Portfolio-0d1117?style=flat-square&logo=vercel&logoColor=00ff41)](https://pcliment.is-a.dev/es/)
[![LinkedIn](https://img.shields.io/badge/LinkedIn-0077B5?style=flat-square&logo=linkedin&logoColor=white)](https://www.linkedin.com/in/pabloclimentsanfelix)
[![GitHub](https://img.shields.io/badge/GitHub-181717?style=flat-square&logo=github&logoColor=white)](https://github.com/pablo7843)

---

<div align="center">

`BOT: ONLINE` · `DB: SUPABASE` · `TZ: EUROPE/MADRID`

</div>
