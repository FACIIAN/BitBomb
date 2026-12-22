"""Hardware de BitBomb: botones, LEDs Grove, LEDs de color, zumbador y OLED.
Con BITBOMB_SIM=1 todo se simula (teclado + consola)."""
import queue
import sys
import threading
import config
import melodia
import simbolos

GPIO = None
if not config.SIMULADO:
    try:
        import RPi.GPIO as GPIO  # python3-rpi-lgpio en la Pi 5
    except ImportError:
        print("[HW] RPi.GPIO no disponible -> modo simulado")
        config.SIMULADO = True
REAL = not config.SIMULADO


# --- Botones ---
class Gesto:
    """Detecta A+B mantenidos SEG_ABORTAR segundos (aborta la partida)."""

    def __init__(self, emitir):
        self.emitir = emitir
        self.pulsado = {"A": False, "B": False}
        self.timer = None
        self.lock = threading.Lock()

    def evento(self, boton, tipo):
        with self.lock:
            self.pulsado[boton] = (tipo == "down")
            if all(self.pulsado.values()):
                if self.timer is None:
                    self.timer = threading.Timer(config.SEG_ABORTAR, self._disparar)
                    self.timer.daemon = True
                    self.timer.start()
            elif self.timer is not None:
                self.timer.cancel()
                self.timer = None

    def _disparar(self):
        with self.lock:
            self.timer = None
        self.emitir(("hold",))


class Botones:
    """Un hilo por botón (esperar una pulsación bloquea). Emite ('btn','A'|'B')."""

    def __init__(self, emitir, parar):
        self.emitir = emitir
        self.parar = parar
        self.gesto = Gesto(emitir)
        if REAL:
            for nombre, pin in (("A", config.PIN_BTN_A), ("B", config.PIN_BTN_B)):
                GPIO.setup(pin, GPIO.IN, pull_up_down=GPIO.PUD_DOWN)  # Button(P): alto al pulsar
                threading.Thread(target=self._hilo_real, args=(nombre, pin),
                                 daemon=True, name=f"boton-{nombre}").start()
        else:
            print("[SIM] Teclado: 'a' o 'b' + Enter = pulsar; 'ab' = mantener A+B; 'q' = salir")
            threading.Thread(target=self._hilo_teclado, daemon=True, name="teclado").start()

    def _pub(self, nombre, tipo):
        self.gesto.evento(nombre, tipo)
        if tipo == "down":
            self.emitir(("btn", nombre))

    def _hilo_real(self, nombre, pin):
        estado = GPIO.input(pin)
        while not self.parar.is_set():
            canal = GPIO.wait_for_edge(pin, GPIO.BOTH, timeout=200)
            if canal is not None:
                self.parar.wait(0.03)  # antirrebote
            nuevo = GPIO.input(pin)
            if nuevo != estado:
                estado = nuevo
                self._pub(nombre, "down" if nuevo else "up")

    def _hilo_teclado(self):
        while not self.parar.is_set():
            linea = sys.stdin.readline()
            if not linea:
                return
            linea = linea.strip().lower()
            if linea == "q":                       # salir (como Ctrl+C)
                self.parar.set()
                return
            if linea in ("a", "b"):
                self._pub(linea.upper(), "down")
                self._pub(linea.upper(), "up")
            elif linea == "ab":
                self._pub("A", "down")
                self._pub("B", "down")
                self.parar.wait(config.SEG_ABORTAR + 0.5)
                self._pub("A", "up")
                self._pub("B", "up")


# --- LEDs ---
_RESPIRAR = [(d, d, 0.06) for d in list(range(0, 101, 5)) + list(range(100, -1, -5))]

# nombre -> (pasos[(dutyA, dutyB, segundos)], repetir)
PATRONES = {
    "espera":    (_RESPIRAR, True),
    "inicio":    ([(100, 100, .1), (0, 0, .1)] * 5, False),
    "separador": ([(100, 100, .08)], False),
    "correcto":  ([(100, 100, .2), (0, 0, .2)] * 2, False),
    "error":     ([(100, 0, .125), (0, 100, .125)] * 4, False),
    "nivel":     ([(100, 100, .05), (0, 0, .05)] * 20, False),
    "explosion": ([(100, 100, 2.0)], False),
    "pausa":     ([(0, 0, config.PAUSA_ENTRE_MINIJUEGOS)], False),
}


class Leds:
    """LEDs Grove A y B. Un hilo ejecuta el patrón actual; cambiar de patrón lo interrumpe."""

    def __init__(self, parar):
        self.parar = parar
        self.cond = threading.Condition()
        self.pat = None
        self.version = 0
        self.fin = threading.Event()
        self.fin.set()
        self._ult = None
        if REAL:
            GPIO.setup(config.PIN_LED_A, GPIO.OUT)
            GPIO.setup(config.PIN_LED_B, GPIO.OUT)
            self.pwm_a = GPIO.PWM(config.PIN_LED_A, 200)
            self.pwm_b = GPIO.PWM(config.PIN_LED_B, 200)
            self.pwm_a.start(0)
            self.pwm_b.start(0)
        self.hilo = threading.Thread(target=self._hilo, daemon=True, name="leds")
        self.hilo.start()

    # API pública
    def secuencia(self, pasos, repetir=False, bloquear=False):
        with self.cond:
            self.pat = (pasos, repetir)
            self.version += 1
            self.fin.clear()
            self.cond.notify_all()
        if bloquear and not repetir:
            self.fin.wait(sum(p[2] for p in pasos) + 1)

    def patron(self, nombre, bloquear=False):
        pasos, rep = PATRONES[nombre]
        self.secuencia(pasos, rep, bloquear)

    def fijo(self, a, b):
        self.secuencia([(a, b, 1)], True)

    def apagar(self):
        self.fijo(0, 0)

    def estado(self, sa, sb):
        """Cada LED: 'on', 'off' o 'blink' (1 parpadeo por segundo)."""
        a1 = 100 if sa in ("on", "blink") else 0
        a2 = 100 if sa == "on" else 0
        b1 = 100 if sb in ("on", "blink") else 0
        b2 = 100 if sb == "on" else 0
        self.secuencia([(a1, b1, .5), (a2, b2, .5)], True)

    def cerrar(self):
        with self.cond:
            self.cond.notify_all()
        self.hilo.join(1)
        if REAL:
            self.pwm_a.stop()
            self.pwm_b.stop()

    # interno
    def _hilo(self):
        while not self.parar.is_set():
            with self.cond:
                while self.pat is None and not self.parar.is_set():
                    self.cond.wait(0.5)
                if self.parar.is_set():
                    break
                (pasos, rep), v = self.pat, self.version
            interrumpido = False
            while not interrumpido:
                for a, b, d in pasos:
                    self._salida(a, b)
                    with self.cond:
                        if self.cond.wait_for(
                                lambda: self.version != v or self.parar.is_set(), timeout=d):
                            interrumpido = True
                            break
                if not rep:
                    break
            if not interrumpido:
                self._salida(0, 0)
                with self.cond:
                    if self.version == v:
                        self.pat = None
                self.fin.set()
        self._salida(0, 0)

    def _salida(self, a, b):
        if REAL:
            self.pwm_a.ChangeDutyCycle(a)
            self.pwm_b.ChangeDutyCycle(b)
        elif a in (0, 100) and b in (0, 100) and (a, b) != self._ult:
            self._ult = (a, b)
            print(f"[LED] A{'●' if a else '○'}  B{'●' if b else '○'}")


class Colores:
    """LEDs sueltos: azul = menú, verde = nivel superado/victoria, rojo = derrota."""
    PINES = {"rojo": config.PIN_LED_ROJO, "verde": config.PIN_LED_VERDE,
             "azul": config.PIN_LED_AZUL}

    def __init__(self):
        if REAL:
            for p in self.PINES.values():
                GPIO.setup(p, GPIO.OUT, initial=GPIO.LOW)

    def poner(self, color):
        """color = 'rojo' | 'verde' | 'azul' | None (todos apagados)."""
        if REAL:
            for n, p in self.PINES.items():
                GPIO.output(p, GPIO.HIGH if n == color else GPIO.LOW)
        else:
            print(f"[COLOR] {color or 'apagados'}")


class Zumbador:
    """Zumbador (GPIO 18, PWM). Lleva su propio hilo con cola para que el motor
    y el timer no se bloqueen esperando a que acabe un pitido o una melodia."""

    def __init__(self, parar):
        self.parar = parar
        self.q = queue.Queue()
        self._despertar = threading.Event()
        self._musica = False            # solo lo toca el hilo del zumbador
        self.pwm = None
        if REAL:
            GPIO.setup(config.PIN_ZUMBADOR, GPIO.OUT)
            self.pwm = GPIO.PWM(config.PIN_ZUMBADOR, 440)
            self.pwm.start(0)           # duty 0 = silencio
        self.hilo = threading.Thread(target=self._hilo, daemon=True, name="zumbador")
        self.hilo.start()

    # API pública (no bloquea)
    def tono(self, freq=1000, dur=0.15):
        self._enviar(("tono", freq, dur))

    def musica(self, activa):
        self._enviar(("musica", bool(activa)))

    def silencio(self):
        self._enviar(("silencio",))

    def melodia(self, notas, nombre="melodía"):
        """Toca una melodía una sola vez (por ejemplo la de victoria). Un pitido nuevo la corta."""
        self._enviar(("melodia", notas, nombre))

    def cerrar(self):
        self._enviar(("fin",))
        self.hilo.join(2)

    def _enviar(self, orden):
        self.q.put(orden)
        self._despertar.set()

    # interno (hilo del zumbador)
    def _hilo(self):
        nota = 0
        while not self.parar.is_set():
            try:
                orden = self.q.get(timeout=0 if self._musica else 0.5)
            except queue.Empty:
                orden = None
            if orden is not None:
                if orden[0] == "tono":
                    self._sonar(orden[1], orden[2])
                elif orden[0] == "musica":
                    self._musica = orden[1]
                    nota = 0
                    if REAL:
                        self._apagar()
                    elif config.VERBOSO or self._musica:
                        print(f"[MUSICA] {'on' if self._musica else 'off'}")
                elif orden[0] == "melodia":
                    self._tocar_unica(orden[1], orden[2])
                elif orden[0] == "silencio":
                    self._musica = False
                    self._apagar()
                elif orden[0] == "fin":
                    break
            elif self._musica:
                nota = self._tocar_nota(nota)
        self._apagar()
        if self.pwm is not None:
            self.pwm.stop()

    def _esperar(self, seg):
        """Espera 'seg' segundos, pero se despierta enseguida si llega otra orden."""
        self._despertar.clear()
        if self.q.empty():
            self._despertar.wait(seg)

    def _encender(self, freq):
        if self.pwm is not None:
            self.pwm.ChangeFrequency(freq)
            self.pwm.ChangeDutyCycle(50)

    def _apagar(self):
        if self.pwm is not None:
            self.pwm.ChangeDutyCycle(0)

    def _sonar(self, freq, dur):
        if REAL:
            self._encender(freq)
        elif dur >= 0.5 or config.VERBOSO:
            print(f"[BEEP] {freq} Hz {dur:.2f} s")
        self._esperar(dur)
        self._apagar()

    def _tocar_unica(self, notas, nombre):
        if not REAL:
            print(f"[MELODIA] {nombre} ({sum(d for _, d in notas):.0f} s)")
        for freq, dur in notas:
            if not self.q.empty():          # ha llegado otra orden: se corta la melodía
                break
            if REAL and freq:
                self._encender(freq)
            self._esperar(dur * 0.9)
            self._apagar()
            self._esperar(dur * 0.1)

    def _tocar_nota(self, i):
        freq, dur = melodia.MELODIA[i]
        if freq is None:
            self._apagar()
            self._esperar(dur)
        else:
            if REAL:
                self._encender(freq)
            self._esperar(dur * 0.88)
            self._apagar()
            self._esperar(dur * 0.12)       # pequeña pausa para separar notas
        return (i + 1) % len(melodia.MELODIA)


# --- OLED ---
class Pantalla:
    """OLED SSD1306 (I2C). Escribir por I2C tarda ~0.1 s, asi que un hilo propio
    va pintando de la cola y descarta frames atrasados quedandose con el ultimo."""

    def __init__(self, parar):
        self.parar = parar
        self.q = queue.Queue()
        self.disp = None
        if REAL:
            try:
                from luma.core.interface.serial import i2c
                from luma.oled.device import ssd1306
                self.disp = ssd1306(i2c(port=1, address=config.OLED_DIRECCION),
                                    width=config.OLED_ANCHO, height=config.OLED_ALTO)
            except Exception as e:  # la bomba sigue funcionando sin OLED
                print("[HW] OLED no disponible:", e)
        self.hilo = threading.Thread(target=self._hilo, daemon=True, name="pantalla")
        self.hilo.start()

    # API pública (no bloquea)
    def splash(self, direccion):
        self.q.put(("splash", direccion))

    def menu(self, nivel, bloqueado=False, desbloqueado=1):
        self.q.put(("menu", nivel, bloqueado, desbloqueado))

    def juego(self, nivel, tiempo, errores, simbolo=None):
        self.q.put(("juego", nivel, tiempo, errores, simbolo))

    def completo(self):
        self.q.put(("completo",))

    def correcto(self):
        self.q.put(("correcto",))

    def mensaje(self, l1, l2=""):
        self.q.put(("mensaje", l1, l2))

    def limpiar(self):
        self.q.put(("limpiar",))

    def cerrar(self):
        self.q.put(("fin",))
        self.hilo.join(2)

    # interno (hilo de la pantalla)
    def _hilo(self):
        while True:
            escena = self.q.get()
            try:                                    # nos quedamos con la última orden
                while True:
                    siguiente = self.q.get_nowait()
                    if escena[0] == "fin" or siguiente[0] == "fin":
                        escena = ("fin",)
                        break
                    escena = siguiente
            except queue.Empty:
                pass
            if escena[0] == "fin":
                break
            try:
                getattr(self, "_" + escena[0])(*escena[1:])
            except Exception as e:                  # un fallo de I2C no debe tirar el juego
                print("[HW] Error al dibujar en el OLED:", e)
        if self.disp is not None:
            try:
                self.disp.clear()
            except Exception:
                pass

    @staticmethod
    def _fuente(n):
        from PIL import ImageFont
        try:
            return ImageFont.load_default(size=n)
        except TypeError:
            return ImageFont.load_default()

    def _dibujar(self, textos, extra=None, invertir=False):
        """textos = [(x, y, texto, tamaño)]; extra(d, color) dibuja formas."""
        if self.disp is None:
            return
        from luma.core.render import canvas
        with canvas(self.disp) as d:
            tinta = "black" if invertir else "white"
            if invertir:
                d.rectangle((0, 0, config.OLED_ANCHO - 1, config.OLED_ALTO - 1), fill="white")
            for x, y, t, n in textos:
                d.text((x, y), t, fill=tinta, font=self._fuente(n))
            if extra:
                extra(d, tinta)

    def _splash(self, direccion):
        print(f"[OLED] BITBOMB   Guía: http://{direccion}")
        self._dibujar([(14, 0, "BITBOMB", 24), (2, 34, "Guia en el portatil:", 10),
                       (2, 47, direccion, 10)])

    def _menu(self, nivel, bloqueado, desbloqueado):
        print(f"[OLED] BITBOMB  <  Nivel {nivel}{' [BLOQUEADO]' if bloqueado else ''}  >"
              f"   (A cambia, B juega)")

        def formas(d, tinta):
            if bloqueado:                           # candado
                d.rectangle((96, 36, 110, 46), fill=tinta)
                d.arc((98, 28, 108, 42), 180, 360, fill=tinta, width=2)
            for i in range(1, config.NIVEL_MAX + 1):    # un cuadrado por nivel
                x = 4 + (i - 1) * 12
                caja = (x, 52, x + 8, 60)
                if i <= desbloqueado:
                    d.rectangle(caja, fill=tinta)
                else:
                    d.rectangle(caja, outline=tinta)
                if i == nivel:
                    d.line((x, 63, x + 8, 63), fill=tinta)
        self._dibujar([(14, 0, "BITBOMB", 24), (4, 30, "<", 16), (118, 30, ">", 16),
                       (24, 30, f"Nivel {nivel}", 16), (58, 52, "A:nivel B:ok", 9)],
                      formas)

    def _juego(self, nivel, tiempo, errores, simbolo=None):
        t = max(0, tiempo)
        alarma = 0 < t <= 10 and t % 2 == 1      # en los últimos 10 s se invierte cada segundo
        if simbolo is None:
            self._dibujar([(12, 6, f"{t // 60:02d}:{t % 60:02d}", 34),
                           (2, 50, f"Nivel {nivel}      Err: {errores}", 12)], invertir=alarma)
            return
        # módulo Símbolos: el símbolo a la izquierda y el reloj pequeño a la derecha
        print(f"[OLED] símbolo: {simbolos.SIMBOLOS[simbolo]['nombre']}   {t // 60:02d}:{t % 60:02d}")

        def forma(d, tinta):
            simbolos.dibujar_pil(d, simbolo, 3, 4, 56, color=tinta)
        self._dibujar([(66, 8, f"{t // 60:02d}:{t % 60:02d}", 21), (66, 38, f"Nivel {nivel}", 11),
                       (66, 51, f"Err: {errores}", 11)], forma, invertir=alarma)

    def _correcto(self):
        print("[OLED] ¡CORRECTO! módulo superado")

        def marca(d, tinta):                          # una V grande
            d.line((10, 34, 26, 50, 56, 12), fill=tinta, width=7, joint="curve")
        self._dibujar([(66, 6, "BIEN", 24), (66, 36, "modulo", 11), (66, 48, "superado", 11)], marca)

    def _completo(self):
        print("[OLED] ¡COMPLETADO! Los 4 niveles")

        def formas(d, tinta):
            for i in range(4):
                d.rectangle((14 + i * 26, 50, 30 + i * 26, 60), fill=tinta)
        self._dibujar([(8, 6, "COMPLETADO", 17), (26, 28, "4 niveles", 16)], formas)

    def _mensaje(self, l1, l2):
        print(f"[OLED] {l1} {l2}")
        self._dibujar([(4, 8, l1, 20), (4, 36, l2, 14)])

    def _limpiar(self):
        if self.disp is not None:
            self.disp.clear()


def limpiar_gpio():
    if REAL:
        GPIO.cleanup()


def iniciar_gpio():
    if REAL:
        GPIO.setmode(GPIO.BCM)
        GPIO.setwarnings(False)
