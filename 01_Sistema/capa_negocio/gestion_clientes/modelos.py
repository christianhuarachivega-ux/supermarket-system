"""Paquete «Gestión de Clientes» — clase: Cliente («EntidadMaestra»).  Cliente 0..1 ── 0..* Venta"""
from sqlalchemy import Column, Integer, String
from capa_persistencia.acceso_datos import Base


class Cliente(Base):
    """«EntidadMaestra»  Cliente  0..1 ── 0..* Venta"""
    __tablename__ = "cliente"
    idCliente = Column(Integer, primary_key=True, autoincrement=True)
    nombre = Column(String(150), nullable=False)
    telefono = Column(String(50), default="")
    correo = Column(String(100), default="")
    # 'ventas' lo define Gestión de Ventas (Venta.cliente), que es quien requiere IClientes.

    def actualizarDatos(self, nombre=None, telefono=None, correo=None) -> None:
        if nombre is not None:
            if not nombre.strip():
                raise ValueError("El nombre del cliente es obligatorio.")
            self.nombre = nombre.strip()
        if telefono is not None:
            self.telefono = telefono.strip()
        if correo is not None:
            self.correo = correo.strip()
