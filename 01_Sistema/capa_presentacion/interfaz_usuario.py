"""
Componente «Interfaz de Usuario» — POS y administración del sistema (Capa de Presentación).

Igual que en el Diagrama de Componentes, esta capa SOLO se comunica con:
  ⊂ ICompras  (Gestión de Compras)    ⊂ IVentas (Gestión de Ventas)    - - administra - -> Gestión de Empleados
Cada pantalla corresponde a un caso de uso del Diagrama de Casos de Uso:
  Registrar ventas «include» Registrar pago ........ Empleado (y el Cliente)
  Consultar y actualizar inventario ................ Empleado, Dueño/Administrador
  Gestionar compras y órdenes de compra ............ Dueño/Administrador (y el Proveedor)
  Aprobar órdenes de compra ........................ Dueño/Administrador
  Gestionar empleados .............................. Dueño/Administrador
Antes de cualquier caso de uso, el empleado inicia sesión con su usuario y contraseña (atributos de Empleado).
"""
import secrets
from functools import wraps
from flask import (Blueprint, render_template, request, redirect, url_for, session, flash, jsonify, abort, g,
                   current_app)
from capa_negocio.comun import ErrorNegocio, ACTOR_EMPLEADO, ACTOR_DUENO_ADMIN, CARGOS_VALIDOS
from capa_negocio.gestion_ventas import gestion_ventas        # IVentas
from capa_negocio.gestion_compras import gestion_compras      # ICompras
from capa_negocio.gestion_empleados import gestion_empleados  # IEmpleados (administra)

interfaz = Blueprint("interfaz", __name__)

CASOS_DE_USO = [  # (endpoint, nombre del caso de uso, ícono, actores unidos a ese caso de uso en el diagrama, módulo)
    ("interfaz.ventas", "Registrar ventas", "bi-cart3", (ACTOR_EMPLEADO,), "ventas"),
    ("interfaz.inventario", "Consultar y actualizar inventario", "bi-box-seam", (ACTOR_EMPLEADO, ACTOR_DUENO_ADMIN), "inventario"),
    ("interfaz.compras", "Gestionar compras y órdenes de compra", "bi-truck", (ACTOR_DUENO_ADMIN,), "compras"),
    ("interfaz.aprobaciones", "Aprobar órdenes de compra", "bi-patch-check", (ACTOR_DUENO_ADMIN,), "compras"),
    ("interfaz.empleados", "Gestionar empleados", "bi-people", (ACTOR_DUENO_ADMIN,), "empleados"),
]


# ----------------------------------------------------------------------------- sesión, actores y seguridad
def token_csrf():
    """Código secreto de la sesión que acompaña a cada formulario (protege contra envíos falsos)."""
    if "csrf" not in session:
        session["csrf"] = secrets.token_urlsafe(32)
    return session["csrf"]


@interfaz.before_app_request
def cargar_empleado():
    # lo escrito en un formulario que dio error se recupera una sola vez, en la pantalla que se abre a continuación
    g.previo = session.pop("previo", None) if request.method == "GET" and request.endpoint not in (None, "static", "favicon") else None
    g.empleado = gestion_empleados.obtenerEmpleado(session.get("idEmpleado"))
    if g.empleado and not g.empleado["estado"]:
        session.clear()
        g.empleado = None


@interfaz.before_app_request
def proteger_formularios():
    if request.method not in ("POST", "PUT", "PATCH", "DELETE"):
        return None
    if current_app.config.get("TESTING") and not current_app.config.get("CSRF_EN_PRUEBAS"):
        return None
    enviado = request.form.get("csrf") or request.headers.get("X-CSRF-Token") or ""
    if session.get("csrf") and secrets.compare_digest(enviado, session["csrf"]):
        return None
    if request.path.startswith("/api/"):
        return jsonify({"ok": False, "error": "La página caducó por seguridad. Recárguela e intente de nuevo."}), 400
    flash("La página caducó por seguridad. Vuelva a intentarlo.", "warning")
    return redirect(request.referrer or url_for("interfaz.entrar"))


@interfaz.app_context_processor
def datos_comunes():
    actor = g.empleado["actor"] if g.get("empleado") else None
    es_admin = actor == ACTOR_DUENO_ADMIN
    menu = [c for c in CASOS_DE_USO if actor in c[3]]
    return {"empleado": g.get("empleado"), "es_admin": es_admin, "menu": menu, "csrf_token": token_csrf, "previo": previo}


class Previo:
    """Lo que el usuario escribió en un formulario que dio error (para no tener que escribirlo de nuevo)."""
    def __init__(self, datos=None):
        self.activo = datos is not None
        self.datos = datos or {}

    def v(self, campo, defecto=""):
        valores = self.datos.get(campo)
        return valores[0] if valores else ("" if self.activo else defecto)

    def lista(self, campo):
        return self.datos.get(campo, [])


def previo(formulario):
    p = g.get("previo")
    return Previo(p["datos"]) if p and p.get("form") == formulario else Previo()


@interfaz.after_app_request
def sin_copias_guardadas(respuesta):
    """Las pantallas no se guardan en el navegador: después de «Salir», el botón «atrás» ya no muestra datos."""
    if request.endpoint not in ("static", "favicon"):
        respuesta.headers["Cache-Control"] = "no-store"
    return respuesta


def requiere_empleado(vista):
    @wraps(vista)
    def envoltura(*a, **k):
        if not g.empleado:
            return redirect(url_for("interfaz.entrar"))
        return vista(*a, **k)
    return envoltura


def requiere_actor_empleado(vista):
    """Registrar ventas: en el diagrama de casos de uso solo está unido al actor Empleado."""
    @wraps(vista)
    @requiere_empleado
    def envoltura(*a, **k):
        if g.empleado["actor"] != ACTOR_EMPLEADO:
            abort(403)
        return vista(*a, **k)
    return envoltura


def pantalla_inicial():
    """Primer caso de uso del actor: Empleado → Registrar ventas; Dueño/Administrador → Consultar inventario."""
    actor = g.empleado["actor"] if g.get("empleado") else None
    return url_for(next(c[0] for c in CASOS_DE_USO if actor in c[3])) if actor else url_for("interfaz.entrar")


def requiere_dueno_admin(vista):
    @wraps(vista)
    @requiere_empleado
    def envoltura(*a, **k):
        if g.empleado["actor"] != ACTOR_DUENO_ADMIN:
            abort(403)
        return vista(*a, **k)
    return envoltura


def ejecutar(accion, exito, tecnico=None, formulario=None):
    """Ejecuta una acción del negocio y muestra el resultado en lenguaje normal.
    'tecnico' es el detalle UML (método del diagrama) que solo se ve con «Detalles técnicos» activado.
    'formulario': si hay error, se guarda lo escrito (sin contraseñas) para volver a mostrarlo."""
    try:
        resultado = accion()
        flash(exito if isinstance(exito, str) else exito(resultado), "success")
        if tecnico:
            flash(tecnico, "uml")
        return resultado
    except (ErrorNegocio, ValueError, KeyError) as e:
        flash(str(e), "danger")
        if formulario:
            session["previo"] = {"form": formulario, "datos": {k: v for k, v in request.form.lists()
                                                               if k not in ("csrf", "contrasena")}}
        return None


def bs(valor):
    """Formato boliviano: Bs 1.234,50"""
    return f"Bs {float(valor or 0):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def json_error(e, codigo=400):
    return jsonify({"ok": False, "error": str(e)}), codigo


@interfaz.app_errorhandler(403)
def prohibido(_):
    return render_template("prohibido.html"), 403


# ----------------------------------------------------------------------------- iniciar / cerrar sesión
@interfaz.route("/")
def inicio():
    return redirect(pantalla_inicial())


@interfaz.route("/entrar", methods=["GET", "POST"])
def entrar():
    if g.empleado and request.method == "GET":
        return redirect(pantalla_inicial())
    usuario = ""
    if request.method == "POST":
        usuario = (request.form.get("usuario") or "").strip()
        try:
            e = gestion_empleados.autenticar(usuario, request.form.get("contrasena", ""))
        except ErrorNegocio as error:
            flash(str(error), "danger")
        else:
            session.clear()
            session.permanent = True
            session["idEmpleado"] = e["idEmpleado"]
            g.empleado = e
            flash(f"Bienvenido(a), {e['nombre']}.", "success")
            return redirect(pantalla_inicial())
    return render_template("entrar.html", usuario=usuario)


@interfaz.route("/salir")
def salir():
    session.clear()
    flash("Sesión cerrada correctamente.", "info")
    return redirect(url_for("interfaz.entrar"))


# ----------------------------------------------------------------------------- Registrar ventas «include» Registrar pago
@interfaz.route("/ventas")
@requiere_actor_empleado
def ventas():
    return render_template("ventas.html", categorias=gestion_ventas.categorias())


@interfaz.route("/api/catalogo")
@requiere_actor_empleado
def api_catalogo():
    return jsonify(gestion_ventas.catalogoProductos(request.args.get("busqueda"), request.args.get("categoria", type=int)))


@interfaz.route("/api/producto/<codigo>")
@requiere_actor_empleado
def api_producto_codigo(codigo):
    p = gestion_ventas.productoPorCodigo(codigo)
    return jsonify(p) if p else json_error(f"No existe un producto con el código '{codigo}'.", 404)


@interfaz.route("/api/clientes", methods=["GET", "POST"])
@requiere_actor_empleado
def api_clientes():
    if request.method == "GET":
        return jsonify(gestion_ventas.buscarClientes(request.args.get("busqueda")))
    d = request.get_json(force=True)
    try:
        return jsonify(gestion_ventas.registrarCliente(d.get("nombre"), d.get("telefono", ""), d.get("correo", ""))), 201
    except ErrorNegocio as e:
        return json_error(e)


@interfaz.route("/api/clientes/<int:id_cliente>", methods=["PUT"])
@requiere_actor_empleado
def api_cliente_actualizar(id_cliente):
    d = request.get_json(force=True)
    try:
        return jsonify(gestion_ventas.actualizarDatosCliente(id_cliente, d.get("nombre", ""), d.get("telefono", ""), d.get("correo", "")))
    except ErrorNegocio as e:
        return json_error(e)


@interfaz.route("/api/ventas", methods=["POST"])
@requiere_actor_empleado
def api_registrar_venta():
    d = request.get_json(force=True)
    try:
        venta = gestion_ventas.registrarVenta(g.empleado["idEmpleado"], d.get("idCliente"), d.get("items", []),
                                              d.get("metodoPago", "Efectivo"), d.get("montoPago", 0))
        return jsonify({"ok": True, "idVenta": venta["idVenta"], "total": venta["total"],
                        "cambio": venta["pago"]["cambio"]}), 201
    except (ErrorNegocio, ValueError, KeyError) as e:
        return json_error(e)


@interfaz.route("/ventas/<int:id_venta>")
@requiere_empleado   # comprobante: lo ve el Empleado al vender y el Dueño/Administrador desde consultarVentas()
def ticket(id_venta):
    venta = gestion_ventas.consultarVenta(id_venta)
    if not venta:
        abort(404)
    return render_template("ticket.html", venta=venta, actor_empleado=g.empleado["actor"] == ACTOR_EMPLEADO)


@interfaz.route("/ventas/<int:id_venta>/anular", methods=["POST"])
@requiere_dueno_admin
def anular_venta(id_venta):
    ejecutar(lambda: gestion_ventas.anularVenta(id_venta, g.empleado["idEmpleado"]),
             f"Venta N.º {id_venta} anulada. Los productos volvieron al inventario.",
             "Venta.cancelarVenta() → estado Cancelada · Inventario.aumentarStock() por producto")
    return redirect(url_for("interfaz.ticket", id_venta=id_venta))


# ----------------------------------------------------------------------------- Consultar y actualizar inventario
@interfaz.route("/inventario")
@requiere_empleado
def inventario():
    filtros = {"busqueda": request.args.get("busqueda", ""), "categoria": request.args.get("categoria", type=int),
               "bajo_minimo": request.args.get("bajo_minimo") == "1"}
    productos = gestion_compras.consultarInventario(filtros["busqueda"] or None, filtros["categoria"], filtros["bajo_minimo"],
                                                    incluir_inactivos=True)
    todos = gestion_compras.consultarInventario(incluir_inactivos=True)
    resumen = {"total": len(todos), "bajo": sum(1 for p in todos if p["estado"] and not p["stockSuficiente"]),
               "inactivos": sum(1 for p in todos if not p["estado"])}
    return render_template("inventario.html", productos=productos, categorias=gestion_compras.categorias(),
                           filtros=filtros, resumen=resumen)


@interfaz.route("/inventario/producto", methods=["POST"])
@requiere_empleado
def crear_producto():
    f = request.form
    ejecutar(lambda: gestion_compras.crearProducto(
        id_categoria=f.get("idCategoria", type=int), codigo_barras=f.get("codigoBarras"), nombre=f.get("nombre"),
        precio_venta=f.get("precioVenta"), descripcion=f.get("descripcion", ""), stock_inicial=f.get("stockInicial", 0, type=int),
        stock_minimo=f.get("stockMinimo", 5, type=int), ubicacion=f.get("ubicacion", "")),
        f"Producto «{(f.get('nombre') or '').strip()}» registrado en el inventario.", formulario="producto")
    return redirect(url_for("interfaz.inventario"))


@interfaz.route("/inventario/<int:id_producto>/precio", methods=["POST"])
@requiere_empleado
def actualizar_precio(id_producto):
    ejecutar(lambda: gestion_compras.actualizarPrecio(id_producto, request.form.get("precio")),
             lambda p: f"Nuevo precio de «{p['nombre']}»: {bs(p['precioVenta'])}.",
             "Producto.actualizarPrecio(precio)")
    return redirect(request.referrer or url_for("interfaz.inventario"))


@interfaz.route("/inventario/<int:id_producto>/stock", methods=["POST"])
@requiere_empleado
def ajustar_stock(id_producto):
    op = request.form.get("operacion")
    ejecutar(lambda: gestion_compras.ajustarStock(id_producto, request.form.get("cantidad", 0, type=int), op),
             lambda p: f"Stock de «{p['nombre']}» actualizado: ahora hay {p['cantidadActual']} unidades.",
             "Inventario.aumentarStock(cantidad)" if op == "aumentar" else "Inventario.reducirStock(cantidad)")
    return redirect(request.referrer or url_for("interfaz.inventario"))


@interfaz.route("/inventario/<int:id_producto>/estado", methods=["POST"])
@requiere_empleado
def cambiar_estado_producto(id_producto):
    activar = request.form.get("estado") == "1"
    ejecutar(lambda: gestion_compras.cambiarEstadoProducto(id_producto, activar),
             lambda p: f"«{p['nombre']}» " + ("vuelve a estar a la venta." if p["estado"]
                                               else "se retiró de la venta (inactivo)."),
             "Producto.estado = " + ("verdadero (activo)" if activar else "falso (inactivo)"))
    return redirect(request.referrer or url_for("interfaz.inventario"))


@interfaz.route("/inventario/categoria", methods=["POST"])
@requiere_empleado
def crear_categoria():
    ejecutar(lambda: gestion_compras.crearCategoria(request.form.get("nombre"), request.form.get("descripcion", "")),
             f"Categoría «{(request.form.get('nombre') or '').strip()}» registrada.", formulario="categoria")
    return redirect(url_for("interfaz.inventario"))


@interfaz.route("/inventario/categoria/<int:id_categoria>", methods=["POST"])
@requiere_empleado
def actualizar_categoria(id_categoria):
    ejecutar(lambda: gestion_compras.actualizarDescripcionCategoria(id_categoria, request.form.get("descripcion", "")),
             "Descripción de la categoría actualizada.", "Categoria.actualizarDescripcion()")
    return redirect(url_for("interfaz.inventario"))


# ----------------------------------------------------------------------------- Gestionar compras y órdenes de compra
@interfaz.route("/compras")
@requiere_dueno_admin
def compras():
    return render_template("compras.html", ordenes=gestion_compras.listarOrdenesCompra(),
                           compras=gestion_compras.listarCompras(), proveedores=gestion_compras.listarProveedores(),
                           productos=gestion_compras.consultarInventario(),
                           bajo_minimo={p["idProducto"] for p in gestion_compras.consultarInventario(solo_bajo_minimo=True)})


@interfaz.route("/compras/orden", methods=["POST"])
@requiere_dueno_admin
def crear_orden():
    f = request.form
    items = [{"idProducto": p, "cantidad": c, "costo": k}
             for p, c, k in zip(f.getlist("idProducto"), f.getlist("cantidad"), f.getlist("costo")) if p]
    o = ejecutar(lambda: gestion_compras.crearOrdenCompra(f.get("idProveedor", type=int), g.empleado["idEmpleado"], items),
                 lambda o: f"Orden de compra N.º {o['idOrdenCompra']} creada. Queda pendiente de aprobación.",
                 "OrdenCompra.agregarDetalle() · calcularTotal() · enviarAprobacion() → estado Pendiente", formulario="orden")
    return redirect(url_for("interfaz.compras") + ("" if o else "#nueva"))


@interfaz.route("/compras/orden/<int:id_orden>/recepcion", methods=["POST"])
@requiere_dueno_admin
def registrar_recepcion(id_orden):
    ejecutar(lambda: gestion_compras.registrarRecepcionCompra(id_orden, request.form.get("nroDocumento"), g.empleado["idEmpleado"]),
             lambda c: f"Compra N.º {c['idCompra']} registrada. El inventario aumentó y la orden N.º {id_orden} quedó completada.",
             "Compra.confirmarCompra() · Inventario.aumentarStock() por producto · OrdenCompra → Completada")
    return redirect(url_for("interfaz.compras"))


@interfaz.route("/compras/<int:id_compra>/anular", methods=["POST"])
@requiere_dueno_admin
def anular_compra(id_compra):
    ejecutar(lambda: gestion_compras.anularCompra(id_compra, g.empleado["idEmpleado"]),
             f"Compra N.º {id_compra} anulada. Sus productos se retiraron del inventario.",
             "Compra.cancelarCompra() → estado Cancelada · Inventario.reducirStock() por producto")
    return redirect(url_for("interfaz.compras") + "#compras")


@interfaz.route("/compras/proveedor", methods=["POST"])
@requiere_dueno_admin
def registrar_proveedor():
    f = request.form
    ejecutar(lambda: gestion_compras.registrarProveedor(f.get("nombre"), f.get("telefono", ""), f.get("correo", ""), f.get("direccion", "")),
             f"Proveedor «{(f.get('nombre') or '').strip()}» registrado.", formulario="proveedor")
    return redirect(url_for("interfaz.compras") + "#proveedores")


@interfaz.route("/compras/proveedor/<int:id_proveedor>", methods=["POST"])
@requiere_dueno_admin
def actualizar_proveedor(id_proveedor):
    f = request.form
    ejecutar(lambda: gestion_compras.actualizarDatosProveedor(id_proveedor, f.get("nombre", ""), f.get("telefono", ""),
                                                              f.get("correo", ""), f.get("direccion", "")),
             "Datos del proveedor actualizados.", "Proveedor.actualizarDatos()", formulario=f"proveedor-{id_proveedor}")
    return redirect(url_for("interfaz.compras") + "#proveedores")


# ----------------------------------------------------------------------------- Aprobar órdenes de compra
@interfaz.route("/aprobaciones")
@requiere_dueno_admin
def aprobaciones():
    return render_template("aprobaciones.html", pendientes=gestion_compras.listarOrdenesCompra("Pendiente"),
                           decididas=[o for o in gestion_compras.listarOrdenesCompra() if o["aprueba"]][:10])


@interfaz.route("/aprobaciones/<int:id_orden>/<decision>", methods=["POST"])
@requiere_dueno_admin
def decidir_orden(id_orden, decision):
    if decision == "aprobar":
        ejecutar(lambda: gestion_compras.aprobarOrdenCompra(id_orden, g.empleado["idEmpleado"]),
                 f"Orden N.º {id_orden} aprobada. Ya se puede recibir la compra cuando llegue el proveedor.",
                 "OrdenCompra.aprobar() → estado Aprobada")
    elif decision == "rechazar":
        ejecutar(lambda: gestion_compras.rechazarOrdenCompra(id_orden, g.empleado["idEmpleado"]),
                 f"Orden N.º {id_orden} rechazada.", "OrdenCompra.rechazar() → estado Rechazada")
    else:
        abort(404)
    return redirect(url_for("interfaz.aprobaciones"))


# ----------------------------------------------------------------------------- Gestionar empleados
@interfaz.route("/empleados")
@requiere_dueno_admin
def empleados():
    ver = request.args.get("ver", type=int)
    seleccionado = gestion_empleados.obtenerEmpleado(ver) if ver else None
    return render_template("empleados.html", empleados=gestion_empleados.listarEmpleados(), cargos=CARGOS_VALIDOS,
                           seleccionado=seleccionado,
                           sus_ventas=gestion_empleados.consultarVentas(ver) if seleccionado else [],
                           sus_compras=gestion_empleados.consultarCompras(ver) if seleccionado else [])


@interfaz.route("/empleados", methods=["POST"])
@requiere_dueno_admin
def registrar_empleado():
    f = request.form
    e = ejecutar(lambda: gestion_empleados.registrarEmpleado(f.get("nombre"), f.get("cargo"), f.get("telefono", ""),
                                                             f.get("usuario", ""), f.get("contrasena", "")),
                 lambda e: f"Empleado «{e['nombre']}» registrado. Ya puede entrar con el usuario «{e['usuario']}».",
                 formulario="empleado")
    return redirect(url_for("interfaz.empleados", ver=e["idEmpleado"]) if e else url_for("interfaz.empleados"))


@interfaz.route("/empleados/<int:id_empleado>", methods=["POST"])
@requiere_dueno_admin
def actualizar_empleado(id_empleado):
    f = request.form
    ejecutar(lambda: gestion_empleados.actualizarEmpleado(id_empleado, f.get("nombre", ""), f.get("cargo", ""),
                                                          f.get("telefono", ""), f.get("estado") == "1",
                                                          f.get("usuario") or None, f.get("contrasena") or None),
             "Datos del empleado actualizados." + (" La contraseña se cambió." if f.get("contrasena") else ""),
             formulario=f"empleado-{id_empleado}")
    return redirect(url_for("interfaz.empleados", ver=id_empleado))
