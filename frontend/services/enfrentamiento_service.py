from services.api_client import session as requests
from config import Config


class EnfrentamientoInvalidoError(Exception):
    pass


def obtener_enfrentamiento(jugador_a_id, jugador_b_id):
    """Devuelve None si alguno de los dos jugadores no existe (404), para
    que la ruta decida qué mostrar -- mismo criterio que obtener_torneo."""
    return _pedir(f"/enfrentamientos/{jugador_a_id}/{jugador_b_id}")


def obtener_enfrentamiento_peleadores(peleador_a_id, peleador_b_id):
    """Igual que obtener_enfrentamiento, entre dos peleadores."""
    return _pedir(f"/enfrentamientos/peleadores/{peleador_a_id}/{peleador_b_id}")


def obtener_rivales_peleadores():
    """{"id de peleador": [ids contra los que ya jugó]}. Las claves llegan
    como texto porque es JSON."""
    resp = requests.get(f"{Config.API_BASE_URL}/enfrentamientos/peleadores")
    resp.raise_for_status()
    return resp.json()


def _pedir(ruta):
    resp = requests.get(f"{Config.API_BASE_URL}{ruta}")
    if resp.status_code == 404:
        return None
    if resp.status_code == 400:
        raise EnfrentamientoInvalidoError(resp.json().get("error", "Enfrentamiento inválido"))
    resp.raise_for_status()
    return resp.json()
