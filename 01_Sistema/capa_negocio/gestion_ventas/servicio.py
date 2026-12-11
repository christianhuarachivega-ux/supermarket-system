"""
Componente «Gestión de Ventas» — provee IVentas.
Requiere (diagrama de componentes): IEmpleados, IClientes, IInventario.
Caso de uso: Registrar ventas «include» Registrar pago   (actores: Empleado, Dueño/Administrador, Cliente)
"""
from datetime import datetime
from capa_persistencia.acceso_datos import SessionLocal
from capa_negocio.comun import dinero, ErrorNegocio
from capa_negocio.interfaces import IVentas, IEmpleados, IClientes, IInventario
from capa_negocio.gestion_ventas.modelos import Venta, Pago
from capa_negocio.gestion_empleados import gestion_empleados
from capa_negocio.gestion_clientes import gestion_clientes
from capa_negocio.gestion_inventario import gestion_inventario


def venta_a_dict(v: Venta) -> dict:
    pago = v.pago
    return {
        "idVenta": v.idVenta, "fechaHora": v.fechaHora, "total": float(v.total), "estado": v.estado,
        "empleado": v.empleado.nombre, "cargoEmpleado": v.empleado.cargo, "idEmpleado": v.idEmpleado,
        "cliente": v.cliente.nombre if v.cliente else None, "idCliente": v.idCliente,
        "detalles": [{"idDetalleVenta": d.idDetalleVenta, "producto": d.producto.nombre,
                      "codigoBarras": d.producto.codigoBarras, "cantidad": d.cantidad,
                      "precioUnitario": float(d.precioUnitario), "subtotal": float(d.subtotal)} for d in v.detalles],
        "pago": None if not pago else {"idPago": pago.idPago, "monto": float(pago.monto), "metodoPago": pago.metodoPago,
                                       "estado": pago.estado, "fechaHora": pago.fechaHora,
                                       "cambio": float(dinero(pago.monto) - dinero(v.total))},
    }


class GestionVentas(IVentas):
    def __init__(self, empleados: IEmpleados, clientes: IClientes, inventario: IInventario):
        self.empleados, self.clientes, self.inventario = empleados, clientes, inventario

    # ------------------------------------------------------------------ Registrar ventas «include» Registrar pago
    def registrarVenta(self, id_empleado, id_cliente, items, metodo_pago="Efectivo", monto_pago=0):
        """Sigue el Diagrama de Secuencia 'Registrar ventas (incluye Registrar pago)', mensaje por mensaje."""
        cantidades = {}
        for it in items or []:
            idp, cant = int(it["idProducto"]), int(it["cantidad"])
            if cant <= 0:
                raise ErrorNegocio("Cada cantidad debe ser mayor a cero.")
            cantidades[idp] = cantidades.get(idp, 0) + cant
        if not cantidades:
            raise ErrorNegocio("Agregue al menos un producto a la venta.")

        with SessionLocal() as s:
            try:
                empleado = self.empleados.validarEmpleado(s, id_empleado, solo_empleado=True)   # IEmpleados (actor Empleado)
                cliente = self.clientes.obtenerCliente(s, id_cliente)              # IClientes (0..1)
                venta = Venta(empleado=empleado, cliente=cliente, fechaHora=datetime.now())   # 3: «create»
                s.add(venta)
                for id_producto, cantidad in cantidades.items():                   # loop [por cada producto]
                    producto = self.inventario.obtenerProducto(s, id_producto)     # IInventario
                    stock = producto.consultarStock()                              # 4: consultarStock()
                    if stock >= cantidad:                                          # alt [stock ≥ cantidad]
                        venta.agregarDetalle(producto, cantidad)                   # 5, 5.1 «create», 5.2 calcularSubtotal()
                        producto.inventario.reducirStock(cantidad)                 # 6: reducirStock(cantidad)
                    else:                                                          # [stock insuficiente]
                        raise ErrorNegocio(f"Stock insuficiente de '{producto.nombre}': hay {stock} y se pidieron {cantidad}.")
                venta.calcularTotal()                                              # 7: calcularTotal()
                pago = Pago(venta=venta, monto=dinero(monto_pago),                 # 8: «create»  (Registrar pago)
                            metodoPago=(metodo_pago or "Efectivo"), fechaHora=datetime.now())
                s.add(pago)
                if not pago.procesarPago():                                        # 9: procesarPago() → 9.1 validarPago()
                    raise ErrorNegocio(f"Pago rechazado: el monto recibido (Bs {dinero(monto_pago)}) es menor al total (Bs {venta.total}).")
                venta.confirmarVenta()                                             # 10: confirmarVenta()
                s.commit()
                return venta_a_dict(venta)                                         # venta registrada (total, ticket)
            except Exception:
                s.rollback()
                raise

    def consultarVenta(self, id_venta):
        with SessionLocal() as s:
            v = s.get(Venta, int(id_venta))
            return venta_a_dict(v) if v else None

    def anularVenta(self, id_venta, id_empleado):
        """Transición Confirmada → Cancelada (solo Dueño/Administrador)."""
        with SessionLocal() as s:
            try:
                self.empleados.validarEmpleado(s, id_empleado, solo_dueno_admin=True)
                v = s.get(Venta, int(id_venta))
                if not v:
                    raise ErrorNegocio("Venta no encontrada.")
                v.cancelarVenta()
                s.commit()
                return venta_a_dict(v)
            except Exception:
                s.rollback()
                raise

    # ------------------------------------------------------------------ lo que la Interfaz de Usuario necesita para vender
    def catalogoProductos(self, busqueda=None, id_categoria=None):
        return self.inventario.listarProductos(busqueda=busqueda, id_categoria=id_categoria, solo_activos=True)

    def categorias(self):
        return self.inventario.listarCategorias()

    def productoPorCodigo(self, codigo_barras):
        p = self.inventario.buscarProductoPorCodigo(codigo_barras)
        return p if p and p["estado"] else None   # un producto inactivo no se vende

    def buscarClientes(self, busqueda=None):
        return self.clientes.listarClientes(busqueda)

    def registrarCliente(self, nombre, telefono="", correo=""):
        return self.clientes.registrarCliente(nombre, telefono, correo)

    def actualizarDatosCliente(self, id_cliente, nombre, telefono, correo):
        return self.clientes.actualizarDatosCliente(id_cliente, nombre, telefono, correo)


gestion_ventas = GestionVentas(gestion_empleados, gestion_clientes, gestion_inventario)
