"""Proceso logger: unico proceso que escribe en SQLite.

Recibe mensajes por multiprocessing.Queue:
    {"tipo": "intento", fecha, nivel, resultado, errores, duracion}
    {"tipo": "progreso", "superado": n}
    {"tipo": "desbloquear", "valor": 0|1}
    {"tipo": "reset"}
Termina al recibir "FIN"."""
import signal
import sqlite3

import config

SQL = [
    """CREATE TABLE IF NOT EXISTS intentos (
        id INTEGER PRIMARY KEY AUTOINCREMENT, fecha TEXT, nivel INTEGER,
        resultado TEXT, errores INTEGER, duracion INTEGER)""",
    """CREATE TABLE IF NOT EXISTS progreso (
        id INTEGER PRIMARY KEY CHECK (id = 1), superado INTEGER NOT NULL)""",
    "INSERT OR IGNORE INTO progreso (id, superado) VALUES (1, 0)",
]


def correr_logger(q_log):
    signal.signal(signal.SIGINT, signal.SIG_IGN)   # main lo cierra enviando "FIN"
    con = sqlite3.connect(config.DB)
    for sentencia in SQL:
        con.execute(sentencia)
    try:                                           # por si existe una BD antigua sin esta columna
        con.execute("ALTER TABLE progreso ADD COLUMN todos INTEGER NOT NULL DEFAULT 0")
    except sqlite3.OperationalError:
        pass                                       # la columna ya existe
    con.commit()
    while True:
        m = q_log.get()
        if m == "FIN":
            break
        if m["tipo"] == "intento":
            con.execute(
                "INSERT INTO intentos (fecha, nivel, resultado, errores, duracion) "
                "VALUES (?,?,?,?,?)",
                (m["fecha"], m["nivel"], m["resultado"], m["errores"], m["duracion"]))
        elif m["tipo"] == "progreso":
            con.execute("UPDATE progreso SET superado = MAX(superado, ?) WHERE id = 1",
                        (m["superado"],))
        elif m["tipo"] == "desbloquear":
            con.execute("UPDATE progreso SET todos = ? WHERE id = 1", (int(m["valor"]),))
        elif m["tipo"] == "reset":
            con.execute("UPDATE progreso SET superado = 0, todos = 0 WHERE id = 1")
        con.commit()
    con.close()
