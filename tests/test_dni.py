import unittest
import hashlib
from unittest.mock import MagicMock, patch

import app.main as repair_api
from app.main import ConsultaReparacionCliente, NuevaReparacion


class ValidacionDniTests(unittest.TestCase):
    def datos_reparacion(self, dni):
        return {
            "matricula": "1234ABC",
            "marca": "Seat",
            "modelo": "Leon",
            "anio": 2018,
            "cliente": "Cliente de prueba",
            "dni": dni,
            "telefono": "600000000",
            "averia": "Revisión",
        }

    def test_acepta_dni_correcto(self):
        reparacion = NuevaReparacion(**self.datos_reparacion("12345678Z"))

        self.assertEqual(reparacion.dni, "12345678Z")

    def test_acepta_nie_espanol_correcto(self):
        reparacion = NuevaReparacion(**self.datos_reparacion("Y1234567X"))

        self.assertEqual(reparacion.dni, "Y1234567X")

    def test_acepta_nie_con_cualquier_letra_final(self):
        reparacion = NuevaReparacion(**self.datos_reparacion("Y1234567N"))

        self.assertEqual(reparacion.dni, "Y1234567N")

    def test_acepta_dni_con_cualquier_letra_final(self):
        reparacion = NuevaReparacion(**self.datos_reparacion("12345678N"))

        self.assertEqual(reparacion.dni, "12345678N")

    def test_acepta_nie_con_cualquier_letra_al_inicio_y_final(self):
        reparacion = NuevaReparacion(**self.datos_reparacion("ñ1234567ñ"))

        self.assertEqual(reparacion.dni, "Ñ1234567Ñ")

    def test_normaliza_letras_minusculas_y_espacios(self):
        reparacion = NuevaReparacion(**self.datos_reparacion(" 12345678z "))

        self.assertEqual(reparacion.dni, "12345678Z")

    def test_normaliza_nie_en_minusculas_y_con_espacios(self):
        reparacion = NuevaReparacion(**self.datos_reparacion(" y1234567n "))

        self.assertEqual(reparacion.dni, "Y1234567N")

    def test_acepta_nie_normalizado_con_ñ(self):
        reparacion = NuevaReparacion(**self.datos_reparacion("ñ1234567a"))

        self.assertEqual(reparacion.dni, "Ñ1234567A")

    def test_rechaza_formato_incorrecto(self):
        with self.assertRaises(ValueError):
            NuevaReparacion(**self.datos_reparacion("1234Z"))

    def test_rechaza_nie_con_ocho_cifras(self):
        with self.assertRaises(ValueError):
            NuevaReparacion(**self.datos_reparacion("Y12345678N"))

    def test_consulta_requiere_codigo_y_filtra_unicamente_por_vehiculo(self):
        cursor = MagicMock()
        cursor.fetchall.return_value = [
            {
                "id": 4,
                "matricula": "1234ABC",
                "marca": "Seat",
                "modelo": "Leon",
                "anio": 2018,
                "fecha_entrada": "2026-01-05",
                "fecha_salida": None,
                "estado": "Pendiente",
                "historial": [],
                "presupuesto_disponible": False,
                "presupuesto_estado": None,
            }
        ]
        conexion = MagicMock()
        conexion.__enter__.return_value = conexion
        conexion.cursor.return_value.__enter__.return_value = cursor

        codigo = "A" * 32
        with patch.object(repair_api.database, "conectar_bd", return_value=conexion):
            reparaciones = repair_api.consultar_reparaciones(
                ConsultaReparacionCliente(
                    dni="12345678Z",
                    codigo_acceso=codigo,
                )
            )

        consulta, parametros = cursor.execute.call_args.args
        self.assertIn("WHERE r.dni = %s AND r.codigo_acceso_hash = %s", consulta)
        self.assertIn("h.visible_cliente = TRUE", consulta)
        self.assertEqual(
            parametros,
            ("12345678Z", hashlib.sha256(codigo.encode("ascii")).hexdigest()),
        )
        self.assertEqual(len(reparaciones), 1)
        self.assertNotIn("telefono", reparaciones[0])
        self.assertNotIn("cliente", reparaciones[0])

    def test_crear_reparacion_guarda_hash_y_devuelve_codigo_una_vez(self):
        cursor = MagicMock()
        cursor.fetchone.side_effect = [
            {
                "id": 4,
                "matricula": "1234ABC",
                "marca": "Seat",
                "modelo": "Leon",
                "anio": 2018,
                "cliente": "Cliente",
                "telefono": "600000000",
                "averia": "Revisión",
                "fecha_entrada": "2026-01-05",
                "fecha_salida": None,
                "coste": None,
                "estado": "Pendiente",
            },
            {"estado": "Pendiente"},
        ]
        conexion = MagicMock()
        conexion.__enter__.return_value = conexion
        conexion.cursor.return_value.__enter__.return_value = cursor
        codigo = "B" * 32
        reparacion = NuevaReparacion(
            **self.datos_reparacion("12345678Z")
        )

        with (
            patch.object(repair_api.database, "conectar_bd", return_value=conexion),
            patch.object(repair_api.secrets, "token_urlsafe", return_value=codigo),
        ):
            resultado = repair_api.crear_reparacion(reparacion, "ana")

        parametros = cursor.execute.call_args_list[0].args[1]
        self.assertEqual(resultado["codigo_acceso_cliente"], codigo)
        self.assertEqual(
            parametros[-1],
            hashlib.sha256(codigo.encode("ascii")).hexdigest(),
        )


if __name__ == "__main__":
    unittest.main()
