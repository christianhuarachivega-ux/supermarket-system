"""
Componente: Acceso a Datos  (Capa de Persistencia)
Diagrama de Componentes: «component» Acceso a Datos  ──consulta / guarda──►  Base de Datos SuperMarket System
Diagrama de Despliegue:  artefacto «Base de Datos» dentro del «executionEnvironment» Gestor de Base de Datos.

Todos los componentes del negocio guardan y recuperan su información a través de este módulo.
"""
import os
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker, declarative_base

# La ruta se puede cambiar con la variable de entorno SUPERMARKET_DB (las pruebas usan una base aparte).
CARPETA_SISTEMA = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RUTA_BD = os.environ.get("SUPERMARKET_DB", os.path.join(CARPETA_SISTEMA, "supermarket.db"))

# timeout: si otra caja está guardando, se espera hasta 15 s en lugar de fallar.
engine = create_engine(f"sqlite:///{RUTA_BD}", connect_args={"check_same_thread": False, "timeout": 15})


@event.listens_for(engine, "connect")
def _configurar_conexion(conexion, _):
    """Claves foráneas activas y transacciones controladas por SQLAlchemy (ver _iniciar_transaccion)."""
    conexion.isolation_level = None
    cursor = conexion.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


@event.listens_for(engine, "begin")
def _iniciar_transaccion(conexion):
    """BEGIN IMMEDIATE: cuando varias cajas guardan a la vez, lo hacen una después de otra.
    Así dos ventas simultáneas del último producto no pueden dejar el stock en negativo."""
    conexion.exec_driver_sql("BEGIN IMMEDIATE")


SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
Base = declarative_base()

# Columnas que se agregaron después de la primera versión: si la base ya existía, se crean sin borrar datos.
COLUMNAS_NUEVAS = {"empleado": [("usuario", "VARCHAR(50)"), ("contrasena", "VARCHAR(255)")]}


def _migrar(conexion):
    for tabla, columnas in COLUMNAS_NUEVAS.items():
        existentes = {fila[1] for fila in conexion.exec_driver_sql(f"PRAGMA table_info({tabla})")}
        for nombre, tipo in columnas:
            if nombre not in existentes:
                conexion.exec_driver_sql(f"ALTER TABLE {tabla} ADD COLUMN {nombre} {tipo}")
    conexion.exec_driver_sql("CREATE UNIQUE INDEX IF NOT EXISTS ix_empleado_usuario ON empleado (usuario)")


def inicializar_bd():
    """Crea las 13 tablas (una por clase del diagrama de clases) si todavía no existen."""
    import capa_negocio  # noqa: F401  (registra las 13 clases de los 6 módulos)
    Base.metadata.create_all(bind=engine)
    with engine.begin() as conexion:
        _migrar(conexion)
