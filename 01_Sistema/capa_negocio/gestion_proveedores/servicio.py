"""Componente «Gestión de Proveedores» — provee IProveedores (la requiere Gestión de Compras)."""
from capa_persistencia.acceso_datos import SessionLocal
from capa_negocio.comun import ErrorNegocio, validar_telefono, validar_correo
from capa_negocio.interfaces import IProveedores
from capa_negocio.gestion_proveedores.modelos import Proveedor


def proveedor_a_dict(p: Proveedor) -> dict:
    return {"idProveedor": p.idProveedor, "nombre": p.nombre, "telefono": p.telefono or "",
            "correo": p.correo or "", "direccion": p.direccion or ""}


class GestionProveedores(IProveedores):
    def listarProveedores(self):
        with SessionLocal() as s:
            return [proveedor_a_dict(p) for p in s.query(Proveedor).order_by(Proveedor.nombre)]

    def registrarProveedor(self, nombre, telefono="", correo="", direccion=""):
        if not (nombre or "").strip():
            raise ErrorNegocio("El nombre del proveedor es obligatorio.")
        telefono, correo = validar_telefono(telefono), validar_correo(correo)
        with SessionLocal() as s:
            p = Proveedor(nombre="-")
            p.actualizarDatos(nombre=nombre, telefono=telefono or "", correo=correo or "", direccion=direccion or "")
            s.add(p); s.commit()
            return proveedor_a_dict(p)

    def actualizarDatosProveedor(self, id_proveedor, nombre, telefono, correo, direccion):
        telefono, correo = validar_telefono(telefono), validar_correo(correo)
        with SessionLocal() as s:
            p = s.get(Proveedor, int(id_proveedor))
            if not p:
                raise ErrorNegocio("Proveedor no encontrado.")
            try:
                p.actualizarDatos(nombre=nombre, telefono=telefono, correo=correo, direccion=direccion)
            except ValueError as e:
                raise ErrorNegocio(str(e))
            s.commit()
            return proveedor_a_dict(p)

    def obtenerProveedor(self, session, id_proveedor):
        p = session.get(Proveedor, int(id_proveedor)) if id_proveedor else None
        if not p:
            raise ErrorNegocio("Debe seleccionar un proveedor válido.")
        return p


gestion_proveedores = GestionProveedores()
