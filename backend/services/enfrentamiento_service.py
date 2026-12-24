from repositories import partido_repository, jugador_repository, peleador_repository, torneo_repository


class JugadorNoEncontradoError(Exception):
    pass


class PeleadorNoEncontradoError(Exception):
    pass


class EnfrentamientoInvalidoError(Exception):
    pass


def obtener_enfrentamiento(jugador_a_id: int, jugador_b_id: int) -> dict:
    """Historial completo entre dos jugadores, visto desde el lado de A.

    No hay query propia a propósito: sale de obtener_finalizados_por_jugador
    (la misma que usa el perfil), filtrando los partidos donde el rival es
    B. Así el récord de acá coincide SIEMPRE con el de 'rivales' del
    perfil -- mismo criterio (sin repechaje/desempate), misma fuente, sin
    dos queries que puedan desincronizarse el día que se cambie una.

    Todo se devuelve orientado a A/B (y no a jugador1/jugador2 del
    partido): quién quedó como jugador1 depende de cómo se armó el fixture,
    y para leer un cara a cara eso es ruido."""
    if jugador_a_id == jugador_b_id:
        raise EnfrentamientoInvalidoError("Elegí dos jugadores distintos")

    jugadores = {j.id: j for j in jugador_repository.obtener_todos()}
    for jid in (jugador_a_id, jugador_b_id):
        if jid not in jugadores:
            raise JugadorNoEncontradoError(f"No existe el jugador {jid}")

    partidos = [
        p for p in partido_repository.obtener_finalizados_por_jugador(jugador_a_id)
        if jugador_b_id in (p.jugador1_id, p.jugador2_id)
    ]
    # Todos los torneos de A, cualquier estado: un partido ya finalizado de
    # un torneo que sigue en curso también cuenta (igual que en el perfil).
    torneos_por_id = {t.id: t for t in torneo_repository.obtener_todos_de_jugador(jugador_a_id)}
    nombres_peleador = {pl.id: pl.nombre for pl in peleador_repository.obtener_todos()}

    def gano_a(p):
        return p.ganador_id == jugador_a_id

    def peleadores(p):
        lados = (p.jugador1_peleador_id, p.jugador2_peleador_id)
        peleador_a_id, peleador_b_id = lados if p.jugador1_id == jugador_a_id else reversed(lados)
        # Si no se cargó peleador en ese partido quedan en None y la
        # plantilla muestra un guion.
        return {
            "peleador_a": nombres_peleador.get(peleador_a_id),
            "peleador_b": nombres_peleador.get(peleador_b_id),
        }

    return {
        "jugador_a": _ficha(jugadores[jugador_a_id]),
        "jugador_b": _ficha(jugadores[jugador_b_id]),
        "resumen": _resumen(partidos, gano_a),
        "torneos": _historial_por_torneo(partidos, gano_a, torneos_por_id, peleadores),
        "evolucion": _evolucion(partidos, gano_a, torneos_por_id),
    }


def obtener_enfrentamiento_peleadores(peleador_a_id: int, peleador_b_id: int) -> dict:
    """Lo mismo que obtener_enfrentamiento, pero entre dos peleadores: todos
    los partidos donde uno usó a A y el otro a B, sin importar quiénes
    fueran los jugadores. Los espejos (A contra A) no son un cara a cara."""
    if peleador_a_id == peleador_b_id:
        raise EnfrentamientoInvalidoError("Elegí dos peleadores distintos")

    fichas = {p.id: p for p in peleador_repository.obtener_todos()}
    for pid in (peleador_a_id, peleador_b_id):
        if pid not in fichas:
            raise PeleadorNoEncontradoError(f"No existe el peleador {pid}")

    torneos, partidos = _partidos_con_peleadores_distintos()
    partidos = [
        p for p in partidos if {p.jugador1_peleador_id, p.jugador2_peleador_id} == {peleador_a_id, peleador_b_id}
    ]
    torneos_por_id = {t.id: t for t in torneos}
    nombres = {j.id: j.nombre for j in jugador_repository.obtener_todos()}

    def lados(p):
        ids = (p.jugador1_id, p.jugador2_id)
        return ids if p.jugador1_peleador_id == peleador_a_id else ids[::-1]

    def gano_a(p):
        return p.ganador_id == lados(p)[0]

    def jugadores(p):
        jugador_a_id, jugador_b_id = lados(p)
        return {"jugador_a": nombres.get(jugador_a_id), "jugador_b": nombres.get(jugador_b_id)}

    return {
        "peleador_a": _ficha(fichas[peleador_a_id]),
        "peleador_b": _ficha(fichas[peleador_b_id]),
        "resumen": _resumen(partidos, gano_a),
        "torneos": _historial_por_torneo(partidos, gano_a, torneos_por_id, jugadores),
        "evolucion": _evolucion(partidos, gano_a, torneos_por_id),
    }


def obtener_rivales_peleadores() -> dict:
    """{peleador_id: [ids de los peleadores contra los que ya jugó]}. Es
    para el selector: con más de 30 peleadores, la mayoría de los pares
    nunca se cruzó, y sin esto elegir dos al azar casi siempre da vacío."""
    rivales = {}
    _torneos, partidos = _partidos_con_peleadores_distintos()
    for p in partidos:
        a, b = p.jugador1_peleador_id, p.jugador2_peleador_id
        rivales.setdefault(a, set()).add(b)
        rivales.setdefault(b, set()).add(a)
    return {peleador_id: sorted(ids) for peleador_id, ids in rivales.items()}


def _partidos_con_peleadores_distintos():
    """(torneos, partidos en orden cronológico). Misma fuente que las
    estadísticas de cada peleador: torneos finalizados, sin repechaje ni
    desempate. Quedan afuera los partidos sin los dos peleadores cargados."""
    torneos = torneo_repository.obtener_finalizados()
    fechas = {t.id: (t.fecha, t.id) for t in torneos}
    partidos = [
        p for p in partido_repository.obtener_finalizados_por_torneos(list(fechas))
        if p.jugador1_peleador_id is not None and p.jugador2_peleador_id is not None
        and p.jugador1_peleador_id != p.jugador2_peleador_id
    ]
    return torneos, sorted(partidos, key=lambda p: (fechas[p.torneo_id], p.orden))


# =========================================================
# Piezas compartidas por los dos cara a cara. gano_a(p) dice si un partido
# lo ganó el lado A, que puede ser un jugador o un peleador.
# =========================================================


def _evolucion(partidos, gano_a, torneos_por_id):
    """Victorias ACUMULADAS de cada uno después de cada partido entre ellos,
    en orden cronológico: la serie del gráfico de evolución del cara a cara
    (partido 1, 2, 3... en el eje horizontal). El último punto coincide
    siempre con el récord del resumen, porque sale de los mismos partidos.

    Cada punto trae además de qué partido se trata, para el detalle que
    aparece al pasar el mouse."""
    acumulado_a = acumulado_b = 0
    puntos = []
    for i, p in enumerate(partidos, start=1):
        if gano_a(p):
            acumulado_a += 1
        else:
            acumulado_b += 1
        torneo = torneos_por_id.get(p.torneo_id)
        puntos.append({
            "n": i,
            "torneo_id": p.torneo_id,
            "torneo_nombre": torneo.nombre if torneo else None,
            "fase": p.fase,
            "ronda": p.ronda,
            "jornada": p.jornada,
            "gano_a": gano_a(p),
            "acumulado_a": acumulado_a,
            "acumulado_b": acumulado_b,
        })
    return puntos


def _ficha(entidad):
    """Sirve para un jugador o un peleador: los dos tienen estos campos."""
    return {
        "id": entidad.id,
        "nombre": entidad.nombre,
        "imagen_icono": entidad.imagen_icono_path,
    }


def _resumen(partidos, gano_a):
    jugados = len(partidos)
    ganados_a = sum(1 for p in partidos if gano_a(p))
    return {
        "partidos_jugados": jugados,
        "ganados_a": ganados_a,
        "ganados_b": jugados - ganados_a,
    }


def _historial_por_torneo(partidos, gano_a, torneos_por_id, datos_de_los_lados):
    """Agrupa por torneo respetando el orden que ya traen los partidos
    (fecha del torneo + orden interno): como vienen ordenados, alcanza con
    abrir un grupo nuevo cada vez que cambia el torneo_id.

    Queda en orden cronológico (más viejo primero), igual que el resto de
    las estadísticas -- cómo se MUESTRA (ej: más reciente arriba) lo decide
    la plantilla, y así lo que se sume después (rachas, forma reciente) ya
    tiene los datos en el orden que necesita.

    datos_de_los_lados(p) devuelve lo que se suma a cada partido: los
    peleadores que usó cada jugador, o los jugadores que usaron a cada
    peleador."""
    grupos = []
    for p in partidos:
        if not grupos or grupos[-1]["torneo_id"] != p.torneo_id:
            torneo = torneos_por_id.get(p.torneo_id)
            grupos.append({
                "torneo_id": p.torneo_id,
                "torneo_nombre": torneo.nombre if torneo else None,
                "fecha": torneo.fecha.isoformat() if torneo and torneo.fecha else None,
                "modo": torneo.modo if torneo else None,
                "ganados_a": 0,
                "ganados_b": 0,
                "partidos": [],
            })
        grupo = grupos[-1]

        if gano_a(p):
            grupo["ganados_a"] += 1
        else:
            grupo["ganados_b"] += 1

        grupo["partidos"].append({
            "partido_id": p.id,
            "fase": p.fase,
            "ronda": p.ronda,
            "jornada": p.jornada,
            "gano_a": gano_a(p),
            **datos_de_los_lados(p),
        })
    return grupos
