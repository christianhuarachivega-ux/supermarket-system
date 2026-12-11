"""Capa de Persistencia — paquete «Acceso a Datos» (Diagrama de Paquetes)."""
from capa_persistencia.acceso_datos import Base, SessionLocal, engine, inicializar_bd, RUTA_BD

__all__ = ["Base", "SessionLocal", "engine", "inicializar_bd", "RUTA_BD"]
