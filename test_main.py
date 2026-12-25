import unittest
from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import discord

import main
from main import IDIOMA, Paginas, Traductor, ahora, client, es_clave_publica, fecha_de


def fila(**cambios):
    return {"id": 1, "usuario_id": 42, "tarea": "Regar", "descripcion": "", "repetir": None,
            "idioma": "es", "completado": False, "avisado": False, "preaviso_enviado": False,
            "fecha_ejecucion": (ahora() - timedelta(minutes=1)).isoformat()} | cambios


def error_http(clase, estado):
    return clase(SimpleNamespace(status=estado, reason="x"), "x")


class Avisar(unittest.IsolatedAsyncioTestCase):
    async def avisar(self, r, error=None, reservado=True, previo=False):
        """Devuelve (estado final de la fila, mensajes enviados)."""
        self.r = dict(r)

        async def cambiar(_, cambios):
            if not reservado:
                return None
            self.r |= cambios
            return dict(self.r)

        enviar = AsyncMock(side_effect=error)
        client.cambiar = cambiar
        client.create_dm = AsyncMock(return_value=SimpleNamespace(send=enviar))
        self.addCleanup(client.__dict__.pop, "cambiar", None)
        self.addCleanup(client.__dict__.pop, "create_dm", None)
        await client.avisar(r, previo)
        self.enviar = enviar
        return self.r, enviar.await_count

    async def test_enviado(self):
        r, n = await self.avisar(fila())
        self.assertEqual((r["avisado"], r["completado"], n), (True, False, 1))

    async def test_en_el_idioma_de_la_persona(self):
        for idioma, titulo, boton in (("es-ES", "⏰ ¡Recordatorio!", "Hecho"), ("en-GB", "⏰ Reminder!", "Done"),
                                      ("fr", "⏰ Reminder!", "Done")):
            r, _ = await self.avisar(fila(idioma=idioma, repetir="diario"))
            enviado = self.enviar.await_args.kwargs
            self.assertEqual((enviado["embed"].title, enviado["view"].children[0].item.label), (titulo, boton))
            self.assertEqual(r["idioma"], idioma)

    async def test_tabla_sin_columna_idioma(self):
        def seleccionar(columnas):
            error = main.PostgrestAPIError({"message": "no existe idioma"}) if "idioma" in columnas else None
            consulta = SimpleNamespace(execute=AsyncMock(side_effect=error))
            return SimpleNamespace(limit=lambda _: consulta)

        db = SimpleNamespace(table=lambda _: SimpleNamespace(select=seleccionar))
        self.addCleanup(client.__dict__.pop, "guarda_idioma", None)
        with patch.object(main, "acreate_client", AsyncMock(return_value=db)), \
                patch.dict(main.os.environ, SUPABASE_URL="x", SUPABASE_KEY="x"), \
                patch.object(client, "abrir_web", AsyncMock()), patch.object(client.tree, "sync", AsyncMock()), \
                patch.object(client, "revisar"), self.assertLogs("bot"):
            await client.setup_hook()
        self.assertNotIn("idioma", main.programar(ahora()))
        antigua = fila(repetir="diario")
        del antigua["idioma"]
        r, n = await self.avisar(antigua)
        self.assertEqual((n, "idioma" in r), (1, False))

    async def test_repetido_salta_a_la_proxima(self):
        r, _ = await self.avisar(fila(repetir="diario"))
        self.assertFalse(r["avisado"])
        self.assertGreater(fecha_de(r), ahora())

    async def test_fallo_temporal_no_pierde_el_aviso(self):
        with self.assertLogs("bot"):
            for error in (error_http(discord.DiscordServerError, 503), ConnectionError()):
                for original in (fila(), fila(repetir="diario")):
                    r, _ = await self.avisar(original, error)
                    self.assertEqual(r, original)

    async def test_mensajes_cerrados_no_reintenta(self):
        with self.assertLogs("bot"):
            r, _ = await self.avisar(fila(), error_http(discord.Forbidden, 403))
        self.assertEqual((r["avisado"], r["completado"]), (True, False))

    async def test_otra_instancia_ya_lo_reservo(self):
        self.assertEqual((await self.avisar(fila(), reservado=False))[1], 0)

    async def test_preaviso(self):
        r, _ = await self.avisar(fila(), previo=True)
        self.assertEqual((r["preaviso_enviado"], r["avisado"]), (True, False))


class Otros(unittest.IsolatedAsyncioTestCase):
    async def test_listado_largo_cabe_en_discord(self):
        filas = [fila(id=10**9 + i, tarea="x" * 500, descripcion="y" * 2000, repetir="laborables") for i in range(60)]
        paginas = Paginas("t", filas, discord.Color.blue())
        self.assertEqual(paginas.total, 8)
        for paginas.n in range(paginas.total):
            self.assertLessEqual(len(paginas.embed().description), 4096)
            self.assertLessEqual(len(paginas.embed()), 6000)

    def test_clave_publica(self):
        self.assertTrue(es_clave_publica("sb_publishable_abc"))
        self.assertTrue(es_clave_publica("x.eyJyb2xlIjoiYW5vbiJ9.x"))
        self.assertFalse(es_clave_publica("x.eyJyb2xlIjoic2VydmljZV9yb2xlIn0.x"))
        self.assertFalse(es_clave_publica("sb_secret_abc"))

    async def test_comandos_en_ingles(self):
        """Falla si un texto no tiene traducción o si se pasa de los límites de Discord."""
        nombres = set()
        for c in client.tree.get_commands():
            datos = await c.get_translated_payload(client.tree, Traductor())
            nombres.add(datos["name_localizations"]["en-US"])
            self.assertNotIn("es-ES", datos["name_localizations"])
            for x in (datos, *datos["options"]):
                self.assertRegex(x["name_localizations"]["en-US"], r"^[a-z]{1,32}$")
                self.assertLessEqual(len(x["description_localizations"]["en-US"]), 100)
        self.assertEqual(nombres, {"new", "list", "today", "week", "search", "edit", "snooze", "done", "delete"})

    async def test_respuesta_en_ingles(self):
        IDIOMA.set("en-US")
        self.assertIn("every day", main.linea(fila(repetir="diario")))
        paginas = Paginas("t", [fila()] * 9, discord.Color.blue())
        self.assertEqual((paginas.embed().footer.text, paginas.adelante.label), ("9 in total · page 1 of 2", "Next"))
        self.assertEqual(main.leer_fecha("1/5/2099 10:00").month, 1)
        interaccion = SimpleNamespace(command=None, response=SimpleNamespace(is_done=lambda: True),
                                      followup=SimpleNamespace(send=AsyncMock()))
        await main.al_fallar(interaccion, main.Aviso("hola", "hello"))
        self.assertEqual(interaccion.followup.send.await_args.args, ("❌ hello",))

    def test_comandos_validos(self):
        nombres = {c["name"] for c in (c.to_dict(client.tree) for c in client.tree.get_commands())}
        self.assertEqual(nombres, {"nuevo", "listar", "hoy", "semana", "buscar",
                                   "editar", "posponer", "completar", "eliminar"})
        self.assertEqual(len(main.botones_aviso(1).children), 4)


if __name__ == "__main__":
    unittest.main()
