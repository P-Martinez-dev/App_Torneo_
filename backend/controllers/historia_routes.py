from flask import Blueprint, jsonify
from services import cache_resultados, historia_service

historia_bp = Blueprint("historia", __name__, url_prefix="/historia")


@historia_bp.route("", methods=["GET"])
def obtener():
    """La línea de tiempo con el wrapped de cada fecha y el de toda la
    historia. Va todo en una sola respuesta: calcular una fecha necesita
    los datos de todas, y son pocos kilobytes."""
    return jsonify(cache_resultados.obtener("historia", historia_service.obtener_historia)), 200
