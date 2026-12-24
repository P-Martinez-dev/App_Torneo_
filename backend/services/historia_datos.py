"""
Los datos de La historia, y las piezas para armar placas con ellos. Lo usan
historia_service (el wrapped de cada fecha y el completo) e
historia_jugador_service (el de cada jugador).

Todo sale de datos que la app ya calcula en otro lado (puestos, ranking
general, probabilidades del rating), así lo que se cuenta no puede
contradecir a las otras pantallas. Como en las estadísticas generales, los
partidos de repechaje y desempate no cuentan.
"""
from repositories import (
    torneo_repository, partido_repository, torneo_jugador_repository, jugador_repository,
    peleador_repository,
)
from services import (
    tabla_general_service, rating_service, estadisticas_config_service, cache_resultados,
)

TOP_RANKING = 5
# Un resultado es "sorpresa" si el rating le daba menos que esto al ganador.
PROBABILIDAD_SORPRESA = 0.25
MIN_USOS_PELEADOR = 5


def obtener_datos() -> list:
    """Una entrada por fecha, en orden cronológico, con todo lo que hace
    falta para contarla. Queda en cache: después de armar el primer
    wrapped, los demás no hacen ninguna consulta a la base por estos datos.

    Lo que devuelve lo comparten todos los que lo piden: es solo para leer."""
    return cache_resultados.obtener("historia-datos", _reunir_datos)


def _reunir_datos():
    """Los datos se traen UNA vez para todas las fechas: la cantidad de
    consultas no crece con la cantidad de torneos."""
    torneos = sorted(torneo_repository.obtener_finalizados(), key=lambda t: (t.fecha, t.id))
    if not torneos:
        return []

    ids = [t.id for t in torneos]
    partidos = partido_repository.obtener_finalizados_por_torneos(ids)
    jugadores_por_torneo = torneo_jugador_repository.obtener_jugadores_de_torneos(ids)
    jugadores = {j.id: j for j in jugador_repository.obtener_todos()}
    peleadores = {p.id: p for p in peleador_repository.obtener_todos()}
    nombres = {j.id: j.nombre for j in jugadores.values()}

    # Los puestos salen de las insignias del ranking general, igual que en
    # las estadísticas generales: ya trae el puesto de cada jugador en cada
    # torneo, sin volver a calcularlos.
    tabla_general = tabla_general_service.calcular_tabla_general(
        incluir_movimiento=False, torneos_prefetch=torneos, partidos_prefetch=partidos,
        nombres_prefetch=nombres, jugadores_por_torneo_prefetch=jugadores_por_torneo,
    )
    puestos_por_torneo = {t.id: {} for t in torneos}
    for fila in tabla_general:
        for insignia in fila["insignias"]:
            puestos_por_torneo[insignia["torneo_id"]][fila["jugador_id"]] = insignia["puesto"]

    rankings = tabla_general_service.calcular_rankings_por_fecha(
        torneos, puestos_por_torneo, partidos, nombres
    )
    _ratings, probabilidades = rating_service.calcular_ratings_y_probabilidades(
        torneos_prefetch=torneos, partidos_prefetch=partidos
    )

    partidos_por_torneo = {t.id: [] for t in torneos}
    for p in sorted(partidos, key=lambda p: p.orden):
        partidos_por_torneo[p.torneo_id].append(p)

    datos_fechas = []
    for i, torneo in enumerate(torneos):
        puestos = puestos_por_torneo[torneo.id]
        datos_fechas.append({
            "torneo": torneo,
            "anteriores": datos_fechas[:],
            "partidos": partidos_por_torneo[torneo.id],
            "participantes": [j["jugador_id"] for j in jugadores_por_torneo[torneo.id]],
            "puestos": puestos,
            "campeones": con_puesto(puestos, 1),
            "record": record(partidos_por_torneo[torneo.id]),
            "ranking": rankings[i],
            "probabilidades": [f for f in probabilidades if f["torneo_id"] == torneo.id],
            "jugadores": jugadores,
            "peleadores": peleadores,
        })

    # Compara cada fecha contra todas las demás, así que necesita la lista
    # completa ya armada.
    for datos in datos_fechas:
        datos["todas"] = datos_fechas

    return datos_fechas


def elegir_curiosidades(datos, funciones, maximo=None):
    """Las que aplican y el admin no ocultó. Si son más que el máximo quedan
    las de mayor prioridad, pero siempre se devuelven en el orden de la
    lista de funciones, que es el orden en que se cuentan."""
    placas = {clave: funcion(datos) for clave, funcion in funciones.items()}
    placas = estadisticas_config_service.filtrar_visibles(placas, "historia")
    placas = [{"clave": clave, **placa} for clave, placa in placas.items() if placa]
    elegidas = sorted(placas, key=lambda c: -c["prioridad"])[:maximo]
    return [c for c in placas if c in elegidas]


# =========================================================
# Ayudas
# =========================================================

def placa(
    etiqueta, destacado, texto, titular=None, prioridad=0, jugadores=(), peleador=None, revela_podio=False,
):
    """revela_podio: la placa cuenta quién salió campeón (o algo parecido),
    así que se muestra después del podio y no antes."""
    return {
        "etiqueta": etiqueta, "destacado": str(destacado), "texto": texto,
        "titular": titular or texto.rstrip("."), "prioridad": prioridad,
        "jugadores": list(jugadores), "peleador": peleador, "revela_podio": revela_podio,
    }


def nombre(datos, jugador_id):
    jugador = datos["jugadores"].get(jugador_id)
    return jugador.nombre if jugador else "?"


def fichas(datos, jugadores_ids):
    fichas = []
    for jugador_id in jugadores_ids:
        jugador = datos["jugadores"].get(jugador_id)
        fichas.append({
            "id": jugador_id,
            "nombre": nombre(datos, jugador_id),
            "imagen_icono": jugador.imagen_icono_path if jugador else None,
            "imagen_vertical": jugador.imagen_vertical_path if jugador else None,
        })
    return fichas


def ficha_peleador(datos, peleador_id):
    peleador = datos["peleadores"][peleador_id]
    return {"id": peleador.id, "nombre": peleador.nombre, "imagen_icono": peleador.imagen_icono_path}


def con_puesto(puestos, puesto):
    return [jugador_id for jugador_id, p in puestos.items() if p == puesto]


def enumerar(palabras):
    """["A", "B", "C"] -> "A, B y C"."""
    palabras = list(palabras)
    if len(palabras) <= 1:
        return "".join(palabras)
    # "y" pasa a "e" delante del sonido "i" (IVO, ISA), salvo "hie".
    ultima = palabras[-1].lower()
    suena_i = ultima.startswith(("i", "hi", "í")) and not ultima.startswith("hie")
    return f"{', '.join(palabras[:-1])} {'e' if suena_i else 'y'} {palabras[-1]}"


def nombres(datos, jugadores_ids):
    return enumerar(nombre(datos, j) for j in jugadores_ids)


def perdedor(partido):
    return partido.jugador2_id if partido.ganador_id == partido.jugador1_id else partido.jugador1_id


def record(partidos):
    """{jugador_id: (ganados, perdidos)}"""
    record = {}
    for p in partidos:
        g, pe = record.get(p.ganador_id, (0, 0))
        record[p.ganador_id] = (g + 1, pe)
        g, pe = record.get(perdedor(p), (0, 0))
        record[perdedor(p)] = (g, pe + 1)
    return record


def maximos(conteo):
    """Las claves que empatan en el valor más alto (nunca se desempata
    arbitrariamente, mismo criterio que en el resto de las estadísticas)."""
    if not conteo:
        return [], 0
    maximo = max(conteo.values())
    return [clave for clave, valor in conteo.items() if valor == maximo], maximo


def mejores_rachas(partidos):
    """Victorias seguidas más largas de cada uno. partidos en orden."""
    actual, mejor = {}, {}
    for p in partidos:
        actual[p.ganador_id] = actual.get(p.ganador_id, 0) + 1
        mejor[p.ganador_id] = max(mejor.get(p.ganador_id, 0), actual[p.ganador_id])
        actual[perdedor(p)] = 0
    return mejor


def conteo_cruces(partidos):
    conteo = {}
    for p in partidos:
        par = frozenset((p.jugador1_id, p.jugador2_id))
        conteo[par] = conteo.get(par, 0) + 1
    return conteo


def conteo_peleadores(partidos):
    conteo = {}
    for p in partidos:
        for peleador_id in (p.jugador1_peleador_id, p.jugador2_peleador_id):
            if peleador_id is not None:
                conteo[peleador_id] = conteo.get(peleador_id, 0) + 1
    return conteo


def presencias(datos_fechas):
    conteo = {}
    for d in datos_fechas:
        for jugador_id in d["participantes"]:
            conteo[jugador_id] = conteo.get(jugador_id, 0) + 1
    return conteo


def titulos(datos_fechas):
    conteo = {}
    for d in datos_fechas:
        for jugador_id in d["campeones"]:
            conteo[jugador_id] = conteo.get(jugador_id, 0) + 1
    return conteo


def resumir_ranking(ranking):
    return [
        {campo: fila[campo] for campo in ("puesto", "jugador_id", "nombre", "puntos", "movimiento")}
        for fila in ranking if fila["puesto"] <= TOP_RANKING
    ]


def porcentaje(probabilidad):
    return f"{max(1, round(probabilidad * 100))}%"


def todos_los_partidos(datos):
    return [p for d in datos["todas"] for p in d["partidos"]]
