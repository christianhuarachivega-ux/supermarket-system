"""
Paquete «Gestión de Compras» — clases: OrdenCompra («RegistroOperacion» area="Compras"),
DetalleOrdenCompra («DetalleOperacion»), Compra («RegistroOperacion» area="Compras"), DetalleCompra («DetalleOperacion»).

  Proveedor 1 ── 0..* OrdenCompra        Empleado 1 ──solicita── 0..* OrdenCompra
  Empleado 0..1 ──aprueba── 0..* OrdenCompra
  OrdenCompra 1 ◆── 1..* DetalleOrdenCompra    OrdenCompra 1 ── 0..1 Compra
  Compra 1 ◆── 1..* DetalleCompra    Producto 1 ── 0..* DetalleOrdenCompra / DetalleCompra

Diagrama de Estados:
  OrdenCompra: [inicio] ─enviarAprobacion()→ Pendiente ─aprobar()→ Aprobada ─confirmarCompra() / aumentarStock()→ Completada
                                              Pendiente ─rechazar()→ Rechazada
  Compra:      [inicio] ─confirmarCompra()→ Confirmada ─cancelarCompra() / reducirStock()→ Cancelada
"""
from datetime import datetime
from sqlalchemy import Column, Integer, String, DateTime, ForeignKey
from sqlalchemy.orm import relationship, backref
from capa_persistencia.acceso_datos import Base
from capa_negocio.comun import DINERO, dinero, ErrorNegocio


class OrdenCompra(Base):
    """«RegistroOperacion» {area = "Compras"}  OrdenCompra  1 ◆── 1..* DetalleOrdenCompra"""
    __tablename__ = "orden_compra"
    idOrdenCompra = Column(Integer, primary_key=True, autoincrement=True)
    fechaSolicitud = Column(DateTime, nullable=False, default=datetime.now)
    estado = Column(String(20), nullable=False)            # se asigna con enviarAprobacion()
    totalEstimado = Column(DINERO, nullable=False, default=0)
    idProveedor = Column(Integer, ForeignKey("proveedor.idProveedor"), nullable=False)
    idEmpleadoSolicita = Column(Integer, ForeignKey("empleado.idEmpleado"), nullable=False)   # solicita (1)
    idEmpleadoAprueba = Column(Integer, ForeignKey("empleado.idEmpleado"), nullable=True)     # aprueba (0..1)

    proveedor = relationship("Proveedor", backref=backref("ordenesCompra"))
    empleadoSolicita = relationship("Empleado", foreign_keys=[idEmpleadoSolicita], backref=backref("ordenesSolicitadas"))
    empleadoAprueba = relationship("Empleado", foreign_keys=[idEmpleadoAprueba], backref=backref("ordenesAprobadas"))
    detalles = relationship("DetalleOrdenCompra", back_populates="ordenCompra", cascade="all, delete-orphan")
    compra = relationship("Compra", back_populates="ordenCompra", uselist=False)

    def agregarDetalle(self, producto, cantidad: int, costo) -> "DetalleOrdenCompra":
        d = DetalleOrdenCompra(producto=producto, cantidadSolicitada=int(cantidad), costoEstimado=dinero(costo))
        d.calcularSubtotal()
        self.detalles.append(d)
        return d

    def calcularTotal(self):
        self.totalEstimado = dinero(sum((dinero(d.subtotal) for d in self.detalles), dinero(0)))
        return self.totalEstimado

    def enviarAprobacion(self) -> None:
        """[inicio] → Pendiente"""
        if not self.detalles:
            raise ErrorNegocio("La orden de compra debe tener al menos un producto.")
        self.estado = "Pendiente"

    def aprobar(self, empleado) -> None:
        """Pendiente → Aprobada  [Dueño/Administrador]"""
        if self.estado != "Pendiente":
            raise ErrorNegocio(f"Solo se aprueban órdenes 'Pendiente' (estado actual: '{self.estado}').")
        self.empleadoAprueba = empleado
        self.estado = "Aprobada"

    def rechazar(self, empleado) -> None:
        """Pendiente → Rechazada  [Dueño/Administrador]"""
        if self.estado != "Pendiente":
            raise ErrorNegocio(f"Solo se rechazan órdenes 'Pendiente' (estado actual: '{self.estado}').")
        self.empleadoAprueba = empleado
        self.estado = "Rechazada"


class DetalleOrdenCompra(Base):
    """«DetalleOperacion»  DetalleOrdenCompra  0..* ── 1 Producto"""
    __tablename__ = "detalle_orden_compra"
    idDetalleOrden = Column(Integer, primary_key=True, autoincrement=True)
    cantidadSolicitada = Column(Integer, nullable=False)
    costoEstimado = Column(DINERO, nullable=False)
    subtotal = Column(DINERO, nullable=False, default=0)
    idOrdenCompra = Column(Integer, ForeignKey("orden_compra.idOrdenCompra"), nullable=False)
    idProducto = Column(Integer, ForeignKey("producto.idProducto"), nullable=False)

    ordenCompra = relationship("OrdenCompra", back_populates="detalles")
    producto = relationship("Producto", backref=backref("detallesOrdenCompra"))

    def calcularSubtotal(self):
        if int(self.cantidadSolicitada) <= 0 or dinero(self.costoEstimado) <= 0:
            raise ErrorNegocio("La cantidad y el costo estimado deben ser mayores a cero.")
        self.subtotal = dinero(dinero(self.costoEstimado) * int(self.cantidadSolicitada))
        return self.subtotal


class Compra(Base):
    """«RegistroOperacion» {area = "Compras"}  Compra  1 ◆── 1..* DetalleCompra"""
    __tablename__ = "compra"
    idCompra = Column(Integer, primary_key=True, autoincrement=True)
    fechaHora = Column(DateTime, nullable=False, default=datetime.now)
    nroDocumento = Column(String(50), nullable=False)       # factura del proveedor
    total = Column(DINERO, nullable=False, default=0)
    estado = Column(String(20), nullable=False)              # se asigna con confirmarCompra()
    idOrdenCompra = Column(Integer, ForeignKey("orden_compra.idOrdenCompra"), nullable=False, unique=True)

    ordenCompra = relationship("OrdenCompra", back_populates="compra")
    detalles = relationship("DetalleCompra", back_populates="compra", cascade="all, delete-orphan")

    def agregarDetalle(self, producto, cantidad: int, costo) -> "DetalleCompra":
        d = DetalleCompra(producto=producto, cantidad=int(cantidad), costoUnitario=dinero(costo))
        d.calcularSubtotal()
        self.detalles.append(d)
        return d

    def calcularTotal(self):
        self.total = dinero(sum((dinero(d.subtotal) for d in self.detalles), dinero(0)))
        return self.total

    def confirmarCompra(self) -> None:
        """[inicio] → Confirmada.  Efecto: aumentarStock() por producto y la orden pasa a 'Completada'."""
        if self.ordenCompra is None or self.ordenCompra.estado != "Aprobada":
            raise ErrorNegocio("Solo se registra la compra de una orden 'Aprobada'.")
        if not self.detalles:
            raise ErrorNegocio("La compra no tiene productos.")
        self.estado = "Confirmada"
        for d in self.detalles:
            d.producto.inventario.aumentarStock(d.cantidad)
        self.ordenCompra.estado = "Completada"

    def cancelarCompra(self) -> None:
        """Confirmada → Cancelada / reducirStock() por cada producto (retira lo que había ingresado)."""
        if self.estado != "Confirmada":
            raise ErrorNegocio(f"Solo se puede anular una compra 'Confirmada' (estado actual: '{self.estado}').")
        for d in self.detalles:   # primero se revisa todo, para no dejar la compra anulada a medias
            if d.producto.consultarStock() < d.cantidad:
                raise ErrorNegocio(
                    f"No se puede anular la compra: ya se vendieron unidades de '{d.producto.nombre}' "
                    f"(ingresaron {d.cantidad} y en inventario quedan {d.producto.consultarStock()}).")
        for d in self.detalles:
            d.producto.inventario.reducirStock(d.cantidad)
        self.estado = "Cancelada"


class DetalleCompra(Base):
    """«DetalleOperacion»  DetalleCompra  0..* ── 1 Producto"""
    __tablename__ = "detalle_compra"
    idDetalleCompra = Column(Integer, primary_key=True, autoincrement=True)
    cantidad = Column(Integer, nullable=False)
    costoUnitario = Column(DINERO, nullable=False)
    subtotal = Column(DINERO, nullable=False, default=0)
    idCompra = Column(Integer, ForeignKey("compra.idCompra"), nullable=False)
    idProducto = Column(Integer, ForeignKey("producto.idProducto"), nullable=False)

    compra = relationship("Compra", back_populates="detalles")
    producto = relationship("Producto", backref=backref("detallesCompra"))

    def calcularSubtotal(self):
        if int(self.cantidad) <= 0 or dinero(self.costoUnitario) <= 0:
            raise ErrorNegocio("La cantidad y el costo deben ser mayores a cero.")
        self.subtotal = dinero(dinero(self.costoUnitario) * int(self.cantidad))
        return self.subtotal
