"""
Copia todos los datos de la base MySQL vieja a la base PostgreSQL nueva.

Se corre UNA sola vez, a mano, en el paso a Postgres. La base de destino
tiene que estar recién creada con schema.sql (vacía): el script se niega a
copiar encima de datos que ya existan.

Qué hace:
  1. Lee cada tabla entera de MySQL y la inserta en Postgres con los MISMOS
     ids, para que todas las foreign keys sigan apuntando a donde apuntaban.
  2. Ajusta los contadores de id de Postgres (las secuencias): al insertar
     ids a mano, Postgres no se entera, y el próximo INSERT de la app
     intentaría usar el id 1 y chocaría con la fila que ya lo tiene.
  3. Compara la cantidad de filas de cada tabla en las dos bases.

Todo pasa en UNA transacción: si algo falla (o los conteos no coinciden),
no queda nada copiado a medias en Postgres -- se puede corregir y volver a
correr. La base MySQL solo se lee, nunca se modifica.

Uso (desde la raíz del proyecto, con el venv activado):
    pip install mysql-connector-python==9.7.0   # solo hace falta para esto
    python3 migrar_mysql_a_postgres.py

Pide los datos de conexión de las dos bases por consola (las contraseñas
sin mostrarlas en pantalla). Para no tipearlos cada vez, se pueden dejar
en variables de entorno: ORIGEN_HOST, ORIGEN_PORT, ORIGEN_USER,
ORIGEN_PASSWORD, ORIGEN_DB, DESTINO_HOST, DESTINO_PORT, DESTINO_USER,
DESTINO_PASSWORD, DESTINO_DB y DESTINO_SSLMODE.
"""
import getpass
import os
import sys

import mysql.connector
import psycopg
from psycopg import sql

# En orden de dependencias: cada tabla va después de las tablas a las que
# apunta por foreign key, así cada fila que se inserta ya encuentra a su
# "padre" del otro lado.
TABLAS = [
    "jugador",
    "peleador",
    "torneo",
    "grupo",
    "torneo_jugador",
    "torneo_jugador_grupo",
    "torneo_jugador_vidas",
    "partido",
    "config_estadistica",
    "admin_usuario",
    "configuracion_general",
]

# schema.sql ya crea la fila id = 1 de configuracion_general (la app asume
# que existe). Antes de copiar se borra, para traer la de MySQL con los
# valores reales -- por eso esta tabla no cuenta para el chequeo de "la
# base de destino tiene que estar vacía".
TABLA_PRECARGADA = "configuracion_general"


def _pedir(texto, variable, por_defecto=None, secreto=False):
    valor = os.getenv(variable)
    if valor:
        return valor
    if secreto:
        return getpass.getpass(f"  {texto}: ")
    sugerencia = f" [{por_defecto}]" if por_defecto else ""
    return input(f"  {texto}{sugerencia}: ").strip() or por_defecto


def _conectar_origen():
    print("Base de ORIGEN (MySQL, la vieja):")
    return mysql.connector.connect(
        host=_pedir("Host", "ORIGEN_HOST", "localhost"),
        port=int(_pedir("Puerto", "ORIGEN_PORT", "3306")),
        user=_pedir("Usuario", "ORIGEN_USER", "avnadmin"),
        password=_pedir("Contraseña", "ORIGEN_PASSWORD", secreto=True),
        database=_pedir("Base", "ORIGEN_DB", "defaultdb"),
        connection_timeout=15,
    )


def _conectar_destino():
    print("\nBase de DESTINO (PostgreSQL, la nueva):")
    return psycopg.connect(
        host=_pedir("Host", "DESTINO_HOST", "localhost"),
        port=int(_pedir("Puerto", "DESTINO_PORT", "5432")),
        user=_pedir("Usuario", "DESTINO_USER", "avnadmin"),
        password=_pedir("Contraseña", "DESTINO_PASSWORD", secreto=True),
        dbname=_pedir("Base", "DESTINO_DB", "defaultdb"),
        sslmode=_pedir("sslmode (require para Aiven)", "DESTINO_SSLMODE", "require"),
        connect_timeout=15,
        autocommit=True,
    )


def _columnas_destino(pg, tabla):
    """{columna: tipo} de la tabla en Postgres, en el orden en que están
    declaradas en schema.sql."""
    cursor = pg.cursor()
    cursor.execute(
        """SELECT column_name, data_type FROM information_schema.columns
           WHERE table_schema = 'public' AND table_name = %s
           ORDER BY ordinal_position""",
        (tabla,),
    )
    columnas = dict(cursor.fetchall())
    cursor.close()
    return columnas


def _columnas_origen(my, tabla):
    cursor = my.cursor()
    cursor.execute(
        """SELECT column_name FROM information_schema.columns
           WHERE table_schema = DATABASE() AND table_name = %s""",
        (tabla,),
    )
    columnas = {fila[0] for fila in cursor.fetchall()}
    cursor.close()
    return columnas


def _contar(pg, tabla):
    cursor = pg.cursor()
    cursor.execute(sql.SQL("SELECT COUNT(*) FROM {}").format(sql.Identifier(tabla)))
    total = cursor.fetchone()[0]
    cursor.close()
    return total


def _verificar_estructuras(my, pg):
    """Antes de tocar nada: que las dos bases tengan las mismas tablas y
    columnas. Si la base de Aiven tenía alguna columna que schema.sql no
    conoce (o al revés), mejor enterarse ahora que perder datos en
    silencio. Devuelve {tabla: {columna: tipo}} del destino."""
    estructuras = {}
    problemas = []
    for tabla in TABLAS:
        destino = _columnas_destino(pg, tabla)
        origen = _columnas_origen(my, tabla)
        if not destino:
            problemas.append(f"'{tabla}' no existe en Postgres (¿se corrió schema.sql?)")
            continue
        if not origen:
            problemas.append(f"'{tabla}' no existe en MySQL")
            continue
        faltan_en_origen = sorted(set(destino) - origen)
        sobran_en_origen = sorted(origen - set(destino))
        if faltan_en_origen:
            problemas.append(f"'{tabla}': Postgres tiene columnas que MySQL no: {faltan_en_origen}")
        if sobran_en_origen:
            problemas.append(f"'{tabla}': MySQL tiene columnas que Postgres no (se perderían): {sobran_en_origen}")
        estructuras[tabla] = destino
    if problemas:
        print("\nLas estructuras de las dos bases no coinciden:")
        for problema in problemas:
            print(f"  - {problema}")
        print("No se copió nada.")
        sys.exit(1)
    return estructuras


def _verificar_destino_vacio(pg):
    con_datos = [t for t in TABLAS if t != TABLA_PRECARGADA and _contar(pg, t) > 0]
    if con_datos:
        print(f"\nLa base de destino ya tiene datos en: {', '.join(con_datos)}")
        print("Este script solo copia sobre una base recién creada con schema.sql.")
        print("No se copió nada.")
        sys.exit(1)


def _leer_origen(my, tabla, columnas):
    cursor = my.cursor()
    lista = ", ".join(f"`{c}`" for c in columnas)
    orden = " ORDER BY `id`" if "id" in columnas else ""
    cursor.execute(f"SELECT {lista} FROM `{tabla}`{orden}")
    filas = cursor.fetchall()
    cursor.close()
    return filas


def _ordenar_grupos(filas, columnas):
    """grupo apunta a sí misma (grupo_padre_id): un grupo de desempate
    tiene que insertarse después del grupo del que salió. Ordenar por id
    casi siempre alcanza, pero esto lo garantiza: va pasando primero los
    grupos cuyo padre ya se insertó."""
    i_id = columnas.index("id")
    i_padre = columnas.index("grupo_padre_id")
    pendientes = list(filas)
    insertados = set()
    ordenadas = []
    while pendientes:
        listos = [f for f in pendientes if f[i_padre] is None or f[i_padre] in insertados]
        if not listos:
            raise RuntimeError("Hay grupos cuyo grupo_padre_id no existe o forma un ciclo")
        for fila in listos:
            ordenadas.append(fila)
            insertados.add(fila[i_id])
        pendientes = [f for f in pendientes if f[i_id] not in insertados]
    return ordenadas


def _convertir(fila, tipos):
    """MySQL guarda BOOLEAN como TINYINT y lo devuelve como 0/1; Postgres
    rechaza un entero en una columna boolean, así que se convierte. Un
    texto que llegue como bytes (pasa con algunos charsets) se decodifica."""
    convertida = []
    for valor, tipo in zip(fila, tipos):
        if valor is not None and tipo == "boolean":
            valor = bool(valor)
        elif isinstance(valor, (bytes, bytearray)) and tipo in ("text", "character varying"):
            valor = bytes(valor).decode("utf-8")
        convertida.append(valor)
    return convertida


def _insertar(pg, tabla, columnas, filas):
    consulta = sql.SQL("INSERT INTO {} ({}) VALUES ({})").format(
        sql.Identifier(tabla),
        sql.SQL(", ").join(sql.Identifier(c) for c in columnas),
        sql.SQL(", ").join(sql.Placeholder() for _ in columnas),
    )
    cursor = pg.cursor()
    cursor.executemany(consulta, filas)
    cursor.close()


def _ajustar_secuencia(pg, tabla):
    """Deja el contador de ids en el máximo id copiado, para que el próximo
    INSERT de la app siga desde ahí. Si la tabla quedó vacía, lo deja para
    que el próximo id sea 1."""
    cursor = pg.cursor()
    cursor.execute(
        sql.SQL(
            "SELECT setval(pg_get_serial_sequence(%s, 'id'), COALESCE(MAX(id), 1), MAX(id) IS NOT NULL) FROM {}"
        ).format(sql.Identifier(tabla)),
        (tabla,),
    )
    cursor.close()


def _tiene_secuencia(pg, tabla):
    cursor = pg.cursor()
    cursor.execute("SELECT pg_get_serial_sequence(%s, 'id')", (tabla,))
    secuencia = cursor.fetchone()[0]
    cursor.close()
    return secuencia is not None


def main():
    my = _conectar_origen()
    pg = _conectar_destino()

    estructuras = _verificar_estructuras(my, pg)
    _verificar_destino_vacio(pg)

    print("\nCopiando...")
    copiadas = {}
    # Todo adentro de una sola transacción: si cualquier cosa falla, el
    # bloque hace ROLLBACK y Postgres queda exactamente como estaba.
    with pg.transaction():
        pg.execute(sql.SQL("DELETE FROM {}").format(sql.Identifier(TABLA_PRECARGADA)))

        for tabla in TABLAS:
            columnas = list(estructuras[tabla])
            tipos = [estructuras[tabla][c] for c in columnas]
            filas = _leer_origen(my, tabla, columnas)
            if tabla == "grupo":
                filas = _ordenar_grupos(filas, columnas)
            if filas:
                _insertar(pg, tabla, columnas, [_convertir(f, tipos) for f in filas])
            if "id" in columnas and _tiene_secuencia(pg, tabla):
                _ajustar_secuencia(pg, tabla)
            copiadas[tabla] = len(filas)
            print(f"  {tabla:<24} {len(filas):>6} filas")

        print("\nVerificando conteos...")
        diferencias = []
        for tabla in TABLAS:
            en_destino = _contar(pg, tabla)
            if en_destino != copiadas[tabla]:
                diferencias.append(f"{tabla}: MySQL {copiadas[tabla]} vs Postgres {en_destino}")
        if diferencias:
            for diferencia in diferencias:
                print(f"  - {diferencia}")
            # Salir con una excepción adentro del bloque hace el ROLLBACK.
            raise RuntimeError("Los conteos no coinciden: no se guardó nada en Postgres.")

    my.close()
    pg.close()
    print("Listo: todas las tablas coinciden. Los datos ya están en Postgres.")


if __name__ == "__main__":
    main()
