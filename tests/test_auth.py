import unittest
from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

import psycopg
from fastapi import HTTPException
from starlette.responses import Response
from starlette.requests import Request

import app.main as repair_api


class AutenticacionEmpleadoTests(unittest.TestCase):
    def request_with_cookie(self, token=None):
        headers = []
        if token is not None:
            headers.append(
                (
                    b"cookie",
                    f"{repair_api.SESSION_COOKIE_NAME}={token}".encode("ascii"),
                )
            )
        return Request({"type": "http", "headers": headers})

    def test_sesion_firmada_es_valida_hasta_su_expiracion(self):
        with patch.multiple(
            repair_api.auth,
            STAFF_USERNAME="empleado",
            STAFF_PASSWORD="password-de-prueba",
            SESSION_SECRET="s" * 64,
        ):
            token = repair_api._crear_sesion_empleado("empleado", ahora=100)

            self.assertTrue(repair_api._sesion_empleado_valida(token, ahora=101))
            self.assertFalse(
                repair_api._sesion_empleado_valida(
                    token,
                    ahora=100 + repair_api.SESSION_LIFETIME_SECONDS,
                )
            )

    def test_sesion_modificada_no_es_valida(self):
        with patch.multiple(
            repair_api.auth,
            STAFF_USERNAME="empleado",
            STAFF_PASSWORD="password-de-prueba",
            SESSION_SECRET="s" * 64,
        ):
            token = repair_api._crear_sesion_empleado("empleado", ahora=100)
            contenido, firma = token.split(".", 1)
            firma_modificada = ("A" if firma[0] != "A" else "B") + firma[1:]
            token_modificado = f"{contenido}.{firma_modificada}"

            self.assertFalse(
                repair_api._sesion_empleado_valida(token_modificado, ahora=101)
            )

    def test_requiere_sesion_para_acceso_empleado(self):
        with patch.multiple(
            repair_api.auth,
            STAFF_USERNAME="empleado",
            STAFF_PASSWORD="password-de-prueba",
            SESSION_SECRET="s" * 64,
        ):
            with self.assertRaises(HTTPException) as error:
                repair_api.exigir_empleado(self.request_with_cookie())

        self.assertEqual(error.exception.status_code, 401)

    def test_acepta_cookie_de_sesion_valida(self):
        with patch.multiple(
            repair_api.auth,
            STAFF_USERNAME="empleado",
            STAFF_PASSWORD="password-de-prueba",
            SESSION_SECRET="s" * 64,
        ):
            token = repair_api._crear_sesion_empleado("empleado")

            repair_api.exigir_empleado(self.request_with_cookie(token))

    def test_sesion_valida_para_usuario_registrado(self):
        with patch.multiple(
            repair_api.auth,
            STAFF_USERNAME="empleado",
            STAFF_PASSWORD="password-de-prueba",
            SESSION_SECRET="s" * 64,
        ):
            token = repair_api._crear_sesion_empleado("nuevo")

            self.assertEqual(
                repair_api.exigir_empleado(self.request_with_cookie(token)),
                "nuevo",
            )

    def test_login_emite_cookie_con_usuario_registrado(self):
        response = Response()
        credenciales = repair_api.CredencialesEmpleado(
            username="nuevo",
            password="contraseña-segura-123",
        )
        with (
            patch.multiple(
                repair_api.auth,
                STAFF_USERNAME="empleado",
                STAFF_PASSWORD="password-de-prueba",
                SESSION_SECRET="s" * 64,
            ),
            patch.object(
                repair_api.auth,
                "_validar_credenciales_empleado",
                return_value=True,
            ),
        ):
            repair_api.iniciar_sesion_empleado(credenciales, response)
            cookie = response.headers["set-cookie"].split(";", 1)[0].split("=", 1)[1]

            self.assertEqual(repair_api._usuario_de_sesion(cookie), "nuevo")

    def test_falla_cerrado_si_no_se_configura_el_secreto(self):
        with patch.multiple(
            repair_api.auth,
            STAFF_USERNAME="empleado",
            STAFF_PASSWORD="password-de-prueba",
            SESSION_SECRET="",
        ):
            with self.assertRaises(HTTPException) as error:
                repair_api.exigir_empleado(self.request_with_cookie())

        self.assertEqual(error.exception.status_code, 503)


class RegistroEmpleadoTests(unittest.TestCase):
    def test_guarda_hash_y_no_contrasena_en_claro(self):
        cursor = MagicMock()
        cursor.fetchone.return_value = {
            "id": 3,
            "nombre": "Ana Garcia",
            "usuario": "ana",
            "fecha_registro": datetime(2026, 1, 1, tzinfo=timezone.utc),
        }
        conexion = MagicMock()
        conexion.__enter__.return_value = conexion
        conexion.cursor.return_value.__enter__.return_value = cursor
        empleado = repair_api.RegistroEmpleado(
            nombre=" Ana Garcia ",
            usuario="ANA",
            password="contraseña-segura-123",
        )

        with (
            patch.object(repair_api.database, "conectar_bd", return_value=conexion),
            patch.object(repair_api.secrets, "token_bytes", return_value=b"s" * 16),
            patch.object(repair_api.auth, "STAFF_USERNAME", "empleado"),
        ):
            resultado = repair_api.registrar_empleado(empleado, "admin")

        parametros = cursor.execute.call_args.args[1]
        self.assertEqual(resultado["usuario"], "ana")
        self.assertEqual(parametros[0:2], ("Ana Garcia", "ana"))
        self.assertEqual(parametros[2], repair_api._hash_password(
            "contraseña-segura-123",
            b"s" * 16,
        ).hex())
        self.assertEqual(parametros[3], (b"s" * 16).hex())
        self.assertNotIn("contraseña-segura-123", parametros)

    def test_login_con_cuenta_registrada(self):
        salt = b"s" * 16
        password = "contraseña-segura-123"
        cursor = MagicMock()
        cursor.fetchone.return_value = {
            "password_hash": repair_api._hash_password(password, salt).hex(),
            "password_salt": salt.hex(),
            "password_iterations": repair_api.PASSWORD_HASH_ITERATIONS,
        }
        conexion = MagicMock()
        conexion.__enter__.return_value = conexion
        conexion.cursor.return_value.__enter__.return_value = cursor

        with (
            patch.object(repair_api.database, "conectar_bd", return_value=conexion),
            patch.object(repair_api.auth, "STAFF_USERNAME", "empleado"),
            patch.object(repair_api.auth, "STAFF_PASSWORD", "otra-clave"),
        ):
            self.assertTrue(
                repair_api._validar_credenciales_empleado(
                    repair_api.CredencialesEmpleado(
                        username="ANA",
                        password=password,
                    )
                )
            )
            self.assertFalse(
                repair_api._validar_credenciales_empleado(
                    repair_api.CredencialesEmpleado(
                        username="ana",
                        password="clave-incorrecta",
                    )
                )
            )

    def test_usuario_duplicado_devuelve_conflicto(self):
        cursor = MagicMock()
        cursor.execute.side_effect = psycopg.errors.UniqueViolation("usuario duplicado")
        conexion = MagicMock()
        conexion.__enter__.return_value = conexion
        conexion.cursor.return_value.__enter__.return_value = cursor
        empleado = repair_api.RegistroEmpleado(
            nombre="Ana",
            usuario="ana",
            password="contraseña-segura-123",
        )

        with (
            patch.object(repair_api.database, "conectar_bd", return_value=conexion),
            patch.object(repair_api.secrets, "token_bytes", return_value=b"s" * 16),
            patch.object(repair_api.auth, "STAFF_USERNAME", "empleado"),
        ):
            with self.assertRaises(HTTPException) as error:
                repair_api.registrar_empleado(empleado, "admin")

        self.assertEqual(error.exception.status_code, 409)

    def test_rechaza_contrasena_corta(self):
        with self.assertRaises(ValueError):
            repair_api.RegistroEmpleado(
                nombre="Ana",
                usuario="ana",
                password="corta",
            )


if __name__ == "__main__":
    unittest.main()
