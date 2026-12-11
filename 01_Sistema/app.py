"""
SuperMarket System — arranque del servidor.
Diagrama de Despliegue: este programa es el «artifact» SuperMarket System que corre en el
«executionEnvironment» Entorno de Ejecución del Servidor, dentro del «device» Servidor Local del Supermercado.
La Terminal POS / PC de Administración lo usa desde el navegador por la red local (LAN).

Uso:  python app.py                      inicia el servidor
      python app.py --abrir-navegador    además abre el navegador cuando el servidor ya responde
"""
import os
import sys
import socket
import secrets
import threading
import time
import urllib.request
import webbrowser
from datetime import timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

try:
    import flask  # noqa: F401
    import sqlalchemy  # noqa: F401
except ImportError as falta:
    print("=" * 62)
    print(f" Falta instalar una librería: {falta.name}")
    print(" Ejecute una sola vez, dentro de la carpeta 01_Sistema:")
    print("     python -m pip install -r requirements.txt")
    print(" y luego vuelva a iniciar con:  python app.py")
    print("=" * 62)
    sys.exit(1)

from flask import Flask, render_template, send_from_directory
from capa_persistencia import inicializar_bd
from capa_persistencia.acceso_datos import RUTA_BD
from capa_presentacion.interfaz_usuario import interfaz

CARPETA = os.path.dirname(os.path.abspath(__file__))
MINUTOS_SIN_USO = 30          # la sesión se cierra sola después de este tiempo sin actividad


def clave_secreta():
    """Clave propia de cada instalación (se crea una sola vez junto a la base de datos)."""
    if os.environ.get("SUPERMARKET_CLAVE"):
        return os.environ["SUPERMARKET_CLAVE"]
    ruta = os.path.join(os.path.dirname(RUTA_BD), "supermarket.clave")
    if not os.path.exists(ruta):
        with open(ruta, "w", encoding="utf-8") as f:
            f.write(secrets.token_hex(32))
    with open(ruta, encoding="utf-8") as f:
        return f.read().strip()


def crear_app():
    app = Flask(__name__, template_folder="capa_presentacion/templates", static_folder="capa_presentacion/static")
    app.config.update(
        SECRET_KEY=clave_secreta(),
        PERMANENT_SESSION_LIFETIME=timedelta(minutes=MINUTOS_SIN_USO),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
    )
    inicializar_bd()
    app.register_blueprint(interfaz)

    @app.template_filter("bs")
    def formato_bs(valor):
        return f"Bs {float(valor or 0):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")

    @app.template_filter("fecha")
    def formato_fecha(valor):
        return valor.strftime("%d/%m/%Y %H:%M") if valor else ""

    @app.route("/favicon.ico")
    def favicon():
        return send_from_directory(os.path.join(app.static_folder, "img"), "favicon.svg", mimetype="image/svg+xml")

    @app.errorhandler(404)
    def no_encontrado(_):
        return render_template("error.html", codigo=404, titulo="Página no encontrada",
                               mensaje="La dirección que escribió no existe en el sistema."), 404

    @app.errorhandler(405)
    def no_permitido(_):
        return render_template("error.html", codigo=405, titulo="Acción no disponible",
                               mensaje="Esta acción no se puede realizar desde aquí."), 405

    @app.errorhandler(500)
    def error_interno(_):
        return render_template("error.html", codigo=500, titulo="Ocurrió un problema",
                               mensaje="El sistema no pudo completar la acción. Intente de nuevo; si continúa, "
                                       "reinicie el servidor."), 500

    return app


app = crear_app()


def ip_de_la_red_local():
    """Dirección de este servidor en la red local (LAN), para que las otras PC lo encuentren."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.254.254.254", 1))   # no envía datos: solo elige la tarjeta de red de salida
        ip = s.getsockname()[0]
    except OSError:
        try:
            ip = socket.gethostbyname(socket.gethostname())
        except OSError:
            ip = "127.0.0.1"
    finally:
        s.close()
    return ip if not ip.startswith("127.") else "IP-del-servidor (vea ipconfig)"


def abrir_navegador_cuando_este_listo(puerto):
    """Espera a que el servidor responda y recién entonces abre el navegador."""
    direccion = f"http://localhost:{puerto}"
    for _ in range(60):
        try:
            urllib.request.urlopen(direccion + "/entrar", timeout=1)
            webbrowser.open(direccion)
            return
        except OSError:
            time.sleep(0.5)


if __name__ == "__main__":
    puerto = int(os.environ.get("PORT", 5000))
    import datos_iniciales
    if datos_iniciales.cargar_si_esta_vacia():
        print(" La base de datos estaba vacía: se cargaron los datos de demostración.")
    print("=" * 62)
    print(" SuperMarket System — servidor local del supermercado")
    print(f"  En este equipo:            http://localhost:{puerto}")
    print(f"  Desde otra PC de la LAN:   http://{ip_de_la_red_local()}:{puerto}")
    print("  Para detenerlo presione CTRL + C")
    print("=" * 62)
    if "--abrir-navegador" in sys.argv:
        threading.Thread(target=abrir_navegador_cuando_este_listo, args=(puerto,), daemon=True).start()
    print("  Cuentas de demostración: carlos / carlos123 · mariana / mariana123 · fernando / fernando123")
    try:
        from waitress import serve        # servidor para varias cajas a la vez
    except ImportError:                    # si Waitress no está instalado, se usa el servidor de Flask
        print(" Aviso: falta la librería Waitress (servidor para varias cajas a la vez).")
        print(" El sistema funciona igual; para instalarla ejecute:  python -m pip install -r requirements.txt")
        print(" Servidor listo. Puede usar el sistema.")
        import logging
        logging.getLogger("werkzeug").setLevel(logging.ERROR)   # oculta el aviso en inglés del servidor de pruebas de Flask
        import flask.cli
        flask.cli.show_server_banner = lambda *a, **k: None
        app.run(host="0.0.0.0", port=puerto, debug=False)
    else:
        print(" Servidor listo. Puede usar el sistema.")
        serve(app, host="0.0.0.0", port=puerto, threads=8, ident="SuperMarket System")
