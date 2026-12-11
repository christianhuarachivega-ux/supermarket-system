"""
Componente «Gestión de Compras» — provee ICompras.
Requiere (diagrama de componentes): IEmpleados, IProveedores, IInventario.
Casos de uso (actor Dueño/Administrador, con el actor Proveedor):
  · Gestionar compras y órdenes de compra   · Aprobar órdenes de compra
Además, la Interfaz de Usuario consulta y actualiza el inventario a través de este componente
(«Compras aumentan existencias»), igual que en el diagrama de componentes.
"""
from datetime import datetime
from capa_persistencia.acceso_datos import SessionLocal
from capa_negocio.comun import dinero, ErrorNegocio
from capa_negocio.interfaces import ICompras, IEmpleados, IProveedores, IInventario
from capa_negocio.gestion_compras.modelos import OrdenCompra, Compra
from capa_negocio.gestion_empleados import gestion_empleados
from capa_negocio.gestion_proveedores import gestion_proveedores
from capa_negocio.gestion_inventario import gestion_inventario


def orden_a_dict(o: OrdenCompra) -> dict:
    return {
        "idOrdenCompra": o.idOrdenCompra, "fechaSolicitud": o.fechaSolicitud, "estado": o.estado,
        "totalEstimado": float(o.totalEstimado), "proveedor": o.proveedor.nombre, "idProveedor": o.idProveedor,
        "solicita": o.empleadoSolicita.nombre, "aprueba": o.empleadoAprueba.nombre if o.empleadoAprueba else None,
        "detalles": [{"producto": d.producto.nombre, "cantidadSolicitada": d.cantidadSolicitada,
                      "costoEstimado": float(d.costoEstimado), "subtotal": float(d.subtotal)} for d in o.detalles],
        "idCompra": o.compra.idCompra if o.compra else None,
        "estadoCompra": o.compra.estado if o.compra else None,
    }


def compra_a_dict(c: Compra) -> dict:
    return {
        "idCompra": c.idCompra, "fechaHora": c.fechaHora, "nroDocumento": c.nroDocumento, "total": float(c.total),
        "estado": c.estado, "idOrdenCompra": c.idOrdenCompra, "proveedor": c.ordenCompra.proveedor.nombre,
        "detalles": [{"producto": d.producto.nombre, "cantidad": d.cantidad, "costoUnitario": float(d.costoUnitario),
                      "subtotal": float(d.subtotal)} for d in c.detalles],
    }


class GestionCompras(ICompras):
    def __init__(self, empleados: IEmpleados, proveedores: IProveedores, inventario: IInventario):
        self.empleados, self.proveedores, self.inventario = empleados, proveedores, inventario

    def _transaccion(self, trabajo):
        with SessionLocal() as s:
            try:
                resultado = trabajo(s)
                s.commit()
                return resultado
            except Exception:
                s.rollback()
                raise

    # ------------------------------------------------------------------ Gestionar compras y órdenes de compra
    def crearOrdenCompra(self, id_proveedor, id_empleado_solicita, items):
        """Diagrama de Actividades: agregarDetalle() y calcularTotal() → enviarAprobacion() → estado 'Pendiente'."""
        lineas = [(int(i["idProducto"]), int(i["cantidad"]), i["costo"]) for i in (items or [])]
        if not lineas:
            raise ErrorNegocio("Agregue al menos un producto a la orden de compra.")

        def trabajo(s):
            empleado = self.empleados.validarEmpleado(s, id_empleado_solicita, solo_dueno_admin=True)
            proveedor = self.proveedores.obtenerProveedor(s, id_proveedor)
            orden = OrdenCompra(proveedor=proveedor, empleadoSolicita=empleado, fechaSolicitud=datetime.now())
            s.add(orden)
            for id_producto, cantidad, costo in lineas:
                orden.agregarDetalle(self.inventario.obtenerProducto(s, id_producto), cantidad, costo)
            orden.calcularTotal()
            orden.enviarAprobacion()
            s.flush()
            return orden_a_dict(orden)
        return self._transaccion(trabajo)

    def registrarRecepcionCompra(self, id_orden, nro_documento, id_empleado):
        """El proveedor entrega con factura (nroDocumento) → confirmarCompra(): crea Compra y DetalleCompra,
        aumentarStock() por producto y la orden queda 'Completada'."""
        nro = (nro_documento or "").strip()
        if not nro:
            raise ErrorNegocio("Ingrese el número de documento (factura del proveedor).")

        def trabajo(s):
            self.empleados.validarEmpleado(s, id_empleado, solo_dueno_admin=True)
            orden = s.get(OrdenCompra, int(id_orden))
            if not orden:
                raise ErrorNegocio("Orden de compra no encontrada.")
            if orden.estado != "Aprobada":
                raise ErrorNegocio(f"Solo se recibe la compra de una orden 'Aprobada' (estado actual: '{orden.estado}').")
            compra = Compra(ordenCompra=orden, nroDocumento=nro, fechaHora=datetime.now())
            s.add(compra)
            for d in orden.detalles:
                compra.agregarDetalle(d.producto, d.cantidadSolicitada, d.costoEstimado)
            compra.calcularTotal()
            compra.confirmarCompra()
            s.flush()
            return compra_a_dict(compra)
        return self._transaccion(trabajo)

    def anularCompra(self, id_compra, id_empleado):
        def trabajo(s):
            self.empleados.validarEmpleado(s, id_empleado, solo_dueno_admin=True)
            compra = s.get(Compra, int(id_compra))
            if not compra:
                raise ErrorNegocio("Compra no encontrada.")
            compra.cancelarCompra()
            return compra_a_dict(compra)
        return self._transaccion(trabajo)

    # ------------------------------------------------------------------ Aprobar órdenes de compra
    def aprobarOrdenCompra(self, id_orden, id_empleado_aprueba):
        return self._decidir(id_orden, id_empleado_aprueba, aprobar=True)

    def rechazarOrdenCompra(self, id_orden, id_empleado_aprueba):
        return self._decidir(id_orden, id_empleado_aprueba, aprobar=False)

    def _decidir(self, id_orden, id_empleado, aprobar):
        def trabajo(s):
            empleado = self.empleados.validarEmpleado(s, id_empleado, solo_dueno_admin=True)
            orden = s.get(OrdenCompra, int(id_orden))
            if not orden:
                raise ErrorNegocio("Orden de compra no encontrada.")
            orden.aprobar(empleado) if aprobar else orden.rechazar(empleado)
            return orden_a_dict(orden)
        return self._transaccion(trabajo)

    # ------------------------------------------------------------------ consultas
    def listarOrdenesCompra(self, estado=None):
        with SessionLocal() as s:
            q = s.query(OrdenCompra)
            if estado:
                q = q.filter(OrdenCompra.estado == estado)
            return [orden_a_dict(o) for o in q.order_by(OrdenCompra.idOrdenCompra.desc())]

    def listarCompras(self):
        with SessionLocal() as s:
            return [compra_a_dict(c) for c in s.query(Compra).order_by(Compra.idCompra.desc())]

    # ------------------------------------------------------------------ proveedores (IProveedores)
    def listarProveedores(self):
        return self.proveedores.listarProveedores()

    def registrarProveedor(self, nombre, telefono="", correo="", direccion=""):
        return self.proveedores.registrarProveedor(nombre, telefono, correo, direccion)

    def actualizarDatosProveedor(self, id_proveedor, nombre, telefono, correo, direccion):
        return self.proveedores.actualizarDatosProveedor(id_proveedor, nombre, telefono, correo, direccion)

    # ------------------------------------------------------------------ Consultar y actualizar inventario (IInventario)
    def consultarInventario(self, busqueda=None, id_categoria=None, solo_bajo_minimo=False, incluir_inactivos=False):
        return self.inventario.listarProductos(busqueda=busqueda, id_categoria=id_categoria,
                                               solo_activos=not incluir_inactivos, solo_bajo_minimo=solo_bajo_minimo)

    def categorias(self):
        return self.inventario.listarCategorias()

    def crearCategoria(self, nombre, descripcion=""):
        return self.inventario.crearCategoria(nombre, descripcion)

    def actualizarDescripcionCategoria(self, id_categoria, descripcion):
        return self.inventario.actualizarDescripcionCategoria(id_categoria, descripcion)

    def crearProducto(self, **datos):
        return self.inventario.crearProducto(**datos)

    def actualizarPrecio(self, id_producto, precio):
        return self.inventario.actualizarPrecio(id_producto, precio)

    def ajustarStock(self, id_producto, cantidad, operacion):
        return self.inventario.ajustarStock(id_producto, cantidad, operacion)

    def cambiarEstadoProducto(self, id_producto, estado):
        return self.inventario.cambiarEstadoProducto(id_producto, estado)


gestion_compras = GestionCompras(gestion_empleados, gestion_proveedores, gestion_inventario)
