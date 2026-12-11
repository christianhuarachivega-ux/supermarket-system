"""
Utilidades comunes de la Capa de Negocio (no son clases del modelo).
- DINERO: tipo de dato 'decimal' del diagrama de clases (dos decimales, sin errores de redondeo).
- Reglas de cargo para los dos actores del diagrama de casos de uso.
"""
from decimal import Decimal, ROUND_HALF_UP
from sqlalchemy import Numeric

DINERO = Numeric(10, 2, asdecimal=True)

# Actores del diagrama de casos de uso
ACTOR_EMPLEADO = "Empleado"
ACTOR_DUENO_ADMIN = "Dueño/Administrador"
CARGOS_DUENO_ADMIN = ("Dueño", "Administrador")
CARGOS_VALIDOS = ("Cajero", "Administrador", "Dueño")


def dinero(valor) -> Decimal:
    """Convierte cualquier número a decimal con 2 decimales (Bs)."""
    if isinstance(valor, Decimal):
        d = valor
    else:
        d = Decimal(str(valor if valor not in (None, "") else 0))
    return d.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def actor_de_cargo(cargo: str) -> str:
    """Traduce el atributo 'cargo' de Empleado al actor del diagrama de casos de uso."""
    return ACTOR_DUENO_ADMIN if cargo in CARGOS_DUENO_ADMIN else ACTOR_EMPLEADO


class ErrorNegocio(ValueError):
    """Error de una regla del negocio (se muestra al usuario tal cual)."""


# ---------------------------------------------------------------- validaciones de datos escritos por el usuario
import re as _re

_TELEFONO = _re.compile(r"^[0-9+()\-\s]{6,20}$")
_CORREO = _re.compile(r"^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$")
_USUARIO = _re.compile(r"^[a-z0-9._]{3,30}$")
LARGO_MINIMO_CONTRASENA = 6


def validar_telefono(telefono: str) -> str:
    telefono = (telefono or "").strip()
    if telefono and not _TELEFONO.match(telefono):
        raise ErrorNegocio("El teléfono solo puede tener números, espacios y los signos + - ( ) (de 6 a 20 caracteres).")
    return telefono


def validar_correo(correo: str) -> str:
    correo = (correo or "").strip()
    if correo and not _CORREO.match(correo):
        raise ErrorNegocio("El correo no es válido. Ejemplo: nombre@correo.com")
    return correo


def validar_usuario(usuario: str) -> str:
    usuario = (usuario or "").strip().lower()
    if not _USUARIO.match(usuario):
        raise ErrorNegocio("El usuario debe tener de 3 a 30 caracteres: letras minúsculas, números, punto o guion bajo.")
    return usuario


def validar_contrasena(contrasena: str) -> str:
    if len(contrasena or "") < LARGO_MINIMO_CONTRASENA:
        raise ErrorNegocio(f"La contraseña debe tener al menos {LARGO_MINIMO_CONTRASENA} caracteres.")
    return contrasena
