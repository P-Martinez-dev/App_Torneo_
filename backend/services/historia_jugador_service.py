"""
El wrapped de cada jugador: su paso por el grupo, contado en placas.

Mismo esquema que historia_service, con los mismos datos (historia_datos):
cada curiosidad es una función que devuelve una placa, o None si no aplica.
Para sumar una nueva: escribir la función, agregarla a CURIOSIDADES y
registrarla en estadisticas_config_service.

Los textos le hablan al jugador ("ganaste"). Quien todavía no ganó ningún
partido tiene su wrapped igual, pero no se le muestran el 0%, su pesadilla
ni el puesto en el ranking: se cuenta cuánto jugó, cuándo llegó y contra
quiénes.
"""
from services import historia_datos as hd

MAX_CURIOSIDADES = 6
# Cuántos nombres entran en una placa cuando hay empate. Con más, el dato
# ya no dice nada de nadie.
MAX_EMPATADOS = 3
MIN_CRUCES = 2
MIN_RACHA = 3
# Partidos que hacen falta para que "nadie" o "la única persona" signifique
# algo.
MIN_PARTIDOS_HISTORIAL = 10
MIN_FECHAS_ASISTENCIA = 3
# Por encima de esto el rating ya te daba como favorito.
PROBABILIDAD_NO_FAVORITO = 0.5


class JugadorSinHistoriaError(Exception):
    pass


def obtener_wrapped(jugador_id: int) -> dict:
    datos_fechas = hd.obtener_datos()
    jugadas = [d for d in datos_fechas if jugador_id in d["participantes"]]
    if not jugadas:
        raise JugadorSinHistoriaError(f"El jugador {jugador_id} no jugó ningún torneo finalizado")

    datos = _reunir_datos_jugador(jugador_id, datos_fechas, jugadas)
    fila = next((f for f in datos_fechas[-1]["ranking"] if f["jugador_id"] == jugador_id), None)
    return {
        "jugador": hd.fichas(datos, [jugador_id])[0],
        "cantidad_fechas": len(jugadas),
        "cantidad_partidos": len(datos["partidos"]),
        "ganados": datos["ganados"],
        "perdidos": datos["perdidos"],
        "fecha_debut": jugadas[0]["torneo"].fecha.isoformat(),
        "curiosidades": hd.elegir_curiosidades(datos, CURIOSIDADES, MAX_CURIOSIDADES),
        "recorrido": _recorrido(datos),
        "ranking": {"puesto": fila["puesto"], "puntos": fila["puntos"]} if fila and datos["ganados"] else None,
        "cantidad_jugadores": len(hd.presencias(datos_fechas)),
    }


def _reunir_datos_jugador(jugador_id, datos_fechas, jugadas):
    ultima = datos_fechas[-1]
    partidos = [p for d in jugadas for p in d["partidos"] if jugador_id in (p.jugador1_id, p.jugador2_id)]
    ganados = sum(1 for p in partidos if p.ganador_id == jugador_id)
    return {
        "jugador_id": jugador_id,
        "todas": datos_fechas,
        "jugadas": jugadas,
        "partidos": partidos,
        "ganados": ganados,
        "perdidos": len(partidos) - ganados,
        "rivales": _historial_por_rival(jugador_id, partidos),
        "jugadores": ultima["jugadores"],
        "peleadores": ultima["peleadores"],
    }


def _historial_por_rival(jugador_id, partidos):
    """{rival_id: (ganados, perdidos)}, desde el lado del jugador."""
    historial = {}
    for p in partidos:
        rival_id = p.jugador2_id if p.jugador1_id == jugador_id else p.jugador1_id
        ganados, perdidos = historial.get(rival_id, (0, 0))
        if p.ganador_id == jugador_id:
            ganados += 1
        else:
            perdidos += 1
        historial[rival_id] = (ganados, perdidos)
    return historial


def _recorrido(datos):
    """El puesto en cada fecha desde el debut. puesto None: no jugó."""
    desde = datos["todas"].index(datos["jugadas"][0])
    return [
        {
            "torneo_id": d["torneo"].id,
            "nombre": d["torneo"].nombre,
            "puesto": d["puestos"].get(datos["jugador_id"]),
        }
        for d in datos["todas"][desde:]
    ]


# =========================================================
# Ayudas
# =========================================================

def _extremo(datos, ganando):
    """Los rivales con más victorias a favor (ganando=True) o en contra,
    entre los que tienen el historial inclinado para ese lado. Si empatan
    en cantidad, define el historial más parejo del otro lado: 6-0 le gana
    a 6-1. Devuelve (ids, a_favor, en_contra)."""
    lado, otro = (0, 1) if ganando else (1, 0)
    candidatos = {
        rival: (h[lado], -h[otro]) for rival, h in datos["rivales"].items()
        if h[lado] >= MIN_CRUCES and h[lado] > h[otro]
    }
    ids, mejor = hd.maximos(candidatos)
    if not ids or len(ids) > MAX_EMPATADOS:
        return [], 0, 0
    return ids, mejor[0], -mejor[1]


def _podios(datos_fechas):
    conteo = {}
    for d in datos_fechas:
        for jugador_id, puesto in d["puestos"].items():
            if puesto <= 3:
                conteo[jugador_id] = conteo.get(jugador_id, 0) + 1
    return conteo


def _es_record(conteo, jugador_id):
    """(tiene el valor más alto, lo comparte con alguien, el valor)"""
    ids, valor = hd.maximos(conteo)
    return jugador_id in ids, len(ids) > 1, valor


# =========================================================
# Curiosidades
# =========================================================

def _debut(datos):
    primera = datos["jugadas"][0]
    torneo = primera["torneo"]
    if not primera["anteriores"]:
        return hd.placa(
            "Desde el día uno", "Fecha 1", f"Estuviste en {torneo.nombre}, donde empezó todo.", prioridad=62,
        )
    vistos = {j for d in primera["anteriores"] for j in d["participantes"]}
    companeros = [j for j in primera["participantes"] if j not in vistos and j != datos["jugador_id"]]
    texto = f"Llegaste en {torneo.nombre}"
    texto += f", junto a {hd.nombres(datos, companeros)}." if companeros else ", y fuiste la única cara nueva."
    numero = datos["todas"].index(primera) + 1
    return hd.placa("Tu debut", f"Fecha {numero}", texto, prioridad=40, jugadores=hd.fichas(datos, companeros))


def _asistencia_perfecta(datos):
    total = len(datos["todas"])
    if total < MIN_FECHAS_ASISTENCIA or len(datos["jugadas"]) != total:
        return None
    otros = [
        j for j, veces in hd.presencias(datos["todas"]).items()
        if veces == total and j != datos["jugador_id"]
    ]
    if not otros:
        texto = "Jugaste todas las fechas. Nadie más puede decir lo mismo."
    elif len(otros) <= MAX_EMPATADOS:
        verbo = "hizo" if len(otros) == 1 else "hicieron"
        texto = f"Jugaste todas las fechas. Lo mismo {verbo} {hd.nombres(datos, otros)}."
    else:
        texto = "Jugaste todas las fechas."
    return hd.placa("No faltaste nunca", f"{total} de {total}", texto, prioridad=88)


def _rivales_distintos(datos):
    cantidad = len(datos["rivales"])
    if cantidad < 2:
        return None
    posibles = len(hd.presencias(datos["todas"])) - 1
    if cantidad == posibles:
        texto = "Jugaste contra todas las personas que pasaron por el grupo."
    else:
        texto = f"Jugaste contra {cantidad} de las {posibles} personas que pasaron por el grupo."
    return hd.placa("Caras conocidas", f"{cantidad} rivales", texto, prioridad=42)


def _peleador(datos):
    conteo = {}
    for p in datos["partidos"]:
        propio = p.jugador1_peleador_id if p.jugador1_id == datos["jugador_id"] else p.jugador2_peleador_id
        if propio is not None:
            conteo[propio] = conteo.get(propio, 0) + 1
    ids, veces = hd.maximos(conteo)
    if len(ids) != 1 or veces < hd.MIN_USOS_PELEADOR or ids[0] not in datos["peleadores"]:
        return None
    total = sum(conteo.values())
    return hd.placa(
        "Tu peleador", datos["peleadores"][ids[0]].nombre,
        f"Lo elegiste en {veces} de los {total} partidos que tienen el peleador cargado.", prioridad=78,
        peleador=hd.ficha_peleador(datos, ids[0]),
    )


def _rival_frecuente(datos):
    """Con quién más jugó. No aparece si esa persona ya es su cliente o su
    pesadilla: sería contar lo mismo dos veces."""
    ids, veces = hd.maximos({rival: sum(h) for rival, h in datos["rivales"].items()})
    if veces < MIN_CRUCES or len(ids) > MAX_EMPATADOS:
        return None
    contadas = [placa for placa in (_cliente(datos), _pesadilla(datos)) if placa]
    if any(ficha["id"] in ids for placa in contadas for ficha in placa["jugadores"]):
        return None
    texto = f"Te cruzaste {veces} veces con {hd.nombres(datos, ids)}, más que con nadie."
    if len(ids) > 1:
        texto = f"Te cruzaste {veces} veces con cada uno: {hd.nombres(datos, ids)}."
    return hd.placa("Otra vez vos", f"{veces} cruces", texto, prioridad=45, jugadores=hd.fichas(datos, ids))


def _mano_a_mano(datos):
    parejos = {
        rival: h[0] for rival, h in datos["rivales"].items() if h[0] == h[1] and h[0] >= MIN_CRUCES
    }
    ids, ganados = hd.maximos(parejos)
    if not ids or len(ids) > MAX_EMPATADOS:
        return None
    return hd.placa(
        "Cuentas pendientes", f"{ganados}-{ganados}", f"Así están con {hd.nombres(datos, ids)}. Falta el desempate.",
        prioridad=57, jugadores=hd.fichas(datos, ids),
    )


def _cliente(datos):
    ids, ganados, perdidos = _extremo(datos, ganando=True)
    if not ids:
        return None
    una = len(ids) == 1
    cierre = "La mayoría fueron para vos." if perdidos else "Ganaste siempre."
    return hd.placa(
        "Tu cliente" if una else "Tus clientes", f"{ganados}-{perdidos}",
        f"Es tu historial contra {'' if una else 'cada uno: '}{hd.nombres(datos, ids)}. {cierre}",
        prioridad=75, jugadores=hd.fichas(datos, ids),
    )


def _pesadilla(datos):
    if datos["ganados"] == 0:
        return None
    ids, perdidos, ganados = _extremo(datos, ganando=False)
    if not ids:
        return None
    una = len(ids) == 1
    le_ganan = [rival for rival, (g, p) in datos["rivales"].items() if p > g]
    if una and le_ganan == ids and len(datos["partidos"]) >= MIN_PARTIDOS_HISTORIAL:
        cierre = "Es la única persona que lo tiene a favor contra vos."
    elif ganados:
        cierre = "La mayoría se te escaparon."
    else:
        cierre = "Quedó pendiente la revancha."
    return hd.placa(
        "Tu pesadilla" if una else "Tus pesadillas", f"{ganados}-{perdidos}",
        f"Es tu historial contra {'' if una else 'cada uno: '}{hd.nombres(datos, ids)}. {cierre}",
        prioridad=74, jugadores=hd.fichas(datos, ids),
    )


def _racha(datos):
    propia = hd.mejores_rachas(datos["partidos"]).get(datos["jugador_id"], 0)
    if propia < MIN_RACHA:
        return None
    es_record, compartido, _ = _es_record(hd.mejores_rachas(hd.todos_los_partidos(datos)), datos["jugador_id"])
    if not es_record:
        return hd.placa("Tu mejor racha", propia, f"Llegaste a ganar {propia} partidos seguidos.", prioridad=60)
    cierre = "Comparten la racha más larga de la historia." if compartido else "Es la racha más larga de la historia."
    return hd.placa("Imparable", propia, f"Ganaste {propia} partidos seguidos. {cierre}", prioridad=90)


def _batacazo(datos):
    todas = [f for d in datos["todas"] for f in d["probabilidades"]]
    propias = [f for f in todas if f["ganador_id"] == datos["jugador_id"]]
    if not propias:
        return None
    f = min(propias, key=lambda f: f["probabilidad_ganador"])
    probabilidad = f["probabilidad_ganador"]
    if probabilidad >= PROBABILIDAD_NO_FAVORITO:
        return None
    etiqueta, prioridad, cierre = "Tu victoria más difícil", 55, "Ganaste igual."
    if probabilidad < hd.PROBABILIDAD_SORPRESA:
        etiqueta, prioridad = "Tu batacazo", 80
    if probabilidad == min(f["probabilidad_ganador"] for f in todas):
        etiqueta, prioridad = "El batacazo histórico", 97
        cierre = "Ganaste igual, y nadie logró algo más difícil."
    rival = f["perdedor_id"]
    return hd.placa(
        etiqueta, hd.porcentaje(probabilidad),
        f"Era tu chance contra {hd.nombre(datos, rival)} en {f['torneo_nombre']}. {cierre}",
        prioridad=prioridad, jugadores=hd.fichas(datos, [rival]),
    )


def _unica_persona_que_le_gana(datos):
    """Alguien con muchos partidos contra quien nadie más tiene el
    historial a favor."""
    partidos = hd.todos_los_partidos(datos)
    for rival, (ganados, perdidos) in datos["rivales"].items():
        if ganados < MIN_CRUCES or ganados <= perdidos:
            continue
        del_rival = [p for p in partidos if rival in (p.jugador1_id, p.jugador2_id)]
        if len(del_rival) < MIN_PARTIDOS_HISTORIAL:
            continue
        le_ganan = [r for r, (g, p) in _historial_por_rival(rival, del_rival).items() if p > g]
        if le_ganan == [datos["jugador_id"]]:
            return hd.placa(
                "Solo vos", f"{ganados}-{perdidos}",
                f"Sos la única persona con el historial a favor contra {hd.nombre(datos, rival)}.",
                prioridad=99, jugadores=hd.fichas(datos, [rival]),
            )
    return None


def _nadie_a_favor(datos):
    if len(datos["partidos"]) < MIN_PARTIDOS_HISTORIAL:
        return None
    if any(perdidos > ganados for ganados, perdidos in datos["rivales"].values()):
        return None
    return hd.placa(
        "Sin dueño", "Nadie", f"De tus {len(datos['rivales'])} rivales, nadie tiene el historial a favor contra vos.",
        prioridad=91,
    )


def _podios_record(datos):
    es_record, compartido, veces = _es_record(_podios(datos["todas"]), datos["jugador_id"])
    if not es_record or veces < 2:
        return None
    cierre = "Nadie tiene más." if compartido else "Más que nadie."
    jugadas = len(datos["jugadas"])
    cuantas = f"tus {jugadas} fechas" if veces == jugadas else f"{veces} de tus {jugadas} fechas"
    return hd.placa(
        "Vivís en el podio", f"{veces} podios",
        f"Terminaste entre los tres primeros en {cuantas}. {cierre}",
        prioridad=92,
    )


def _mejor_fecha(datos):
    """Los títulos, si tiene. Si no, el mejor puesto (con una sola fecha no
    hay nada para comparar)."""
    jugador_id = datos["jugador_id"]
    ganadas = [d["torneo"].nombre for d in datos["jugadas"] if jugador_id in d["campeones"]]
    if ganadas:
        es_record, compartido, _ = _es_record(hd.titulos(datos["todas"]), jugador_id)
        una = len(ganadas) == 1
        texto = f"Saliste primero en {hd.enumerar(ganadas)}."
        if es_record and not una:
            texto += " Nadie tiene más títulos." if compartido else " Más títulos que nadie."
        return hd.placa(
            "Tu título" if una else "Tu vitrina", "1° puesto" if una else f"{len(ganadas)} títulos", texto,
            prioridad=98 if es_record and not una else 89,
        )
    puestos = {
        d["torneo"].nombre: -d["puestos"][jugador_id] for d in datos["jugadas"] if jugador_id in d["puestos"]
    }
    nombres, mejor = hd.maximos(puestos)
    if len(datos["jugadas"]) < 2 or not nombres or len(nombres) > MAX_EMPATADOS:
        return None
    etiqueta = "Tu mejor fecha" if len(nombres) == 1 else "Tus mejores fechas"
    return hd.placa(etiqueta, f"{-mejor}° puesto", f"Fue en {hd.enumerar(nombres)}.", prioridad=70)


# El orden es el de lectura: primero cómo llegó, después contra quiénes, y
# al final lo más grande que logró.
CURIOSIDADES = {
    "jugador_debut": _debut,
    "jugador_asistencia_perfecta": _asistencia_perfecta,
    "jugador_rivales_distintos": _rivales_distintos,
    "jugador_peleador": _peleador,
    "jugador_rival_frecuente": _rival_frecuente,
    "jugador_mano_a_mano": _mano_a_mano,
    "jugador_cliente": _cliente,
    "jugador_pesadilla": _pesadilla,
    "jugador_racha": _racha,
    "jugador_batacazo": _batacazo,
    "jugador_unica_persona": _unica_persona_que_le_gana,
    "jugador_nadie_a_favor": _nadie_a_favor,
    "jugador_podios": _podios_record,
    "jugador_mejor_fecha": _mejor_fecha,
}
