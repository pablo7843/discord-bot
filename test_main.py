import unittest
from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock

import discord

import main
from main import Paginas, ahora, client, es_clave_publica, fecha_de


def fila(**cambios):
    return {"id": 1, "usuario_id": 42, "tarea": "Regar", "descripcion": "", "repetir": None,
            "completado": False, "avisado": False, "preaviso_enviado": False,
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
        return self.r, enviar.await_count

    async def test_enviado(self):
        r, n = await self.avisar(fila())
        self.assertEqual((r["avisado"], r["completado"], n), (True, False, 1))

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

    def test_comandos_validos(self):
        nombres = {c["name"] for c in (c.to_dict(client.tree) for c in client.tree.get_commands())}
        self.assertEqual(nombres, {"nuevo", "listar", "hoy", "semana", "buscar",
                                   "editar", "posponer", "completar", "eliminar"})
        self.assertEqual(len(main.botones_aviso(1).children), 4)


if __name__ == "__main__":
    unittest.main()
