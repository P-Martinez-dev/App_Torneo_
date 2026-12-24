from repositories import config_estadistica_repository

# Registro central de TODAS las estadísticas que se pueden apagar,
# agrupadas por categoría. Cada 'clave' tiene que coincidir exactamente
# con el nombre del campo que devuelve el service correspondiente (ver
# _filtrar_visibles en cada uno) -- si se agrega una estadística nueva
# en el futuro, hay que sumarla acá también para que aparezca en la
# pantalla de admin.
REGISTRO = [
    # --- Torneo puntual ---
    {"clave": "torneo.rounds", "etiqueta": "Barridas vs. cerrados", "categoria": "Torneo"},
    {"clave": "torneo.instancias_especiales", "etiqueta": "Instancias especiales (desempates/repechajes)", "categoria": "Torneo"},
    {"clave": "torneo.partido_mas_renido", "etiqueta": "Partido más reñido", "categoria": "Torneo"},
    {"clave": "torneo.mas_tiempo_en_cancha", "etiqueta": "Más tiempo en cancha (rey de la cancha)", "categoria": "Torneo"},
    {"clave": "torneo.mas_victorias", "etiqueta": "Más victorias en el torneo", "categoria": "Torneo"},
    {"clave": "torneo.peleador_mas_usado", "etiqueta": "Peleador más usado", "categoria": "Torneo"},
    {"clave": "torneo.rival_mas_diverso", "etiqueta": "Rival más diverso", "categoria": "Torneo"},

    # --- Jugador ---
    {"clave": "jugador.ultimos_resultados", "etiqueta": "Últimos resultados", "categoria": "Jugador"},
    {"clave": "jugador.rachas", "etiqueta": "Rachas", "categoria": "Jugador"},
    {"clave": "jugador.rivales.rival_mas_vencido", "etiqueta": "Rival más vencido", "categoria": "Jugador"},
    {"clave": "jugador.rivales.rival_mas_frecuente", "etiqueta": "Rival más frecuente", "categoria": "Jugador"},
    {"clave": "jugador.rivales.matchup_parejo", "etiqueta": "Matchup parejo", "categoria": "Jugador"},
    {"clave": "jugador.rivales.nemesis", "etiqueta": "Némesis", "categoria": "Jugador"},
    {"clave": "jugador.rivales.historial", "etiqueta": "Historial contra cada rival", "categoria": "Jugador"},
    {"clave": "jugador.peleadores.mas_frecuente", "etiqueta": "Peleador más usado (propio)", "categoria": "Jugador"},
    {"clave": "jugador.peleadores.mejor_win_rate", "etiqueta": "Peleador con mejor win rate (propio)", "categoria": "Jugador"},
    {"clave": "jugador.peleadores.peor_win_rate", "etiqueta": "Peleador con peor win rate (propio)", "categoria": "Jugador"},
    {"clave": "jugador.peleadores_rivales.mas_frecuente", "etiqueta": "Peleador rival más frecuente", "categoria": "Jugador"},
    {"clave": "jugador.peleadores_rivales.que_te_gana_mas", "etiqueta": "Peleador que más te gana", "categoria": "Jugador"},
    {"clave": "jugador.peleadores_rivales.que_le_ganas_mas", "etiqueta": "Peleador al que más le ganás", "categoria": "Jugador"},
    {"clave": "jugador.torneos.torneos_jugados_por_modo", "etiqueta": "Torneos jugados por modo", "categoria": "Jugador"},
    {"clave": "jugador.torneos.veces_campeon", "etiqueta": "Veces campeón", "categoria": "Jugador"},
    {"clave": "jugador.torneos.mejor_puesto_historico", "etiqueta": "Mejor puesto histórico", "categoria": "Jugador"},
    {"clave": "jugador.torneos.promedio_puesto", "etiqueta": "Promedio de puesto", "categoria": "Jugador"},
    {"clave": "jugador.veces_en_repechaje_o_desempate", "etiqueta": "Veces en repechaje/desempate", "categoria": "Jugador"},
    {"clave": "jugador.rounds", "etiqueta": "Barridas vs. cerrados (propio)", "categoria": "Jugador"},
    {"clave": "jugador.rey_de_la_cancha.quien_te_elimino_mas", "etiqueta": "Quién te eliminó más (rey de la cancha)", "categoria": "Jugador"},
    {"clave": "jugador.rey_de_la_cancha.a_quien_eliminaste_mas", "etiqueta": "A quién eliminaste más (rey de la cancha)", "categoria": "Jugador"},
    {"clave": "jugador.mejores_victorias", "etiqueta": "Mejores victorias", "categoria": "Jugador"},
    {"clave": "jugador.peores_caidas", "etiqueta": "Peores caídas", "categoria": "Jugador"},

    # --- Peleador ---
    {"clave": "peleador.mas_usado_por", "etiqueta": "Más usado por", "categoria": "Peleador"},
    {"clave": "peleador.a_quien_le_gano_mas", "etiqueta": "A qué peleador le ganó más", "categoria": "Peleador"},
    {"clave": "peleador.con_quien_perdio_mas", "etiqueta": "Con qué peleador perdió más", "categoria": "Peleador"},
    {"clave": "peleador.contra_quien_perdio_mas", "etiqueta": "Contra qué jugador perdió más", "categoria": "Peleador"},
    {"clave": "peleador.contra_quien_jugo_mas", "etiqueta": "Contra qué jugador jugó más", "categoria": "Peleador"},
    {"clave": "peleador.barridas_a_favor", "etiqueta": "Barridas a favor (2-0)", "categoria": "Peleador"},
    {"clave": "peleador.barridas_en_contra", "etiqueta": "Barridas en contra (2-0)", "categoria": "Peleador"},
    {"clave": "peleador.partidos_cerrados", "etiqueta": "Partidos cerrados (2-1)", "categoria": "Peleador"},
    {"clave": "peleador.torneos_distintos", "etiqueta": "En cuántos torneos apareció", "categoria": "Peleador"},
    {"clave": "peleador.primera_vez", "etiqueta": "Primera vez que se usó", "categoria": "Peleador"},
    {"clave": "peleador.ultima_vez", "etiqueta": "Última vez que se usó", "categoria": "Peleador"},
    {"clave": "peleador.espejos", "etiqueta": "Espejos (los dos lo eligieron)", "categoria": "Peleador"},
    {"clave": "peleador.mejor_racha", "etiqueta": "Racha de victorias más larga", "categoria": "Peleador"},
    {"clave": "peleador.peor_enemigo", "etiqueta": "Su peor enemigo (peor win rate)", "categoria": "Peleador"},
    {"clave": "peleador.mejor_resultado", "etiqueta": "Mejor resultado logrado", "categoria": "Peleador"},

    # --- Generales ---
    {"clave": "generales.top_torneos_mas_jugadores", "etiqueta": "Torneos con más jugadores", "categoria": "Generales"},
    {"clave": "generales.top_torneos_mas_partidos", "etiqueta": "Torneos con más partidos", "categoria": "Generales"},
    {"clave": "generales.top_rivalidades_mas_frecuentes", "etiqueta": "Rivalidades más frecuentes", "categoria": "Generales"},
    {"clave": "generales.top_rivalidades_mas_parejas", "etiqueta": "Rivalidades más parejas", "categoria": "Generales"},
    {"clave": "generales.top_padreadas", "etiqueta": "Mayores \"padreadas\"", "categoria": "Generales"},
    {"clave": "generales.top_apariciones_podio", "etiqueta": "Más apariciones en podio", "categoria": "Generales"},
    {"clave": "generales.top_resultados_sorpresivos", "etiqueta": "Resultados más sorpresivos", "categoria": "Generales"},
    {"clave": "generales.distancia_rating_primero_ultimo", "etiqueta": "Distancia de rating (1° a último)", "categoria": "Generales"},

    # --- La historia (placas del wrapped) ---
    {"clave": "historia.fundadores", "etiqueta": "Quiénes estuvieron en la primera fecha", "categoria": "Historia"},
    {"clave": "historia.debuts", "etiqueta": "Debuts", "categoria": "Historia"},
    {"clave": "historia.asistencia", "etiqueta": "Fecha con más o menos jugadores", "categoria": "Historia"},
    {"clave": "historia.peleador_mas_usado", "etiqueta": "Peleador más usado", "categoria": "Historia"},
    {"clave": "historia.definicion_de_rounds", "etiqueta": "Barridas o partidos al tercer round", "categoria": "Historia"},
    {"clave": "historia.cruce_repetido", "etiqueta": "Cruce repetido", "categoria": "Historia"},
    {"clave": "historia.racha_en_cancha", "etiqueta": "Racha en cancha (rey de la cancha)", "categoria": "Historia"},
    {"clave": "historia.sorpresa", "etiqueta": "Resultado más sorpresivo", "categoria": "Historia"},
    {"clave": "historia.titulo_compartido", "etiqueta": "Título compartido", "categoria": "Historia"},
    {"clave": "historia.campeon_sin_derrotas", "etiqueta": "Campeón sin derrotas", "categoria": "Historia"},
    {"clave": "historia.nunca_se_cruzaron", "etiqueta": "Primero y segundo que no se cruzaron", "categoria": "Historia"},
    {"clave": "historia.campeon_debutante", "etiqueta": "Título en el debut", "categoria": "Historia"},
    {"clave": "historia.titulos_seguidos", "etiqueta": "Títulos seguidos", "categoria": "Historia"},
    {"clave": "historia.suma_titulos", "etiqueta": "Suma de títulos", "categoria": "Historia"},
    {"clave": "historia.campeon_con_menos_victorias", "etiqueta": "Campeón con menos victorias que otro", "categoria": "Historia"},
    {"clave": "historia.empate_multiple", "etiqueta": "Empate múltiple en el podio", "categoria": "Historia"},
    {"clave": "historia.cambio_de_lider", "etiqueta": "Cambio de líder del ranking", "categoria": "Historia"},
    {"clave": "historia.mayor_subida", "etiqueta": "Mayor subida en el ranking", "categoria": "Historia"},
    {"clave": "historia.completa_presencia", "etiqueta": "Toda la historia: presencia", "categoria": "Historia"},
    {"clave": "historia.completa_peleador", "etiqueta": "Toda la historia: peleador más usado", "categoria": "Historia"},
    {"clave": "historia.completa_clasico", "etiqueta": "Toda la historia: cruce más jugado", "categoria": "Historia"},
    {"clave": "historia.completa_sorpresa", "etiqueta": "Toda la historia: resultado más sorpresivo", "categoria": "Historia"},
    {"clave": "historia.completa_racha", "etiqueta": "Toda la historia: racha más larga", "categoria": "Historia"},
    {"clave": "historia.completa_podios", "etiqueta": "Toda la historia: más podios", "categoria": "Historia"},
    {"clave": "historia.completa_titulos", "etiqueta": "Toda la historia: más títulos", "categoria": "Historia"},
    {"clave": "historia.jugador_debut", "etiqueta": "Por jugador: Debut", "categoria": "Historia"},
    {"clave": "historia.jugador_asistencia_perfecta", "etiqueta": "Por jugador: Asistencia perfecta", "categoria": "Historia"},
    {"clave": "historia.jugador_rivales_distintos", "etiqueta": "Por jugador: Cantidad de rivales", "categoria": "Historia"},
    {"clave": "historia.jugador_peleador", "etiqueta": "Por jugador: Peleador más usado", "categoria": "Historia"},
    {"clave": "historia.jugador_rival_frecuente", "etiqueta": "Por jugador: Rival más frecuente", "categoria": "Historia"},
    {"clave": "historia.jugador_mano_a_mano", "etiqueta": "Por jugador: Historial empatado", "categoria": "Historia"},
    {"clave": "historia.jugador_cliente", "etiqueta": "Por jugador: Mejor historial", "categoria": "Historia"},
    {"clave": "historia.jugador_pesadilla", "etiqueta": "Por jugador: Peor historial", "categoria": "Historia"},
    {"clave": "historia.jugador_racha", "etiqueta": "Por jugador: Mejor racha", "categoria": "Historia"},
    {"clave": "historia.jugador_batacazo", "etiqueta": "Por jugador: Victoria menos probable", "categoria": "Historia"},
    {"clave": "historia.jugador_unica_persona", "etiqueta": "Por jugador: Única persona que le gana a alguien", "categoria": "Historia"},
    {"clave": "historia.jugador_nadie_a_favor", "etiqueta": "Por jugador: Nadie tiene el historial a favor", "categoria": "Historia"},
    {"clave": "historia.jugador_podios", "etiqueta": "Por jugador: Récord de podios", "categoria": "Historia"},
    {"clave": "historia.jugador_mejor_fecha", "etiqueta": "Por jugador: Títulos o mejor puesto", "categoria": "Historia"},
]


def obtener_registro_con_estado():
    """El registro completo, con el estado actual de cada una -- para la
    pantalla de admin."""
    ocultas = config_estadistica_repository.obtener_ocultas()
    return [{**item, "visible": item["clave"] not in ocultas} for item in REGISTRO]


def actualizar_visibilidad(clave, visible):
    claves_validas = {item["clave"] for item in REGISTRO}
    if clave not in claves_validas:
        raise ValueError(f"'{clave}' no es una estadística conocida")
    config_estadistica_repository.actualizar_visibilidad(clave, visible)


def filtrar_visibles(resultado, prefijo, campos_lista=()):
    """Recorre 'resultado' (un dict) y, para cada clave marcada como NO
    visible bajo ese prefijo, la vacía -- None para un campo simple, []
    para uno que la plantilla ya trata como lista (evita romper los
    '{% if %}' que ya existen en las plantillas, no hace falta tocarlas)."""
    from services import cache_resultados
    ocultas = cache_resultados.obtener("estadisticas-ocultas",
        config_estadistica_repository.obtener_ocultas)
    for campo in list(resultado.keys()):
        if f"{prefijo}.{campo}" in ocultas:
            resultado[campo] = [] if campo in campos_lista else None
    return resultado
