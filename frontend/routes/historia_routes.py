from flask import Blueprint, render_template, redirect, url_for, flash
from services import historia_service

historia_bp = Blueprint("historia", __name__, url_prefix="/historia")


@historia_bp.route("")
def linea():
    historia = historia_service.obtener_historia()
    return render_template("historia/linea.html", historia=historia)


@historia_bp.route("/<int:torneo_id>")
def detalle(torneo_id):
    historia = historia_service.obtener_historia()
    fechas = historia["fechas"]
    posicion = next((i for i, f in enumerate(fechas) if f["torneo_id"] == torneo_id), None)
    if posicion is None:
        flash("Esa fecha no está en la historia: el torneo no existe o todavía no terminó.")
        return redirect(url_for("historia.linea"))
    siguiente = fechas[posicion + 1] if posicion + 1 < len(fechas) else None
    return render_template(
        "historia/fecha.html", fecha=fechas[posicion], siguiente=siguiente, completa=historia["completa"]
    )


@historia_bp.route("/completa")
def completa():
    historia = historia_service.obtener_historia()
    if historia["completa"] is None:
        flash("El resumen completo aparece cuando hay más de una fecha jugada.")
        return redirect(url_for("historia.linea"))
    return render_template("historia/completa.html", completa=historia["completa"])


@historia_bp.route("/jugadores/<int:jugador_id>")
def jugador(jugador_id):
    wrapped = historia_service.obtener_wrapped_jugador(jugador_id)
    if wrapped is None:
        flash("Ese jugador todavía no tiene un wrapped: no existe o no jugó ningún torneo terminado.")
        return redirect(url_for("jugador.grid"))
    return render_template("historia/jugador.html", wrapped=wrapped)
