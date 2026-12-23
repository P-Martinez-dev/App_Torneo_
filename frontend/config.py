import os
from dotenv import load_dotenv

load_dotenv()


def _leer_clave(nombre, valor_de_desarrollo):
    """Lee una clave secreta. En la compu de desarrollo, si falta, usa el
    valor de desarrollo. En Render (que define la variable RENDER sola) no:
    ese valor está a la vista en el repo público, así que arrancar con él
    es lo mismo que no tener clave. Se corta el arranque con un mensaje
    claro; el deploy falla y Render deja andando la versión anterior."""
    valor = (os.getenv(nombre) or "").strip()
    es_de_ejemplo = valor == valor_de_desarrollo or valor.startswith("cambiar-por")
    if os.getenv("RENDER") and (not valor or es_de_ejemplo):
        raise RuntimeError(
            f"Falta configurar {nombre} (o quedó el valor de ejemplo). "
            f"Cargala en Render: servicio -> Environment."
        )
    return valor or valor_de_desarrollo


class Config:
    """
    Configuración de la app Flask del frontend. Igual que en el backend,
    load_dotenv() corre antes que estas lecturas porque están en el mismo
    módulo, así que es seguro leerlas acá arriba (a diferencia de
    API_BASE_URL usado dentro de los repositories, que se lee por función
    en el momento de la llamada, mismo criterio que db.py en el backend).
    """
    DEBUG = os.getenv("FLASK_DEBUG", "True") == "True"
    PORT = int(os.getenv("FLASK_PORT", 3000))
    # Firma la cookie de sesión: quien la conozca puede fabricarse una
    # sesión de admin sin pasar por el login.
    SECRET_KEY = _leer_clave("SECRET_KEY", "dev")
    API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost:5000")
    # Misma clave que el backend -- ver INTERNAL_API_KEY en backend/config.py
    INTERNAL_API_KEY = _leer_clave("INTERNAL_API_KEY", "dev-key-cambiar-en-produccion")
