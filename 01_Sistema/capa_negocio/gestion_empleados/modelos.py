"""
Paquete «Gestión de Empleados» — clase: Empleado («EntidadMaestra»).
  Empleado 1 ── 0..* Venta · Empleado 1 ──solicita── 0..* OrdenCompra · Empleado 0..1 ──aprueba── 0..* OrdenCompra
El atributo 'cargo' define el actor del diagrama de casos de uso:
  Dueño / Administrador  → actor «Dueño/Administrador»;   Cajero → actor «Empleado».
Los atributos 'usuario' y 'contrasena' permiten iniciar sesión (la contraseña se guarda cifrada, nunca legible).
"""
from sqlalchemy import Column, Integer, String, Boolean
from capa_persistencia.acceso_datos import Base


class Empleado(Base):
    """«EntidadMaestra»  Empleado  1 ── 0..* Venta · solicita / aprueba OrdenCompra"""
    __tablename__ = "empleado"
    idEmpleado = Column(Integer, primary_key=True, autoincrement=True)
    nombre = Column(String(150), nullable=False)
    cargo = Column(String(50), nullable=False)
    telefono = Column(String(50), default="")
    estado = Column(Boolean, nullable=False, default=True)
    usuario = Column(String(50), nullable=False, unique=True, index=True)
    contrasena = Column(String(255), nullable=False)        # solo el resultado cifrado (hash), nunca la contraseña escrita
    # Las listas 'ventas', 'ordenesSolicitadas' y 'ordenesAprobadas' las agregan Gestión de Ventas y
    # Gestión de Compras, que son los componentes que requieren IEmpleados (diagrama de componentes).

    def consultarVentas(self):
        """Ventas registradas por este empleado."""
        return sorted(getattr(self, "ventas", []), key=lambda v: v.fechaHora, reverse=True)

    def consultarCompras(self):
        """Órdenes de compra que este empleado solicitó o aprobó."""
        ordenes = {o.idOrdenCompra: o for o in getattr(self, "ordenesSolicitadas", [])}
        ordenes.update({o.idOrdenCompra: o for o in getattr(self, "ordenesAprobadas", [])})
        return sorted(ordenes.values(), key=lambda o: o.fechaSolicitud, reverse=True)
