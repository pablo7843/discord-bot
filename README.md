<div align="center">
<a href="https://pcliment.is-a.dev/"><img src=".github/banner.svg" alt="Calendar Bot: una campana de notificacion con un recordatorio en Discord" width="100%"></a>
</div>

<div align="center">

# 🤖 Discord Calendar Bot

### `> REMINDER_SCHEDULER_ONLINE`

[![Python](https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://python.org/)
[![discord.py](https://img.shields.io/badge/discord.py-5865F2?style=for-the-badge&logo=discord&logoColor=white)](https://discordpy.readthedocs.io/)
[![Supabase](https://img.shields.io/badge/Supabase-3ECF8E?style=for-the-badge&logo=supabase&logoColor=white)](https://supabase.com/)

**Bot de Discord de recordatorios con comandos *slash* y fechas en lenguaje natural. Te avisa por mensaje directo cuando llega la hora, con un preaviso previo. Los recordatorios se guardan en Supabase.**

[🐛 Reportar Bug](https://github.com/pablo7843/discord-bot/issues)

</div>

---

## 📖 Descripción

Un bot que funciona como agenda personal dentro de Discord. Añades recordatorios con fechas escritas de forma natural ("mañana a las 10:00", "el viernes a las 3pm", "en 2 horas") y el bot te los envía por mensaje directo a la hora indicada, con un **preaviso ~30 minutos antes**. Las fechas se interpretan en la zona horaria **Europe/Madrid**.

---

## ✨ Comandos

| Comando | Descripción |
|---------|-------------|
| `/nuevo` | Añade un recordatorio (`tarea`, `cuando`, `descripcion` opcional) |
| `/listar` | Muestra todos tus recordatorios pendientes |
| `/hoy` | Tareas programadas para hoy |
| `/semana` | Agenda de los próximos 7 días |
| `/editar` | Cambia la fecha o la descripción de un recordatorio |
| `/posponer` | Pospone un recordatorio a una nueva fecha/hora |
| `/completar` | Marca un recordatorio como completado |
| `/eliminar` | Elimina un recordatorio por su ID |
| `/buscar` | Busca recordatorios por texto en título o descripción |

Cada minuto el bot revisa los recordatorios: envía el aviso cuando vence y un preaviso en la ventana de ~25–35 min antes.

---

## 🛠️ Stack Tecnológico

| Componente | Tecnología |
|------------|-----------|
| **Bot** | `discord.py` (comandos slash via `app_commands`) |
| **Base de datos** | Supabase (tabla `recordatorios`) |
| **Fechas naturales** | `dateparser` + `pytz` (Europe/Madrid) |
| **Keep-alive** | Flask en el puerto 8080 (para hosting tipo Render) |
| **Config** | `python-dotenv` |

### Tabla `recordatorios`

`id` · `usuario_id` · `tarea` · `descripcion` · `fecha_ejecucion` · `completado` · `preaviso_enviado`

---

## 🚀 Instalación

### Prerrequisitos
- Python 3.10+
- Una aplicación de bot de Discord (token)
- Un proyecto de Supabase con la tabla `recordatorios`

### Pasos

```bash
# 1. Clonar
git clone https://github.com/pablo7843/discord-bot.git
cd discord-bot

# 2. Instalar dependencias
pip install -r requirements.txt

# 3. Crear un archivo .env con tus credenciales
#    DISCORD_TOKEN=...
#    SUPABASE_URL=...
#    SUPABASE_KEY=...

# 4. Ejecutar
python main.py
```

El bot sincroniza los comandos slash al arrancar y levanta un pequeño servidor Flask en el puerto `8080` para mantenerse activo en servicios de hosting gratuitos.

### Variables de entorno

| Variable | Descripción |
|----------|-------------|
| `DISCORD_TOKEN` | Token del bot de Discord |
| `SUPABASE_URL` | URL del proyecto de Supabase |
| `SUPABASE_KEY` | Clave de Supabase |

> El repositorio incluye un `docker-compose.yaml`, pero **falta el `Dockerfile`** al que hace referencia, así que el arranque por Docker no funciona tal cual. Usa `python main.py` o añade un `Dockerfile` antes de usar Compose.

---

## 📂 Estructura del Proyecto

```
discord-bot/
├── main.py              # Bot, comandos slash, loop de avisos, keep-alive
├── requirements.txt     # discord.py, supabase, python-dotenv, pytz, dateparser, flask
├── docker-compose.yaml  # (requiere un Dockerfile aún no incluido)
└── .gitignore
```

---

## 👤 Autor

**Pablo Climent**

[![Portfolio](https://img.shields.io/badge/Portfolio-0d1117?style=flat-square&logo=vercel&logoColor=00ff41)](https://pcliment.is-a.dev/)
[![LinkedIn](https://img.shields.io/badge/LinkedIn-0077B5?style=flat-square&logo=linkedin&logoColor=white)](https://www.linkedin.com/in/pabloclimentsanfelix)
[![GitHub](https://img.shields.io/badge/GitHub-181717?style=flat-square&logo=github&logoColor=white)](https://github.com/pablo7843)

---

<div align="center">

`BOT: ONLINE` · `DB: SUPABASE` · `TZ: EUROPE/MADRID`

</div>
