"""
Componente «Gestión de Inventario» — provee la interfaz IInventario.
"""
from capa_persistencia.acceso_datos import SessionLocal
from capa_negocio.comun import dinero, ErrorNegocio
from capa_negocio.interfaces import IInventario
from capa_negocio.gestion_inventario.modelos import Categoria, Producto, Inventario


def producto_a_dict(p: Producto) -> dict:
    inv = p.inventario
    return {
        "idProducto": p.idProducto, "codigoBarras": p.codigoBarras, "nombre": p.nombre,
        "precioVenta": float(p.precioVenta), "descripcion": p.descripcion or "", "estado": bool(p.estado),
        "idCategoria": p.idCategoria, "categoria": p.categoria.nombre if p.categoria else "",
        "cantidadActual": inv.cantidadActual if inv else 0, "stockMinimo": inv.stockMinimo if inv else 0,
        "ubicacion": inv.ubicacion if inv else "",
        "stockSuficiente": inv.verificarStock() if inv else False,   # resultado de verificarStock()
    }


class GestionInventario(IInventario):

    # ---------- Categoria
    def listarCategorias(self):
        with SessionLocal() as s:
            return [{"idCategoria": c.idCategoria, "nombre": c.nombre, "descripcion": c.descripcion or "",
                     "productos": len(c.productos)} for c in s.query(Categoria).order_by(Categoria.nombre)]

    def crearCategoria(self, nombre, descripcion=""):
        nombre = (nombre or "").strip()
        if not nombre:
            raise ErrorNegocio("El nombre de la categoría es obligatorio.")
        with SessionLocal() as s:
            if s.query(Categoria).filter(Categoria.nombre.ilike(nombre)).first():
                raise ErrorNegocio(f"La categoría '{nombre}' ya existe.")
            c = Categoria(nombre=nombre)
            c.actualizarDescripcion(descripcion)
            s.add(c); s.commit()
            return c.idCategoria

    def actualizarDescripcionCategoria(self, id_categoria, descripcion):
        with SessionLocal() as s:
            c = s.get(Categoria, int(id_categoria))
            if not c:
                raise ErrorNegocio("Categoría no encontrada.")
            c.actualizarDescripcion(descripcion)
            s.commit()

    # ---------- Producto e Inventario
    def listarProductos(self, busqueda=None, id_categoria=None, solo_activos=True, solo_bajo_minimo=False):
        with SessionLocal() as s:
            q = s.query(Producto)
            if solo_activos:
                q = q.filter(Producto.estado.is_(True))
            if id_categoria:
                q = q.filter(Producto.idCategoria == int(id_categoria))
            if busqueda:
                f = f"%{busqueda.strip()}%"
                q = q.filter(Producto.nombre.ilike(f) | Producto.codigoBarras.ilike(f))
            productos = [producto_a_dict(p) for p in q.order_by(Producto.nombre)]
            if solo_bajo_minimo:
                productos = [p for p in productos if not p["stockSuficiente"]]
            return productos

    def buscarProductoPorCodigo(self, codigo_barras):
        with SessionLocal() as s:
            p = s.query(Producto).filter(Producto.codigoBarras == (codigo_barras or "").strip()).first()
            return producto_a_dict(p) if p else None

    def crearProducto(self, id_categoria, codigo_barras, nombre, precio_venta, descripcion="",
                      stock_inicial=0, stock_minimo=5, ubicacion="Almacén general"):
        codigo, nombre = (codigo_barras or "").strip(), (nombre or "").strip()
        if not codigo or not nombre:
            raise ErrorNegocio("El código de barras y el nombre son obligatorios.")
        if int(stock_inicial) < 0 or int(stock_minimo) < 0:
            raise ErrorNegocio("El stock no puede ser negativo.")
        with SessionLocal() as s:
            if s.query(Producto).filter(Producto.codigoBarras == codigo).first():
                raise ErrorNegocio(f"Ya existe un producto con el código '{codigo}'.")
            if not s.get(Categoria, int(id_categoria)):
                raise ErrorNegocio("La categoría no existe.")
            p = Producto(codigoBarras=codigo, nombre=nombre, descripcion=(descripcion or "").strip(),
                         estado=True, idCategoria=int(id_categoria))
            p.actualizarPrecio(precio_venta)
            p.inventario = Inventario(cantidadActual=int(stock_inicial), stockMinimo=int(stock_minimo),
                                      ubicacion=(ubicacion or "Almacén general").strip())
            s.add(p); s.commit()
            return p.idProducto

    def actualizarPrecio(self, id_producto, precio):
        with SessionLocal() as s:
            p = s.get(Producto, int(id_producto))
            if not p:
                raise ErrorNegocio("Producto no encontrado.")
            p.actualizarPrecio(precio)
            s.commit()
            return producto_a_dict(p)

    def ajustarStock(self, id_producto, cantidad, operacion):
        """operacion: 'aumentar' (aumentarStock) o 'reducir' (reducirStock)."""
        with SessionLocal() as s:
            p = s.get(Producto, int(id_producto))
            if not p or not p.inventario:
                raise ErrorNegocio("Producto no encontrado.")
            if operacion == "aumentar":
                p.inventario.aumentarStock(cantidad)
            elif operacion == "reducir":
                p.inventario.reducirStock(cantidad)
            else:
                raise ErrorNegocio("Operación no válida.")
            s.commit()
            return producto_a_dict(p)

    def cambiarEstadoProducto(self, id_producto, estado):
        """Actualiza el atributo Producto.estado (True = activo, se puede vender; False = inactivo)."""
        with SessionLocal() as s:
            p = s.get(Producto, int(id_producto))
            if not p:
                raise ErrorNegocio("Producto no encontrado.")
            p.estado = bool(estado)
            s.commit()
            return producto_a_dict(p)

    def consultarStock(self, id_producto):
        with SessionLocal() as s:
            p = s.get(Producto, int(id_producto))
            return p.consultarStock() if p else 0

    def obtenerProducto(self, session, id_producto):
        """Para Compras y Ventas: devuelve el Producto dentro de su misma transacción."""
        p = session.get(Producto, int(id_producto))
        if not p or not p.estado:
            raise ErrorNegocio(f"El producto {id_producto} no existe o está inactivo.")
        return p


gestion_inventario = GestionInventario()
