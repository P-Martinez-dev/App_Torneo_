"""
"La historia": la línea de tiempo del grupo y el wrapped de cada fecha.

Todo sale de datos que la app ya calcula en otro lado (puestos, ranking
general, probabilidades del rating), así lo que se cuenta acá no puede
contradecir a las otras pantallas. Como en las estadísticas generales, los
partidos de repechaje y desempate no cuentan.

Los datos se traen UNA vez para todas las fechas: la cantidad de consultas
no crece con la cantidad de torneos.

Cada curiosidad es una función que recibe los datos de una fecha y
devuelve una placa, o None si en esa fecha no hay nada para contar. Para
sumar una nueva: escribir la función, agregarla a CURIOSIDADES_FECHA (o a
CURIOSIDADES_COMPLETA) y registrarla en estadisticas_config_service.
"""
from repositories import (
    torneo_repository, partido_repository, torneo_jugador_repository, jugador_repository,
    peleador_repository,
)
from services import tabla_general_service, rating_service, estadisticas_config_service

MAX_CURIOSIDADES_POR_FECHA = 5
TOP_RANKING = 5
# Un resultado es "sorpresa" si el rating le daba menos que esto al ganador.
PROBABILIDAD_SORPRESA = 0.25
MIN_RACHA_EN_CANCHA = 4
# Diferencia de victorias para destacar que el título no fue para quien más
# ganó. Con 1 o 2 no dice nada: en grupos + eliminación pasa casi siempre.
MIN_DIFERENCIA_VICTORIAS = 3
MIN_EMPATADOS = 3
MIN_SUBIDA_RANKING = 3
MIN_USOS_PELEADOR = 5


# =========================================================
# Entrada
# =========================================================

def obtener_historia() -> dict:
    """{"fechas": [...], "completa": {...} | None}, con las fechas en orden
    cronológico. 'completa' es el resumen de toda la historia, y recién
    tiene sentido con más de una fecha jugada."""
    torneos = sorted(torneo_repository.obtener_finalizados(), key=lambda t: (t.fecha, t.id))
    if not torneos:
        return {"fechas": [], "completa": None}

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
            "campeones": _con_puesto(puestos, 1),
            "record": _record(partidos_por_torneo[torneo.id]),
            "ranking": rankings[i],
            "probabilidades": [f for f in probabilidades if f["torneo_id"] == torneo.id],
            "jugadores": jugadores,
            "peleadores": peleadores,
        })

    # Compara cada fecha contra todas las demás, así que necesita la lista
    # completa ya armada.
    for datos in datos_fechas:
        datos["todas"] = datos_fechas

    return {
        "fechas": [_armar_fecha(datos) for datos in datos_fechas],
        "completa": _armar_completa(datos_fechas) if len(datos_fechas) > 1 else None,
    }


def _armar_fecha(datos):
    torneo = datos["torneo"]
    curiosidades = _elegir_curiosidades(datos, CURIOSIDADES_FECHA)
    # El titular de la línea de tiempo es el de la curiosidad más llamativa.
    titular = max(curiosidades, key=lambda c: c["prioridad"])["titular"] if curiosidades else None
    return {
        "torneo_id": torneo.id,
        "nombre": torneo.nombre,
        "fecha": torneo.fecha.isoformat(),
        "modo": torneo.modo,
        "lugar": torneo.lugar,
        "descripcion": torneo.descripcion,
        "cantidad_jugadores": len(datos["participantes"]),
        "cantidad_partidos": len(datos["partidos"]),
        "campeones": _fichas(datos, datos["campeones"]),
        "titular": titular,
        "curiosidades": curiosidades,
        "podio": [
            {"puesto": puesto, "jugadores": _fichas(datos, _con_puesto(datos["puestos"], puesto))}
            for puesto in (1, 2, 3) if _con_puesto(datos["puestos"], puesto)
        ],
        "ranking": _resumir_ranking(datos["ranking"]),
    }


def _armar_completa(datos_fechas):
    ultima = datos_fechas[-1]
    # Por cantidad de fechas jugadas: los que más estuvieron, primero.
    presencias = _presencias(datos_fechas)
    todos = sorted(presencias, key=lambda j: (-presencias[j], _nombre(ultima, j)))
    return {
        "cantidad_torneos": len(datos_fechas),
        "cantidad_jugadores": len(todos),
        "cantidad_partidos": sum(len(d["partidos"]) for d in datos_fechas),
        "fecha_desde": datos_fechas[0]["torneo"].fecha.isoformat(),
        "fecha_hasta": ultima["torneo"].fecha.isoformat(),
        "curiosidades": _elegir_curiosidades(ultima, CURIOSIDADES_COMPLETA, maximo=None),
        "ranking": _resumir_ranking(ultima["ranking"]),
        "jugadores": _fichas(ultima, todos),
    }


def _elegir_curiosidades(datos, funciones, maximo=MAX_CURIOSIDADES_POR_FECHA):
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

def _placa(etiqueta, destacado, texto, titular=None, prioridad=0, jugadores=(), revela_podio=False):
    """revela_podio: la placa cuenta quién salió campeón (o algo parecido),
    así que se muestra después del podio y no antes."""
    return {
        "etiqueta": etiqueta, "destacado": str(destacado), "texto": texto,
        "titular": titular or texto.rstrip("."), "prioridad": prioridad,
        "jugadores": list(jugadores), "revela_podio": revela_podio,
    }


def _nombre(datos, jugador_id):
    jugador = datos["jugadores"].get(jugador_id)
    return jugador.nombre if jugador else "?"


def _fichas(datos, jugadores_ids):
    fichas = []
    for jugador_id in jugadores_ids:
        jugador = datos["jugadores"].get(jugador_id)
        fichas.append({
            "id": jugador_id,
            "nombre": _nombre(datos, jugador_id),
            "imagen_icono": jugador.imagen_icono_path if jugador else None,
            "imagen_vertical": jugador.imagen_vertical_path if jugador else None,
        })
    return fichas


def _con_puesto(puestos, puesto):
    return [jugador_id for jugador_id, p in puestos.items() if p == puesto]


def _enumerar(palabras):
    """["A", "B", "C"] -> "A, B y C"."""
    palabras = list(palabras)
    if len(palabras) <= 1:
        return "".join(palabras)
    # "y" pasa a "e" delante del sonido "i" (IVO, ISA), salvo "hie".
    ultima = palabras[-1].lower()
    suena_i = ultima.startswith(("i", "hi", "í")) and not ultima.startswith("hie")
    return f"{', '.join(palabras[:-1])} {'e' if suena_i else 'y'} {palabras[-1]}"


def _nombres(datos, jugadores_ids):
    return _enumerar(_nombre(datos, j) for j in jugadores_ids)


def _perdedor(partido):
    return partido.jugador2_id if partido.ganador_id == partido.jugador1_id else partido.jugador1_id


def _record(partidos):
    """{jugador_id: (ganados, perdidos)}"""
    record = {}
    for p in partidos:
        g, pe = record.get(p.ganador_id, (0, 0))
        record[p.ganador_id] = (g + 1, pe)
        g, pe = record.get(_perdedor(p), (0, 0))
        record[_perdedor(p)] = (g, pe + 1)
    return record


def _maximos(conteo):
    """Las claves que empatan en el valor más alto (nunca se desempata
    arbitrariamente, mismo criterio que en el resto de las estadísticas)."""
    if not conteo:
        return [], 0
    maximo = max(conteo.values())
    return [clave for clave, valor in conteo.items() if valor == maximo], maximo


def _mejores_rachas(partidos):
    """Victorias seguidas más largas de cada uno. partidos en orden."""
    actual, mejor = {}, {}
    for p in partidos:
        actual[p.ganador_id] = actual.get(p.ganador_id, 0) + 1
        mejor[p.ganador_id] = max(mejor.get(p.ganador_id, 0), actual[p.ganador_id])
        actual[_perdedor(p)] = 0
    return mejor


def _conteo_cruces(partidos):
    conteo = {}
    for p in partidos:
        par = frozenset((p.jugador1_id, p.jugador2_id))
        conteo[par] = conteo.get(par, 0) + 1
    return conteo


def _conteo_peleadores(partidos):
    conteo = {}
    for p in partidos:
        for peleador_id in (p.jugador1_peleador_id, p.jugador2_peleador_id):
            if peleador_id is not None:
                conteo[peleador_id] = conteo.get(peleador_id, 0) + 1
    return conteo


def _presencias(datos_fechas):
    conteo = {}
    for d in datos_fechas:
        for jugador_id in d["participantes"]:
            conteo[jugador_id] = conteo.get(jugador_id, 0) + 1
    return conteo


def _titulos(datos_fechas):
    conteo = {}
    for d in datos_fechas:
        for jugador_id in d["campeones"]:
            conteo[jugador_id] = conteo.get(jugador_id, 0) + 1
    return conteo


def _resumir_ranking(ranking):
    return [
        {campo: fila[campo] for campo in ("puesto", "jugador_id", "nombre", "puntos", "movimiento")}
        for fila in ranking if fila["puesto"] <= TOP_RANKING
    ]


def _porcentaje(probabilidad):
    return f"{max(1, round(probabilidad * 100))}%"


# =========================================================
# Curiosidades de una fecha
# =========================================================

def _fundadores(datos):
    if datos["anteriores"]:
        return None
    ids = datos["participantes"]
    return _placa(
        "Donde empezó todo", len(ids), f"Estuvieron en la primera fecha: {_nombres(datos, ids)}.",
        titular="La primera fecha de todas", prioridad=70, jugadores=_fichas(datos, ids),
    )


def _debuts(datos):
    if not datos["anteriores"]:
        return None
    vistos = {j for d in datos["anteriores"] for j in d["participantes"]}
    nuevos = [j for j in datos["participantes"] if j not in vistos]
    if not nuevos:
        return None
    una = len(nuevos) == 1
    return _placa(
        "Caras nuevas", len(nuevos),
        f"{_nombres(datos, nuevos)} {'jugó' if una else 'jugaron'} por primera vez.",
        titular=f"{'Debutó' if una else 'Debutaron'} {_nombres(datos, nuevos)}",
        prioridad=60, jugadores=_fichas(datos, nuevos),
    )


def _asistencia(datos):
    """La fecha con más o con menos jugadores de todas, si es una sola."""
    cantidades = [len(d["participantes"]) for d in datos["todas"]]
    propia = len(datos["participantes"])
    if len(cantidades) < 3 or cantidades.count(propia) > 1:
        return None
    if propia == max(cantidades):
        return _placa("Récord", propia, "La fecha con más jugadores de la historia.", prioridad=62)
    if propia == min(cantidades):
        return _placa("Pocos pero buenos", propia, "La fecha con menos jugadores de la historia.", prioridad=45)
    return None


def _peleador_mas_usado(datos):
    ids, veces = _maximos(_conteo_peleadores(datos["partidos"]))
    if len(ids) != 1 or veces < MIN_USOS_PELEADOR or ids[0] not in datos["peleadores"]:
        return None
    nombre = datos["peleadores"][ids[0]].nombre
    return _placa(
        "El peleador de la fecha", nombre, f"Apareció {veces} veces, más que cualquier otro.",
        titular=f"{nombre}, el peleador más elegido", prioridad=65,
    )


def _definicion_de_rounds(datos):
    barridas = sum(1 for p in datos["partidos"] if p.rondas_jugadas == 2)
    cerrados = sum(1 for p in datos["partidos"] if p.rondas_jugadas == 3)
    total = barridas + cerrados
    # Con menos de la mitad cargada, el porcentaje no representa a la fecha.
    if total == 0 or total * 2 < len(datos["partidos"]):
        return None
    if barridas >= cerrados:
        texto = f"{barridas} de {total} partidos se definieron sin llegar al tercer round."
        return _placa("Sin vueltas", _porcentaje(barridas / total), texto, prioridad=50)
    texto = f"{cerrados} de {total} partidos se fueron al tercer round."
    return _placa("Todo al límite", _porcentaje(cerrados / total), texto, prioridad=55)


def _cruce_repetido(datos):
    pares, veces = _maximos(_conteo_cruces(datos["partidos"]))
    if veces < 2 or len(pares) != 1:
        return None
    ids = sorted(pares[0], key=lambda j: _nombre(datos, j))
    return _placa(
        "Otra vez vos", f"{veces} veces",
        f"{_nombres(datos, ids)} se cruzaron {veces} veces en la misma fecha.",
        prioridad=52, jugadores=_fichas(datos, ids),
    )


def _racha_en_cancha(datos):
    if datos["torneo"].modo != "rey_de_la_cancha":
        return None
    ids, racha = _maximos(_mejores_rachas(datos["partidos"]))
    if racha < MIN_RACHA_EN_CANCHA:
        return None
    verbo = "ganó" if len(ids) == 1 else "ganaron"
    return _placa(
        "No suelta la cancha" if len(ids) == 1 else "No sueltan la cancha", racha, f"{_nombres(datos, ids)} {verbo} {racha} partidos seguidos en la cancha.",
        prioridad=80, jugadores=_fichas(datos, ids),
    )


def _sorpresa(datos):
    if not datos["probabilidades"]:
        return None
    f = min(datos["probabilidades"], key=lambda f: f["probabilidad_ganador"])
    if f["probabilidad_ganador"] >= PROBABILIDAD_SORPRESA:
        return None
    ganador, perdedor = _nombre(datos, f["ganador_id"]), _nombre(datos, f["perdedor_id"])
    porcentaje = _porcentaje(f["probabilidad_ganador"])
    return _placa(
        "El batacazo", porcentaje,
        f"Era la chance que el rating le daba a {ganador} contra {perdedor}. Ganó igual.",
        titular=f"{ganador} le ganó a {perdedor} con {porcentaje} de chances",
        prioridad=85, jugadores=_fichas(datos, [f["ganador_id"], f["perdedor_id"]]),
    )


def _titulo_compartido(datos):
    ids = datos["campeones"]
    if len(ids) < 2:
        return None
    return _placa(
        "Nadie cedió", f"{len(ids)} en la cima", f"{_nombres(datos, ids)} terminaron con los mismos puntos.",
        titular=f"{_nombres(datos, ids)} compartieron el primer puesto",
        prioridad=96, jugadores=_fichas(datos, ids), revela_podio=True,
    )


def _nunca_se_cruzaron(datos):
    """Primero y segundo de un todos contra todos que no jugaron entre sí:
    pasa cuando la fecha se terminó con partidos sin jugar."""
    segundos = _con_puesto(datos["puestos"], 2)
    if datos["torneo"].modo != "todos_contra_todos" or len(datos["campeones"]) != 1 or len(segundos) != 1:
        return None
    ids = [datos["campeones"][0], segundos[0]]
    if frozenset(ids) in _conteo_cruces(datos["partidos"]):
        return None
    cantidad = len(datos["participantes"])
    sin_jugar = cantidad * (cantidad - 1) // 2 - len(datos["partidos"])
    return _placa(
        "La final que no fue", "0 cruces",
        f"{_nombres(datos, ids)} terminaron primero y segundo sin enfrentarse: "
        f"quedaron {sin_jugar} partidos sin jugar.",
        titular=f"{_nombres(datos, ids)}: primero y segundo sin cruzarse",
        prioridad=100, jugadores=_fichas(datos, ids), revela_podio=True,
    )


def _campeon_sin_derrotas(datos):
    invictos = [j for j in datos["campeones"] if datos["record"].get(j, (0, 1))[1] == 0]
    if len(invictos) != 1:
        return None
    ganados = datos["record"][invictos[0]][0]
    nombre = _nombre(datos, invictos[0])
    return _placa(
        "Paso perfecto", f"{ganados}-0", f"{nombre} ganó el título sin perder un solo partido.",
        titular=f"{nombre} ganó todo: {ganados}-0", prioridad=90,
        jugadores=_fichas(datos, invictos), revela_podio=True,
    )


def _campeon_debutante(datos):
    if not datos["anteriores"] or len(datos["campeones"]) != 1:
        return None
    campeon = datos["campeones"][0]
    if any(campeon in d["participantes"] for d in datos["anteriores"]):
        return None
    return _placa(
        "Llegar y ganar", "1ra fecha", f"{_nombre(datos, campeon)} se llevó el título en su debut.",
        prioridad=98, jugadores=_fichas(datos, [campeon]), revela_podio=True,
    )


def _titulos_seguidos(datos):
    if len(datos["campeones"]) != 1:
        return None
    campeon = datos["campeones"][0]
    seguidos = 1
    for d in reversed(datos["anteriores"]):
        if campeon not in d["campeones"]:
            break
        seguidos += 1
    if seguidos < 2:
        return None
    return _placa(
        "Defendió la corona", f"{seguidos} al hilo", f"{_nombre(datos, campeon)} ganó {seguidos} fechas seguidas.",
        prioridad=93, jugadores=_fichas(datos, [campeon]), revela_podio=True,
    )


def _suma_titulos(datos):
    """Un título más para alguien que ya tenía. Los que además son seguidos
    ya los cuenta _titulos_seguidos."""
    if len(datos["campeones"]) != 1 or _titulos_seguidos(datos):
        return None
    campeon = datos["campeones"][0]
    total = _titulos(datos["anteriores"]).get(campeon, 0) + 1
    if total < 2:
        return None
    return _placa(
        "Vitrina", f"{total} títulos", f"{_nombre(datos, campeon)} volvió a ganar y ya suma {total}.",
        titular=f"{_nombre(datos, campeon)} llega a los {total} títulos",
        prioridad=75, jugadores=_fichas(datos, [campeon]), revela_podio=True,
    )


def _campeon_con_menos_victorias(datos):
    if len(datos["campeones"]) != 1:
        return None
    campeon = datos["campeones"][0]
    ganados = {j: r[0] for j, r in datos["record"].items()}
    ids, maximo = _maximos(ganados)
    propias = ganados.get(campeon, 0)
    if maximo - propias < MIN_DIFERENCIA_VICTORIAS:
        return None
    verbo = "ganó" if len(ids) == 1 else "ganaron"
    return _placa(
        "Ganar cuando importa", f"{propias} vs {maximo}",
        f"{_nombres(datos, ids)} {verbo} {maximo} partidos. "
        f"{_nombre(datos, campeon)} ganó {propias}, y se llevó el título.",
        titular=f"{_nombre(datos, campeon)} ganó el título con {propias} victorias; {_nombres(datos, ids)} tuvo {maximo}"
        if len(ids) == 1 else None,
        prioridad=94, jugadores=_fichas(datos, [campeon] + ids), revela_podio=True,
    )


def _empate_multiple(datos):
    for puesto in (2, 3):
        ids = _con_puesto(datos["puestos"], puesto)
        # En grupos + eliminación los puestos se comparten por instancia
        # alcanzada, no por haber empatado.
        if len(ids) >= MIN_EMPATADOS and datos["torneo"].modo == "todos_contra_todos":
            return _placa(
                "Amontonados", len(ids), f"{_nombres(datos, ids)} empataron en el {puesto}° puesto.",
                titular=f"{len(ids)} jugadores empatados en el {puesto}° puesto",
                prioridad=78, jugadores=_fichas(datos, ids), revela_podio=True,
            )
    return None


def _cambio_de_lider(datos):
    if not datos["anteriores"]:
        return None
    antes = set(_con_puesto({f["jugador_id"]: f["puesto"] for f in datos["anteriores"][-1]["ranking"]}, 1))
    ahora = _con_puesto({f["jugador_id"]: f["puesto"] for f in datos["ranking"]}, 1)
    nuevos = [j for j in ahora if j not in antes]
    if not nuevos:
        return None
    siguen = [j for j in ahora if j in antes]
    una = len(nuevos) == 1
    if siguen:
        texto = f"{_nombres(datos, nuevos)} {'alcanzó' if una else 'alcanzaron'} a {_nombres(datos, siguen)} en lo más alto del ranking general."
    else:
        texto = f"{_nombres(datos, nuevos)} {'pasó' if una else 'pasaron'} al frente del ranking general."
    return _placa(
        "Cambio en la cima", "N° 1", texto, prioridad=88,
        jugadores=_fichas(datos, nuevos + siguen), revela_podio=True,
    )


def _mayor_subida(datos):
    subidas = {
        f["jugador_id"]: f["movimiento"]["cantidad"] for f in datos["ranking"]
        if f["movimiento"] and f["movimiento"]["tipo"] == "subio"
    }
    ids, puestos = _maximos(subidas)
    if puestos < MIN_SUBIDA_RANKING or len(ids) != 1:
        return None
    return _placa(
        "En ascenso", f"+{puestos}", f"{_nombre(datos, ids[0])} subió {puestos} puestos en el ranking general.",
        prioridad=58, jugadores=_fichas(datos, ids), revela_podio=True,
    )


# El orden es el de lectura del wrapped. Las que revelan el podio van
# después de él, así que quedan al final también acá.
CURIOSIDADES_FECHA = {
    "fundadores": _fundadores,
    "debuts": _debuts,
    "asistencia": _asistencia,
    "peleador_mas_usado": _peleador_mas_usado,
    "definicion_de_rounds": _definicion_de_rounds,
    "cruce_repetido": _cruce_repetido,
    "racha_en_cancha": _racha_en_cancha,
    "sorpresa": _sorpresa,
    "titulo_compartido": _titulo_compartido,
    "campeon_sin_derrotas": _campeon_sin_derrotas,
    "nunca_se_cruzaron": _nunca_se_cruzaron,
    "campeon_debutante": _campeon_debutante,
    "titulos_seguidos": _titulos_seguidos,
    "suma_titulos": _suma_titulos,
    "campeon_con_menos_victorias": _campeon_con_menos_victorias,
    "empate_multiple": _empate_multiple,
    "cambio_de_lider": _cambio_de_lider,
    "mayor_subida": _mayor_subida,
}


# =========================================================
# Curiosidades de toda la historia (reciben los datos de la última fecha)
# =========================================================

def _todos_los_partidos(datos):
    return [p for d in datos["todas"] for p in d["partidos"]]


def _historia_presencia(datos):
    ids, veces = _maximos(_presencias(datos["todas"]))
    una, total = len(ids) == 1, len(datos["todas"])
    if veces == total:
        texto = f"{_nombres(datos, ids)} no {'faltó' if una else 'faltaron'} nunca."
    else:
        texto = f"{_nombres(datos, ids)} {'es' if una else 'son'} quien{'' if una else 'es'} más fechas {'jugó' if una else 'jugaron'}."
    return _placa("Siempre estuvo ahí", f"{veces} de {total}", texto, jugadores=_fichas(datos, ids))


def _historia_peleador(datos):
    ids, veces = _maximos(_conteo_peleadores(_todos_los_partidos(datos)))
    if len(ids) != 1 or veces < MIN_USOS_PELEADOR or ids[0] not in datos["peleadores"]:
        return None
    return _placa(
        "El favorito del grupo", datos["peleadores"][ids[0]].nombre,
        f"Es el peleador más usado: apareció {veces} veces en los partidos que lo tienen cargado.",
    )


def _historia_clasico(datos):
    pares, veces = _maximos(_conteo_cruces(_todos_los_partidos(datos)))
    if veces < 2 or len(pares) != 1:
        return None
    ganados = {j: 0 for j in pares[0]}
    for p in _todos_los_partidos(datos):
        if frozenset((p.jugador1_id, p.jugador2_id)) == pares[0]:
            ganados[p.ganador_id] += 1
    ids = sorted(ganados, key=lambda j: (-ganados[j], _nombre(datos, j)))
    marcador = f"{ganados[ids[0]]}-{ganados[ids[1]]}"
    if ganados[ids[0]] == ganados[ids[1]]:
        cierre = f"están {marcador}."
    else:
        cierre = f"gana {_nombre(datos, ids[0])}."
    return _placa(
        "El clásico", marcador, f"{_nombres(datos, ids)} se cruzaron {veces} veces, más que nadie: {cierre}",
        jugadores=_fichas(datos, ids),
    )


def _historia_sorpresa(datos):
    todas = [f for d in datos["todas"] for f in d["probabilidades"]]
    if not todas:
        return None
    f = min(todas, key=lambda f: f["probabilidad_ganador"])
    return _placa(
        "El batacazo histórico", _porcentaje(f["probabilidad_ganador"]),
        f"Era la chance de {_nombre(datos, f['ganador_id'])} contra {_nombre(datos, f['perdedor_id'])} "
        f"en {f['torneo_nombre']}. Ganó igual.",
        jugadores=_fichas(datos, [f["ganador_id"], f["perdedor_id"]]),
    )


def _historia_racha(datos):
    ids, racha = _maximos(_mejores_rachas(_todos_los_partidos(datos)))
    if racha < 2:
        return None
    verbo = "ganó" if len(ids) == 1 else "ganaron"
    return _placa(
        "Imparable", racha, f"{_nombres(datos, ids)} {verbo} {racha} partidos seguidos, la racha más larga de todas.",
        jugadores=_fichas(datos, ids),
    )


def _historia_podios(datos):
    conteo = {}
    for d in datos["todas"]:
        for jugador_id, puesto in d["puestos"].items():
            if puesto <= 3:
                conteo[jugador_id] = conteo.get(jugador_id, 0) + 1
    ids, veces = _maximos(conteo)
    if not ids:
        return None
    verbo = "terminó" if len(ids) == 1 else "terminaron"
    total = len(datos["todas"])
    cuantas = f"las {total} fechas" if veces == total else f"{veces} de {total} fechas"
    return _placa(
        "Vive en el podio" if len(ids) == 1 else "Viven en el podio", f"{veces} podios",
        f"{_nombres(datos, ids)} {verbo} entre los tres primeros en {cuantas}.",
        jugadores=_fichas(datos, ids),
    )


def _historia_titulos(datos):
    ids, veces = _maximos(_titulos(datos["todas"]))
    if veces < 2:
        return None
    verbo = "salió primero" if len(ids) == 1 else "salieron primeros"
    return _placa(
        "Más títulos que nadie", f"{veces} títulos", f"{_nombres(datos, ids)} {verbo} {veces} veces.",
        jugadores=_fichas(datos, ids),
    )


CURIOSIDADES_COMPLETA = {
    "completa_presencia": _historia_presencia,
    "completa_peleador": _historia_peleador,
    "completa_clasico": _historia_clasico,
    "completa_sorpresa": _historia_sorpresa,
    "completa_racha": _historia_racha,
    "completa_podios": _historia_podios,
    "completa_titulos": _historia_titulos,
}
