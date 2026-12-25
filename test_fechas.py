import unittest
from datetime import datetime, timedelta, timezone

from fechas import ZONA, Aviso, parsear_fecha, siguiente

AHORA = datetime(2026, 12, 23, 15, 45, tzinfo=ZONA)  # miércoles


def es(*a):
    return datetime(*a, tzinfo=ZONA)


class Parsear(unittest.TestCase):
    def test_entiende(self):
        casos = {
            "mañana a las 10:00": es(2026, 12, 24, 10),
            "mañana a las 10": es(2026, 12, 24, 10),
            "Mañana a las 3pm": es(2026, 12, 24, 15),
            "manana a las 9 y media": es(2026, 12, 24, 9, 30),
            "mañana a las 10 menos cuarto": es(2026, 12, 24, 9, 45),
            "mañana a la una": es(2026, 12, 24, 1),
            "mañana a la una de la tarde": es(2026, 12, 24, 13),
            "mañana a las 9 de la noche": es(2026, 12, 24, 21),
            "mañana a las 10 de la mañana": es(2026, 12, 24, 10),
            "mañana al mediodía": es(2026, 12, 24, 12),
            "mañana": es(2026, 12, 24, 9),
            "pasado mañana a las 18:00": es(2026, 12, 25, 18),
            "el viernes a las 3pm": es(2026, 12, 25, 15),
            "viernes 15:00": es(2026, 12, 25, 15),
            "el lunes a las 9": es(2026, 12, 28, 9),
            "próximo lunes a las 9:00": es(2026, 12, 28, 9),
            "el lunes que viene a las 9": es(2026, 12, 28, 9),
            "el sabado a las 11h": es(2026, 12, 26, 11),
            "miércoles a las 20:00": es(2026, 12, 23, 20),
            "miércoles a las 10:00": es(2026, 12, 30, 10),
            "el próximo miércoles a las 20:00": es(2026, 12, 30, 20),
            "a las 23:30": es(2026, 12, 23, 23, 30),
            "10:00": es(2026, 12, 24, 10),
            "hoy a las 12 de la noche": es(2026, 12, 24, 0),
            "en 2 horas": AHORA + timedelta(hours=2),
            "en una hora": AHORA + timedelta(hours=1),
            "en 2h": AHORA + timedelta(hours=2),
            "en media hora": AHORA + timedelta(minutes=30),
            "en una hora y media": AHORA + timedelta(minutes=90),
            "en 2 horas y media": AHORA + timedelta(minutes=150),
            "dentro de 1 hora y 15 minutos": AHORA + timedelta(minutes=75),
            "en 3 días": es(2026, 12, 26, 15, 45),
            "en 2 días a las 10:00": es(2026, 12, 25, 10),
            "en una semana a las 8": es(2026, 12, 30, 8),
            "05/01/2027 10:00": es(2027, 1, 5, 10),
            "05/01/2027": es(2027, 1, 5, 9),
            "el 5 de enero a las 9:00": es(2027, 1, 5, 9),
            "5 enero 9:00": es(2027, 1, 5, 9),
            "el 15 a las 10": es(2027, 1, 15, 10),
            "el 23 a las 20:00": es(2026, 12, 23, 20),
            "el 23 a las 10:00": es(2027, 1, 23, 10),
            "viernes 25 a las 10": es(2026, 12, 25, 10),
            "viernes 25 de diciembre a las 10": es(2026, 12, 25, 10),
            "31/12 a las 22:00": es(2026, 12, 31, 22),
        }
        for texto, esperado in casos.items():
            with self.subTest(texto):
                self.assertEqual(parsear_fecha(texto, AHORA), esperado)

    def test_rechaza(self):
        for texto in ("", "ayer", "hace 2 horas", "hoy a las 9:00", "patata", "mañana a las diez", "mañana 10", "lunes 9", "lunes 25 de diciembre", "32",
                      "mañana por la tarde", "esta noche", "a las 25:00", "a las 10:75", "a las 15 pm",
                      "en 0 minutos", "en 2 horas mañana", "en 99999999999999 horas", "01/01/2020"):
            with self.subTest(texto), self.assertRaises(Aviso):
                print(texto, "→", parsear_fecha(texto, AHORA))

    def test_entiende_ingles(self):
        casos = {
            "tomorrow at 10": es(2026, 12, 24, 10),
            "Tomorrow at 3pm": es(2026, 12, 24, 15),
            "tomorrow at 3:30 p.m.": es(2026, 12, 24, 15, 30),
            "tomorrow": es(2026, 12, 24, 9),
            "tomorrow morning at 8": es(2026, 12, 24, 8),
            "tomorrow evening at 8pm": es(2026, 12, 24, 20),
            "tomorrow at 9 in the evening": es(2026, 12, 24, 21),
            "tomorrow at noon": es(2026, 12, 24, 12),
            "tomorrow at half past 9": es(2026, 12, 24, 9, 30),
            "tomorrow at a quarter to 10": es(2026, 12, 24, 9, 45),
            "tomorrow at 9 o'clock": es(2026, 12, 24, 9),
            "tonight at 9": es(2026, 12, 23, 21),
            "today at midnight": es(2026, 12, 24, 0),
            "the day after tomorrow at 18:00": es(2026, 12, 25, 18),
            "friday at 3pm": es(2026, 12, 25, 15),
            "on Fri 3pm": es(2026, 12, 25, 15),
            "next monday at 9:00": es(2026, 12, 28, 9),
            "this saturday at 11": es(2026, 12, 26, 11),
            "at 23:30": es(2026, 12, 23, 23, 30),
            "in 2 hours": AHORA + timedelta(hours=2),
            "in an hour": AHORA + timedelta(hours=1),
            "in half an hour": AHORA + timedelta(minutes=30),
            "in an hour and a half": AHORA + timedelta(minutes=90),
            "in 2 and a half hours": AHORA + timedelta(minutes=150),
            "in 1 hour and 15 minutes": AHORA + timedelta(minutes=75),
            "10 minutes from now": AHORA + timedelta(minutes=10),
            "in 3 days": es(2026, 12, 26, 15, 45),
            "in a week at 8": es(2026, 12, 30, 8),
            "next week at 8": es(2026, 12, 30, 8),
            "january 5 at 9:00": es(2027, 1, 5, 9),
            "January 5th, 2027 at 9am": es(2027, 1, 5, 9),
            "5 Jan 9am": es(2027, 1, 5, 9),
            "the 5th of may at 10": es(2027, 5, 5, 10),
            "the 15th at 10": es(2027, 1, 15, 10),
            "friday, december 25 at 10": es(2026, 12, 25, 10),
            "05/01/2027 10:00": es(2027, 1, 5, 10),
            "2027-01-05 10:00": es(2027, 1, 5, 10),
        }
        for texto, esperado in casos.items():
            with self.subTest(texto):
                self.assertEqual(parsear_fecha(texto, AHORA), esperado)

    def test_mes_primero(self):
        for texto in ("1/5 at 10", "01/05/2027 10:00", "january 5 at 10"):
            with self.subTest(texto):
                self.assertEqual(parsear_fecha(texto, AHORA, mes_primero=True), es(2027, 1, 5, 10))

    def test_rechaza_ingles(self):
        for texto in ("yesterday", "2 hours ago", "today at 9:00", "tomorrow at ten", "monday, december 25",
                      "tonight", "at 25:00", "in 2 hours tomorrow", "potato"):
            with self.subTest(texto), self.assertRaises(Aviso) as e:
                print(texto, "→", parsear_fecha(texto, AHORA))
            self.assertEqual(len(e.exception.args), 2)

    def test_cambio_de_hora(self):
        noche = es(2027, 3, 28, 1, 30)  # a las 2:00 pasan a ser las 3:00
        self.assertEqual(parsear_fecha("en 1 hora", noche).astimezone(ZONA).hour, 3)


class Repetir(unittest.TestCase):
    def test_siguiente(self):
        un_seg = timedelta(seconds=1)
        for fecha, repetir, esperado in (
            (es(2026, 12, 23, 9), "diario", es(2026, 12, 24, 9)),
            (es(2026, 12, 25, 9), "laborables", es(2026, 12, 28, 9)),
            (es(2026, 12, 26, 9), "laborables", es(2026, 12, 28, 9)),
            (es(2026, 12, 23, 9), "semanal", es(2026, 12, 30, 9)),
            (es(2026, 12, 23, 9), "mensual", es(2027, 1, 23, 9)),
            (es(2027, 1, 31, 9), "mensual", es(2027, 3, 31, 9)),
            (es(2027, 3, 27, 9), "diario", es(2027, 3, 28, 9)),  # misma hora tras el cambio
        ):
            with self.subTest(f"{fecha} {repetir}"):
                self.assertEqual(siguiente(fecha, repetir, fecha + un_seg), esperado)

    def test_bot_apagado_varios_dias(self):
        self.assertEqual(siguiente(es(2026, 12, 1, 9), "diario", AHORA), es(2026, 12, 24, 9))

    def test_completar_antes_de_tiempo(self):
        self.assertEqual(siguiente(es(2026, 12, 25, 9), "diario", AHORA), es(2026, 12, 26, 9))

    def test_devuelve_utc(self):
        self.assertEqual(siguiente(AHORA, "diario", AHORA).tzinfo, timezone.utc)


if __name__ == "__main__":
    unittest.main()
