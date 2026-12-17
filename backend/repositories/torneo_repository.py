from psycopg.rows import dict_row

from database.db import get_connection
from models.torneo import Torneo

# Las consultas que devuelven varias filas llevan ORDER BY aunque el orden
# "no importe": MySQL las devolvía en el orden del índice que usaba, y
# parte de la lógica de servicios (desempates, "el primero que aparece")
# dependía de eso sin decirlo. Postgres no garantiza ningún orden sin
# ORDER BY -- puede cambiar de un día para el otro con los mismos datos.


def crear(nombre, modo, fecha, cupos_eliminacion=None, vidas_iniciales=None, descripcion=None,
          formato_grupos=None, lugar=None):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        """INSERT INTO torneo (nombre, modo, fecha, cupos_eliminacion, vidas_iniciales,
                               descripcion, formato_grupos, lugar, estado)
           VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 'planificado')
           RETURNING id""",
        (nombre, modo, fecha, cupos_eliminacion, vidas_iniciales, descripcion,
         formato_grupos, lugar),
    )
    nuevo_id = cursor.fetchone()[0]
    conn.commit()
    cursor.close()
    conn.close()
    return nuevo_id


def actualizar(torneo_id, nombre, fecha, descripcion=None, lugar=None):
    """Solo nombre, fecha, descripción y lugar -- son datos descriptivos. modo/
    cupos_eliminacion/vidas_iniciales NO se editan acá a propósito: cambiarlos
    después de que ya hay partidos/clasificación/bracket calculados dejaría
    el torneo inconsistente con lo que ya se jugó."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "UPDATE torneo SET nombre = %s, fecha = %s, descripcion = %s, lugar = %s WHERE id = %s",
        (nombre, fecha, descripcion, lugar, torneo_id),
    )
    conn.commit()
    filas_afectadas = cursor.rowcount
    cursor.close()
    conn.close()
    return filas_afectadas > 0


def obtener_por_id(torneo_id):
    conn = get_connection()
    cursor = conn.cursor(row_factory=dict_row)
    cursor.execute("SELECT * FROM torneo WHERE id = %s", (torneo_id,))
    fila = cursor.fetchone()
    cursor.close()
    conn.close()
    return Torneo.from_row(fila)


def obtener_fecha_ultimo_torneo():
    """La fecha (del evento, no de cuándo se cargó) del torneo más
    reciente que haya, sea cual sea su estado -- para el 'días desde el
    último torneo' del inicio."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT MAX(fecha) FROM torneo")
    fila = cursor.fetchone()
    cursor.close()
    conn.close()
    return fila[0] if fila else None


def obtener_todos():
    """Listado de torneos, más recientes primero (por fecha del evento,
    no por id -- alguien puede cargar torneos pasados fuera de orden)."""
    conn = get_connection()
    cursor = conn.cursor(row_factory=dict_row)
    cursor.execute("SELECT * FROM torneo ORDER BY fecha DESC, id DESC")
    filas = cursor.fetchall()
    cursor.close()
    conn.close()
    return [Torneo.from_row(f) for f in filas]


def asignar_jugadores(torneo_id, jugadores_ids):
    """Crea las filas base en torneo_jugador. Devuelve dict {jugador_id: torneo_jugador_id}."""
    conn = get_connection()
    cursor = conn.cursor()
    ids_map = {}
    for jugador_id in jugadores_ids:
        cursor.execute(
            "INSERT INTO torneo_jugador (torneo_id, jugador_id) VALUES (%s, %s) RETURNING id",
            (torneo_id, jugador_id),
        )
        ids_map[jugador_id] = cursor.fetchone()[0]
    conn.commit()
    cursor.close()
    conn.close()
    return ids_map


def asignar_jugadores_a_grupo(grupo_id, jugadores_ids):
    """Inserta en torneo_jugador_grupo para jugadores ya existentes en torneo_jugador."""
    conn = get_connection()
    cursor = conn.cursor(row_factory=dict_row)
    # Varias escrituras que tienen que aplicarse todas o ninguna: como la
    # conexion viene en autocommit (para que las LECTURAS no paguen el costo
    # de abrir y cerrar una transaccion en cada una), acá se abre una
    # explicita para no perder esa garantia. El bloque hace COMMIT al
    # terminar, o ROLLBACK si sale por una excepcion.
    with conn.transaction():
        for jugador_id in jugadores_ids:
            cursor.execute(
                """SELECT tj.id FROM torneo_jugador tj
                   JOIN grupo g ON g.torneo_id = tj.torneo_id
                   WHERE g.id = %s AND tj.jugador_id = %s""",
                (grupo_id, jugador_id),
            )
            fila = cursor.fetchone()
            cursor.execute(
                """INSERT INTO torneo_jugador_grupo (torneo_jugador_id, grupo_id)
                   VALUES (%s, %s)""",
                (fila["id"], grupo_id),
            )
    cursor.close()
    conn.close()


def inicializar_cola_rey_de_la_cancha(torneo_id, jugadores_ids_ordenados, vidas_iniciales):
    """
    Crea solo la extensión torneo_jugador_vidas. Las filas base de
    torneo_jugador ya existen (las crea asignar_jugadores en crear_torneo).
    """
    conn = get_connection()
    cursor = conn.cursor(row_factory=dict_row)
    # Varias escrituras que tienen que aplicarse todas o ninguna: como la
    # conexion viene en autocommit (para que las LECTURAS no paguen el costo
    # de abrir y cerrar una transaccion en cada una), acá se abre una
    # explicita para no perder esa garantia. El bloque hace COMMIT al
    # terminar, o ROLLBACK si sale por una excepcion.
    with conn.transaction():
        for posicion, jugador_id in enumerate(jugadores_ids_ordenados):
            cursor.execute(
                "SELECT id FROM torneo_jugador WHERE torneo_id = %s AND jugador_id = %s",
                (torneo_id, jugador_id),
            )
            torneo_jugador_id = cursor.fetchone()["id"]
            # los dos primeros arrancan jugando: no están "en cola" en el sentido
            # estricto, pero posicion_cola igual les sirve de referencia inicial
            cursor.execute(
                """INSERT INTO torneo_jugador_vidas
                   (torneo_jugador_id, vidas, eliminado, posicion_cola, en_cancha)
                   VALUES (%s, %s, FALSE, %s, FALSE)""",
                (torneo_jugador_id, vidas_iniciales, posicion),
            )
    cursor.close()
    conn.close()


def marcar_finalizado(torneo_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE torneo SET estado = 'finalizado' WHERE id = %s", (torneo_id,))
    conn.commit()
    cursor.close()
    conn.close()


def marcar_en_curso(torneo_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE torneo SET estado = 'en_curso' WHERE id = %s", (torneo_id,))
    conn.commit()
    cursor.close()
    conn.close()


def existe_torneo_sin_finalizar():
    """Regla de negocio: no se puede arrancar un torneo nuevo mientras haya
    uno en curso. 'planificado' no se chequea porque en la práctica ningún
    torneo queda en ese estado -- crear_torneo pasa a 'en_curso' enseguida."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM torneo WHERE estado = 'en_curso'")
    total = cursor.fetchone()[0]
    cursor.close()
    conn.close()
    return total > 0


def obtener_finalizados(excluidos_ids=None):
    conn = get_connection()
    cursor = conn.cursor(row_factory=dict_row)
    query = "SELECT * FROM torneo WHERE estado = 'finalizado'"
    params = []
    if excluidos_ids:
        placeholders = ",".join(["%s"] * len(excluidos_ids))
        query += f" AND id NOT IN ({placeholders})"
        params += excluidos_ids
    query += " ORDER BY id"
    cursor.execute(query, params)
    filas = cursor.fetchall()
    cursor.close()
    conn.close()
    return [Torneo.from_row(f) for f in filas]


def obtener_finalizados_de_jugador(jugador_id):
    """Torneos finalizados donde participó un jugador -- para calcular su
    mejor puesto histórico, veces campeón, etc."""
    conn = get_connection()
    cursor = conn.cursor(row_factory=dict_row)
    cursor.execute(
        """SELECT t.* FROM torneo t
           JOIN torneo_jugador tj ON tj.torneo_id = t.id
           WHERE tj.jugador_id = %s AND t.estado = 'finalizado'
           ORDER BY t.id""",
        (jugador_id,),
    )
    filas = cursor.fetchall()
    cursor.close()
    conn.close()
    return [Torneo.from_row(f) for f in filas]


def obtener_todos_de_jugador(jugador_id):
    """Todos los torneos donde participó un jugador, sin importar el estado
    (para contar cuántos jugó por modo, incluidos los que siguen en curso)."""
    conn = get_connection()
    cursor = conn.cursor(row_factory=dict_row)
    cursor.execute(
        """SELECT t.* FROM torneo t
           JOIN torneo_jugador tj ON tj.torneo_id = t.id
           WHERE tj.jugador_id = %s
           ORDER BY t.id""",
        (jugador_id,),
    )
    filas = cursor.fetchall()
    cursor.close()
    conn.close()
    return [Torneo.from_row(f) for f in filas]


def eliminar_completo(torneo_id):
    """
    Borra el torneo y todo lo que depende de él, en el orden correcto
    para no chocar con las foreign keys: primero lo más 'hijo'
    (partido, extensiones de torneo_jugador), después grupo y
    torneo_jugador, y recién al final el torneo en sí.
    """
    conn = get_connection()
    cursor = conn.cursor()
    try:
        # Varias escrituras que tienen que aplicarse todas o ninguna: como la
        # conexion viene en autocommit (para que las LECTURAS no paguen el costo
        # de abrir y cerrar una transaccion en cada una), acá se abre una
        # explicita para no perder esa garantia. El bloque hace COMMIT al
        # terminar, o ROLLBACK si sale por una excepcion.
        with conn.transaction():
            cursor.execute("DELETE FROM partido WHERE torneo_id = %s", (torneo_id,))
            # Postgres no tiene el "DELETE alias FROM ... JOIN" de MySQL: la
            # tabla con la que se cruza va en USING y la condición del JOIN
            # pasa al WHERE.
            cursor.execute(
                """DELETE FROM torneo_jugador_grupo tjg
                   USING torneo_jugador tj
                   WHERE tj.id = tjg.torneo_jugador_id AND tj.torneo_id = %s""",
                (torneo_id,),
            )
            cursor.execute(
                """DELETE FROM torneo_jugador_vidas tjv
                   USING torneo_jugador tj
                   WHERE tj.id = tjv.torneo_jugador_id AND tj.torneo_id = %s""",
                (torneo_id,),
            )
            cursor.execute("DELETE FROM grupo WHERE torneo_id = %s", (torneo_id,))
            cursor.execute("DELETE FROM torneo_jugador WHERE torneo_id = %s", (torneo_id,))
            cursor.execute("DELETE FROM torneo WHERE id = %s", (torneo_id,))
            filas_afectadas = cursor.rowcount
    finally:
        cursor.close()
        conn.close()
    return filas_afectadas > 0