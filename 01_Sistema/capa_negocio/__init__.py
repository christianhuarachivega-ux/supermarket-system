"""
Capa de Negocio — los 6 paquetes/componentes del negocio con sus 13 clases:
  Gestión de Compras      : OrdenCompra, DetalleOrdenCompra, Compra, DetalleCompra   (provee ICompras)
  Gestión de Ventas       : Venta, DetalleVenta, Pago                                (provee IVentas)
  Gestión de Inventario   : Categoria, Producto, Inventario                          (provee IInventario)
  Gestión de Empleados    : Empleado                                                 (provee IEmpleados)
  Gestión de Clientes     : Cliente                                                  (provee IClientes)
  Gestión de Proveedores  : Proveedor                                                (provee IProveedores)
"""
from capa_negocio.gestion_inventario import Categoria, Producto, Inventario, gestion_inventario
from capa_negocio.gestion_empleados import Empleado, gestion_empleados
from capa_negocio.gestion_clientes import Cliente, gestion_clientes
from capa_negocio.gestion_proveedores import Proveedor, gestion_proveedores
from capa_negocio.gestion_ventas import Venta, DetalleVenta, Pago, gestion_ventas
from capa_negocio.gestion_compras import OrdenCompra, DetalleOrdenCompra, Compra, DetalleCompra, gestion_compras

CLASES = [Categoria, Producto, Inventario, Proveedor, Empleado, Cliente, OrdenCompra, DetalleOrdenCompra,
          Compra, DetalleCompra, Venta, DetalleVenta, Pago]
