"""Lectura del progreso guardado en SQLite.

Solo el proceso logger escribe en la BD; el motor lee el estado al arrancar."""
import sqlite3


def leer_todos(ruta_db):
    """True si en el menu esta activado 'Desbloquear todos los niveles'."""
    try:
        con = sqlite3.connect(f"file:{ruta_db}?mode=ro", uri=True)
        fila = con.execute("SELECT todos FROM progreso WHERE id = 1").fetchone()
        con.close()
        return bool(fila and fila[0])
    except sqlite3.Error:
        return False


def leer_superado(ruta_db):
    """Devuelve el nivel más alto superado (0 si todavía ninguno)."""
    try:
        con = sqlite3.connect(f"file:{ruta_db}?mode=ro", uri=True)
        fila = con.execute("SELECT superado FROM progreso WHERE id = 1").fetchone()
        con.close()
        return int(fila[0]) if fila else 0
    except sqlite3.Error:
        return 0        # la BD o la tabla aun no existen
