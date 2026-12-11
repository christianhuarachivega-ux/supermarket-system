"""
Datos iniciales del SuperMarket System.
Se crean usando los MISMOS métodos de las clases (agregarDetalle, calcularTotal, procesarPago, confirmarVenta,
enviarAprobacion, aprobar, rechazar, confirmarCompra...), igual que lo haría el sistema en uso.

Incluye la Venta N.º 1001 del Diagrama de Objetos:
  venta01:Venta        idVenta = 1001, fechaHora = "19/10/2026 11:00", total = 25.00, estado = "Confirmada"
  detalle01:DetalleVenta idDetalleVenta = 501, cantidad = 2, precioUnitario = 12.50, subtotal = 25.00
  pago01:Pago          idPago = 601, monto = 25.00, metodoPago = "Efectivo", estado = "Validado"

Cuentas para entrar al sistema (usuario / contraseña):
  carlos   / carlos123     Carlos Pérez    · Cajero         → actor Empleado
  mariana  / mariana123    Mariana López   · Administrador  → actor Dueño/Administrador
  fernando / fernando123   Fernando Ramos  · Dueño          → actor Dueño/Administrador

Uso:   python datos_iniciales.py              (carga los datos si la base está vacía)
       python datos_iniciales.py --reiniciar  (borra la base y la vuelve a crear, útil antes de una presentación)
"""
import os
import sys
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from capa_persistencia import inicializar_bd, SessionLocal, RUTA_BD, engine
from capa_negocio import (Categoria, Producto, Inventario, Proveedor, Empleado, Cliente,
                          OrdenCompra, Compra, Venta, Pago)

CATEGORIAS = [
    ("Abarrotes y Despensa", "Arroz, fideos, azúcar, aceites y harinas."),
    ("Lácteos y Huevos", "Leches, quesos, yogures y mantequillas."),
    ("Bebidas y Refrescos", "Gaseosas, jugos y aguas."),
    ("Carnicería y Embutidos", "Pollo, carne y embutidos."),
    ("Limpieza y Hogar", "Detergentes, lavandinas y jabones."),
    ("Panadería y Snacks", "Galletas, snacks y confitería."),
]
# código, nombre, precio, categoría, stock, mínimo, ubicación
# nombre del empleado: (usuario, contraseña) — cuentas de demostración
CUENTAS_DEMO = {"Carlos Pérez": ("carlos", "carlos123"), "Mariana López": ("mariana", "mariana123"),
                "Fernando Ramos": ("fernando", "fernando123")}
_cifradas = {}


def credenciales(nombre):
    """Usuario y contraseña cifrada de una cuenta de demostración (el cifrado se calcula una sola vez)."""
    from capa_negocio.gestion_empleados.servicio import cifrar
    usuario, clave = CUENTAS_DEMO[nombre]
    if nombre not in _cifradas:
        _cifradas[nombre] = cifrar(clave)
    return {"usuario": usuario, "contrasena": _cifradas[nombre]}


def asegurar_credenciales(s):
    """Si la base ya existía de una versión anterior (sin usuario/contraseña), da su cuenta a los empleados de demostración."""
    cambios = 0
    for e in s.query(Empleado).filter(Empleado.usuario.is_(None), Empleado.nombre.in_(list(CUENTAS_DEMO))):
        datos = credenciales(e.nombre)
        if not s.query(Empleado).filter(Empleado.usuario == datos["usuario"]).first():
            e.usuario, e.contrasena = datos["usuario"], datos["contrasena"]
            cambios += 1
    if cambios:
        s.commit()
        print(f"Se asignaron las cuentas de demostración a {cambios} empleado(s) existentes.")


PRODUCTOS = [
    ("77710001", "Arroz Grano de Oro 1kg", "12.50", 0, 50, 10, "Pasillo 1 - Estante A"),
    ("77710002", "Fideo Spaguetti Lazzaroni 500g", "6.50", 0, 40, 8, "Pasillo 1 - Estante B"),
    ("77710003", "Aceite Vegetal Fino 900ml", "14.00", 0, 35, 10, "Pasillo 1 - Estante C"),
    ("77710004", "Azúcar Blanca Guabirá 1kg", "7.00", 0, 60, 15, "Pasillo 1 - Estante D"),
    ("77710005", "Harina de Trigo Especial 1kg", "8.00", 0, 25, 5, "Pasillo 1 - Estante E"),
    ("77720001", "Leche Entera UHT PIL 1L", "7.50", 1, 0, 12, "Refrigerador 1"),
    ("77720002", "Yogurt Frutado Fresa PIL 1L", "13.50", 1, 20, 6, "Refrigerador 1"),
    ("77720003", "Queso Criollo San Javier 500g", "24.00", 1, 15, 4, "Refrigerador 2"),
    ("77720004", "Mantequilla con Sal Regia 200g", "11.50", 1, 18, 5, "Refrigerador 2"),
    ("77730001", "Coca-Cola Original 2L Retornable", "11.00", 2, 8, 10, "Pasillo 2 - Estante A"),
    ("77730002", "Agua Mineral Vital sin gas 2L", "6.00", 2, 30, 8, "Pasillo 2 - Estante B"),
    ("77730003", "Jugo Del Valle Naranja 1L", "9.50", 2, 25, 5, "Pasillo 2 - Estante C"),
    ("77740001", "Pollo Entero Sofía 1kg", "18.50", 3, 22, 6, "Isla de frío"),
    ("77740002", "Carne Molida Especial 1kg", "38.00", 3, 14, 5, "Isla de frío"),
    ("77740003", "Salchicha Viena Stege 500g", "22.00", 3, 18, 5, "Isla de frío"),
    ("77750001", "Detergente en Polvo OMO 800g", "16.50", 4, 30, 8, "Pasillo 3 - Estante A"),
    ("77750002", "Lavandina Clorox 1L", "8.50", 4, 40, 10, "Pasillo 3 - Estante B"),
    ("77750003", "Papel Higiénico Scott 4u", "14.50", 4, 35, 8, "Pasillo 3 - Estante C"),
    ("77750004", "Jaboncillo Rexona 90g", "5.00", 4, 50, 12, "Pasillo 3 - Estante D"),
    ("77760001", "Galletas Mabel's Wafer 140g", "5.50", 5, 35, 10, "Cabecera pasillo 1"),
    ("77760002", "Papas Fritas Lay's Clásicas 85g", "8.50", 5, 4, 10, "Cabecera pasillo 2"),
]


def poblar_sistema():
    inicializar_bd()
    with SessionLocal() as s:
        if s.query(Categoria).count() > 0:
            print("La base de datos ya tiene datos. No se cargó nada nuevo.")
            asegurar_credenciales(s)
            return
        cats = [Categoria(nombre=n, descripcion=d) for n, d in CATEGORIAS]
        s.add_all(cats)

        carlos = Empleado(nombre="Carlos Pérez", cargo="Cajero", telefono="71234501", estado=True, **credenciales("Carlos Pérez"))
        mariana = Empleado(nombre="Mariana López", cargo="Administrador", telefono="71234502", estado=True,
                           **credenciales("Mariana López"))
        fernando = Empleado(nombre="Fernando Ramos", cargo="Dueño", telefono="71234503", estado=True,
                            **credenciales("Fernando Ramos"))
        s.add_all([carlos, mariana, fernando])

        p_alimentos = Proveedor(nombre="Distribuidora Alimentos del Valle S.R.L.", telefono="3-3415566",
                                correo="pedidos@alimentosvalle.bo", direccion="Parque Industrial, Santa Cruz")
        p_pil = Proveedor(nombre="Industrias Lácteas PIL Andina S.A.", telefono="3-3821100",
                          correo="ventas@pilandina.com.bo", direccion="Av. Banzer km 6, Santa Cruz")
        p_embol = Proveedor(nombre="Embotelladora Boliviana S.A.", telefono="3-3148000",
                            correo="atencion@embol.bo", direccion="Av. Cristo Redentor, Santa Cruz")
        p_quimica = Proveedor(nombre="Química Industrial del Oriente Ltda.", telefono="3-3233445",
                              correo="contacto@quimicaoriente.bo", direccion="Zona Norte, Santa Cruz")
        s.add_all([p_alimentos, p_pil, p_embol, p_quimica])

        s.add_all([Cliente(nombre="Ana Rojas", telefono="72098765", correo="ana.rojas@gmail.com"),
                   Cliente(nombre="Jorge Mendoza", telefono="73012345", correo="jorge.mendoza@hotmail.com"),
                   Cliente(nombre="Patricia Guzmán", telefono="71567890", correo="patricia.guzman@yahoo.es")])

        prod = {}
        for codigo, nombre, precio, icat, stock, minimo, ubic in PRODUCTOS:
            p = Producto(codigoBarras=codigo, nombre=nombre, descripcion=f"Presentación comercial: {nombre}",
                         estado=True, categoria=cats[icat])
            p.actualizarPrecio(precio)
            p.inventario = Inventario(cantidadActual=stock, stockMinimo=minimo, ubicacion=ubic)
            s.add(p)
            prod[codigo] = p
        s.flush()

        # --- Orden 1: Completada (con su Compra confirmada) — leche
        o1 = OrdenCompra(proveedor=p_pil, empleadoSolicita=mariana, fechaSolicitud=datetime(2026, 11, 20, 10, 30))
        s.add(o1)
        o1.agregarDetalle(prod["77720001"], 50, "6.00"); o1.calcularTotal(); o1.enviarAprobacion(); o1.aprobar(fernando)
        c1 = Compra(ordenCompra=o1, nroDocumento="FAC-PIL-98214", fechaHora=datetime(2026, 11, 21, 9, 15))
        s.add(c1)
        c1.agregarDetalle(prod["77720001"], 50, "6.00"); c1.calcularTotal(); c1.confirmarCompra()
        # --- Orden 2: Rechazada — detergente
        o2 = OrdenCompra(proveedor=p_quimica, empleadoSolicita=mariana, fechaSolicitud=datetime(2026, 11, 25, 16, 0))
        s.add(o2)
        o2.agregarDetalle(prod["77750001"], 30, "12.00"); o2.calcularTotal(); o2.enviarAprobacion(); o2.rechazar(fernando)
        # --- Orden 3: Aprobada (espera la entrega del proveedor) — Coca-Cola bajo stock mínimo
        o3 = OrdenCompra(proveedor=p_embol, empleadoSolicita=mariana, fechaSolicitud=datetime(2026, 12, 2, 9, 0))
        s.add(o3)
        o3.agregarDetalle(prod["77730001"], 24, "8.50"); o3.calcularTotal(); o3.enviarAprobacion(); o3.aprobar(fernando)
        # --- Orden 4: Pendiente (espera aprobación) — papas bajo stock mínimo
        o4 = OrdenCompra(proveedor=p_alimentos, empleadoSolicita=mariana, fechaSolicitud=datetime(2026, 12, 8, 11, 45))
        s.add(o4)
        o4.agregarDetalle(prod["77760002"], 40, "6.00"); o4.calcularTotal(); o4.enviarAprobacion()

        # --- Venta N.º 1001 del Diagrama de Objetos (mismo orden de mensajes que el Diagrama de Secuencia)
        arroz = prod["77710001"]
        venta01 = Venta(idVenta=1001, empleado=carlos, cliente=None, fechaHora=datetime(2026, 10, 19, 11, 0))
        s.add(venta01)
        detalle01 = venta01.agregarDetalle(arroz, 2)
        detalle01.idDetalleVenta = 501
        arroz.inventario.reducirStock(2)
        venta01.calcularTotal()
        pago01 = Pago(idPago=601, venta=venta01, monto="25.00", metodoPago="Efectivo",
                      fechaHora=datetime(2026, 10, 19, 11, 0))
        s.add(pago01)
        pago01.procesarPago()
        venta01.confirmarVenta()

        s.commit()
        print("Datos iniciales cargados: 6 categorías, 21 productos, 3 empleados, 4 proveedores, 3 clientes,")
        print("4 órdenes de compra (Completada, Rechazada, Aprobada, Pendiente) y la Venta N.º 1001.")
        print("Cuentas: carlos / carlos123 (Cajero) · mariana / mariana123 (Administrador) · fernando / fernando123 (Dueño)")


def reiniciar():
    engine.dispose()
    if os.path.exists(RUTA_BD):
        os.remove(RUTA_BD)
        print("Base de datos anterior eliminada.")
    poblar_sistema()


def cargar_si_esta_vacia():
    """La usa app.py al arrancar: si la base de datos no tiene datos, carga los de demostración.
    Así el sistema funciona aunque se abra directamente con python app.py (o el botón ▶ de VS Code)."""
    inicializar_bd()
    with SessionLocal() as s:
        if s.query(Categoria).count() > 0:
            asegurar_credenciales(s)
            return False
    poblar_sistema()
    return True


if __name__ == "__main__":
    reiniciar() if "--reiniciar" in sys.argv else poblar_sistema()
