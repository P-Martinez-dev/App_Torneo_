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
    Configuración de la app Flask. A diferencia de las variables que usa
    db.py (que se leen por función para evitar el problema de evaluación
    a nivel de módulo antes de load_dotenv), estas sí se pueden leer acá
    porque config.py se importa DESPUÉS de load_dotenv() en este mismo archivo.
    """
    DEBUG = os.getenv("FLASK_DEBUG", "True") == "True"
    PORT = int(os.getenv("FLASK_PORT", 5000))
    # El backend no firma cookies ni sesiones (el login vive en el frontend),
    # así que esta no se exige en producción como la de abajo.
    SECRET_KEY = os.getenv("SECRET_KEY", "dev")
    # Clave compartida con el frontend -- el backend rechaza cualquier
    # pedido que no la traiga (ver middleware en app.py). Así nadie puede
    # pegarle directo a la API salteándose el login del frontend, ni
    # aunque el backend termine expuesto en su propia URL pública.
    INTERNAL_API_KEY = _leer_clave("INTERNAL_API_KEY", "dev-key-cambiar-en-produccion")
    # Límite global de subida (además del chequeo de 5MB por imagen en
    # jugador_service) para no dejar que Werkzeug cargue en memoria un
    # archivo gigante antes de que nuestra propia validación lo rechace.
    MAX_CONTENT_LENGTH = 10 * 1024 * 1024  # 10MB