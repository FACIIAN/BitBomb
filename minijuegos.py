"""Los 6 minijuegos. Todos comparten la misma interfaz: iniciar, reintentar,
procesar_evento, estado_para_guia, detener (y debug para el script de pruebas).

procesar_evento(ev) devuelve None (sigue), 'error' o 'completo'.
ev = ('btn', 'A'|'B') o ('texto', 'ABC')."""
import random
from collections import deque

import config
import simbolos
from manual import MORSE, TABLA_CUAL


class Minijuego:
    nombre = ""
    clave = ""
    simbolo = None      # si no es None, la OLED de la bomba enseña ese símbolo (módulo Símbolos)

    def __init__(self, leds):
        self.leds = leds

    def iniciar(self): ...
    def reintentar(self): self.iniciar()
    def procesar_evento(self, ev): return None
    def estado_para_guia(self): return {"tipo": self.clave}
    def detener(self): self.leds.apagar()
    def debug(self): return {}


# --- Morse ---
class Morse(Minijuego):
    nombre, clave = "Morse", "morse"

    def iniciar(self):
        self.letras = random.sample(list(MORSE), 3)
        self.solucion = "".join(self.letras)
        self._emitir()

    def reintentar(self):  # mismas letras
        self._emitir()

    def _emitir(self):
        # Para cada letra: PRIMERO el LED B anuncia la posición (1, 2 o 3 destellos),
        # una pausa, y DESPUÉS el LED A da los puntos (cortos) y las rayas (largos).
        pasos = []
        for posicion, l in enumerate(self.letras, 1):
            for _ in range(posicion):
                pasos += [(0, 100, 0.25), (0, 0, 0.25)]
            pasos += [(0, 0, 0.7)]
            for s in MORSE[l]:
                pasos += [(100, 0, 0.25 if s == "." else 0.75), (0, 0, 0.25)]
            pasos += [(0, 0, 1.0)]
        pasos += [(0, 0, 1.2)]
        self.leds.secuencia(pasos, repetir=True)

    def procesar_evento(self, ev):
        if ev[0] != "texto":
            return None
        return "completo" if ev[1].strip().upper() == self.solucion else "error"

    def estado_para_guia(self):
        return {"tipo": "morse", "letras": 3}

    def debug(self):
        return {"solucion": self.solucion}


# --- Binario ---
def clics_binario(n):
    if n < 10:
        return n
    return sum(int(d) for d in str(n)) + (2 if n % 2 == 0 else 3)


class Binario(Minijuego):
    nombre, clave = "Binario a decimal", "binario"

    def iniciar(self):
        while True:
            self.bloques = [random.randint(0, 3) for _ in range(3)]
            n = int("".join(f"{b:02b}" for b in self.bloques), 2)
            if n:  # evitamos 000000 (0 clics)
                break
        self.numero = n
        self.esperados = clics_binario(n)
        self.fase, self.bloque, self.clics = "bits", 0, 0
        self._mostrar()

    def reintentar(self):  # mismo puzzle, solo se repite la entrada de clics
        self.fase, self.clics = "clics", 0
        self.leds.apagar()

    def _mostrar(self):
        b = self.bloques[self.bloque]
        self.leds.fijo(100 if b & 2 else 0, 100 if b & 1 else 0)

    def procesar_evento(self, ev):
        if ev[0] != "btn":
            return None
        if self.fase == "bits":
            self.bloque += 1
            if self.bloque < 3:
                self.leds.patron("separador", bloquear=True)
                self._mostrar()
            else:
                self.fase = "clics"
                self.leds.apagar()
        elif ev[1] == "A":
            self.clics += 1
        else:
            return "completo" if self.clics == self.esperados else "error"
        return None

    def estado_para_guia(self):
        return {"tipo": "binario", "fase": self.fase,
                "bloque": min(self.bloque + 1, 3), "clics": self.clics}

    def debug(self):
        return {"clics": self.esperados, "numero": self.numero}


# --- Cual de los dos ---
class Cual(Minijuego):
    nombre, clave = "Cuál de los dos", "cual"

    def iniciar(self):
        filas = random.sample(list(TABLA_CUAL), 3)
        self.fases = [(f, random.randint(0, 3)) for f in filas]
        self.f, self.clics = 0, 0
        self._mostrar()

    def reintentar(self):  # misma fase
        self.clics = 0
        self._mostrar()

    def _mostrar(self):
        (sa, sb), _ = self.fases[self.f]
        self.leds.estado(sa, sb)

    def procesar_evento(self, ev):
        if ev[0] != "btn":
            return None
        if ev[1] == "A":
            self.clics += 1
            return None
        fila, codigo = self.fases[self.f]
        if self.clics != TABLA_CUAL[fila][codigo]:
            return "error"
        self.f += 1
        if self.f == 3:
            return "completo"
        self.clics = 0
        self.leds.patron("separador", bloquear=True)
        self._mostrar()
        return None

    def estado_para_guia(self):
        return {"tipo": "cual", "fase": min(self.f + 1, 3),
                "codigo": f"{self.fases[min(self.f, 2)][1]:02b}", "clics": self.clics}

    def debug(self):
        fila, codigo = self.fases[min(self.f, 2)]
        return {"clics": TABLA_CUAL[fila][codigo]}


# --- Memoria ---
class Memoria(Minijuego):
    nombre, clave = "Memoria", "memoria"

    def iniciar(self):
        self.seq = [random.choice("AB") for _ in range(config.MEMORIA_INICIAL)]
        self.pos, self.ronda = 0, 1
        self.leds.apagar()

    def procesar_evento(self, ev):
        if ev[0] != "btn":
            return None
        if ev[1] != self.seq[self.pos]:
            return "error"
        self.pos += 1
        if self.pos == len(self.seq):
            if len(self.seq) >= config.MEMORIA_MAXIMA:
                return "completo"
            self.seq.append(random.choice("AB"))
            self.pos, self.ronda = 0, self.ronda + 1
        return None

    def estado_para_guia(self):
        # letras visibles: en la ronda 1 todas; después solo la nueva (None = oculta)
        if self.ronda == 1:
            letras = list(self.seq)
        else:
            letras = [None] * (len(self.seq) - 1) + [self.seq[-1]]
        return {"tipo": "memoria", "ronda": self.ronda, "longitud": len(self.seq),
                "inicial": config.MEMORIA_INICIAL, "maximo": config.MEMORIA_MAXIMA,
                "letras": letras}

    def debug(self):
        return {"secuencia": "".join(self.seq)}


# --- Laberinto ---
ARRIBA, DERECHA, ABAJO, IZQUIERDA = range(4)
DIRS = [(-1, 0), (0, 1), (1, 0), (0, -1)]       # en el sentido del reloj


class Laberinto(Minijuego):
    """El Guía ve el laberinto (6x6, con muchas paredes) y guía al Operador: A avanza una casilla en la dirección
    actual y B gira esa dirección en el sentido del reloj. Tocar una pared (o salirse) cuenta
    como error y la bola vuelve a la salida. Las paredes solo las ve el Guía."""
    nombre, clave = "Laberinto", "laberinto"
    N = 6
    MIN_PULSACIONES, MAX_PULSACIONES = 18, 30   # recorrido óptimo (A y B): ni trivial ni eterno

    def iniciar(self):
        while True:
            self._generar()
            self.pos, self.dir = list(self.inicio), DERECHA
            if self.MIN_PULSACIONES <= len(self.debug()["acciones"]) <= self.MAX_PULSACIONES:
                break
        self._reset()

    def reintentar(self):                       # mismo laberinto, otra vez desde la salida
        self._reset()

    def _reset(self):
        self.pos = list(self.inicio)
        self.dir = DERECHA
        self.leds.apagar()

    def _generar(self):
        n = self.N
        # h[r][c]: pared sobre la casilla (r, c); v[r][c]: pared a su izquierda (1 = hay pared)
        self.h = [[1] * n for _ in range(n + 1)]
        self.v = [[1] * (n + 1) for _ in range(n)]
        visitado, pila = {(0, 0)}, [(0, 0)]
        while pila:                              # laberinto perfecto por búsqueda en profundidad
            r, c = pila[-1]
            vecinos = [(d, r + dr, c + dc) for d, (dr, dc) in enumerate(DIRS)
                       if 0 <= r + dr < n and 0 <= c + dc < n and (r + dr, c + dc) not in visitado]
            if not vecinos:
                pila.pop()
                continue
            d, nr, nc = random.choice(vecinos)
            self._pared(r, c, d, 0)
            visitado.add((nr, nc))
            pila.append((nr, nc))
        # laberinto perfecto: un solo camino entre dos casillas y muchas paredes con callejones sin salida
        fila, col = random.choice([0, n - 1]), random.choice([0, n - 1])
        self.inicio = [fila, col]
        self.meta = [n - 1 - fila, n - 1 - col]

    def _pared(self, r, c, d, valor):
        if d == ARRIBA:
            self.h[r][c] = valor
        elif d == DERECHA:
            self.v[r][c + 1] = valor
        elif d == ABAJO:
            self.h[r + 1][c] = valor
        else:
            self.v[r][c] = valor

    def _bloqueado(self, r, c, d):
        if d == ARRIBA:
            return bool(self.h[r][c])
        if d == DERECHA:
            return bool(self.v[r][c + 1])
        if d == ABAJO:
            return bool(self.h[r + 1][c])
        return bool(self.v[r][c])

    def procesar_evento(self, ev):
        if ev[0] != "btn":
            return None
        if ev[1] == "B":                         # girar en el sentido del reloj
            self.dir = (self.dir + 1) % 4
            return None
        r, c = self.pos
        if self._bloqueado(r, c, self.dir):      # pared (o borde): se muere
            return "error"
        self.pos = [r + DIRS[self.dir][0], c + DIRS[self.dir][1]]
        return "completo" if self.pos == self.meta else None

    def estado_para_guia(self):
        return {"tipo": "laberinto", "n": self.N, "h": self.h, "v": self.v, "pos": self.pos,
                "dir": self.dir, "inicio": self.inicio, "meta": self.meta}

    def debug(self):
        """Pulsaciones más cortas (a = avanzar, b = girar) desde donde está la bola."""
        ini = (self.pos[0], self.pos[1], self.dir)
        previo, cola = {ini: None}, deque([ini])
        while cola:
            est = cola.popleft()
            r, c, d = est
            if [r, c] == self.meta:
                acciones = []
                while previo[est]:
                    est, a = previo[est]
                    acciones.append(a)
                return {"acciones": "".join(reversed(acciones))}
            siguientes = [((r, c, (d + 1) % 4), "b")]
            if not self._bloqueado(r, c, d):
                siguientes.append(((r + DIRS[d][0], c + DIRS[d][1], d), "a"))
            for sig, a in siguientes:
                if sig not in previo:
                    previo[sig] = (est, a)
                    cola.append(sig)
        return {"acciones": ""}


# --- Simbolos ---
class Simbolos(Minijuego):
    """La OLED de la bomba enseña un símbolo (una forma con otra dentro). El Operador se lo
    describe al Guía; el Guía lo busca en el manual y le dice cuántos clics dar. 3 símbolos."""
    nombre, clave = "Símbolos", "simbolos"

    def iniciar(self):
        self.ids = random.sample(range(len(simbolos.SIMBOLOS)), 3)
        self.fase, self.clics = 0, 0
        self.simbolo = self.ids[0]
        self.leds.apagar()

    def reintentar(self):                        # mismo símbolo
        self.clics = 0

    def procesar_evento(self, ev):
        if ev[0] != "btn":
            return None
        if ev[1] == "A":
            self.clics += 1
            return None
        if self.clics != simbolos.CLICS[self.ids[self.fase]]:
            return "error"
        self.fase += 1
        if self.fase == 3:
            return "completo"
        self.clics = 0
        self.simbolo = self.ids[self.fase]
        self.leds.patron("separador", bloquear=True)
        return None

    def estado_para_guia(self):
        return {"tipo": "simbolos", "fase": min(self.fase + 1, 3), "clics": self.clics}

    def debug(self):
        return {"clics": simbolos.CLICS[self.ids[min(self.fase, 2)]]}


TODAS = [Morse, Binario, Cual, Memoria, Laberinto, Simbolos]
CLASES = [c for c in TODAS if not config.MODULOS or c.clave in config.MODULOS] or TODAS
