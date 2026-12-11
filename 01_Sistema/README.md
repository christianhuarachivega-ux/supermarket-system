# SuperMarket System

Sistema de gestión para supermercado: ventas con su pago, inventario, compras con aprobación de órdenes y personal.
Materia **INF422 – Ingeniería de Software I** · FINI · UAGRM.

## Cómo iniciarlo

### Opción 1 — Windows, con doble clic
1. Instale **Python 3.10 o superior** (marque *Add Python to PATH*).
2. Haga doble clic en **`iniciar_sistema.bat`**.
   - La primera vez instala Flask, SQLAlchemy y Waitress (necesita internet). Después funciona **sin internet**.
   - Prepara la base de datos y abre el navegador cuando el servidor está listo.

### Opción 2 — desde la terminal (por ejemplo, en VS Code), dentro de la carpeta `01_Sistema`
```
python -m pip install -r requirements.txt      (solo la primera vez)
python app.py
```
Si la base de datos está vacía, `app.py` carga solo los datos de demostración.
Luego abra `http://localhost:5000`. Para detenerlo: `CTRL + C`.

## Cuentas de demostración

| Usuario | Contraseña | Empleado | Cargo | Ve en el menú |
|---|---|---|---|---|
| `carlos` | `carlos123` | Carlos Pérez | Cajero | Registrar ventas · Inventario |
| `mariana` | `mariana123` | Mariana López | Administrador | Inventario · Compras · Aprobaciones · Empleados |
| `fernando` | `fernando123` | Fernando Ramos | Dueño | Inventario · Compras · Aprobaciones · Empleados |

El Dueño o el Administrador pueden crear empleados y cambiar usuarios y contraseñas en **Gestionar empleados**.
Las contraseñas se guardan cifradas. La sesión se cierra sola tras 30 minutos sin uso.

Para volver a los datos de demostración: cierre el servidor y ejecute **`reiniciar_datos.bat`**
(o `python datos_iniciales.py --reiniciar`).

Otras computadoras o celulares de la misma red entran con la dirección que muestra el servidor al iniciar
(línea «Desde otra PC de la LAN»).

## Qué hace cada actor (diagrama de casos de uso)

| Caso de uso | Empleado (Cajero) | Dueño/Administrador |
|---|:---:|:---:|
| Registrar ventas «include» Registrar pago | ✔ | |
| Consultar y actualizar inventario | ✔ | ✔ |
| Gestionar compras y órdenes de compra | | ✔ |
| Aprobar órdenes de compra | | ✔ |
| Gestionar empleados | | ✔ |

El interruptor **Detalles técnicos** (arriba a la derecha) muestra en cada pantalla las clases y métodos de los diagramas UML.

## Estructura (igual que los diagramas de paquetes y componentes)

```
app.py                         arranque del servidor (artefacto «SuperMarket System» del despliegue)
datos_iniciales.py             datos y cuentas de demostración (incluye la Venta N.º 1001 del diagrama de objetos)
capa_presentacion/             Capa de Presentación — componente «Interfaz de Usuario»
    interfaz_usuario.py        inicio de sesión y una pantalla por caso de uso; solo usa ICompras, IVentas e IEmpleados
    templates/                 pantallas
    static/                    estilos, lógica de la caja (ventas.js), comportamiento común (app.js) y Bootstrap local
capa_negocio/                  Capa de Negocio — 6 componentes con sus 13 clases
    interfaces.py              ICompras, IVentas, IInventario, IEmpleados, IClientes, IProveedores
    gestion_compras/           OrdenCompra, DetalleOrdenCompra, Compra, DetalleCompra
    gestion_ventas/            Venta, DetalleVenta, Pago
    gestion_inventario/        Categoria, Producto, Inventario
    gestion_empleados/         Empleado (con usuario y contrasena para iniciar sesión)
    gestion_clientes/          Cliente
    gestion_proveedores/       Proveedor
capa_persistencia/             Capa de Persistencia — componente «Acceso a Datos»
    acceso_datos.py            conexión con la Base de Datos (supermarket.db, SQLite)
pruebas/test_sistema.py        42 pruebas automáticas
```

## Pruebas

```
python -m unittest -v pruebas.test_sistema
```
Usan una base de datos temporal; no modifican `supermarket.db`.
