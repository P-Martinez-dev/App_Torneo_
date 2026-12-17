"""
Mide de dónde sale el tiempo de cada consulta a la base.

Distingue cosas que se confunden entre sí:
  1) Cuánto tarda ABRIR una conexión nueva (handshake TCP + TLS)
  2) Cuánto tarda una consulta trivial sobre una conexión YA abierta
  3) Cuánto tarda una consulta real del proyecto sobre esa conexión
  4) Cuánto tarda esa misma consulta con el método que usa la app
     (backend/database/db.py, que reusa la conexión entre pedidos)

Correr desde la raíz del proyecto, con el venv activado:
    python3 medir_latencia.py
"""
import os
import statistics
import time

from dotenv import load_dotenv
import psycopg
from psycopg.rows import dict_row

load_dotenv(os.path.join("backend", ".env"))

CONFIG = {
    "host": os.getenv("DB_HOST"),
    "port": int(os.getenv("DB_PORT", 5432)),
    "user": os.getenv("DB_USER"),
    "password": os.getenv("DB_PASSWORD"),
    "dbname": os.getenv("DB_NAME"),
    "sslmode": os.getenv("DB_SSLMODE", "prefer"),
    "autocommit": True,
}

REPETICIONES = 5


def _ms(segundos):
    return f"{segundos * 1000:.0f} ms"


def _resumen(nombre, tiempos):
    print(f"{nombre}")
    print(f"   media: {_ms(statistics.mean(tiempos))}   |   min: {_ms(min(tiempos))}   |   max: {_ms(max(tiempos))}")
    print()


print(f"Midiendo contra {CONFIG['host']}:{CONFIG['port']}")
print(f"({REPETICIONES} repeticiones de cada cosa)\n")

# --- 1) Abrir una conexión nueva de cero ---
tiempos = []
for _ in range(REPETICIONES):
    t0 = time.perf_counter()
    conn = psycopg.connect(**CONFIG)
    tiempos.append(time.perf_counter() - t0)
    conn.close()
_resumen("1) Abrir una conexion NUEVA (TCP + TLS + login)", tiempos)

# --- 2) Consulta trivial sobre una conexión ya abierta ---
conn = psycopg.connect(**CONFIG)
tiempos = []
for _ in range(REPETICIONES):
    t0 = time.perf_counter()
    cursor = conn.cursor()
    cursor.execute("SELECT 1")
    cursor.fetchall()
    cursor.close()
    tiempos.append(time.perf_counter() - t0)
_resumen("2) Consulta trivial sobre conexion YA abierta (esto es el RTT puro)", tiempos)

# --- 3) Una consulta real del proyecto, para comparar contra la trivial ---
tiempos = []
for _ in range(REPETICIONES):
    t0 = time.perf_counter()
    cursor = conn.cursor(row_factory=dict_row)
    cursor.execute("SELECT nombre_club FROM configuracion_general WHERE id = 1")
    cursor.fetchall()
    cursor.close()
    tiempos.append(time.perf_counter() - t0)
conn.close()
_resumen("3) La consulta real de 'nombre-club' (conexion ya abierta)", tiempos)

print("--- Como leer esto ---")
print("Si (2) da ~150-250ms  -> la distancia a la base es la normal para San Francisco.")
print("Si (3) es MUCHO mayor que (2) -> la consulta en si es lenta, no la red.")
print("Si (2) ya da >1s -> el problema es la distancia/red, no el codigo.")
print()

# --- 4) La forma que usa la app AHORA (backend/database/db.py) ---
import sys
sys.path.insert(0, "backend")
try:
    from database.db import get_connection
except ImportError as e:
    print(f"(No se pudo medir el metodo de la app: {e})")
else:
    tiempos = []
    for _ in range(REPETICIONES):
        t0 = time.perf_counter()
        conn = get_connection()
        cursor = conn.cursor(row_factory=dict_row)
        cursor.execute("SELECT nombre_club FROM configuracion_general WHERE id = 1")
        cursor.fetchall()
        cursor.close()
        conn.close()
        tiempos.append(time.perf_counter() - t0)
    print("=" * 60)
    _resumen("4) La MISMA consulta, con el metodo que usa la app ahora", tiempos)
    print("La primera repeticion de (4) paga abrir la conexion (1); las demas")
    print("tienen que quedar cerca de (3), porque reusan la misma conexion.")
    print("Lo mas bajo posible es (2), que es el viaje puro y no se puede evitar.")
