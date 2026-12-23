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
