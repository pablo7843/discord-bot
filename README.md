<div align="center">
<a href="https://pcliment.is-a.dev/"><img src=".github/banner.svg" alt="Calendar Bot: a notification bell with a reminder on Discord" width="100%"></a>
</div>

<div align="center">

**English** · [Español](README.es.md)

# 🤖 Discord Calendar Bot

### `> REMINDER_SCHEDULER_ONLINE`

[![Python](https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://python.org/)
[![discord.py](https://img.shields.io/badge/discord.py-5865F2?style=for-the-badge&logo=discord&logoColor=white)](https://discordpy.readthedocs.io/)
[![Supabase](https://img.shields.io/badge/Supabase-3ECF8E?style=for-the-badge&logo=supabase&logoColor=white)](https://supabase.com/)
[![Tests](https://img.shields.io/github/actions/workflow/status/pablo7843/discord-bot/tests.yml?branch=main&style=for-the-badge&label=tests)](https://github.com/pablo7843/discord-bot/actions/workflows/tests.yml)

**Your planner inside Discord: one-off or recurring reminders, with dates in natural language. It alerts you by direct message, and from the alert itself you can mark it as done or snooze it.**

[🐛 Report a bug](https://github.com/pablo7843/discord-bot/issues)

</div>

---

## 📖 What it does

- **Understands dates in English and Spanish**: “tomorrow at 10”, “friday at 3pm”, “in 2 and a half hours”, “january 5 at 9:00”, «el viernes a las 3pm». If something is ambiguous, it asks instead of guessing.
- **Speaks your language**: commands, replies and alerts are in Spanish if your Discord is in Spanish, and in English otherwise.
- **Repeats** reminders every day, Monday to Friday, every week or every month, at the same time even when the clocks change.
- **Alerts you by direct message** on time and up to 30 minutes before, with buttons: ✅ Done · 💤 10 min · 💤 1 hour · 📅 Tomorrow.
- **Does not lose alerts**: if Discord fails, it tries again a minute later. Whatever has been announced but not done stays in `/list` with ⚠️.
- **Is private**: only the person using the command sees the replies, and nobody can touch someone else's reminders.

Dates are read in Spanish time (Europe/Madrid) and each person sees them in their own time zone. With Discord in American English, `1/5` is January 5; in any other language, it is 1 May.

---

## ✨ Commands

| Command | In Spanish | Description |
|---------|------------|-------------|
| `/new` | `/nuevo` | Adds a reminder (`task`, `when`, and optionally `description` and `repeat`) |
| `/list` | `/listar` | All your pending reminders |
| `/today` | `/hoy` | Today's reminders, done and to do |
| `/week` | `/semana` | The next 7 days |
| `/search` | `/buscar` | Searches titles and descriptions |
| `/edit` | `/editar` | Changes the title, date, description or repetition |
| `/snooze` | `/posponer` | Moves it to another date |
| `/done` | `/completar` | Marks it as done; if it repeats, it moves on to the next one |
| `/delete` | `/eliminar` | Deletes it, with all its repeats |

There is no need to know the IDs: as you type, Discord suggests your reminders.

---

## 🚀 Installation

You need a [Discord bot](https://discord.com/developers/applications) and a [Supabase](https://supabase.com/) project.

1. In Supabase → **SQL Editor**, run [`schema.sql`](schema.sql).
2. Copy `.env.example` as `.env` and fill it in:

| Variable | Description |
|----------|-------------|
| `DISCORD_TOKEN` | Bot token |
| `SUPABASE_URL` | Project URL |
| `SUPABASE_KEY` | **Secret** key (`service_role` or `sb_secret_…`). With the public one the bot does not start |
| `PORT` | Port of the status page (optional, `8080`) |

3. Start it with Docker:

```bash
docker compose up -d --build
```

or with Python 3.11 or later:

```bash
pip install -r requirements.txt
python main.py
```

### Upgrading from an earlier version

Run `schema.sql` **before** deploying: it adds the `avisado`, `repetir` and `idioma` columns, keeps the data and enables RLS. If you were using the public key, replace it with the secret one.

---

## 🛠️ How it works

| File | Contents |
|------|----------|
| `main.py` | Bot: commands, translations, buttons, alerts and status page |
| `fechas.py` | Dates in English and Spanish, and repeats, independent of Discord |
| `schema.sql` | Table, indexes and RLS; works both to install and to upgrade |
| `test_*.py` | Tests: `python -m unittest` |

- Every minute it looks for pending alerts. Each one is **claimed in the database before it is sent**, so two instances running at once do not send it twice.
- Each reminder stores its owner's language, because Discord does not say which one to use when the bot writes first.
- The buttons carry the action and the ID inside, so they still work if the bot restarts.
- `GET /` always answers, for the hosting's pings; `GET /health` returns `503` if the bot is not connected or has gone more than 3 minutes without checking alerts.
- A monthly reminder on the 31st does not go off in months without that day; the bot says so when you create it.

**Stack:** `discord.py` · Supabase (PostgreSQL) · `dateparser` · Docker · GitHub Actions

---

## 👤 Author

**Pablo Climent**

[![Portfolio](https://img.shields.io/badge/Portfolio-0d1117?style=flat-square&logo=vercel&logoColor=00ff41)](https://pcliment.is-a.dev/)
[![LinkedIn](https://img.shields.io/badge/LinkedIn-0077B5?style=flat-square&logo=linkedin&logoColor=white)](https://www.linkedin.com/in/pabloclimentsanfelix)
[![GitHub](https://img.shields.io/badge/GitHub-181717?style=flat-square&logo=github&logoColor=white)](https://github.com/pablo7843)

---

<div align="center">

`BOT: ONLINE` · `DB: SUPABASE` · `TZ: EUROPE/MADRID`

</div>
