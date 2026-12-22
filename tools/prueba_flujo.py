"""Prueba automatica del flujo completo en modo SIMULADO (sin hardware).

Arranca main.py con BITBOMB_DEBUG=1 y comprueba: menu, musica, niveles bloqueados,
desbloqueo progresivo, penalizacion de 5 s al fallar, tic-tac por segundo,
explosion, abortar, reinicio y registro en SQLite.

    python tools/prueba_flujo.py
"""
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PUERTO = 5099
URL = f"http://127.0.0.1:{PUERTO}"
fallos = []


def comprobar(nombre, condicion, detalle=""):
    print(("  OK    " if condicion else "  FALLO ") + nombre + (f"  [{detalle}]" if detalle and not condicion else ""))
    if not condicion:
        fallos.append(nombre)
    return condicion


class Juego:
    def __init__(self, ruta_db, env_extra):
        env = dict(os.environ, BITBOMB_SIM="1", BITBOMB_DEBUG="1", BITBOMB_VERBOSO="1",
                   BITBOMB_DB=ruta_db, BITBOMB_PUERTO=str(PUERTO), BITBOMB_PAUSA="0.3",
                   BITBOMB_SEG_FINAL="0.6", BITBOMB_SEG_COMPLETO="3", BITBOMB_SEG_SPLASH="0.3", BITBOMB_SEG_ABORTAR="1",
                   **{k: str(v) for k, v in env_extra.items()})
        self.p = subprocess.Popen([sys.executable, os.path.join(RAIZ, "main.py")], cwd=RAIZ, env=env,
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.STDOUT, text=True, bufsize=1)
        self.log = []
        threading.Thread(target=self._leer, daemon=True).start()
        self.esperar(lambda s: s["fase"] == "menu", 15)
        time.sleep(1.0)        # la web ya responde, pero el motor aún muestra la pantalla de arranque

    def _leer(self):
        for linea in self.p.stdout:
            self.log.append((time.monotonic(), linea.rstrip()))

    def estado(self):
        for _ in range(50):
            try:
                with urllib.request.urlopen(URL + "/api/eventos", timeout=5) as r:
                    while True:
                        linea = r.readline()
                        if linea.startswith(b"data:"):
                            return json.loads(linea[5:])
            except Exception:
                time.sleep(0.2)
        raise RuntimeError("la web no responde")

    def esperar(self, pred, timeout=20):
        fin = time.monotonic() + timeout
        while time.monotonic() < fin:
            try:
                s = self.estado()
                if pred(s):
                    return s
            except RuntimeError:
                pass
            time.sleep(0.1)
        raise TimeoutError("no se cumplió la condición; último estado: " + json.dumps(self.estado()))

    def teclear(self, orden):
        self.p.stdin.write(orden + "\n")
        self.p.stdin.flush()
        time.sleep(0.12)

    def post(self, ruta, cuerpo=None):
        req = urllib.request.Request(URL + ruta, data=json.dumps(cuerpo or {}).encode(),
                                     headers={"Content-Type": "application/json"}, method="POST")
        urllib.request.urlopen(req, timeout=5).read()

    def lineas(self, patron, desde=0.0):
        return [t for t, l in self.log if patron in l and t >= desde]

    def cerrar(self):
        try:
            self.teclear("q")
            self.p.wait(timeout=15)
        except Exception:
            self.p.kill()
        return self.p.returncode

    # --- Jugar ---
    def resolver_minijuego(self, matar=False):
        st = self.estado()
        tipo, idx = st["mj"].get("tipo"), st["idx"]

        def cambio(s):
            return s["fase"] != "jugando" or s["idx"] != idx

        if tipo == "morse":
            self.post("/api/texto", {"texto": st["debug"]["solucion"]})
        elif tipo == "binario":
            if st["mj"].get("fase") == "bits":          # tras un error ya se está en la fase de clics
                for _ in range(3):
                    self.teclear("a")
            s = self.esperar(lambda s: s["mj"].get("fase") == "clics")
            for _ in range(s["debug"]["clics"]):
                self.teclear("a")
            self.teclear("b")
        elif tipo == "cual":
            for fase in (1, 2, 3):
                s = self.esperar(lambda s: s["mj"].get("fase") == fase or cambio(s))
                if cambio(s):
                    break
                for _ in range(s["debug"]["clics"]):
                    self.teclear("a")
                self.teclear("b")
                time.sleep(0.4)
        elif tipo == "laberinto":
            if matar:                                   # primero chocamos con una pared a propósito
                errores = st["errores"]
                for _ in range(8):
                    self.teclear("a")
                    if self.estado()["errores"] > errores:
                        break
                s = self.esperar(lambda s: s["errores"] > errores and s["mj"].get("pos") == s["mj"].get("inicio"), 8)
                comprobar("laberinto: chocar con una pared es un error y la bola vuelve a la salida",
                          s["mj"]["pos"] == s["mj"]["inicio"] and s["mj"]["dir"] == 1)
                time.sleep(1.2)
            for a in self.esperar(lambda s: s["mj"].get("tipo") == "laberinto" or cambio(s))["debug"]["acciones"]:
                self.teclear(a)
        elif tipo == "simbolos":
            for fase in (1, 2, 3):
                s = self.esperar(lambda s: s["mj"].get("fase") == fase or cambio(s))
                if cambio(s):
                    break
                for _ in range(s["debug"]["clics"]):
                    self.teclear("a")
                self.teclear("b")
                time.sleep(0.4)
        elif tipo == "memoria":
            for _ in range(10):
                s = self.estado()
                if cambio(s):
                    break
                ronda = s["mj"]["ronda"]
                for letra in s["debug"]["secuencia"]:
                    self.teclear(letra.lower())
                try:
                    self.esperar(lambda s: cambio(s) or s["mj"].get("ronda") != ronda, 6)
                except TimeoutError:
                    break
        self.esperar(cambio, 20)

    def resolver_nivel(self, matar=False):
        while True:
            st = self.estado()
            if st["fase"] in ("nivel_superado", "desactivada", "explotada", "menu"):
                return st
            if st["fase"] == "jugando":
                self.resolver_minijuego(matar)
            else:
                time.sleep(0.15)


def main():
    carpeta = tempfile.mkdtemp()
    ruta_db = os.path.join(carpeta, "t.db")

    print("\n[1] Menú, música y niveles bloqueados")
    j = Juego(ruta_db, {"BITBOMB_TIEMPOS": "30,40,50,60"})
    s = j.estado()
    comprobar("arranca en el menú con solo el nivel 1 desbloqueado", s["fase"] == "menu" and s["desbloqueado"] == 1)
    comprobar("suena la música del menú", len(j.lineas("[MUSICA] on")) >= 1)
    j.teclear("a")
    comprobar("el botón A cambia de nivel", j.estado()["nivel_sel"] == 2)
    j.teclear("b")
    s = j.esperar(lambda s: s["flash"]["tipo"] == "bloqueado")
    comprobar("B en un nivel bloqueado avisa y no empieza", s["fase"] == "menu")
    j.post("/api/start", {"nivel": 3})
    time.sleep(1.8)
    comprobar("la web tampoco puede empezar un nivel bloqueado", j.estado()["fase"] == "menu")
    comprobar("la música sigue sonando en el menú", len(j.lineas("[MUSICA] off")) == 0)
    for _ in range(3):
        j.teclear("a")
    comprobar("tras 4 pulsaciones de A se vuelve al nivel 1", j.estado()["nivel_sel"] == 1)

    print("\n[2] Un error resta 5 s + tic-tac cada segundo")
    j.teclear("b")
    s = j.esperar(lambda s: s["fase"] == "jugando")
    comprobar("al empezar se apaga la música", len(j.lineas("[MUSICA] off")) == 1)
    comprobar("nivel 1 = 1 minijuego y su tiempo", s["total_mj"] == 1 and s["tiempo"] <= 30, s["tiempo"])
    t_ini = time.monotonic()
    t_antes = s["tiempo"]
    tipo = s["mj"]["tipo"]
    if tipo == "morse":
        j.post("/api/texto", {"texto": "ZZZ"})
    elif tipo == "binario":
        for _ in range(3):
            j.teclear("a")
        j.esperar(lambda s: s["mj"].get("fase") == "clics")
        j.teclear("b")
    elif tipo in ("cual", "simbolos"):
        j.teclear("b")
    elif tipo == "laberinto":
        for _ in range(8):
            j.teclear("a")
            if j.estado()["errores"] > 0:
                break
    else:
        j.teclear("a" if s["debug"]["secuencia"][0] == "B" else "b")
    s2 = j.esperar(lambda s: s["errores"] == 1)
    comprobar("el error se cuenta", s2["errores"] == 1)
    comprobar("el error resta 5 s", 5 <= (t_antes - s2["tiempo"]) <= 7.5, f"antes {t_antes}, después {s2['tiempo']}")
    time.sleep(1.5)                      # la animación de error dura 1 s (el reloj se pausa)
    tic_antes = len(j.lineas("0.05 s"))
    time.sleep(3.3)
    s3 = j.estado()
    gastado = 30 - s3["tiempo"]
    comprobar("tras el error el reloj sigue (tiempo real + los 5 s)", gastado <= (time.monotonic() - t_ini) + 5 + 1.5,
              f"gastado {gastado} s en {time.monotonic() - t_ini:.1f} s")
    tics = len(j.lineas("0.05 s")) - tic_antes
    comprobar("hay un tic-tac cada segundo", tics >= 3, f"{tics} tics")

    print("\n[3] Se superan los 4 niveles y se desbloquean de uno en uno")
    for nivel in (1, 2, 3, 4):
        if nivel > 1:
            s = j.esperar(lambda s: s["fase"] == "menu", 20)
            comprobar(f"tras superar el nivel {nivel - 1}: vuelve al menú con el {nivel} desbloqueado y seleccionado",
                      s["desbloqueado"] == nivel and s["nivel_sel"] == nivel, json.dumps({k: s[k] for k in ("desbloqueado", "nivel_sel")}))
            j.teclear("b")
            j.esperar(lambda s: s["fase"] == "jugando")
        s = j.estado()
        comprobar(f"nivel {nivel}: {nivel} minijuegos", s["total_mj"] == nivel and s["nivel"] == nivel)
        final = j.resolver_nivel()
        esperado = "desactivada" if nivel == 4 else "nivel_superado"
        comprobar(f"nivel {nivel} superado", final["fase"] == esperado, final["fase"])
        if nivel == 4:
            comprobar("al completar los 4 niveles suena la melodía de victoria", len(j.lineas("[MELODIA] victoria")) == 1)
            comprobar("la web recibe 'completo' (todos los niveles)", final.get("completo") is True)
    s = j.esperar(lambda s: s["fase"] == "menu", 20)
    comprobar("al terminar todo, el menú muestra los 4 niveles superados", s["superado"] == 4 and s["desbloqueado"] == 4)

    print("\n[4] Abortar con A+B y reiniciar el progreso")
    j.teclear("b")
    j.esperar(lambda s: s["fase"] == "jugando")
    j.teclear("ab")
    s = j.esperar(lambda s: s["fase"] == "menu", 10)
    comprobar("mantener A+B aborta la partida", s["fase"] == "menu")
    j.post("/api/reset")
    s = j.esperar(lambda s: s["desbloqueado"] == 1, 5)
    comprobar("reiniciar progreso vuelve al nivel 1", s["superado"] == 0 and s["nivel_sel"] == 1)
    rc = j.cerrar()
    comprobar("cierre limpio (código 0)", rc == 0, rc)

    con = sqlite3.connect(ruta_db)
    intentos = con.execute("SELECT nivel, resultado FROM intentos ORDER BY id").fetchall()
    prog = con.execute("SELECT superado FROM progreso").fetchone()[0]
    con.close()
    comprobar("SQLite: 4 niveles superados + 1 abortado",
              [r for _, r in intentos].count("superado") == 4 and intentos[-1][1] == "abortada", intentos)
    comprobar("SQLite: el reinicio dejó el progreso a 0", prog == 0, prog)

    print("\n[5] Explosión y progreso guardado entre ejecuciones")
    # primero dejamos guardado el nivel 1 superado
    j = Juego(ruta_db, {"BITBOMB_TIEMPOS": "30,40,50,60"})
    j.teclear("b")
    j.esperar(lambda s: s["fase"] == "jugando")
    j.resolver_nivel()
    j.esperar(lambda s: s["fase"] == "menu", 20)
    j.cerrar()
    j = Juego(ruta_db, {"BITBOMB_TIEMPOS": "4,4,4,4"})
    s = j.estado()
    comprobar("al reiniciar el programa se recuerda el progreso", s["desbloqueado"] == 2 and s["nivel_sel"] == 2, s["desbloqueado"])
    j.teclear("b")
    j.esperar(lambda s: s["fase"] == "jugando")
    s = j.esperar(lambda s: s["fase"] == "explotada", 15)
    comprobar("al acabarse el tiempo, explota", s["fase"] == "explotada")
    comprobar("suena la explosión", len(j.lineas("300 Hz 1.80 s")) >= 1)
    s = j.esperar(lambda s: s["fase"] == "menu", 15)
    comprobar("tras explotar se vuelve al menú", s["fase"] == "menu")
    j.cerrar()
    con = sqlite3.connect(ruta_db)
    resultados = [r for _, r in con.execute("SELECT nivel, resultado FROM intentos ORDER BY id")]
    con.close()
    comprobar("SQLite: queda registrada la explosión", resultados[-1] == "explotada", resultados[-3:])

    print("\n[6] Módulos nuevos: Laberinto y Símbolos (nivel 2 = los dos)")
    j = Juego(os.path.join(carpeta, "nuevos.db"), {"BITBOMB_TIEMPOS": "60,60,60,60", "BITBOMB_MODULOS": "laberinto,simbolos",
                                                    "BITBOMB_DESBLOQUEAR": "1"})
    j.teclear("a")                           # nivel 2
    j.esperar(lambda s: s["nivel_sel"] == 2)
    j.teclear("b")
    s = j.esperar(lambda s: s["fase"] == "jugando")
    comprobar("el nivel 2 tiene 2 módulos", s["total_mj"] == 2)
    tipos, primero = set(), True
    while True:
        st = j.estado()
        if st["fase"] != "jugando":
            if st["fase"] in ("nivel_superado", "menu"):
                break
            time.sleep(0.15)
            continue
        tipos.add(st["mj"]["tipo"])
        puzzle_antes = st["puzzle"]
        j.resolver_minijuego(matar=primero and st["mj"]["tipo"] == "laberinto")
        primero = primero and st["mj"]["tipo"] != "laberinto"
        if len(tipos) == 1:                      # acabamos de superar el primer módulo del nivel
            st2 = j.estado()
            comprobar("al superar un modulo la web pasa a 'pausa' con aviso de acierto",
                      st2["fase"] == "pausa" and st2["flash"]["tipo"] == "ok", st2["fase"])
            comprobar("suena el sonido de 'correcto'", len(j.lineas("[MELODIA] correcto")) >= 1)
            st3 = j.esperar(lambda s: s["fase"] == "jugando", 10)
            comprobar("cada módulo nuevo cuenta como libreta nueva (puzzle +1)", st3["puzzle"] > puzzle_antes)
    comprobar("salieron los dos módulos nuevos", tipos == {"laberinto", "simbolos"}, tipos)
    comprobar("se superó el nivel con los módulos nuevos", j.esperar(lambda s: s["fase"] in ("nivel_superado", "menu"), 15)["superado"] >= 2)
    j.cerrar()

    print("\n[7] Desbloquear todos los niveles desde el menú")
    ruta_todos = os.path.join(carpeta, "todos.db")
    j = Juego(ruta_todos, {"BITBOMB_TIEMPOS": "30,40,50,60"})
    s = j.estado()
    comprobar("al empezar solo está el nivel 1", s["desbloqueado"] == 1 and not s["todos"])
    j.post("/api/desbloquear", {"on": True})
    s = j.esperar(lambda s: s["todos"], 5)
    comprobar("'desbloquear todos' abre los 4 niveles sin marcarlos como superados", s["desbloqueado"] == 4 and s["superado"] == 0)
    j.cerrar()
    j = Juego(ruta_todos, {"BITBOMB_TIEMPOS": "30,40,50,60"})
    s = j.estado()
    comprobar("al reiniciar el programa se recuerda", s["todos"] and s["desbloqueado"] == 4)
    j.post("/api/start", {"nivel": 3})
    s = j.esperar(lambda s: s["fase"] == "jugando", 8)
    comprobar("se puede empezar el nivel 3 sin haber superado los anteriores", s["nivel"] == 3 and s["total_mj"] == 3)
    j.teclear("ab")
    j.esperar(lambda s: s["fase"] == "menu", 10)
    j.post("/api/desbloquear", {"on": False})
    s = j.esperar(lambda s: not s["todos"], 5)
    comprobar("'volver a bloquear' deja otra vez solo el nivel 1", s["desbloqueado"] == 1)
    j.post("/api/desbloquear", {"on": True})
    j.esperar(lambda s: s["todos"], 5)
    j.post("/api/reset")
    s = j.esperar(lambda s: not s["todos"], 5)
    comprobar("reiniciar el progreso también vuelve a bloquear", s["desbloqueado"] == 1)
    j.cerrar()

    print("\nTODO OK" if not fallos else f"\nFALLOS: {fallos}")
    return 0 if not fallos else 1


if __name__ == "__main__":
    sys.exit(main())
