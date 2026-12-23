from services.api_client import session as requests
from config import Config


def obtener_historia():
    resp = requests.get(f"{Config.API_BASE_URL}/historia")
    resp.raise_for_status()
    return resp.json()
