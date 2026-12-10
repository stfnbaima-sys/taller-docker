import unittest
from datetime import date, datetime, timezone
from decimal import Decimal
from unittest.mock import MagicMock, patch

import app.main as repair_api


class FacturasTests(unittest.TestCase):
    def lineas(self):
        return [
            repair_api.FacturaLineaEntrada(
                tipo="mano_obra",
                descripcion="Diagnóstico",
                cantidad="1.25",
                precio_unitario="80.00",
                iva_porcentaje="21.00",
            ),
            repair_api.FacturaLineaEntrada(
                tipo="material",
                descripcion="Repuesto",
                cantidad="2",
                precio_unitario="15.00",
                iva_porcentaje="10.00",
            ),
        ]

    def test_calcula_horas_tarifas_y_iva_variable_por_linea(self):
        lineas, subtotal, iva, total = repair_api._calcular_lineas_factura(
            self.lineas()
        )

        self.assertEqual(subtotal, Decimal("130.00"))
        self.assertEqual(iva, Decimal("24.00"))
        self.assertEqual(total, Decimal("154.00"))
        self.assertEqual(lineas[0]["subtotal"], Decimal("100.00"))
        self.assertEqual(lineas[1]["iva"], Decimal("3.00"))

    def test_crea_factura_con_numero_y_totales_calculados_en_servidor(self):
        cursor = MagicMock()
        cursor.fetchone.side_effect = [
            {"id": 8},
            {"ultimo_numero": 3},
            {
                "id": 12,
                "numero": f"F-{date.today().year}-00003",
                "reparacion_id": 8,
                "cliente": "Ana Garcia",
                "dni": "12345678Z",
                "direccion_facturacion": "Calle Mayor 1",
                "emisor_nombre": "Taller",
                "emisor_nif": "",
                "emisor_direccion": "",
                "subtotal": Decimal("130.00"),
                "iva": Decimal("24.00"),
                "total": Decimal("154.00"),
                "fecha_emision": datetime.now(timezone.utc),
                "emitida_por": "ana",
            },
        ]
        conexion = MagicMock()
        conexion.__enter__.return_value = conexion
        conexion.cursor.return_value.__enter__.return_value = cursor
        factura = repair_api.CrearFactura(
            cliente="Ana Garcia",
            dni="12345678Z",
            direccion_facturacion="Calle Mayor 1",
            lineas=[
                {
                    "tipo": "mano_obra",
                    "descripcion": "Diagnóstico",
                    "cantidad": "1.25",
                    "precio_unitario": "80.00",
                    "iva_porcentaje": "21.00",
                },
                {
                    "tipo": "material",
                    "descripcion": "Repuesto",
                    "cantidad": "2",
                    "precio_unitario": "15.00",
                    "iva_porcentaje": "10.00",
                },
            ],
        )

        with patch.object(
            repair_api.database,
            "conectar_bd",
            return_value=conexion,
        ):
            resultado = repair_api.crear_factura(8, factura, "ana")

        self.assertEqual(resultado["numero"], f"F-{date.today().year}-00003")
        self.assertEqual(resultado["total"], Decimal("154.00"))
        lineas_guardadas = [
            call.args[1]
            for call in cursor.execute.call_args_list
            if "INSERT INTO factura_lineas" in call.args[0]
        ]
        self.assertEqual(lineas_guardadas[0][1:], (
            "mano_obra",
            "Diagnóstico",
            Decimal("1.25"),
            Decimal("80.00"),
            Decimal("21.00"),
            Decimal("100.00"),
            Decimal("21.00"),
            Decimal("121.00"),
        ))

    def test_rechaza_iva_fuera_de_rango(self):
        with self.assertRaises(ValueError):
            repair_api.FacturaLineaEntrada(
                tipo="mano_obra",
                descripcion="Trabajo",
                cantidad="1",
                precio_unitario="50",
                iva_porcentaje="101",
            )
