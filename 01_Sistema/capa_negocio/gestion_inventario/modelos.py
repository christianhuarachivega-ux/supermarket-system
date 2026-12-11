"""
Paquete «Gestión de Inventario» — clases: Categoria, Producto, Inventario
(Diagrama de Clases / Diagrama de Paquetes / Diagrama de Perfiles: «EntidadMaestra», «ControlExistencias»)
"""
from sqlalchemy import Column, Integer, String, Boolean, ForeignKey
from sqlalchemy.orm import relationship
from capa_persistencia.acceso_datos import Base
from capa_negocio.comun import DINERO, dinero, ErrorNegocio


class Categoria(Base):
    """«EntidadMaestra»  Categoria  1 ── 0..* Producto"""
    __tablename__ = "categoria"
    idCategoria = Column(Integer, primary_key=True, autoincrement=True)
    nombre = Column(String(100), nullable=False, unique=True)
    descripcion = Column(String(255), default="")

    productos = relationship("Producto", back_populates="categoria")

    def actualizarDescripcion(self, descripcion: str) -> None:
        self.descripcion = (descripcion or "").strip()


class Producto(Base):
    """«EntidadMaestra»  Producto  1 ── 1 Inventario"""
    __tablename__ = "producto"
    idProducto = Column(Integer, primary_key=True, autoincrement=True)
    codigoBarras = Column(String(50), nullable=False, unique=True)
    nombre = Column(String(150), nullable=False)
    precioVenta = Column(DINERO, nullable=False)
    descripcion = Column(String(255), default="")
    estado = Column(Boolean, nullable=False, default=True)
    idCategoria = Column(Integer, ForeignKey("categoria.idCategoria"), nullable=False)  # asociación con Categoria

    categoria = relationship("Categoria", back_populates="productos")
    inventario = relationship("Inventario", back_populates="producto", uselist=False, cascade="all, delete-orphan")

    def actualizarPrecio(self, precio) -> None:
        precio = dinero(precio)
        if precio <= 0:
            raise ErrorNegocio("El precio de venta debe ser mayor a cero.")
        self.precioVenta = precio

    def consultarStock(self) -> int:
        return self.inventario.cantidadActual if self.inventario else 0


class Inventario(Base):
    """«ControlExistencias»  Inventario"""
    __tablename__ = "inventario"
    idInventario = Column(Integer, primary_key=True, autoincrement=True)
    cantidadActual = Column(Integer, nullable=False, default=0)
    stockMinimo = Column(Integer, nullable=False, default=5)
    ubicacion = Column(String(100), default="Almacén general")
    idProducto = Column(Integer, ForeignKey("producto.idProducto"), nullable=False, unique=True)  # 1 ── 1

    producto = relationship("Producto", back_populates="inventario")

    def aumentarStock(self, cantidad: int) -> None:
        """Lo usa Gestión de Compras: las compras aumentan existencias."""
        cantidad = int(cantidad)
        if cantidad <= 0:
            raise ErrorNegocio("La cantidad a aumentar debe ser mayor a cero.")
        self.cantidadActual += cantidad

    def reducirStock(self, cantidad: int) -> None:
        """Lo usa Gestión de Ventas: las ventas disminuyen existencias."""
        cantidad = int(cantidad)
        if cantidad <= 0:
            raise ErrorNegocio("La cantidad a reducir debe ser mayor a cero.")
        if cantidad > self.cantidadActual:
            raise ErrorNegocio(f"Stock insuficiente: hay {self.cantidadActual} y se pidieron {cantidad}.")
        self.cantidadActual -= cantidad

    def verificarStock(self) -> bool:
        """True = stock suficiente (por encima del mínimo).  False = bajo stock mínimo (hay que comprar)."""
        return self.cantidadActual > self.stockMinimo
