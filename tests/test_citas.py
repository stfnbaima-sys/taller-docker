import unittest
from datetime import date, time, timedelta
from unittest.mock import MagicMock, patch

import app.main as repair_api


class CitasTests(unittest.TestCase):
    def solicitud(self, **overrides):
        datos = {
            "nombre": "Ana Garcia",
            "dni": "12345678Z",
            "telefono": "600000000",
            "matricula": "1234ABC",
            "marca": "Seat",
            "modelo": "Leon",
            "fecha": date.today() + timedelta(days=1),
            "hora": time(10, 30),
            "motivo": "Revisión general",
        }
        datos.update(overrides)
        return repair_api.SolicitudCita(**datos)

    def test_solicitud_de_cita_se_guarda_pendiente(self):
        cursor = MagicMock()
        cursor.fetchone.return_value = {
            "id": 5,
            "nombre": "Ana Garcia",
            "dni": "12345678Z",
            "telefono": "600000000",
            "matricula": "1234ABC",
            "marca": "Seat",
            "modelo": "Leon",
            "fecha": date.today() + timedelta(days=1),
            "hora": time(10, 30),
            "motivo": "Revisión general",
            "estado": "solicitada",
        }
        conexion = MagicMock()
        conexion.__enter__.return_value = conexion
        conexion.cursor.return_value.__enter__.return_value = cursor

        with patch.object(
            repair_api.database,
            "conectar_bd",
            return_value=conexion,
        ):
            resultado = repair_api.solicitar_cita(self.solicitud())

        self.assertEqual(resultado["estado"], "solicitada")
        self.assertIn("INSERT INTO citas", cursor.execute.call_args.args[0])

    def test_rechaza_fecha_de_cita_pasada_o_de_hoy(self):
        with self.assertRaises(ValueError):
            self.solicitud(fecha=date.today())
