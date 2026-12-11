"""
Paquete «Gestión de Ventas» — clases: Venta («RegistroOperacion» area="Ventas"),
DetalleVenta («DetalleOperacion»), Pago («RegistroOperacion» area="Ventas").

  Venta 1 ◆── 1..* DetalleVenta (composición)   Venta 1 ── 0..1 Pago
  Cliente 0..1 ── 0..* Venta    Empleado 1 ── 0..* Venta    Producto 1 ── 0..* DetalleVenta

Diagrama de Estados:
  Venta: [inicio] ─confirmarVenta() [pago validado]→ Confirmada ─cancelarVenta() / aumentarStock()→ Cancelada
  Pago:  [inicio] ─procesarPago()→ Pendiente ─validarPago() [monto ≥ total]→ Validado
                                              └validarPago() [monto < total]→ Rechazado
"""
from datetime import datetime
from sqlalchemy import Column, Integer, String, DateTime, ForeignKey
from sqlalchemy.orm import relationship, backref
from capa_persistencia.acceso_datos import Base
from capa_negocio.comun import DINERO, dinero, ErrorNegocio


class Venta(Base):
    """«RegistroOperacion» {area = "Ventas"}  Venta  1 ◆── 1..* DetalleVenta · 1 ── 0..1 Pago"""
    __tablename__ = "venta"
    idVenta = Column(Integer, primary_key=True, autoincrement=True)
    fechaHora = Column(DateTime, nullable=False, default=datetime.now)
    total = Column(DINERO, nullable=False, default=0)
    estado = Column(String(20), nullable=False)          # se asigna con confirmarVenta()
    idCliente = Column(Integer, ForeignKey("cliente.idCliente"), nullable=True)      # Cliente 0..1
    idEmpleado = Column(Integer, ForeignKey("empleado.idEmpleado"), nullable=False)  # Empleado 1

    cliente = relationship("Cliente", backref=backref("ventas"))
    empleado = relationship("Empleado", backref=backref("ventas"))
    detalles = relationship("DetalleVenta", back_populates="venta", cascade="all, delete-orphan")
    pago = relationship("Pago", back_populates="venta", uselist=False, cascade="all, delete-orphan")

    def agregarDetalle(self, producto, cantidad: int) -> "DetalleVenta":
        """Mensaje 5 del diagrama de secuencia: crea el DetalleVenta (5.1) y calcula su subtotal (5.2)."""
        detalle = DetalleVenta(producto=producto, cantidad=int(cantidad), precioUnitario=producto.precioVenta)  # 5.1 «create»
        detalle.calcularSubtotal()                                                                             # 5.2
        self.detalles.append(detalle)
        return detalle

    def calcularTotal(self):
        """Mensaje 7: suma de los subtotales."""
        self.total = dinero(sum((dinero(d.subtotal) for d in self.detalles), dinero(0)))
        return self.total

    def confirmarVenta(self) -> None:
        """Mensaje 10. Transición [inicio] → Confirmada, solo con [pago validado]."""
        if not self.detalles:
            raise ErrorNegocio("La venta debe tener al menos un producto.")
        if not self.pago or self.pago.estado != "Validado":
            raise ErrorNegocio("No se puede confirmar la venta: el pago no está validado.")
        self.estado = "Confirmada"

    def cancelarVenta(self) -> None:
        """Transición Confirmada → Cancelada / aumentarStock() por cada producto (devuelve las existencias)."""
        if self.estado != "Confirmada":
            raise ErrorNegocio(f"Solo se puede anular una venta 'Confirmada' (estado actual: '{self.estado}').")
        for d in self.detalles:
            d.producto.inventario.aumentarStock(d.cantidad)
        self.estado = "Cancelada"


class DetalleVenta(Base):
    """«DetalleOperacion»  DetalleVenta  0..* ── 1 Producto"""
    __tablename__ = "detalle_venta"
    idDetalleVenta = Column(Integer, primary_key=True, autoincrement=True)
    cantidad = Column(Integer, nullable=False)
    precioUnitario = Column(DINERO, nullable=False)
    subtotal = Column(DINERO, nullable=False, default=0)
    idVenta = Column(Integer, ForeignKey("venta.idVenta"), nullable=False)
    idProducto = Column(Integer, ForeignKey("producto.idProducto"), nullable=False)

    venta = relationship("Venta", back_populates="detalles")
    producto = relationship("Producto", backref=backref("detallesVenta"))

    def calcularSubtotal(self):
        if int(self.cantidad) <= 0:
            raise ErrorNegocio("La cantidad debe ser mayor a cero.")
        self.subtotal = dinero(dinero(self.precioUnitario) * int(self.cantidad))
        return self.subtotal


class Pago(Base):
    """«RegistroOperacion» {area = "Ventas"}  Pago"""
    __tablename__ = "pago"
    idPago = Column(Integer, primary_key=True, autoincrement=True)
    monto = Column(DINERO, nullable=False)
    metodoPago = Column(String(30), nullable=False, default="Efectivo")
    fechaHora = Column(DateTime, nullable=False, default=datetime.now)
    estado = Column(String(20), nullable=False)
    idVenta = Column(Integer, ForeignKey("venta.idVenta"), nullable=False, unique=True)   # Venta 1 ── 0..1 Pago

    venta = relationship("Venta", back_populates="pago")

    METODOS = ("Efectivo", "Tarjeta", "QR")

    def procesarPago(self) -> bool:
        """Mensaje 9. Transición [inicio] → Pendiente; luego se valida (mensaje 9.1)."""
        if self.metodoPago not in self.METODOS:
            raise ErrorNegocio(f"Método de pago no válido. Use: {', '.join(self.METODOS)}.")
        self.estado = "Pendiente"
        return self.validarPago()

    def validarPago(self) -> bool:
        """Mensaje 9.1.  [monto ≥ total] → Validado   ·   [monto < total] → Rechazado"""
        if dinero(self.monto) >= dinero(self.venta.total):
            self.estado = "Validado"
            return True
        self.estado = "Rechazado"
        return False
