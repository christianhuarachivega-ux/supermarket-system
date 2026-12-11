"""
Pruebas automáticas del SuperMarket System: una por caso de uso y por cada diagrama UML.
Usan una base de datos TEMPORAL (no tocan supermarket.db).

Ejecutar desde la carpeta del sistema:   python -m unittest -v pruebas.test_sistema
"""
import ast
import pathlib
import os
import sys
import tempfile
import unittest
from decimal import Decimal

CARPETA = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, CARPETA)
_tmp = tempfile.mkdtemp()
os.environ["SUPERMARKET_DB"] = os.path.join(_tmp, "pruebas.db")

import datos_iniciales                                                          # noqa: E402
from capa_persistencia import SessionLocal, engine                              # noqa: E402
from capa_negocio import (CLASES, gestion_ventas, gestion_compras, gestion_empleados,  # noqa: E402
                          gestion_inventario, Producto, Inventario, Venta, DetalleVenta, Pago)
from capa_negocio.comun import ErrorNegocio                                     # noqa: E402

CARLOS, MARIANA, FERNANDO = 1, 2, 3            # Cajero, Administrador, Dueño (datos iniciales)
CUENTAS = {CARLOS: ("carlos", "carlos123"), MARIANA: ("mariana", "mariana123"), FERNANDO: ("fernando", "fernando123")}
ARROZ, QUESO = 1, 8


def reiniciar_bd():
    engine.dispose()
    if os.path.exists(os.environ["SUPERMARKET_DB"]):
        os.remove(os.environ["SUPERMARKET_DB"])
    datos_iniciales.poblar_sistema()


def stock(id_producto):
    return gestion_inventario.consultarStock(id_producto)


class Base(unittest.TestCase):
    def setUp(self):
        reiniciar_bd()


# =========================================================================== Diagrama de Clases
class TestDiagramaDeClases(Base):
    ESPERADO = {  # clase: (atributos, métodos) — exactamente los del diagrama de clases
        "Categoria": ({"idCategoria", "nombre", "descripcion"}, {"actualizarDescripcion"}),
        "Producto": ({"idProducto", "codigoBarras", "nombre", "precioVenta", "descripcion", "estado"},
                     {"actualizarPrecio", "consultarStock"}),
        "Inventario": ({"idInventario", "cantidadActual", "stockMinimo", "ubicacion"},
                       {"aumentarStock", "reducirStock", "verificarStock"}),
        "Proveedor": ({"idProveedor", "nombre", "telefono", "correo", "direccion"}, {"actualizarDatos"}),
        "Empleado": ({"idEmpleado", "nombre", "cargo", "telefono", "estado", "usuario", "contrasena"},
                     {"consultarVentas", "consultarCompras"}),
        "Cliente": ({"idCliente", "nombre", "telefono", "correo"}, {"actualizarDatos"}),
        "OrdenCompra": ({"idOrdenCompra", "fechaSolicitud", "estado", "totalEstimado"},
                        {"agregarDetalle", "calcularTotal", "enviarAprobacion", "aprobar", "rechazar"}),
        "DetalleOrdenCompra": ({"idDetalleOrden", "cantidadSolicitada", "costoEstimado", "subtotal"}, {"calcularSubtotal"}),
        "Compra": ({"idCompra", "fechaHora", "nroDocumento", "total", "estado"},
                   {"agregarDetalle", "calcularTotal", "confirmarCompra", "cancelarCompra"}),
        "DetalleCompra": ({"idDetalleCompra", "cantidad", "costoUnitario", "subtotal"}, {"calcularSubtotal"}),
        "Venta": ({"idVenta", "fechaHora", "total", "estado"},
                  {"agregarDetalle", "calcularTotal", "confirmarVenta", "cancelarVenta"}),
        "DetalleVenta": ({"idDetalleVenta", "cantidad", "precioUnitario", "subtotal"}, {"calcularSubtotal"}),
        "Pago": ({"idPago", "monto", "metodoPago", "fechaHora", "estado"}, {"procesarPago", "validarPago"}),
    }

    def test_13_clases_con_sus_atributos_y_metodos(self):
        self.assertEqual({c.__name__ for c in CLASES}, set(self.ESPERADO))
        for c in CLASES:
            atributos, metodos = self.ESPERADO[c.__name__]
            columnas = {col.name for col in c.__table__.columns if not col.foreign_keys}   # las FK implementan asociaciones
            self.assertEqual(columnas, atributos, c.__name__)
            propios = {n for n, v in vars(c).items() if callable(v) and not n.startswith("_") and n[0].islower()}
            self.assertEqual(propios, metodos, c.__name__)

    def test_dinero_es_decimal(self):
        with SessionLocal() as s:
            self.assertIsInstance(s.get(Producto, ARROZ).precioVenta, Decimal)


# =========================================================================== Diagrama de Objetos
class TestDiagramaDeObjetos(Base):
    def test_venta_1001(self):
        v = gestion_ventas.consultarVenta(1001)
        self.assertEqual((v["idVenta"], v["fechaHora"].strftime("%d/%m/%Y %H:%M"), v["total"], v["estado"]),
                         (1001, "19/10/2026 11:00", 25.00, "Confirmada"))
        d = v["detalles"][0]
        self.assertEqual((d["idDetalleVenta"], d["cantidad"], d["precioUnitario"], d["subtotal"]), (501, 2, 12.50, 25.00))
        p = v["pago"]
        self.assertEqual((p["idPago"], p["monto"], p["metodoPago"], p["estado"]), (601, 25.00, "Efectivo", "Validado"))


# =========================================================================== Casos de uso y actores
class TestCasosDeUsoYActores(Base):
    def setUp(self):
        super().setUp()
        from app import app
        app.config["TESTING"] = True
        self.web = app.test_client()

    def entrar(self, id_empleado):
        usuario, contrasena = CUENTAS[id_empleado]
        self.web.get("/salir")
        self.web.post("/entrar", data={"usuario": usuario, "contrasena": contrasena})

    def test_empleado_solo_tiene_2_casos_de_uso(self):
        self.entrar(CARLOS)
        for url in ("/ventas", "/inventario"):
            self.assertEqual(self.web.get(url).status_code, 200, url)
        for url in ("/compras", "/aprobaciones", "/empleados"):
            self.assertEqual(self.web.get(url).status_code, 403, url)

    def test_dueno_administrador_tiene_sus_4_casos_de_uso(self):
        for quien in (MARIANA, FERNANDO):
            self.entrar(quien)
            for url in ("/inventario", "/compras", "/aprobaciones", "/empleados"):
                self.assertEqual(self.web.get(url).status_code, 200, url)
            self.assertEqual(self.web.get("/ventas").status_code, 403)          # Registrar ventas no está unido a este actor
            r = self.web.post("/api/ventas", json={"items": [{"idProducto": ARROZ, "cantidad": 1}], "montoPago": 99})
            self.assertEqual(r.status_code, 403)
        with self.assertRaises(ErrorNegocio):                                    # también lo impide la capa de negocio
            gestion_ventas.registrarVenta(FERNANDO, None, [{"idProducto": ARROZ, "cantidad": 1}], "Efectivo", 99)

    def test_sin_entrar_no_se_usa_el_sistema(self):
        self.assertEqual(self.web.get("/ventas").status_code, 302)

    def test_registrar_venta_desde_la_pantalla(self):
        self.entrar(CARLOS)
        r = self.web.post("/api/ventas", json={"idCliente": 1, "metodoPago": "QR", "montoPago": 30,
                                               "items": [{"idProducto": ARROZ, "cantidad": 2}]})
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.get_json()["idVenta"], 1002)


# =========================================================================== Registrar ventas «include» Registrar pago
class TestRegistrarVentas(Base):
    def test_venta_completa_con_pago(self):
        antes = stock(ARROZ)
        v = gestion_ventas.registrarVenta(CARLOS, None, [{"idProducto": ARROZ, "cantidad": 3}], "Efectivo", 50)
        self.assertEqual((v["estado"], v["total"], v["pago"]["estado"], v["pago"]["cambio"]), ("Confirmada", 37.50, "Validado", 12.50))
        self.assertEqual(stock(ARROZ), antes - 3)

    def test_stock_insuficiente_no_registra_nada(self):
        antes = stock(QUESO)
        with self.assertRaises(ErrorNegocio):
            gestion_ventas.registrarVenta(CARLOS, None, [{"idProducto": QUESO, "cantidad": 999}], "Efectivo", 99999)
        self.assertEqual(stock(QUESO), antes)

    def test_pago_rechazado_no_registra_nada(self):
        antes = stock(ARROZ)
        with self.assertRaises(ErrorNegocio):
            gestion_ventas.registrarVenta(CARLOS, None, [{"idProducto": ARROZ, "cantidad": 1}], "Efectivo", 5)
        self.assertEqual(stock(ARROZ), antes)
        with SessionLocal() as s:
            self.assertEqual(s.query(Venta).count(), 1)          # solo la 1001

    def test_orden_de_mensajes_del_diagrama_de_secuencia(self):
        llamadas = []
        espiar = [(Producto, "consultarStock"), (Venta, "agregarDetalle"), (DetalleVenta, "calcularSubtotal"),
                  (Inventario, "reducirStock"), (Venta, "calcularTotal"), (Pago, "procesarPago"),
                  (Pago, "validarPago"), (Venta, "confirmarVenta")]
        originales = {}
        for clase, nombre in espiar:
            original = getattr(clase, nombre)
            originales[(clase, nombre)] = original
            def espia(self_, *a, _o=original, _n=nombre, **k):
                llamadas.append(_n)
                return _o(self_, *a, **k)
            setattr(clase, nombre, espia)
        try:
            gestion_ventas.registrarVenta(CARLOS, None, [{"idProducto": ARROZ, "cantidad": 1}], "Efectivo", 20)
        finally:
            for (clase, nombre), original in originales.items():
                setattr(clase, nombre, original)
        self.assertEqual(llamadas, ["consultarStock", "agregarDetalle", "calcularSubtotal", "reducirStock",
                                    "calcularTotal", "procesarPago", "validarPago", "confirmarVenta"])

    def test_anular_venta_solo_dueno_y_devuelve_stock(self):
        v = gestion_ventas.registrarVenta(CARLOS, None, [{"idProducto": ARROZ, "cantidad": 2}], "Efectivo", 25)
        antes = stock(ARROZ)
        with self.assertRaises(ErrorNegocio):
            gestion_ventas.anularVenta(v["idVenta"], CARLOS)
        self.assertEqual(gestion_ventas.anularVenta(v["idVenta"], FERNANDO)["estado"], "Cancelada")
        self.assertEqual(stock(ARROZ), antes + 2)
        with self.assertRaises(ErrorNegocio):                   # Cancelada no se vuelve a anular
            gestion_ventas.anularVenta(v["idVenta"], FERNANDO)


# =========================================================================== Consultar y actualizar inventario
class TestInventario(Base):
    def test_actualizar_precio_y_stock(self):
        self.assertEqual(gestion_compras.actualizarPrecio(ARROZ, "13.00")["precioVenta"], 13.00)
        antes = stock(ARROZ)
        gestion_compras.ajustarStock(ARROZ, 5, "aumentar")
        gestion_compras.ajustarStock(ARROZ, 2, "reducir")
        self.assertEqual(stock(ARROZ), antes + 3)
        with self.assertRaises(ErrorNegocio):
            gestion_compras.ajustarStock(ARROZ, 99999, "reducir")
        with self.assertRaises(ErrorNegocio):
            gestion_compras.actualizarPrecio(ARROZ, 0)

    def test_verificar_stock(self):
        nombres = {p["nombre"] for p in gestion_compras.consultarInventario(solo_bajo_minimo=True)}
        self.assertEqual(nombres, {"Coca-Cola Original 2L Retornable", "Papas Fritas Lay's Clásicas 85g"})

    def test_estado_del_producto_activar_desactivar(self):
        """Atributo Producto.estado: un producto inactivo no se vende ni se pide, y se puede reactivar."""
        self.assertFalse(gestion_compras.cambiarEstadoProducto(ARROZ, False)["estado"])
        self.assertNotIn(ARROZ, [x["idProducto"] for x in gestion_ventas.catalogoProductos()])
        self.assertIsNone(gestion_ventas.productoPorCodigo("77710001"))
        self.assertIn(ARROZ, [x["idProducto"] for x in gestion_compras.consultarInventario(incluir_inactivos=True)])
        with self.assertRaises(ErrorNegocio):
            gestion_ventas.registrarVenta(CARLOS, None, [{"idProducto": ARROZ, "cantidad": 1}], "Efectivo", 100)
        with self.assertRaises(ErrorNegocio):
            gestion_compras.crearOrdenCompra(1, MARIANA, [{"idProducto": ARROZ, "cantidad": 1, "costo": 1}])
        self.assertTrue(gestion_compras.cambiarEstadoProducto(ARROZ, True)["estado"])
        self.assertIn(ARROZ, [x["idProducto"] for x in gestion_ventas.catalogoProductos()])


# =========================================================================== Gestionar compras + Aprobar órdenes (Actividades y Estados)
class TestComprasYAprobacion(Base):
    def test_flujo_del_diagrama_de_actividades(self):
        o = gestion_compras.crearOrdenCompra(1, MARIANA, [{"idProducto": QUESO, "cantidad": 10, "costo": "20"}])
        self.assertEqual((o["estado"], o["totalEstimado"]), ("Pendiente", 200.0))
        self.assertEqual(gestion_compras.aprobarOrdenCompra(o["idOrdenCompra"], FERNANDO)["estado"], "Aprobada")
        antes = stock(QUESO)
        c = gestion_compras.registrarRecepcionCompra(o["idOrdenCompra"], "FAC-001", MARIANA)
        self.assertEqual(c["estado"], "Confirmada")
        self.assertEqual(stock(QUESO), antes + 10)
        orden = [x for x in gestion_compras.listarOrdenesCompra() if x["idOrdenCompra"] == o["idOrdenCompra"]][0]
        self.assertEqual(orden["estado"], "Completada")

    def test_empleado_no_gestiona_ni_aprueba_compras(self):
        with self.assertRaises(ErrorNegocio):
            gestion_compras.crearOrdenCompra(1, CARLOS, [{"idProducto": QUESO, "cantidad": 1, "costo": 1}])
        with self.assertRaises(ErrorNegocio):
            gestion_compras.aprobarOrdenCompra(4, CARLOS)

    def test_transiciones_no_permitidas(self):
        with self.assertRaises(ErrorNegocio):
            gestion_compras.rechazarOrdenCompra(3, FERNANDO)          # 3 ya está Aprobada
        with self.assertRaises(ErrorNegocio):
            gestion_compras.registrarRecepcionCompra(4, "F", FERNANDO)  # 4 está Pendiente
        self.assertEqual(gestion_compras.rechazarOrdenCompra(4, FERNANDO)["estado"], "Rechazada")
        with self.assertRaises(ErrorNegocio):
            gestion_compras.aprobarOrdenCompra(4, FERNANDO)           # Rechazada no se aprueba

    def test_anular_compra_retira_stock(self):
        antes = stock(10)                                             # Coca-Cola, orden 3 aprobada
        c = gestion_compras.registrarRecepcionCompra(3, "FAC-EMBOL", FERNANDO)
        self.assertEqual(stock(10), antes + 24)
        self.assertEqual(gestion_compras.anularCompra(c["idCompra"], FERNANDO)["estado"], "Cancelada")
        self.assertEqual(stock(10), antes)

    def test_no_se_anula_compra_ya_vendida(self):
        c = gestion_compras.registrarRecepcionCompra(3, "FAC-EMBOL", FERNANDO)     # +24 Coca-Cola
        gestion_ventas.registrarVenta(CARLOS, None, [{"idProducto": 10, "cantidad": 30}], "Efectivo", 500)
        antes = stock(10)
        with self.assertRaisesRegex(ErrorNegocio, "ya se vendieron"):
            gestion_compras.anularCompra(c["idCompra"], FERNANDO)
        self.assertEqual(stock(10), antes)                                      # no tocó el inventario
        estado = [x for x in gestion_compras.listarCompras() if x["idCompra"] == c["idCompra"]][0]["estado"]
        self.assertEqual(estado, "Confirmada")


# =========================================================================== Gestionar empleados
class TestEmpleados(Base):
    def test_consultar_ventas_y_compras(self):
        self.assertEqual([v["idVenta"] for v in gestion_empleados.consultarVentas(CARLOS)], [1001])
        self.assertEqual(len(gestion_empleados.consultarCompras(MARIANA)), 4)
        self.assertEqual(len(gestion_empleados.consultarCompras(FERNANDO)), 3)

    def test_registrar_y_actualizar(self):
        e = gestion_empleados.registrarEmpleado("Lucía Vargas", "Cajero", "70000000", "lucia", "lucia123")
        self.assertEqual((e["actor"], e["usuario"]), ("Empleado", "lucia"))
        e = gestion_empleados.actualizarEmpleado(e["idEmpleado"], "Lucía Vargas", "Administrador", "70000000", True)
        self.assertEqual(e["actor"], "Dueño/Administrador")
        with self.assertRaises(ErrorNegocio):
            gestion_empleados.registrarEmpleado("X", "Gerente", "", "equis", "equis123")


# =========================================================================== Diagramas de Componentes y Paquetes
class TestComponentesYPaquetes(unittest.TestCase):
    def importa(self, ruta):
        arbol = ast.parse(pathlib.Path(CARPETA, ruta).read_text(encoding="utf-8"))
        mods = set()
        for n in ast.walk(arbol):
            if isinstance(n, ast.ImportFrom) and n.module and "gestion_" in n.module:
                mods.add(n.module.split(".")[1])
        return mods

    def test_interfaz_de_usuario_solo_usa_compras_ventas_y_empleados(self):
        self.assertEqual(self.importa("capa_presentacion/interfaz_usuario.py"),
                         {"gestion_compras", "gestion_ventas", "gestion_empleados"})

    def test_conexiones_entre_componentes(self):
        esperado = {
            "gestion_compras": {"gestion_compras", "gestion_empleados", "gestion_proveedores", "gestion_inventario"},
            "gestion_ventas": {"gestion_ventas", "gestion_empleados", "gestion_clientes", "gestion_inventario"},
            "gestion_inventario": {"gestion_inventario"}, "gestion_empleados": {"gestion_empleados"},
            "gestion_clientes": {"gestion_clientes"}, "gestion_proveedores": {"gestion_proveedores"},
        }
        for modulo, deps in esperado.items():
            usados = self.importa(f"capa_negocio/{modulo}/servicio.py") | self.importa(f"capa_negocio/{modulo}/modelos.py")
            self.assertEqual(usados, deps, modulo)

    def test_paquetes_y_clases(self):
        paquetes = {"gestion_compras": {"OrdenCompra", "DetalleOrdenCompra", "Compra", "DetalleCompra"},
                    "gestion_ventas": {"Venta", "DetalleVenta", "Pago"},
                    "gestion_inventario": {"Categoria", "Producto", "Inventario"},
                    "gestion_empleados": {"Empleado"}, "gestion_clientes": {"Cliente"}, "gestion_proveedores": {"Proveedor"}}
        for paquete, clases in paquetes.items():
            arbol = ast.parse(pathlib.Path(CARPETA, f"capa_negocio/{paquete}/modelos.py").read_text(encoding="utf-8"))
            self.assertEqual({n.name for n in arbol.body if isinstance(n, ast.ClassDef)}, clases, paquete)


if __name__ == "__main__":
    unittest.main(verbosity=2)


# =========================================================================== Inicio de sesión (atributos usuario y contrasena de Empleado)
class TestInicioDeSesion(Base):
    def setUp(self):
        super().setUp()
        from app import app
        app.config["TESTING"] = True
        self.web = app.test_client()

    def test_entra_con_usuario_y_contrasena_correctos(self):
        r = self.web.post("/entrar", data={"usuario": "Carlos", "contrasena": "carlos123"})
        self.assertEqual((r.status_code, r.headers["Location"]), (302, "/ventas"))
        self.assertEqual(self.web.get("/ventas").status_code, 200)

    def test_contrasena_incorrecta_no_entra(self):
        r = self.web.post("/entrar", data={"usuario": "fernando", "contrasena": "equivocada"})
        self.assertEqual(r.status_code, 200)
        self.assertIn("Usuario o contraseña incorrectos", r.get_data(as_text=True))
        self.assertEqual(self.web.get("/inventario").status_code, 302)

    def test_empleado_inactivo_no_entra(self):
        gestion_empleados.actualizarEmpleado(CARLOS, "Carlos Pérez", "Cajero", "71234501", False)
        r = self.web.post("/entrar", data={"usuario": "carlos", "contrasena": "carlos123"})
        self.assertIn("inactiva", r.get_data(as_text=True))
        self.assertEqual(self.web.get("/ventas").status_code, 302)

    def test_contrasena_guardada_cifrada(self):
        from werkzeug.security import check_password_hash
        from capa_negocio import Empleado
        with SessionLocal() as s:
            guardada = s.get(Empleado, CARLOS).contrasena
        self.assertNotIn("carlos123", guardada)
        self.assertTrue(guardada.startswith("pbkdf2:sha256"))
        self.assertTrue(check_password_hash(guardada, "carlos123"))

    def test_usuario_unico_y_datos_validos(self):
        for args in [("Otro", "Cajero", "", "carlos", "clave123"),      # usuario repetido
                     ("Otro", "Cajero", "", "AB", "clave123"),          # usuario muy corto
                     ("Otro", "Cajero", "", "otro", "123"),             # contraseña muy corta
                     ("Otro", "Cajero", "abc", "otro", "clave123")]:    # teléfono con letras
            with self.assertRaises(ErrorNegocio, msg=str(args)):
                gestion_empleados.registrarEmpleado(*args)

    def test_cambiar_contrasena(self):
        gestion_empleados.actualizarEmpleado(CARLOS, "Carlos Pérez", "Cajero", "71234501", True, contrasena="nueva456")
        self.assertEqual(gestion_empleados.autenticar("carlos", "nueva456")["idEmpleado"], CARLOS)
        with self.assertRaises(ErrorNegocio):
            gestion_empleados.autenticar("carlos", "carlos123")

    def test_cerrar_sesion(self):
        self.web.post("/entrar", data={"usuario": "carlos", "contrasena": "carlos123"})
        self.web.get("/salir")
        self.assertEqual(self.web.get("/ventas").status_code, 302)


# =========================================================================== Seguridad y funcionamiento
class TestSeguridadYFuncionamiento(Base):
    def test_formularios_sin_codigo_de_seguridad_se_rechazan(self):
        from app import app
        app.config.update(TESTING=True, CSRF_EN_PRUEBAS=True)
        try:
            web = app.test_client()
            r = web.post("/entrar", data={"usuario": "carlos", "contrasena": "carlos123"})       # sin código
            self.assertEqual(r.status_code, 302)
            self.assertEqual(web.get("/ventas").status_code, 302)                                # no entró
            web.get("/entrar")
            with web.session_transaction() as ses:
                codigo = ses["csrf"]
            web.post("/entrar", data={"usuario": "carlos", "contrasena": "carlos123", "csrf": codigo})
            self.assertEqual(web.get("/ventas").status_code, 200)                                # con código sí
            r = web.post("/api/ventas", json={"items": [{"idProducto": ARROZ, "cantidad": 1}], "montoPago": 99})
            self.assertEqual(r.status_code, 400)                                                 # API sin código
        finally:
            app.config["CSRF_EN_PRUEBAS"] = False

    def test_pagina_no_encontrada_en_espanol(self):
        from app import app
        r = app.test_client().get("/no-existe")
        self.assertEqual(r.status_code, 404)
        self.assertIn("Página no encontrada", r.get_data(as_text=True))

    def test_dos_cajas_venden_a_la_vez_el_ultimo_producto(self):
        import threading
        gestion_compras.ajustarStock(QUESO, stock(QUESO) - 1, "reducir")          # queda 1 sola unidad
        barrera, resultados = threading.Barrier(2), []

        def vender():
            barrera.wait()
            try:
                gestion_ventas.registrarVenta(CARLOS, None, [{"idProducto": QUESO, "cantidad": 1}], "Efectivo", 100)
                resultados.append("vendida")
            except ErrorNegocio:
                resultados.append("rechazada")
        hilos = [threading.Thread(target=vender) for _ in range(2)]
        [h.start() for h in hilos]
        [h.join(30) for h in hilos]
        self.assertEqual(sorted(resultados), ["rechazada", "vendida"])
        self.assertEqual(stock(QUESO), 0)                                          # nunca negativo

    def test_telefono_y_correo_con_formato_valido(self):
        with self.assertRaises(ErrorNegocio):
            gestion_ventas.registrarCliente("Ana", "71234567", "correo-sin-arroba")
        with self.assertRaises(ErrorNegocio):
            gestion_compras.registrarProveedor("Prov", "teléfono", "", "")
        self.assertEqual(gestion_ventas.registrarCliente("Ana", "71234567", "ana@correo.com")["correo"], "ana@correo.com")


# =========================================================================== Ajustes finales de la interfaz y del arranque
class TestPantallasYArranque(Base):
    def setUp(self):
        super().setUp()
        from app import app
        app.config["TESTING"] = True
        self.web = app.test_client()

    def entrar(self, usuario):
        self.web.post("/entrar", data={"usuario": usuario, "contrasena": usuario + "123"})

    def test_base_vacia_se_carga_sola_al_iniciar(self):
        engine.dispose()
        os.remove(os.environ["SUPERMARKET_DB"])
        self.assertTrue(datos_iniciales.cargar_si_esta_vacia())        # estaba vacía: carga los datos
        self.assertFalse(datos_iniciales.cargar_si_esta_vacia())       # ya tiene datos: no repite nada
        self.assertEqual(gestion_empleados.autenticar("carlos", "carlos123")["idEmpleado"], CARLOS)

    def test_pantallas_no_se_guardan_en_el_navegador(self):
        self.assertEqual(self.web.get("/entrar").headers.get("Cache-Control"), "no-store")
        self.entrar("fernando")
        self.assertEqual(self.web.get("/inventario").headers.get("Cache-Control"), "no-store")
        with self.web.get("/static/css/estilos.css") as r:                       # los estilos sí se pueden guardar
            self.assertNotEqual(r.headers.get("Cache-Control"), "no-store")

    def test_orden_muestra_si_su_compra_fue_anulada(self):
        gestion_compras.anularCompra(1, FERNANDO)
        orden = next(o for o in gestion_compras.listarOrdenesCompra() if o["idCompra"] == 1)
        self.assertEqual((orden["estado"], orden["estadoCompra"]), ("Completada", "Cancelada"))
        self.entrar("fernando")
        import re
        texto = re.sub(r"<[^>]+>", "", self.web.get("/compras").get_data(as_text=True))     # texto visible, sin etiquetas
        self.assertIn("Compra N.º 1 anulada", texto)

    def test_formulario_con_error_conserva_lo_escrito(self):
        self.entrar("fernando")
        r = self.web.post("/compras/proveedor", data={"nombre": "Prueba SRL", "telefono": "abc"})
        self.assertTrue(r.headers["Location"].endswith("#proveedores"))
        pagina = self.web.get("/compras").get_data(as_text=True)
        self.assertIn('value="Prueba SRL"', pagina)
        self.assertIn('value="abc"', pagina)
        self.assertNotIn('value="Prueba SRL"', self.web.get("/compras").get_data(as_text=True))   # solo una vez

    def test_empleado_con_error_conserva_datos_pero_nunca_la_contrasena(self):
        self.entrar("fernando")
        self.web.post("/empleados", data={"nombre": "Ana Paz", "cargo": "Cajero", "usuario": "carlos", "contrasena": "secreta99"})
        pagina = self.web.get("/empleados").get_data(as_text=True)
        self.assertIn('value="Ana Paz"', pagina)
        self.assertIn("data-reabrir", pagina)
        self.assertNotIn("secreta99", pagina)

    def test_orden_con_error_vuelve_a_la_pestana_nueva_orden(self):
        self.entrar("fernando")
        r = self.web.post("/compras/orden", data={"idProveedor": "1", "idProducto": ["1"], "cantidad": ["0"], "costo": ["5"]})
        self.assertTrue(r.headers["Location"].endswith("#nueva"))
        self.assertIn('"productos": ["1"]', self.web.get("/compras").get_data(as_text=True))


def tearDownModule():
    engine.dispose()        # cierra las conexiones a la base de datos temporal al terminar
