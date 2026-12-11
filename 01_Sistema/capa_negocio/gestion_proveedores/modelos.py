"""Paquete «Gestión de Proveedores» — clase: Proveedor («EntidadMaestra»).  Proveedor 1 ── 0..* OrdenCompra"""
from sqlalchemy import Column, Integer, String
from capa_persistencia.acceso_datos import Base


class Proveedor(Base):
    """«EntidadMaestra»  Proveedor  1 ── 0..* OrdenCompra"""
    __tablename__ = "proveedor"
    idProveedor = Column(Integer, primary_key=True, autoincrement=True)
    nombre = Column(String(150), nullable=False)
    telefono = Column(String(50), default="")
    correo = Column(String(100), default="")
    direccion = Column(String(200), default="")
    # 'ordenesCompra' lo define Gestión de Compras (OrdenCompra.proveedor), que es quien requiere IProveedores.

    def actualizarDatos(self, nombre=None, telefono=None, correo=None, direccion=None) -> None:
        if nombre is not None:
            if not nombre.strip():
                raise ValueError("El nombre del proveedor es obligatorio.")
            self.nombre = nombre.strip()
        if telefono is not None:
            self.telefono = telefono.strip()
        if correo is not None:
            self.correo = correo.strip()
        if direccion is not None:
            self.direccion = direccion.strip()
