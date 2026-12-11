"""
Componente «Gestión de Empleados» — provee IEmpleados.
Caso de uso: Gestionar empleados (actor: Dueño/Administrador).
También valida el inicio de sesión con los atributos 'usuario' y 'contrasena' de la clase Empleado.
"""
from werkzeug.security import generate_password_hash, check_password_hash
from capa_persistencia.acceso_datos import SessionLocal
from capa_negocio.comun import (ErrorNegocio, CARGOS_DUENO_ADMIN, CARGOS_VALIDOS, actor_de_cargo,
                                validar_telefono, validar_usuario, validar_contrasena)
from capa_negocio.interfaces import IEmpleados
from capa_negocio.gestion_empleados.modelos import Empleado

METODO_CIFRADO = "pbkdf2:sha256"
MENSAJE_ACCESO_INCORRECTO = "Usuario o contraseña incorrectos."


def cifrar(contrasena: str) -> str:
    """Devuelve la contraseña cifrada (hash). Es lo único que se guarda en la base de datos."""
    return generate_password_hash(contrasena, method=METODO_CIFRADO)


def empleado_a_dict(e: Empleado) -> dict:
    return {"idEmpleado": e.idEmpleado, "nombre": e.nombre, "cargo": e.cargo, "telefono": e.telefono or "",
            "estado": bool(e.estado), "actor": actor_de_cargo(e.cargo), "usuario": e.usuario or ""}


class GestionEmpleados(IEmpleados):
    def listarEmpleados(self, solo_activos=False):
        with SessionLocal() as s:
            q = s.query(Empleado)
            if solo_activos:
                q = q.filter(Empleado.estado.is_(True))
            return [empleado_a_dict(e) for e in q.order_by(Empleado.nombre)]

    def obtenerEmpleado(self, id_empleado):
        with SessionLocal() as s:
            e = s.get(Empleado, int(id_empleado)) if id_empleado else None
            return empleado_a_dict(e) if e else None

    # ------------------------------------------------------------------ inicio de sesión
    def autenticar(self, usuario, contrasena):
        """Devuelve el empleado si el usuario y la contraseña son correctos y está activo."""
        usuario = (usuario or "").strip().lower()
        with SessionLocal() as s:
            e = s.query(Empleado).filter(Empleado.usuario == usuario).first() if usuario else None
            if not e or not e.contrasena or not check_password_hash(e.contrasena, contrasena or ""):
                raise ErrorNegocio(MENSAJE_ACCESO_INCORRECTO)
            if not e.estado:
                raise ErrorNegocio("Su cuenta está inactiva. Consulte con el Dueño o el Administrador.")
            return empleado_a_dict(e)

    def _usuario_libre(self, s, usuario, id_empleado=None):
        otro = s.query(Empleado).filter(Empleado.usuario == usuario).first()
        if otro and otro.idEmpleado != id_empleado:
            raise ErrorNegocio(f"El usuario '{usuario}' ya está en uso. Elija otro.")

    # ------------------------------------------------------------------ Gestionar empleados
    def registrarEmpleado(self, nombre, cargo, telefono="", usuario="", contrasena=""):
        nombre, cargo = (nombre or "").strip(), (cargo or "").strip()
        if not nombre:
            raise ErrorNegocio("El nombre del empleado es obligatorio.")
        if cargo not in CARGOS_VALIDOS:
            raise ErrorNegocio(f"Cargo no válido. Use: {', '.join(CARGOS_VALIDOS)}.")
        telefono = validar_telefono(telefono)
        usuario, contrasena = validar_usuario(usuario), validar_contrasena(contrasena)
        with SessionLocal() as s:
            self._usuario_libre(s, usuario)
            e = Empleado(nombre=nombre, cargo=cargo, telefono=telefono, estado=True,
                         usuario=usuario, contrasena=cifrar(contrasena))
            s.add(e); s.commit()
            return empleado_a_dict(e)

    def actualizarEmpleado(self, id_empleado, nombre, cargo, telefono, estado, usuario=None, contrasena=None):
        """'usuario' y 'contrasena' son opcionales: si se dejan vacíos, se conservan los actuales."""
        if cargo not in CARGOS_VALIDOS:
            raise ErrorNegocio(f"Cargo no válido. Use: {', '.join(CARGOS_VALIDOS)}.")
        telefono = validar_telefono(telefono)
        with SessionLocal() as s:
            e = s.get(Empleado, int(id_empleado))
            if not e:
                raise ErrorNegocio("Empleado no encontrado.")
            if not (nombre or "").strip():
                raise ErrorNegocio("El nombre del empleado es obligatorio.")
            quedaria_sin_admin = (e.cargo in CARGOS_DUENO_ADMIN and e.estado and
                                  (cargo not in CARGOS_DUENO_ADMIN or not estado) and
                                  s.query(Empleado).filter(Empleado.cargo.in_(CARGOS_DUENO_ADMIN),
                                                           Empleado.estado.is_(True)).count() <= 1)
            if quedaria_sin_admin:
                raise ErrorNegocio("Debe quedar al menos un Dueño o Administrador activo.")
            if usuario:
                usuario = validar_usuario(usuario)
                self._usuario_libre(s, usuario, e.idEmpleado)
                e.usuario = usuario
            if contrasena:
                e.contrasena = cifrar(validar_contrasena(contrasena))
            e.nombre, e.cargo, e.telefono, e.estado = nombre.strip(), cargo, telefono, bool(estado)
            s.commit()
            return empleado_a_dict(e)

    def consultarVentas(self, id_empleado):
        with SessionLocal() as s:
            e = s.get(Empleado, int(id_empleado))
            if not e:
                raise ErrorNegocio("Empleado no encontrado.")
            return [{"idVenta": v.idVenta, "fechaHora": v.fechaHora, "total": float(v.total), "estado": v.estado,
                     "cliente": v.cliente.nombre if v.cliente else "Sin cliente"} for v in e.consultarVentas()]

    def consultarCompras(self, id_empleado):
        with SessionLocal() as s:
            e = s.get(Empleado, int(id_empleado))
            if not e:
                raise ErrorNegocio("Empleado no encontrado.")
            return [{"idOrdenCompra": o.idOrdenCompra, "fechaSolicitud": o.fechaSolicitud, "estado": o.estado,
                     "totalEstimado": float(o.totalEstimado), "proveedor": o.proveedor.nombre,
                     "rol": "Solicitó" if o.idEmpleadoSolicita == e.idEmpleado else "Aprobó/Rechazó"}
                    for o in e.consultarCompras()]

    def validarEmpleado(self, session, id_empleado, solo_dueno_admin=False, solo_empleado=False):
        """Para Compras y Ventas: verifica que el empleado exista, esté activo y tenga el cargo necesario."""
        e = session.get(Empleado, int(id_empleado)) if id_empleado else None
        if not e or not e.estado:
            raise ErrorNegocio("Empleado no válido o inactivo.")
        if solo_dueno_admin and e.cargo not in CARGOS_DUENO_ADMIN:
            raise ErrorNegocio(f"El cargo '{e.cargo}' no puede realizar esta acción: es exclusiva del Dueño/Administrador.")
        if solo_empleado and e.cargo in CARGOS_DUENO_ADMIN:
            raise ErrorNegocio("Registrar ventas corresponde al actor Empleado (diagrama de casos de uso).")
        return e


gestion_empleados = GestionEmpleados()
