"""Motor del juego: maquina de estados, temporizador y coordinacion de hilos.

Hilos: motor (eventos), timer (cuenta atras y tic-tac), guia (ordenes de la web)
y los hilos de hardware (botones, leds, zumbador y pantalla).

Cada nivel es una partida independiente: se elige en el menu (A cambia de nivel,
B empieza) y al superarlo se desbloquea el siguiente. Cada error resta PENALIZACION
segundos (5 s por defecto), cuenta para el ranking y repite el intento."""
import queue
import random
import threading
import time
from datetime import datetime

import config
import hardware as hw
import melodia
import progreso
from minijuegos import CLASES


class Motor:
    def __init__(self, q_estado, q_cmd, q_log, ip=""):
        self.q_estado, self.q_cmd, self.q_log = q_estado, q_cmd, q_log
        self.ip = ip
        self.parar = threading.Event()          # parada ordenada
        self.corriendo = threading.Event()      # el reloj corre solo si está activo
        self.lock = threading.Lock()            # protege tiempo y errores
        self.q = queue.Queue()                  # eventos hacia el motor

        hw.iniciar_gpio()
        self.botones = hw.Botones(self.q.put, self.parar)
        self.leds = hw.Leds(self.parar)
        self.colores = hw.Colores()
        self.zumb = hw.Zumbador(self.parar)
        self.pantalla = hw.Pantalla(self.parar)

        self.superado = progreso.leer_superado(config.DB)   # nivel mas alto superado
        self.todos = progreso.leer_todos(config.DB)         # opcion "desbloquear todos los niveles"
        self.puzzle_n = 0                                   # contador de modulos para limpiar apuntes en web
        self.musica = config.MUSICA_MENU
        self.fase = "menu"
        # al arrancar se selecciona el nivel mas alto disponible (o el 1 si estan todos abiertos)
        self.nivel_sel = 1 if config.DESBLOQUEAR_TODO else min(self.desbloqueado, config.NIVEL_MAX)
        self.nivel = 1
        self.tiempo = self.errores = 0
        self.minijuegos, self.idx, self.actual = [], 0, None
        self.t0 = time.monotonic()
        self.flash = {"tipo": "", "n": 0}       # avisos para la web (acierto, error...)
        self.hilos = []

    @property
    def desbloqueado(self):
        """Nivel más alto que se puede jugar (los niveles se desbloquean de uno en uno)."""
        if config.DESBLOQUEAR_TODO or self.todos:
            return config.NIVEL_MAX
        return min(config.NIVEL_MAX, self.superado + 1)

    # --- Arranque ---
    def iniciar(self):
        for nombre, f in (("motor", self._hilo_motor), ("timer", self._hilo_timer),
                          ("guia", self._hilo_guia)):
            t = threading.Thread(target=f, name=nombre, daemon=True)
            t.start()
            self.hilos.append(t)

    def esperar(self):
        while not self.parar.wait(0.5):
            pass

    def cerrar(self):
        self.parar.set()
        self.corriendo.clear()
        for t in self.hilos:
            t.join(2)
        self.leds.cerrar()
        self.colores.poner(None)
        self.zumb.cerrar()
        self.pantalla.limpiar()
        self.pantalla.cerrar()
        hw.limpiar_gpio()

    # --- Hilos ---
    def refrescar_oled(self, tiempo=None):
        """Dibuja el reloj en la OLED (y el símbolo, si el módulo actual lo tiene)."""
        with self.lock:
            t, e = (self.tiempo if tiempo is None else tiempo), self.errores
        simbolo = self.actual.simbolo if self.actual is not None else None
        self.pantalla.juego(self.nivel, t, e, simbolo)

    def _hilo_timer(self):
        """Cuenta atrás con un tic-tac cada segundo (y un tic extra cada medio segundo
        en los últimos 10 s). Usa plazos absolutos para que no se acumule retraso."""
        medio = False
        siguiente = time.monotonic() + 0.5
        while not self.parar.wait(max(0.0, siguiente - time.monotonic())):
            siguiente += 0.5
            if not self.corriendo.is_set():
                medio = False
                siguiente = time.monotonic() + 0.5
                continue
            medio = not medio
            if medio:                                   # medio segundo
                with self.lock:
                    t = self.tiempo
                if 0 < t <= 10:
                    self.zumb.tono(2600, 0.03)
                continue
            with self.lock:                             # segundo completo
                self.tiempo -= 1
                t, e = self.tiempo, self.errores
            if t > 0:
                self.zumb.tono(2000 if t % 2 == 0 else 1600, 0.05)    # tic - tac
            self.refrescar_oled(t)
            self.publicar()
            if t <= 0:
                self.corriendo.clear()
                self.q.put(("timeout",))

    def _hilo_guia(self):
        """Recoge lo que llega de la web (otro proceso)."""
        while not self.parar.is_set():
            try:
                c = self.q_cmd.get(timeout=0.5)
            except queue.Empty:
                continue
            if c[0] == "start":
                self.q.put(("web_start", int(c[1])))
            elif c[0] == "abort":
                self.q.put(("web_abort",))
            elif c[0] == "texto":
                self.q.put(("texto", str(c[1])))
            elif c[0] == "reset":
                self.q.put(("web_reset",))
            elif c[0] == "musica":
                self.q.put(("web_musica", bool(c[1])))
            elif c[0] == "desbloquear":
                self.q.put(("web_desbloquear", bool(c[1])))

    def _hilo_motor(self):
        self.pantalla.splash(f"{self.ip}" if self.ip else "?")
        self.parar.wait(config.SEG_SPLASH)
        self.ir_menu()
        while not self.parar.is_set():
            try:
                ev = self.q.get(timeout=0.5)
            except queue.Empty:
                continue
            self.manejar(ev)

    # --- Utilidades ---
    def vaciar(self):
        """Descarta entradas acumuladas durante las animaciones."""
        guardar = []
        while True:
            try:
                ev = self.q.get_nowait()
            except queue.Empty:
                break
            if ev[0] in ("hold", "web_abort"):
                guardar.append(ev)
        for e in guardar:
            self.q.put(e)

    def avisar(self, tipo):
        """Aviso puntual para la web (parpadeo verde, rojo...)."""
        self.flash = {"tipo": tipo, "n": self.flash["n"] + 1}

    def publicar(self):
        a = self.actual
        with self.lock:
            s = {"fase": self.fase, "nivel_sel": self.nivel_sel, "nivel": self.nivel,
                 "superado": self.superado, "desbloqueado": self.desbloqueado,
                 "niveles": config.NIVEL_MAX, "tiempos": config.TIEMPO_NIVEL,
                 "penalizacion": config.PENALIZACION, "completo": self.fase == "desactivada",
                 "todos": self.todos or config.DESBLOQUEAR_TODO, "puzzle": self.puzzle_n,
                 "tiempo": self.tiempo, "errores": self.errores,
                 "total_mj": len(self.minijuegos), "idx": self.idx + 1,
                 "nombre": a.nombre if a else "", "mj": {},
                 "flash": dict(self.flash), "musica": self.musica}
        if a and self.fase == "jugando":
            try:
                s["mj"] = a.estado_para_guia()
                if config.DEBUG:
                    s["debug"] = a.debug()
            except Exception:       # lectura a mitad de un cambio: se publica en la siguiente
                pass
        try:
            self.q_estado.put_nowait(s)   # si la web se cuelga, el juego sigue
        except queue.Full:
            pass

    def registrar(self, resultado):
        """Manda el resultado al proceso logger (el motor no escribe en disco)."""
        try:
            self.q_log.put_nowait({
                "tipo": "intento", "fecha": datetime.now().isoformat(timespec="seconds"),
                "nivel": self.nivel, "resultado": resultado, "errores": self.errores,
                "duracion": int(time.monotonic() - self.t0)})
            if resultado == "superado":
                self.q_log.put_nowait({"tipo": "progreso", "superado": self.nivel})
        except queue.Full:
            pass

    # --- Estados ---
    def ir_menu(self):
        self.corriendo.clear()
        self.actual = None
        self.fase = "menu"
        self.vaciar()
        self.colores.poner("azul")
        self.leds.patron("espera")
        self.zumb.musica(self.musica)
        self.refrescar_menu()

    def refrescar_menu(self):
        self.pantalla.menu(self.nivel_sel, self.nivel_sel > self.desbloqueado,
                           self.desbloqueado)
        self.publicar()

    def manejar(self, ev):
        tipo = ev[0]
        if self.fase == "menu":
            if ev == ("btn", "A"):
                self.nivel_sel = self.nivel_sel % config.NIVEL_MAX + 1
                self.refrescar_menu()
            elif ev == ("btn", "B"):
                self.intentar_empezar(self.nivel_sel)
            elif tipo == "web_start" and 1 <= ev[1] <= config.NIVEL_MAX:
                self.nivel_sel = ev[1]
                self.intentar_empezar(ev[1])
            elif tipo == "web_reset":
                self.reiniciar_progreso()
            elif tipo == "web_desbloquear":
                self.desbloquear_todos(ev[1])
            elif tipo == "web_musica":
                self.musica = ev[1]
                self.zumb.musica(self.musica)
                self.publicar()
        elif self.fase in ("jugando", "pausa"):
            if tipo in ("hold", "web_abort"):
                self.abortar()
            elif tipo == "timeout":
                with self.lock:
                    vencido = self.tiempo <= 0
                if vencido:
                    self.explotar()
            elif tipo in ("btn", "texto") and self.fase == "jugando":
                self.entrada(ev)

    def desbloquear_todos(self, activo):
        """Opción del menú: abre (o vuelve a cerrar) todos los niveles sin tener que superarlos."""
        self.todos = activo
        try:
            self.q_log.put_nowait({"tipo": "desbloquear", "valor": int(activo)})
        except queue.Full:
            pass
        self.refrescar_menu()

    def reiniciar_progreso(self):
        self.superado = 0
        self.todos = False
        self.nivel_sel = 1
        try:
            self.q_log.put_nowait({"tipo": "reset"})
        except queue.Full:
            pass
        self.refrescar_menu()

    def intentar_empezar(self, n):
        if n > self.desbloqueado:
            self.nivel_bloqueado(n)
        else:
            self.empezar(n)

    def nivel_bloqueado(self, n):
        self.avisar("bloqueado")
        self.zumb.tono(220, 0.3)
        self.pantalla.mensaje("BLOQUEADO", f"Supera el nivel {n - 1}")
        self.publicar()
        self.parar.wait(1.5)
        self.vaciar()
        self.refrescar_menu()

    def empezar(self, n):
        self.zumb.musica(False)
        self.colores.poner(None)
        self.nivel = n
        self.errores = 0
        self.t0 = time.monotonic()
        self.fase = "arranque"
        self.pantalla.mensaje(f"NIVEL {n}", "Armando...")
        self.publicar()
        self.leds.patron("inicio", bloquear=True)
        self.preparar_nivel()

    def preparar_nivel(self):
        with self.lock:
            self.tiempo = config.TIEMPO_NIVEL[self.nivel - 1]
        self.minijuegos = random.sample(CLASES, min(self.nivel, len(CLASES)))   # sin repetir en el nivel
        self.idx = 0
        self.arrancar_minijuego()

    def arrancar_minijuego(self):
        self.vaciar()
        self.actual = self.minijuegos[self.idx](self.leds)
        self.actual.iniciar()
        self.puzzle_n += 1
        self.fase = "jugando"
        self.corriendo.set()
        self.refrescar_oled()
        self.publicar()

    def entrada(self, ev):
        r = self.actual.procesar_evento(ev)
        if r == "error":
            self.fallo()
        elif r == "completo":
            self.minijuego_completado()
        else:
            self.refrescar_oled()       # por si cambia el símbolo del módulo
            self.publicar()

    def fallo(self):
        self.corriendo.clear()
        with self.lock:                      # el Lock evita perder una resta
            self.tiempo -= config.PENALIZACION
            self.errores += 1
            sin_tiempo = self.tiempo <= 0
        if sin_tiempo:
            self.explotar()
            return
        self.avisar("error")
        self.zumb.tono(400, 0.3)
        self.refrescar_oled()
        self.publicar()
        self.leds.patron("error", bloquear=True)
        self.vaciar()
        self.actual.reintentar()
        self.corriendo.set()
        self.publicar()

    def minijuego_completado(self):
        self.corriendo.clear()
        self.actual.detener()
        if self.idx < len(self.minijuegos) - 1:
            self.fase = "pausa"
            self.avisar("ok")
            self.publicar()                         # la web muestra "Modulo superado"
            self.pantalla.correcto()                # y la OLED de la bomba tambien
            self.zumb.melodia(melodia.CORRECTO, "correcto")
            self.leds.patron("correcto", bloquear=True)
            self.leds.patron("pausa", bloquear=True)
            self.idx += 1
            self.arrancar_minijuego()
        else:
            self.nivel_superado()

    def nivel_superado(self):
        n = self.nivel
        ultimo = n >= config.NIVEL_MAX
        self.fase = "desactivada" if ultimo else "nivel_superado"
        self.superado = max(self.superado, n)
        self.registrar("superado")
        self.colores.poner("verde")
        self.avisar("ok")
        self.publicar()
        if ultimo:                                  # los 4 niveles completados: música y fiesta
            self.pantalla.completo()
            self.zumb.melodia(melodia.VICTORIA, "victoria")
            fiesta = [(100, 0, .25), (0, 100, .25)] * max(1, int(config.SEG_FINAL_COMPLETO * 2))
            self.leds.secuencia(fiesta, bloquear=True)      # los LEDs bailan mientras suena la melodia
        else:
            self.pantalla.mensaje("NIVEL", f"{n} SUPERADO")
            self.zumb.tono(1500, 0.3)
            self.leds.patron("nivel", bloquear=True)
            self.parar.wait(config.SEG_PANTALLA_FINAL)
        self.nivel_sel = min(n + 1, config.NIVEL_MAX)
        self.ir_menu()

    def explotar(self):
        self.corriendo.clear()
        if self.actual:
            self.actual.detener()
        self.fase = "explotada"
        self.publicar()
        self.pantalla.mensaje("BOOM!", "EXPLOTADA")
        self.colores.poner("rojo")
        self.zumb.tono(300, 1.8)
        self.leds.patron("explosion", bloquear=True)
        self.registrar("explotada")
        self.parar.wait(config.SEG_PANTALLA_FINAL)
        self.ir_menu()

    def abortar(self):
        self.corriendo.clear()
        if self.actual:
            self.actual.detener()
        self.registrar("abortada")
        self.ir_menu()
