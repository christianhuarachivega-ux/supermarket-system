"""Componente «Gestión de Clientes» — provee IClientes (la requiere Gestión de Ventas)."""
from capa_persistencia.acceso_datos import SessionLocal
from capa_negocio.comun import ErrorNegocio, validar_telefono, validar_correo
from capa_negocio.interfaces import IClientes
from capa_negocio.gestion_clientes.modelos import Cliente


def cliente_a_dict(c: Cliente) -> dict:
    return {"idCliente": c.idCliente, "nombre": c.nombre, "telefono": c.telefono or "", "correo": c.correo or ""}


class GestionClientes(IClientes):
    def listarClientes(self, busqueda=None):
        with SessionLocal() as s:
            q = s.query(Cliente)
            if busqueda:
                f = f"%{busqueda.strip()}%"
                q = q.filter(Cliente.nombre.ilike(f) | Cliente.telefono.ilike(f))
            return [cliente_a_dict(c) for c in q.order_by(Cliente.nombre)]

    def registrarCliente(self, nombre, telefono="", correo=""):
        if not (nombre or "").strip():
            raise ErrorNegocio("El nombre del cliente es obligatorio.")
        telefono, correo = validar_telefono(telefono), validar_correo(correo)
        with SessionLocal() as s:
            c = Cliente(nombre="-")
            c.actualizarDatos(nombre=nombre, telefono=telefono or "", correo=correo or "")
            s.add(c); s.commit()
            return cliente_a_dict(c)

    def actualizarDatosCliente(self, id_cliente, nombre, telefono, correo):
        telefono, correo = validar_telefono(telefono), validar_correo(correo)
        with SessionLocal() as s:
            c = s.get(Cliente, int(id_cliente))
            if not c:
                raise ErrorNegocio("Cliente no encontrado.")
            try:
                c.actualizarDatos(nombre=nombre, telefono=telefono, correo=correo)
            except ValueError as e:
                raise ErrorNegocio(str(e))
            s.commit()
            return cliente_a_dict(c)

    def obtenerCliente(self, session, id_cliente):
        if not id_cliente:
            return None                       # multiplicidad 0..1: la venta puede no tener cliente
        c = session.get(Cliente, int(id_cliente))
        if not c:
            raise ErrorNegocio("Cliente no encontrado.")
        return c


gestion_clientes = GestionClientes()
