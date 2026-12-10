import io
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import MagicMock, patch

import psycopg
from fastapi import HTTPException
from starlette.datastructures import Headers, UploadFile

import app.main as repair_api
from app.main import RecepcionVehiculo


def conexion_falsa(cursor):
    conexion = MagicMock()
    conexion.__enter__.return_value = conexion
    conexion.cursor.return_value.__enter__.return_value = cursor
    return conexion


class RecepcionesTests(unittest.TestCase):
    def datos_recepcion(self, **overrides):
        datos = {
            "reparacion_id": 12,
            "kilometros": 120000,
            "estado_llegada": "Buen estado",
            "motor_arranca": True,
            "motor_funciona": True,
        }
        datos.update(overrides)
        return datos

    def test_rechaza_kilometraje_negativo(self):
        with self.assertRaises(ValueError):
            RecepcionVehiculo(**self.datos_recepcion(kilometros=-1))

    def test_rechaza_fotografias_en_el_json_de_recepcion(self):
        with self.assertRaises(ValueError):
            RecepcionVehiculo(
                **self.datos_recepcion(fotografias=["foto.jpg"])
            )

    def test_crea_recepcion_para_orden_existente(self):
        cursor = MagicMock()
        cursor.fetchone.side_effect = [
            {"id": 12},
            {
                "id": 4,
                "reparacion_id": 12,
                "fecha_recepcion": datetime(2026, 1, 1, tzinfo=timezone.utc),
                "kilometros": 120000,
                "estado_llegada": "Buen estado",
                "motor_arranca": True,
                "motor_funciona": True,
                "bateria_marca": None,
                "bateria_voltaje": None,
                "nivel_combustible": None,
                "testigos_encendidos": None,
                "danos_existentes": None,
                "observaciones": None,
            },
        ]
        conexion = conexion_falsa(cursor)

        with patch.object(repair_api.recepcion, "conectar_bd", return_value=conexion):
            resultado = repair_api.crear_recepcion(
                RecepcionVehiculo(**self.datos_recepcion())
            )

        self.assertEqual(resultado["reparacion_id"], 12)
        self.assertIn("INSERT INTO recepciones", cursor.execute.call_args_list[1].args[0])

    def test_rechaza_recepcion_para_orden_inexistente(self):
        cursor = MagicMock()
        cursor.fetchone.return_value = None
        conexion = conexion_falsa(cursor)

        with patch.object(repair_api.recepcion, "conectar_bd", return_value=conexion):
            with self.assertRaises(HTTPException) as error:
                repair_api.crear_recepcion(
                    RecepcionVehiculo(**self.datos_recepcion())
                )

        self.assertEqual(error.exception.status_code, 404)

    def test_convierte_conflicto_de_orden_en_409(self):
        cursor = MagicMock()
        cursor.fetchone.return_value = {"id": 12}
        cursor.execute.side_effect = [
            None,
            psycopg.errors.UniqueViolation("duplicate reception"),
        ]
        conexion = conexion_falsa(cursor)

        with patch.object(repair_api.recepcion, "conectar_bd", return_value=conexion):
            with self.assertRaises(HTTPException) as error:
                repair_api.crear_recepcion(
                    RecepcionVehiculo(**self.datos_recepcion())
                )

        self.assertEqual(error.exception.status_code, 409)

    def test_guarda_fotografia_en_almacenamiento_persistente(self):
        cursor = MagicMock()
        cursor.fetchone.side_effect = [
            {"id": 4},
            {
                "id": 8,
                "zona": "Motor",
                "fecha_foto": datetime(2026, 1, 1, tzinfo=timezone.utc),
            },
        ]
        conexion = conexion_falsa(cursor)
        archivo = UploadFile(
            filename="nombre-no-utilizado.jpg",
            file=io.BytesIO(b"\xff\xd8\xffcontenido de prueba"),
            headers=Headers({"content-type": "image/jpeg"}),
        )

        with tempfile.TemporaryDirectory() as directorio:
            with (
                patch.object(
                    repair_api.recepcion,
                    "conectar_bd",
                    return_value=conexion,
                ),
                patch.object(
                    repair_api.recepcion,
                    "PHOTO_STORAGE_DIR",
                    Path(directorio),
                ),
            ):
                resultado = repair_api.subir_fotografias_recepcion(
                    4,
                    "Motor",
                    [archivo],
                )

            ruta_relativa = cursor.execute.call_args_list[1].args[1][2]
            self.assertTrue((Path(directorio) / ruta_relativa).is_file())

        self.assertEqual(resultado[0]["id"], 8)
        self.assertEqual(resultado[0]["url"], "/api/recepciones/4/fotografias/8")

    def test_rechaza_foto_que_no_coincide_con_el_tipo_declarado(self):
        archivo = UploadFile(
            filename="falsa.jpg",
            file=io.BytesIO(b"no es una imagen"),
            headers=Headers({"content-type": "image/jpeg"}),
        )

        with self.assertRaises(HTTPException) as error:
            repair_api.subir_fotografias_recepcion(
                4,
                "General",
                [archivo],
            )

        self.assertEqual(error.exception.status_code, 415)


if __name__ == "__main__":
    unittest.main()
