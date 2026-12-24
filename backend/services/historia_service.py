"""
"La historia": la línea de tiempo del grupo y el wrapped de cada fecha.

De dónde salen los datos y cómo se arma una placa está en hd.
Acá está QUÉ se cuenta: cada curiosidad es una función que recibe los datos
de una fecha y devuelve una placa, o None si en esa fecha no hay nada para
contar. Para sumar una nueva: escribir la función, agregarla a
CURIOSIDADES_FECHA (o a CURIOSIDADES_COMPLETA) y registrarla en
estadisticas_config_service.
"""
from services import historia_datos as hd

MAX_CURIOSIDADES_POR_FECHA = 5
MIN_RACHA_EN_CANCHA = 4
# Diferencia de victorias para destacar que el título no fue para quien más
# ganó. Con 1 o 2 no dice nada: en grupos + eliminación pasa casi siempre.
MIN_DIFERENCIA_VICTORIAS = 3
MIN_EMPATADOS = 3
MIN_SUBIDA_RANKING = 3


def obtener_historia() -> dict:
    """{"fechas": [...], "completa": {...} | None}, con las fechas en orden
    cronológico. 'completa' es el resumen de toda la historia, y recién
    tiene sentido con más de una fecha jugada."""
    datos_fechas = hd.obtener_datos()
    return {
        "fechas": [_armar_fecha(datos) for datos in datos_fechas],
        "completa": _armar_completa(datos_fechas) if len(datos_fechas) > 1 else None,
    }


def _armar_fecha(datos):
    torneo = datos["torneo"]
    curiosidades = hd.elegir_curiosidades(
        datos, CURIOSIDADES_FECHA, MAX_CURIOSIDADES_POR_FECHA
    )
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
        "campeones": hd.fichas(datos, datos["campeones"]),
        "titular": titular,
        "curiosidades": curiosidades,
        "podio": [
            {"puesto": puesto, "jugadores": hd.fichas(datos, hd.con_puesto(datos["puestos"], puesto))}
            for puesto in (1, 2, 3) if hd.con_puesto(datos["puestos"], puesto)
        ],
        "ranking": hd.resumir_ranking(datos["ranking"]),
    }


def _armar_completa(datos_fechas):
    ultima = datos_fechas[-1]
    # Por cantidad de fechas jugadas: los que más estuvieron, primero.
    presencias = hd.presencias(datos_fechas)
    todos = sorted(presencias, key=lambda j: (-presencias[j], hd.nombre(ultima, j)))
    return {
        "cantidad_torneos": len(datos_fechas),
        "cantidad_jugadores": len(todos),
        "cantidad_partidos": sum(len(d["partidos"]) for d in datos_fechas),
        "fecha_desde": datos_fechas[0]["torneo"].fecha.isoformat(),
        "fecha_hasta": ultima["torneo"].fecha.isoformat(),
        "curiosidades": hd.elegir_curiosidades(ultima, CURIOSIDADES_COMPLETA),
        "ranking": hd.resumir_ranking(ultima["ranking"]),
        "jugadores": hd.fichas(ultima, todos),
    }


# =========================================================
# Curiosidades de una fecha
# =========================================================

def _fundadores(datos):
    if datos["anteriores"]:
        return None
    ids = datos["participantes"]
    return hd.placa(
        "Donde empezó todo", len(ids), f"Estuvieron en la primera fecha: {hd.nombres(datos, ids)}.",
        titular="La primera fecha de todas", prioridad=70, jugadores=hd.fichas(datos, ids),
    )


def _debuts(datos):
    if not datos["anteriores"]:
        return None
    vistos = {j for d in datos["anteriores"] for j in d["participantes"]}
    nuevos = [j for j in datos["participantes"] if j not in vistos]
    if not nuevos:
        return None
    una = len(nuevos) == 1
    return hd.placa(
        "Caras nuevas", len(nuevos),
        f"{hd.nombres(datos, nuevos)} {'jugó' if una else 'jugaron'} por primera vez.",
        titular=f"{'Debutó' if una else 'Debutaron'} {hd.nombres(datos, nuevos)}",
        prioridad=60, jugadores=hd.fichas(datos, nuevos),
    )


def _asistencia(datos):
    """La fecha con más o con menos jugadores de todas, si es una sola."""
    cantidades = [len(d["participantes"]) for d in datos["todas"]]
    propia = len(datos["participantes"])
    if len(cantidades) < 3 or cantidades.count(propia) > 1:
        return None
    if propia == max(cantidades):
        return hd.placa("Récord", propia, "La fecha con más jugadores de la historia.", prioridad=62)
    if propia == min(cantidades):
        return hd.placa("Pocos pero buenos", propia, "La fecha con menos jugadores de la historia.", prioridad=45)
    return None


def _peleador_mas_usado(datos):
    ids, veces = hd.maximos(hd.conteo_peleadores(datos["partidos"]))
    if len(ids) != 1 or veces < hd.MIN_USOS_PELEADOR or ids[0] not in datos["peleadores"]:
        return None
    nombre = datos["peleadores"][ids[0]].nombre
    return hd.placa(
        "El peleador de la fecha", nombre, f"Apareció {veces} veces, más que cualquier otro.",
        titular=f"{nombre}, el peleador más elegido", prioridad=65, peleador=hd.ficha_peleador(datos, ids[0]),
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
        return hd.placa("Sin vueltas", hd.porcentaje(barridas / total), texto, prioridad=50)
    texto = f"{cerrados} de {total} partidos se fueron al tercer round."
    return hd.placa("Todo al límite", hd.porcentaje(cerrados / total), texto, prioridad=55)


def _cruce_repetido(datos):
    pares, veces = hd.maximos(hd.conteo_cruces(datos["partidos"]))
    if veces < 2 or len(pares) != 1:
        return None
    ids = sorted(pares[0], key=lambda j: hd.nombre(datos, j))
    return hd.placa(
        "Otra vez vos", f"{veces} veces",
        f"{hd.nombres(datos, ids)} se cruzaron {veces} veces en la misma fecha.",
        prioridad=52, jugadores=hd.fichas(datos, ids),
    )


def _racha_en_cancha(datos):
    if datos["torneo"].modo != "rey_de_la_cancha":
        return None
    ids, racha = hd.maximos(hd.mejores_rachas(datos["partidos"]))
    if racha < MIN_RACHA_EN_CANCHA:
        return None
    verbo = "ganó" if len(ids) == 1 else "ganaron"
    return hd.placa(
        "No suelta la cancha" if len(ids) == 1 else "No sueltan la cancha", racha, f"{hd.nombres(datos, ids)} {verbo} {racha} partidos seguidos en la cancha.",
        prioridad=80, jugadores=hd.fichas(datos, ids),
    )


def _sorpresa(datos):
    if not datos["probabilidades"]:
        return None
    f = min(datos["probabilidades"], key=lambda f: f["probabilidad_ganador"])
    if f["probabilidad_ganador"] >= hd.PROBABILIDAD_SORPRESA:
        return None
    ganador, perdedor = hd.nombre(datos, f["ganador_id"]), hd.nombre(datos, f["perdedor_id"])
    porcentaje = hd.porcentaje(f["probabilidad_ganador"])
    return hd.placa(
        "El batacazo", porcentaje,
        f"Era la chance que el rating le daba a {ganador} contra {perdedor}. Ganó igual.",
        titular=f"{ganador} le ganó a {perdedor} con {porcentaje} de chances",
        prioridad=85, jugadores=hd.fichas(datos, [f["ganador_id"], f["perdedor_id"]]),
    )


def _titulo_compartido(datos):
    ids = datos["campeones"]
    if len(ids) < 2:
        return None
    return hd.placa(
        "Nadie cedió", f"{len(ids)} en la cima", f"{hd.nombres(datos, ids)} terminaron con los mismos puntos.",
        titular=f"{hd.nombres(datos, ids)} compartieron el primer puesto",
        prioridad=96, jugadores=hd.fichas(datos, ids), revela_podio=True,
    )


def _nunca_se_cruzaron(datos):
    """Primero y segundo de un todos contra todos que no jugaron entre sí:
    pasa cuando la fecha se terminó con partidos sin jugar."""
    segundos = hd.con_puesto(datos["puestos"], 2)
    if datos["torneo"].modo != "todos_contra_todos" or len(datos["campeones"]) != 1 or len(segundos) != 1:
        return None
    ids = [datos["campeones"][0], segundos[0]]
    if frozenset(ids) in hd.conteo_cruces(datos["partidos"]):
        return None
    cantidad = len(datos["participantes"])
    sin_jugar = cantidad * (cantidad - 1) // 2 - len(datos["partidos"])
    return hd.placa(
        "La final que no fue", "0 cruces",
        f"{hd.nombres(datos, ids)} terminaron primero y segundo sin enfrentarse: "
        f"quedaron {sin_jugar} partidos sin jugar.",
        titular=f"{hd.nombres(datos, ids)}: primero y segundo sin cruzarse",
        prioridad=100, jugadores=hd.fichas(datos, ids), revela_podio=True,
    )


def _campeon_sin_derrotas(datos):
    invictos = [j for j in datos["campeones"] if datos["record"].get(j, (0, 1))[1] == 0]
    if len(invictos) != 1:
        return None
    ganados = datos["record"][invictos[0]][0]
    nombre = hd.nombre(datos, invictos[0])
    return hd.placa(
        "Paso perfecto", f"{ganados}-0", f"{nombre} ganó el título sin perder un solo partido.",
        titular=f"{nombre} ganó todo: {ganados}-0", prioridad=90,
        jugadores=hd.fichas(datos, invictos), revela_podio=True,
    )


def _campeon_debutante(datos):
    if not datos["anteriores"] or len(datos["campeones"]) != 1:
        return None
    campeon = datos["campeones"][0]
    if any(campeon in d["participantes"] for d in datos["anteriores"]):
        return None
    return hd.placa(
        "Llegar y ganar", "1ra fecha", f"{hd.nombre(datos, campeon)} se llevó el título en su debut.",
        prioridad=98, jugadores=hd.fichas(datos, [campeon]), revela_podio=True,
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
    return hd.placa(
        "Defendió la corona", f"{seguidos} al hilo", f"{hd.nombre(datos, campeon)} ganó {seguidos} fechas seguidas.",
        prioridad=93, jugadores=hd.fichas(datos, [campeon]), revela_podio=True,
    )


def _suma_titulos(datos):
    """Un título más para alguien que ya tenía. Los que además son seguidos
    ya los cuenta _titulos_seguidos."""
    if len(datos["campeones"]) != 1 or _titulos_seguidos(datos):
        return None
    campeon = datos["campeones"][0]
    total = hd.titulos(datos["anteriores"]).get(campeon, 0) + 1
    if total < 2:
        return None
    return hd.placa(
        "Vitrina", f"{total} títulos", f"{hd.nombre(datos, campeon)} volvió a ganar y ya suma {total}.",
        titular=f"{hd.nombre(datos, campeon)} llega a los {total} títulos",
        prioridad=75, jugadores=hd.fichas(datos, [campeon]), revela_podio=True,
    )


def _campeon_con_menos_victorias(datos):
    if len(datos["campeones"]) != 1:
        return None
    campeon = datos["campeones"][0]
    ganados = {j: r[0] for j, r in datos["record"].items()}
    ids, maximo = hd.maximos(ganados)
    propias = ganados.get(campeon, 0)
    if maximo - propias < MIN_DIFERENCIA_VICTORIAS:
        return None
    verbo = "ganó" if len(ids) == 1 else "ganaron"
    return hd.placa(
        "Ganar cuando importa", f"{propias} vs {maximo}",
        f"{hd.nombres(datos, ids)} {verbo} {maximo} partidos. "
        f"{hd.nombre(datos, campeon)} ganó {propias}, y se llevó el título.",
        titular=f"{hd.nombre(datos, campeon)} ganó el título con {propias} victorias; {hd.nombres(datos, ids)} tuvo {maximo}"
        if len(ids) == 1 else None,
        prioridad=94, jugadores=hd.fichas(datos, [campeon] + ids), revela_podio=True,
    )


def _empate_multiple(datos):
    for puesto in (2, 3):
        ids = hd.con_puesto(datos["puestos"], puesto)
        # En grupos + eliminación los puestos se comparten por instancia
        # alcanzada, no por haber empatado.
        if len(ids) >= MIN_EMPATADOS and datos["torneo"].modo == "todos_contra_todos":
            return hd.placa(
                "Amontonados", len(ids), f"{hd.nombres(datos, ids)} empataron en el {puesto}° puesto.",
                titular=f"{len(ids)} jugadores empatados en el {puesto}° puesto",
                prioridad=78, jugadores=hd.fichas(datos, ids), revela_podio=True,
            )
    return None


def _cambio_de_lider(datos):
    if not datos["anteriores"]:
        return None
    antes = set(hd.con_puesto({f["jugador_id"]: f["puesto"] for f in datos["anteriores"][-1]["ranking"]}, 1))
    ahora = hd.con_puesto({f["jugador_id"]: f["puesto"] for f in datos["ranking"]}, 1)
    nuevos = [j for j in ahora if j not in antes]
    if not nuevos:
        return None
    siguen = [j for j in ahora if j in antes]
    una = len(nuevos) == 1
    if siguen:
        texto = f"{hd.nombres(datos, nuevos)} {'alcanzó' if una else 'alcanzaron'} a {hd.nombres(datos, siguen)} en lo más alto del ranking general."
    else:
        texto = f"{hd.nombres(datos, nuevos)} {'pasó' if una else 'pasaron'} al frente del ranking general."
    return hd.placa(
        "Cambio en la cima", "N° 1", texto, prioridad=88,
        jugadores=hd.fichas(datos, nuevos + siguen), revela_podio=True,
    )


def _mayor_subida(datos):
    subidas = {
        f["jugador_id"]: f["movimiento"]["cantidad"] for f in datos["ranking"]
        if f["movimiento"] and f["movimiento"]["tipo"] == "subio"
    }
    ids, puestos = hd.maximos(subidas)
    if puestos < MIN_SUBIDA_RANKING or len(ids) != 1:
        return None
    return hd.placa(
        "En ascenso", f"+{puestos}", f"{hd.nombre(datos, ids[0])} subió {puestos} puestos en el ranking general.",
        prioridad=58, jugadores=hd.fichas(datos, ids), revela_podio=True,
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

def _historia_presencia(datos):
    ids, veces = hd.maximos(hd.presencias(datos["todas"]))
    una, total = len(ids) == 1, len(datos["todas"])
    if veces == total:
        texto = f"{hd.nombres(datos, ids)} no {'faltó' if una else 'faltaron'} nunca."
    else:
        texto = f"{hd.nombres(datos, ids)} {'es' if una else 'son'} quien{'' if una else 'es'} más fechas {'jugó' if una else 'jugaron'}."
    return hd.placa("Siempre estuvo ahí", f"{veces} de {total}", texto, jugadores=hd.fichas(datos, ids))


def _historia_peleador(datos):
    ids, veces = hd.maximos(hd.conteo_peleadores(hd.todos_los_partidos(datos)))
    if len(ids) != 1 or veces < hd.MIN_USOS_PELEADOR or ids[0] not in datos["peleadores"]:
        return None
    return hd.placa(
        "El favorito del grupo", datos["peleadores"][ids[0]].nombre,
        f"Es el peleador más usado: apareció {veces} veces en los partidos que lo tienen cargado.",
        peleador=hd.ficha_peleador(datos, ids[0]),
    )


def _historia_clasico(datos):
    pares, veces = hd.maximos(hd.conteo_cruces(hd.todos_los_partidos(datos)))
    if veces < 2 or len(pares) != 1:
        return None
    ganados = {j: 0 for j in pares[0]}
    for p in hd.todos_los_partidos(datos):
        if frozenset((p.jugador1_id, p.jugador2_id)) == pares[0]:
            ganados[p.ganador_id] += 1
    ids = sorted(ganados, key=lambda j: (-ganados[j], hd.nombre(datos, j)))
    marcador = f"{ganados[ids[0]]}-{ganados[ids[1]]}"
    if ganados[ids[0]] == ganados[ids[1]]:
        cierre = f"están {marcador}."
    else:
        cierre = f"gana {hd.nombre(datos, ids[0])}."
    return hd.placa(
        "El clásico", marcador, f"{hd.nombres(datos, ids)} se cruzaron {veces} veces, más que nadie: {cierre}",
        jugadores=hd.fichas(datos, ids),
    )


def _historia_sorpresa(datos):
    todas = [f for d in datos["todas"] for f in d["probabilidades"]]
    if not todas:
        return None
    f = min(todas, key=lambda f: f["probabilidad_ganador"])
    return hd.placa(
        "El batacazo histórico", hd.porcentaje(f["probabilidad_ganador"]),
        f"Era la chance de {hd.nombre(datos, f['ganador_id'])} contra {hd.nombre(datos, f['perdedor_id'])} "
        f"en {f['torneo_nombre']}. Ganó igual.",
        jugadores=hd.fichas(datos, [f["ganador_id"], f["perdedor_id"]]),
    )


def _historia_racha(datos):
    ids, racha = hd.maximos(hd.mejores_rachas(hd.todos_los_partidos(datos)))
    if racha < 2:
        return None
    verbo = "ganó" if len(ids) == 1 else "ganaron"
    return hd.placa(
        "Imparable", racha, f"{hd.nombres(datos, ids)} {verbo} {racha} partidos seguidos, la racha más larga de todas.",
        jugadores=hd.fichas(datos, ids),
    )


def _historia_podios(datos):
    conteo = {}
    for d in datos["todas"]:
        for jugador_id, puesto in d["puestos"].items():
            if puesto <= 3:
                conteo[jugador_id] = conteo.get(jugador_id, 0) + 1
    ids, veces = hd.maximos(conteo)
    if not ids:
        return None
    verbo = "terminó" if len(ids) == 1 else "terminaron"
    total = len(datos["todas"])
    cuantas = f"las {total} fechas" if veces == total else f"{veces} de {total} fechas"
    return hd.placa(
        "Vive en el podio" if len(ids) == 1 else "Viven en el podio", f"{veces} podios",
        f"{hd.nombres(datos, ids)} {verbo} entre los tres primeros en {cuantas}.",
        jugadores=hd.fichas(datos, ids),
    )


def _historia_titulos(datos):
    ids, veces = hd.maximos(hd.titulos(datos["todas"]))
    if veces < 2:
        return None
    verbo = "salió primero" if len(ids) == 1 else "salieron primeros"
    return hd.placa(
        "Más títulos que nadie", f"{veces} títulos", f"{hd.nombres(datos, ids)} {verbo} {veces} veces.",
        jugadores=hd.fichas(datos, ids),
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
