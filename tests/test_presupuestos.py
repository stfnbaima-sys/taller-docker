import hashlib
import unittest
from datetime import datetime, timezone
from decimal import Decimal
from unittest.mock import MagicMock, patch

from fastapi import HTTPException

import app.main as repair_api


class PresupuestosTests(unittest.TestCase):
    def test_calcula_subtotal_iva_y_total_redondeando_a_centimos(self):
        lineas = [
            repair_api.LineaPresupuestoEntrada(
                descripcion="Diagnóstico",
                coste="100.00",
            ),
            repair_api.LineaPresupuestoEntrada(
                descripcion="Repuesto",
                coste="25.50",
            ),
        ]

        subtotal, iva, total = repair_api._calcular_importes_presupuesto(lineas)

        self.assertEqual(subtotal, Decimal("125.50"))
        self.assertEqual(iva, Decimal("26.36"))
        self.assertEqual(total, Decimal("151.86"))

    def test_rechaza_estado_de_decision_en_cambio_manual(self):
        with self.assertRaises(ValueError):
            repair_api.CambioEstado(estado="Presupuesto aceptado")

    def test_observacion_se_mantiene_privada_por_defecto(self):
        cambio = repair_api.CambioEstado(
            estado="En diagnóstico",
            observacion="Revisión inicial.",
        )

        self.assertFalse(cambio.compartir_con_cliente)
        self.assertEqual(cambio.observacion, "Revisión inicial.")

    def test_actualiza_estado_y_registra_visibilidad_de_observacion(self):
        cursor = MagicMock()
        cursor.fetchone.side_effect = [
            {"id": 8},
            {
                "estado": "En diagnóstico",
                "fecha": datetime(2026, 12, 6, tzinfo=timezone.utc),
                "observacion": "Revisión inicial.",
                "visible_cliente": True,
                "empleado_usuario": "ana",
            },
        ]
        conexion = MagicMock()
        conexion.__enter__.return_value = conexion
        conexion.cursor.return_value.__enter__.return_value = cursor
        cambio = repair_api.CambioEstado(
            estado="En diagnóstico",
            observacion="Revisión inicial.",
            compartir_con_cliente=True,
        )

        with patch.object(repair_api.recepcion, "conectar_bd", return_value=conexion):
            resultado = repair_api.actualizar_estado_reparacion(8, cambio, "ana")

        self.assertTrue(resultado["visible_cliente"])
        self.assertEqual(
            cursor.execute.call_args_list[1].args[1],
            (8, "En diagnóstico", "Revisión inicial.", True, "ana"),
        )

    def test_detalle_empleado_incluye_lineas_y_firma_disponible(self):
        cursor = MagicMock()
        cursor.fetchone.return_value = {
            "id": 8,
            "matricula": "1234ABC",
            "marca": "Seat",
            "modelo": "Leon",
            "anio": 2018,
            "estado": "Presupuesto aceptado",
        }
        cursor.fetchall.side_effect = [
            [
                {
                    "estado": "Presupuesto aceptado",
                    "fecha": datetime(2026, 12, 6, tzinfo=timezone.utc),
                    "observacion": "Aceptado.",
                    "visible_cliente": True,
                    "empleado_usuario": None,
                }
            ],
            [
                {
                    "id": 12,
                    "version": 1,
                    "estado": "aceptado",
                    "subtotal": Decimal("100.00"),
                    "iva": Decimal("21.00"),
                    "total": Decimal("121.00"),
                    "fecha_envio": datetime(2026, 12, 5, tzinfo=timezone.utc),
                    "fecha_decision": datetime(2026, 12, 6, tzinfo=timezone.utc),
                    "firma_disponible": True,
                }
            ],
            [
                {
                    "presupuesto_id": 12,
                    "descripcion": "Diagnóstico",
                    "coste": Decimal("100.00"),
                }
            ],
        ]
        conexion = MagicMock()
        conexion.__enter__.return_value = conexion
        conexion.cursor.return_value.__enter__.return_value = cursor

        with patch.object(repair_api.recepcion, "conectar_bd", return_value=conexion):
            resultado = repair_api.obtener_seguimiento_reparacion(8)

        validado = repair_api.SeguimientoReparacionEmpleado.model_validate(resultado)
        self.assertEqual(validado.presupuestos[0].lineas[0].descripcion, "Diagnóstico")
        self.assertTrue(validado.presupuestos[0].firma_disponible)

    def test_crea_presupuesto_con_codigo_y_total_calculado(self):
        cursor = MagicMock()
        cursor.fetchone.side_effect = [
            {"id": 8, "matricula": "1234ABC", "marca": "Seat", "modelo": "Leon"},
            None,
            {"version": 1},
            {
                "id": 12,
                "reparacion_id": 8,
                "version": 1,
                "estado": "enviado",
                "subtotal": Decimal("125.50"),
                "iva": Decimal("26.36"),
                "total": Decimal("151.86"),
                "fecha_envio": "2026-12-06T12:00:00+00:00",
                "fecha_decision": None,
            },
            {
                "estado": "Presupuesto enviado",
                "fecha": "2026-12-06T12:00:00+00:00",
                "observacion": "Presupuesto 1 enviado al cliente.",
                "visible_cliente": True,
                "empleado_usuario": "ana",
            },
        ]
        conexion = MagicMock()
        conexion.__enter__.return_value = conexion
        conexion.cursor.return_value.__enter__.return_value = cursor
        datos = repair_api.CrearPresupuesto(
            lineas=[
                {"descripcion": "Diagnóstico", "coste": "100.00"},
                {"descripcion": "Repuesto", "coste": "25.50"},
            ]
        )
        codigo = "A" * 32

        with (
            patch.object(repair_api.recepcion, "conectar_bd", return_value=conexion),
            patch.object(repair_api.secrets, "token_urlsafe", return_value=codigo),
        ):
            resultado = repair_api.crear_presupuesto(8, datos, "ana")

        validado = repair_api.PresupuestoCreado.model_validate(resultado)
        self.assertEqual(validado.codigo_acceso, codigo)
        self.assertEqual(validado.total, Decimal("151.86"))
        quote_insert = cursor.execute.call_args_list[3].args[1]
        self.assertEqual(quote_insert[1:6], (1, Decimal("125.50"), Decimal("26.36"), Decimal("151.86"), hashlib.sha256(codigo.encode("ascii")).hexdigest()))

    def test_no_crea_otro_presupuesto_si_hay_uno_pendiente(self):
        cursor = MagicMock()
        cursor.fetchone.side_effect = [
            {"id": 8, "matricula": "1234ABC", "marca": "Seat", "modelo": "Leon"},
            {"id": 12},
        ]
        conexion = MagicMock()
        conexion.__enter__.return_value = conexion
        conexion.cursor.return_value.__enter__.return_value = cursor
        datos = repair_api.CrearPresupuesto(
            lineas=[{"descripcion": "Reparación", "coste": "10.00"}]
        )

        with (
            patch.object(repair_api.recepcion, "conectar_bd", return_value=conexion),
            patch.object(repair_api.secrets, "token_urlsafe", return_value="A" * 32),
        ):
            with self.assertRaises(HTTPException) as error:
                repair_api.crear_presupuesto(8, datos, "ana")

        self.assertEqual(error.exception.status_code, 409)

    def test_rechaza_firma_que_no_es_png(self):
        with self.assertRaises(HTTPException) as error:
            repair_api._decodificar_firma_png("data:image/png;base64,SGVsbG8=")

        self.assertEqual(error.exception.status_code, 422)


if __name__ == "__main__":
    unittest.main()
