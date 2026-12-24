from services.api_client import session as requests
from config import Config


def obtener_historia():
    resp = requests.get(f"{Config.API_BASE_URL}/historia")
    resp.raise_for_status()
    return resp.json()


def obtener_wrapped_jugador(jugador_id):
    """Devuelve None si el jugador no existe o no jugó ningún torneo
    finalizado (404), para que la ruta decida qué mostrar."""
    resp = requests.get(f"{Config.API_BASE_URL}/historia/jugadores/{jugador_id}")
    if resp.status_code == 404:
        return None
    resp.raise_for_status()
    return resp.json()
