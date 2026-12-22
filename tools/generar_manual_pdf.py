"""Genera el manual del Guia en PDF (A4) usando los datos de manual.py y simbolos.py.

    python tools/generar_manual_pdf.py -> static/BitBomb_Manual_del_Guia.pdf

Necesita reportlab instalado."""
import math
import os
import sys

from reportlab.lib.colors import HexColor, white
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
os.environ.setdefault("BITBOMB_SIM", "1")       # no hace falta GPIO para generar el manual

import config
import manual
import simbolos

SALIDA = os.path.join(RAIZ, "static", "BitBomb_Manual_del_Guia.pdf")

# --- Paleta para imprimir ---
PLACA = HexColor("#0b3a33")      # verde de la placa (bandas)
TINTA = HexColor("#10241f")
SUAVE = HexColor("#5b7a70")
CAJA = HexColor("#eef4ee")
LINEA = HexColor("#b9c9c0")
COBRE = HexColor("#b9831f")
ROJO = HexColor("#d62b2b")
VERDE = HexColor("#1f9d5a")
AZUL = HexColor("#1f7fc4")
AMBAR = HexColor("#e08a00")

W, H = A4
M = 40                           # margen
ANCHO = W - 2 * M


# --- Fuentes ---
def registrar_fuentes():
    buscar = {
        "BB-Titulo": ("LiberationSansNarrow-Bold.ttf", "Helvetica-Bold",
                      ["/usr/share/fonts/truetype/liberation/LiberationSansNarrow-Bold.ttf", "C:/Windows/Fonts/arialnb.ttf"]),
        "BB-Texto": ("LiberationSans-Regular.ttf", "Helvetica",
                     ["/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf", "C:/Windows/Fonts/arial.ttf"]),
        "BB-Negrita": ("LiberationSans-Bold.ttf", "Helvetica-Bold",
                       ["/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf", "C:/Windows/Fonts/arialbd.ttf"]),
        "BB-Mono": ("LiberationMono-Bold.ttf", "Courier-Bold",
                    ["/usr/share/fonts/truetype/liberation/LiberationMono-Bold.ttf", "C:/Windows/Fonts/consolab.ttf"]),
    }
    nombres = {}
    for clave, (archivo, respaldo, rutas) in buscar.items():
        for ruta in [os.path.join(RAIZ, "static", "fuentes", archivo)] + rutas:
            if os.path.exists(ruta):
                pdfmetrics.registerFont(TTFont(clave, ruta))
                nombres[clave] = clave
                break
        else:
            nombres[clave] = respaldo
    return nombres


F = registrar_fuentes()
TITULO, TEXTO, NEGRITA, MONO = F["BB-Titulo"], F["BB-Texto"], F["BB-Negrita"], F["BB-Mono"]


# --- Utilidades de dibujo ---
def envolver(c, texto, fuente, tam, ancho):
    lineas, actual = [], ""
    for palabra in texto.split():
        prueba = (actual + " " + palabra).strip()
        if stringWidth(prueba, fuente, tam) <= ancho:
            actual = prueba
        else:
            lineas.append(actual)
            actual = palabra
    if actual:
        lineas.append(actual)
    return lineas


def parrafo(c, texto, x, y, ancho, fuente=TEXTO, tam=11, color=TINTA, inter=None):
    """Dibuja texto con saltos de línea automáticos; devuelve la y final."""
    inter = inter or tam * 1.32
    c.setFillColor(color)
    c.setFont(fuente, tam)
    for linea in envolver(c, texto, fuente, tam, ancho):
        c.drawString(x, y, linea)
        y -= inter
    return y


def caja(c, x, y, w, h, relleno=CAJA, borde=LINEA, radio=8, grosor=1):
    """(x, y) = esquina inferior izquierda."""
    c.setFillColor(relleno)
    c.setStrokeColor(borde)
    c.setLineWidth(grosor)
    c.roundRect(x, y, w, h, radio, fill=1, stroke=1 if borde else 0)


def numero_circulo(c, n, x, y, r=10, color=PLACA):
    c.setFillColor(color)
    c.circle(x, y, r, fill=1, stroke=0)
    c.setFillColor(white)
    c.setFont(NEGRITA, r * 1.15)
    c.drawCentredString(x, y - r * 0.4, str(n))


def punto_raya(c, simbolo, x, y, color=TINTA):
    """Dibuja un punto o una raya centrados en (x, y); devuelve su ancho."""
    c.setFillColor(color)
    if simbolo == ".":
        c.circle(x, y, 3.4, fill=1, stroke=0)
        return 7
    c.roundRect(x - 6, y - 3.2, 12, 6.4, 3.2, fill=1, stroke=0)
    return 12


def led(c, x, y, estado, color=ROJO, r=8):
    """LED dibujado: 'on' = relleno, 'off' = vacío, 'blink' = con destellos."""
    if estado == "on":
        c.setFillColor(color)
        c.setStrokeColor(TINTA)
        c.setLineWidth(1)
        c.circle(x, y, r, fill=1, stroke=1)
        c.setFillColor(white)
        c.circle(x - r * 0.3, y + r * 0.3, r * 0.22, fill=1, stroke=0)
    elif estado == "off":
        c.setFillColor(white)
        c.setStrokeColor(SUAVE)
        c.setLineWidth(1.2)
        c.circle(x, y, r, fill=1, stroke=1)
    else:  # blink
        c.setStrokeColor(color)
        c.setLineWidth(1.6)
        for k in range(8):
            a = k * math.pi / 4
            c.line(x + math.cos(a) * (r + 3), y + math.sin(a) * (r + 3),
                   x + math.cos(a) * (r + 7), y + math.sin(a) * (r + 7))
        c.setFillColor(HexColor("#f6c9c9") if color == ROJO else white)
        c.setStrokeColor(color)
        c.setLineWidth(1.6)
        c.circle(x, y, r, fill=1, stroke=1)
        c.setFillColor(color)
        c.wedge(x - r, y - r, x + r, y + r, 90, 180, stroke=0, fill=1)


def logo(c, x, y, r=15):
    """Marca de BitBomb: bomba con la mecha acabada en un LED."""
    c.setFillColor(TINTA)
    c.setStrokeColor(COBRE)
    c.setLineWidth(2)
    c.circle(x, y, r, fill=1, stroke=1)
    c.setStrokeColor(COBRE)
    c.setLineWidth(2.4)
    p = c.beginPath()
    p.moveTo(x + r * 0.55, y + r * 0.85)
    p.curveTo(x + r * 0.9, y + r * 1.5, x + r * 1.3, y + r * 1.4, x + r * 1.45, y + r * 1.9)
    c.drawPath(p, stroke=1, fill=0)
    c.setFillColor(ROJO)
    c.circle(x + r * 1.5, y + r * 2.0, r * 0.28, fill=1, stroke=0)
    c.setFillColor(HexColor("#7fd0ff"))
    c.setFont(MONO, r * 0.8)
    c.drawCentredString(x, y - r * 0.28, "01")


def cabecera(c, titulo, subtitulo, pagina, total):
    c.setFillColor(PLACA)
    c.rect(0, H - 78, W, 78, fill=1, stroke=0)
    c.setFillColor(COBRE)
    c.rect(0, H - 82, W, 4, fill=1, stroke=0)
    # tres LED en la esquina, como los de la bomba
    for i, col in enumerate((ROJO, VERDE, AZUL)):
        c.setFillColor(col)
        c.circle(W - M - 8 - i * 20, H - 22, 5, fill=1, stroke=0)
    logo(c, M + 18, H - 38, 13)
    c.setFillColor(white)
    c.setFont(TITULO, 30)
    c.drawString(M + 48, H - 48, titulo)
    c.setFillColor(HexColor("#a8c9bd"))
    c.setFont(TEXTO, 11)
    c.drawString(M + 48, H - 66, subtitulo)
    # pie
    c.setFillColor(SUAVE)
    c.setFont(TEXTO, 8.5)
    c.drawString(M, 24, "BitBomb · Manual del Guía")
    c.drawRightString(W - M, 24, f"Página {pagina} de {total}")
    c.setStrokeColor(LINEA)
    c.setLineWidth(.8)
    c.line(M, 36, W - M, 36)


def titulo_seccion(c, texto, x, y, ancho=None):
    c.setFillColor(TINTA)
    c.setFont(TITULO, 17)
    c.drawString(x, y, texto)
    if ancho:
        c.setStrokeColor(COBRE)
        c.setLineWidth(2)
        c.line(x, y - 5, x + ancho, y - 5)
    return y - 22


def paso(c, n, texto, x, y, ancho, tam=11):
    numero_circulo(c, n, x + 10, y + 3.5, 10)
    return parrafo(c, texto, x + 28, y, ancho - 28, tam=tam) - 8


def nota(c, texto, x, y, ancho, color=AMBAR, titulo="Ojo"):
    lineas = envolver(c, texto, TEXTO, 10.5, ancho - 24)
    h = 18 + len(lineas) * 13.5 + 6
    caja(c, x, y - h, ancho, h, relleno=HexColor("#fff6e5") if color == AMBAR else CAJA,
         borde=color, radio=6, grosor=1.4)
    c.setFillColor(color)
    c.setFont(NEGRITA, 10)
    c.drawString(x + 12, y - 15, titulo)
    parrafo(c, texto, x + 12, y - 29, ancho - 24, tam=10.5, inter=13.5)
    return y - h - 18


TOTAL = 6
TIEMPOS = config.TIEMPO_NIVEL
PENAL = int(config.PENALIZACION)


def mmss(seg):
    return f"{seg // 60}:{seg % 60:02d}"


def pasos(c, lista, y, tam=11.5, ancho=ANCHO):
    for i, t in enumerate(lista, 1):
        y = paso(c, i, t, M, y, ancho, tam)
    return y


# --- Pagina 1: resumen ---
def pagina_1(c):
    cabecera(c, "Manual del Guía", "Tú ves la pantalla y este manual. El Operador tiene la bomba.", 1, TOTAL)
    y = H - 112
    y = titulo_seccion(c, "Qué hace cada uno", M, y, ANCHO)
    mitad = (ANCHO - 14) / 2
    alto = 84
    for i, (quien, cuerpo, col) in enumerate((
        ("Operador", ["Tiene la bomba: botones A y B, LEDs y zumbador.", "No ve la pantalla ni este manual."], ROJO),
        ("Guía (tú)", ["Ve la pantalla y este manual.", "Dice al Operador qué pulsar."], AZUL))):
        x = M + i * (mitad + 14)
        caja(c, x, y - alto, mitad, alto)
        c.setFillColor(col)
        c.rect(x, y - 26, mitad, 26, fill=1, stroke=0)
        c.setFillColor(white)
        c.setFont(TITULO, 15)
        c.drawString(x + 12, y - 19, quien)
        yy = y - 44
        for linea in cuerpo:
            yy = parrafo(c, "•  " + linea, x + 12, yy, mitad - 24, tam=11, inter=13) - 3
    y -= alto + 26

    y = titulo_seccion(c, "Cómo se juega", M, y, ANCHO)
    y = pasos(c, ["Elegid nivel en la bomba: A cambia de nivel, B lo empieza.",
                  "Mira en tu pantalla el nombre del módulo y busca su página en este manual.",
                  "Resolvedlo hablando antes de que se acabe el reloj."], y, 12)
    y -= 6

    y = titulo_seccion(c, "Niveles", M, y, ANCHO)
    ancho_fila = 250
    c.setFillColor(PLACA)
    c.rect(M, y - 18, ancho_fila, 20, fill=1, stroke=0)
    c.setFillColor(white)
    c.setFont(NEGRITA, 10.5)
    for etiqueta, dx in (("Nivel", 10), ("Módulos", 80), ("Tiempo", 170)):
        c.drawString(M + dx, y - 12, etiqueta)
    for k in range(1, 5):
        yy = y - 18 - k * 22
        c.setFillColor(CAJA if k % 2 else white)
        c.setStrokeColor(LINEA)
        c.rect(M, yy, ancho_fila, 22, fill=1, stroke=1)
        c.setFillColor(TINTA)
        c.setFont(NEGRITA, 12)
        c.drawString(M + 10, yy + 7, str(k))
        c.setFont(TEXTO, 12)
        c.drawString(M + 80, yy + 7, str(k))
        c.drawString(M + 170, yy + 7, mmss(TIEMPOS[k - 1]))
    xr = M + ancho_fila + 20
    wr = ANCHO - ancho_fila - 20
    caja(c, xr, y - 18 - 4 * 22, wr, 18 + 4 * 22 + 2, relleno=HexColor("#fff6e5"), borde=AMBAR, radio=6, grosor=1.4)
    c.setFillColor(AMBAR)
    c.setFont(NEGRITA, 12)
    c.drawString(xr + 12, y - 16, f"Cada error resta {PENAL} segundos")
    yy = parrafo(c, "Al superar un nivel se desbloquea el siguiente.", xr + 12, y - 36, wr - 24, tam=11, inter=13)
    parrafo(c, "Los módulos salen al azar y no se repiten dentro de un nivel.", xr + 12, yy - 4, wr - 24, tam=11, inter=13)
    y -= 18 + 4 * 22 + 36

    y = titulo_seccion(c, "Los 6 módulos", M, y, ANCHO)
    modulos = [("Morse", 2), ("Binario a decimal", 3), ("Cuál de los dos", 4), ("Memoria", 5), ("Laberinto", 5), ("Símbolos", 6)]
    ancho_m = (ANCHO - 2 * 12) / 3
    for k, (nombre, pag) in enumerate(modulos):
        x = M + (k % 3) * (ancho_m + 12)
        yy = y - (k // 3) * 46
        caja(c, x, yy - 38, ancho_m, 38, relleno=white, borde=PLACA, radio=8, grosor=1.6)
        c.setFillColor(TINTA)
        c.setFont(NEGRITA, 12.5)
        c.drawString(x + 12, yy - 18, nombre)
        c.setFillColor(SUAVE)
        c.setFont(TEXTO, 10)
        c.drawString(x + 12, yy - 31, f"página {pag}")


# --- Pagina 2: Morse ---
def pagina_2(c):
    cabecera(c, "Morse", "Escribe las 3 letras que te describa el Operador.", 2, TOTAL)
    y = H - 112
    y = titulo_seccion(c, "Qué hacer", M, y, ANCHO)
    y = pasos(c, ["Cada letra empieza con el LED B: 1 destello = 1.ª letra, 2 = 2.ª, 3 = 3.ª. Apunta en qué fila va.",
                  "Tras una pausa, el LED A da los símbolos de esa letra: corto = punto (·), largo = raya (–).",
                  "Busca los símbolos en la tabla y escribe las 3 letras en tu pantalla. Pulsa Enter."], y)
    # LED B: posición de la letra
    y -= 4
    ancho_c = (ANCHO - 24) / 3
    for k in range(3):
        x = M + k * (ancho_c + 12)
        caja(c, x, y - 40, ancho_c, 40, relleno=CAJA)
        c.setFillColor(TINTA)
        c.setFont(NEGRITA, 11)
        c.drawString(x + 12, y - 16, f"{k + 1}.ª letra")
        c.setFont(TEXTO, 10)
        c.setFillColor(SUAVE)
        c.drawString(x + 12, y - 31, f"LED B: {k + 1} {'destello' if k == 0 else 'destellos'}")
        for j in range(k + 1):
            c.setFillColor(AZUL)
            c.roundRect(x + ancho_c - 30 - j * 18, y - 24, 12, 12, 3, fill=1, stroke=0)
    y -= 66

    y = titulo_seccion(c, "Tabla Morse", M, y, ANCHO)
    grupos = {}
    for letra, codigo in manual.MORSE.items():
        grupos.setdefault(len(codigo), []).append((letra, codigo))
    for n in sorted(grupos):
        c.setFillColor(SUAVE)
        c.setFont(NEGRITA, 10)
        c.drawString(M, y - 22, f"{n} {'símbolo' if n == 1 else 'símbolos'}")
        x = M + 78
        for letra, codigo in grupos[n]:
            caja(c, x, y - 44, 50, 44, relleno=white, borde=LINEA, radio=6)
            c.setFillColor(PLACA)
            c.setFont(TITULO, 22)
            c.drawCentredString(x + 25, y - 24, letra)
            simbolos_morse(c, codigo, x + 25, y - 36)
            x += 55
        y -= 52

    y = titulo_seccion(c, "Libreta", M, y - 8, ANCHO)
    for i in range(3):
        yy = y - i * 54
        c.setFillColor(TINTA)
        c.setFont(NEGRITA, 11)
        c.drawString(M, yy - 20, f"{i + 1}.ª letra")
        c.setFont(TEXTO, 9)
        c.setFillColor(SUAVE)
        c.drawString(M, yy - 32, f"LED B ×{i + 1}")
        for k in range(3):
            caja(c, M + 82 + k * 44, yy - 40, 38, 38, relleno=white, borde=SUAVE, radio=5, grosor=1.2)
        c.setFont(NEGRITA, 16)
        c.setFillColor(SUAVE)
        c.drawString(M + 82 + 3 * 44 + 10, yy - 28, "→")
        caja(c, M + 82 + 3 * 44 + 42, yy - 40, 38, 38, relleno=white, borde=PLACA, radio=5, grosor=2)
    c.setFillColor(SUAVE)
    c.setFont(TEXTO, 10)
    c.drawString(M + 380, y - 24, "Dibuja puntos y rayas en las casillas")
    c.drawString(M + 380, y - 38, "y la letra en la casilla gruesa.")


def simbolos_morse(c, codigo, cx, y, color=TINTA, hueco=3):
    anchos = [7 if s_ == "." else 12 for s_ in codigo]
    total = sum(anchos) + hueco * (len(codigo) - 1)
    x = cx - total / 2
    for s_, a in zip(codigo, anchos):
        punto_raya(c, s_, x + a / 2, y, color)
        x += a + hueco


# --- Pagina 3: Binario ---
def pagina_3(c):
    cabecera(c, "Binario a decimal", "Anota 6 bits, pásalos a número y dile cuántos clics dar.", 3, TOTAL)
    y = H - 112
    y = titulo_seccion(c, "Qué hacer", M, y, ANCHO)
    y = pasos(c, ["El Operador te dicta 3 bloques de 2 bits: LED A = 1.º bit, LED B = 2.º. Encendido = 1, apagado = 0. Anótalos abajo.",
                  "Suma los pesos de las casillas donde has puesto un 1: es el número.",
                  "Aplica la regla de los clics (abajo) y díselos. Confirma con B."], y)
    y -= 12

    # anotar los bits
    y = titulo_seccion(c, "Anota los bits (escribe 1 o 0)", M, y, ANCHO)
    c.setFillColor(SUAVE)
    c.setFont(NEGRITA, 10)
    xa, xb = M + 120, M + 240
    c.drawCentredString(xa + 40, y - 6, "LED A (1.º bit)")
    c.drawCentredString(xb + 40, y - 6, "LED B (2.º bit)")
    pesos = [(32, 16), (8, 4), (2, 1)]
    for b, (pa, pb) in enumerate(pesos):
        yy = y - 16 - b * 48
        c.setFillColor(TINTA)
        c.setFont(NEGRITA, 12)
        c.drawString(M, yy - 26, f"Bloque {b + 1}")
        for x, peso in ((xa, pa), (xb, pb)):
            caja(c, x, yy - 40, 80, 40, relleno=white, borde=PLACA, radio=6, grosor=2)
            c.setFillColor(SUAVE)
            c.setFont(TEXTO, 9)
            c.drawString(x + 6, yy - 12, f"vale {peso}")
    # resultados a la derecha
    xr = M + 370
    wr = ANCHO - 370
    for k, et in enumerate(("Número", "Clics en A")):
        yy = y - 6 - k * 70
        c.setFillColor(TINTA)
        c.setFont(NEGRITA, 12)
        c.drawString(xr, yy - 10, et)
        caja(c, xr, yy - 56, wr, 38, relleno=white, borde=AZUL if k else PLACA, radio=6, grosor=2.4)
    y -= 16 + 3 * 48 + 22

    # regla de clics
    y = titulo_seccion(c, "Regla de los clics", M, y, ANCHO)
    filas = [("1 dígito", "ese mismo número", PLACA),
             ("2 dígitos y par", "suma los dos dígitos  +  2", AZUL),
             ("2 dígitos e impar", "suma los dos dígitos  +  3", ROJO)]
    for k, (etq, regla, col) in enumerate(filas):
        yy = y - k * 32
        c.setFillColor(col)
        c.roundRect(M, yy - 26, 170, 26, 6, fill=1, stroke=0)
        c.setFillColor(white)
        c.setFont(NEGRITA, 12)
        c.drawString(M + 12, yy - 18, etq)
        c.setFillColor(TINTA)
        c.setFont(NEGRITA, 12.5)
        c.drawString(M + 186, yy - 18, "→  " + regla)
    y -= 3 * 32 + 20


# --- Pagina 4: Cual de los dos ---
def pagina_4(c):
    cabecera(c, "Cuál de los dos", "El Operador describe los LEDs. Tú buscas cuántos clics.", 4, TOTAL)
    y = H - 112
    y = titulo_seccion(c, "Qué hacer (3 fases)", M, y, ANCHO)
    y = pasos(c, ["El Operador te dice cómo están el LED A y el LED B: encendido, apagado o parpadeando.",
                  "Busca esa fila. La columna es el código de 2 dígitos de «Tu columna» en tu pantalla.",
                  "El número donde se cruzan son los clics en A. El Operador confirma con B."], y)
    y -= 6
    c.setFillColor(TINTA)
    c.setFont(NEGRITA, 11)
    c.drawString(M, y - 10, "Los LEDs:")
    xs = M + 70
    for est, txt in (("on", "encendido"), ("off", "apagado"), ("blink", "parpadeando")):
        led(c, xs + 8, y - 6, est, ROJO, 7)
        c.setFillColor(TINTA)
        c.setFont(TEXTO, 11)
        c.drawString(xs + (34 if est == "blink" else 24), y - 10, txt)
        xs += 60 + stringWidth(txt, TEXTO, 11)
    y -= 30

    tw = ANCHO
    c0, c1 = 74, 74
    cw = (tw - c0 - c1) / 4
    alto_h, alto_f = 52, 54
    c.setFillColor(PLACA)
    c.rect(M, y - alto_h, tw, alto_h, fill=1, stroke=0)
    c.setFillColor(white)
    c.setFont(NEGRITA, 12)
    c.drawCentredString(M + c0 / 2, y - 31, "LED A")
    c.drawCentredString(M + c0 + c1 / 2, y - 31, "LED B")
    for k, cod in enumerate(manual.CODIGOS):
        x = M + c0 + c1 + k * cw
        c.setFillColor(COBRE)
        c.roundRect(x + 8, y - 46, cw - 16, 38, 7, fill=1, stroke=0)
        c.setFillColor(white)
        c.setFont(NEGRITA, 9)
        c.drawCentredString(x + cw / 2, y - 20, "COLUMNA")
        c.setFont(MONO, 20)
        c.drawCentredString(x + cw / 2, y - 40, cod)
    y -= alto_h
    for r, ((a, b), vals) in enumerate(manual.TABLA_CUAL.items()):
        yy = y - (r + 1) * alto_f
        c.setFillColor(CAJA if r % 2 == 0 else white)
        c.setStrokeColor(LINEA)
        c.setLineWidth(.8)
        c.rect(M, yy, tw, alto_f, fill=1, stroke=1)
        led(c, M + c0 / 2, yy + alto_f / 2 + 5, a, ROJO, 8)
        led(c, M + c0 + c1 / 2, yy + alto_f / 2 + 5, b, ROJO, 8)
        c.setFillColor(SUAVE)
        c.setFont(TEXTO, 8.5)
        c.drawCentredString(M + c0 / 2, yy + 4, manual.ESTADOS_LED[a])
        c.drawCentredString(M + c0 + c1 / 2, yy + 4, manual.ESTADOS_LED[b])
        for k, v in enumerate(vals):
            c.setFillColor(PLACA)
            c.setFont(TITULO, 30)
            c.drawCentredString(M + c0 + c1 + k * cw + cw / 2, yy + 15, str(v))
    c.setStrokeColor(LINEA)
    for k in range(5):
        xl = M + c0 + c1 + k * cw
        c.line(xl, y, xl, y - 6 * alto_f)
    c.line(M + c0, y, M + c0, y - 6 * alto_f)
    y -= 6 * alto_f + 20
    c.setFillColor(SUAVE)
    c.setFont(TEXTO, 10.5)
    c.drawString(M, y, "Si falla una fase, se repite esa misma fase.")


# --- Pagina 5: Memoria y Laberinto ---
def flecha(c, cx, cy, direccion, r=13, color=PLACA):
    """Flecha en un circulo: 0 arriba, 1 derecha, 2 abajo, 3 izquierda."""
    c.setFillColor(white)
    c.setStrokeColor(color)
    c.setLineWidth(1.8)
    c.circle(cx, cy, r, fill=1, stroke=1)
    ang = [90, 0, -90, 180][direccion] * math.pi / 180
    c.setFillColor(color)
    p = c.beginPath()
    p.moveTo(cx + math.cos(ang) * (r - 4), cy + math.sin(ang) * (r - 4))
    for da in (140, -140):
        a2 = ang + da * math.pi / 180
        p.lineTo(cx + math.cos(a2) * (r - 4), cy + math.sin(a2) * (r - 4))
    p.close()
    c.drawPath(p, stroke=0, fill=1)


def pagina_5(c):
    cabecera(c, "Memoria y Laberinto", "Dos módulos cortos.", 5, TOTAL)
    y = H - 112
    y = titulo_seccion(c, "Memoria", M, y, ANCHO)
    y = pasos(c, ["Ves letras A y B. Díctaselas al Operador en orden (ronda 1: 3 letras).",
                  "Cada ronda se añade una letra y solo ves la nueva: dicta solo esa.",
                  "El Operador repite TODA la secuencia, de memoria. Llega hasta 8 letras.",
                  "Si falla, empieza otra secuencia de 3 letras."], y)
    y -= 14

    y = titulo_seccion(c, "Laberinto", M, y, ANCHO)
    y = pasos(c, ["Ves el laberinto, la bola y la meta. El Operador no ve nada de eso.",
                  "Dile qué pulsar: A avanza una casilla; B gira la flecha en el sentido del reloj.",
                  "Si la bola toca una pared o se sale, es un error y vuelve a la salida."], y)
    y -= 6
    # ciclo de la flecha de B
    c.setFillColor(TINTA)
    c.setFont(NEGRITA, 11)
    c.drawString(M, y - 14, "Cada vez que pulsa B")
    xs = M + 140
    for k, d_ in enumerate((0, 1, 2, 3, 0)):
        flecha(c, xs + k * 62, y - 10, d_, 15, PLACA if k < 4 else SUAVE)
        if k < 4:
            c.setFillColor(SUAVE)
            c.setFont(NEGRITA, 12)
            c.drawString(xs + k * 62 + 22, y - 14, "→")
    c.setFillColor(SUAVE)
    c.setFont(TEXTO, 10)
    c.drawString(M, y - 44, "Empieza mirando a la derecha. B gira: arriba, derecha, abajo, izquierda.")
    y -= 70
    # así se ve en pantalla: un laberinto de verdad (6×6, con muchas paredes)
    import random as _azar
    from minijuegos import Laberinto

    class _Leds:
        def secuencia(self, *a, **k): pass
        def apagar(self): pass
        def patron(self, *a, **k): pass
        def fijo(self, *a): pass
        def estado(self, *a): pass

    _azar.seed(21)
    lab = Laberinto(_Leds())
    lab.iniciar()
    n, cel = lab.N, 27
    caja(c, M, y - 192, ANCHO, 192, relleno=CAJA)
    ox, oy = M + 40, y - 180
    c.setStrokeColor(COBRE)
    c.setLineWidth(3)
    c.setLineCap(1)
    for r_ in range(n + 1):
        for k_ in range(n):
            if lab.h[r_][k_]:
                c.line(ox + k_ * cel, oy + (n - r_) * cel, ox + (k_ + 1) * cel, oy + (n - r_) * cel)
    for r_ in range(n):
        for k_ in range(n + 1):
            if lab.v[r_][k_]:
                c.line(ox + k_ * cel, oy + (n - r_) * cel, ox + k_ * cel, oy + (n - r_ - 1) * cel)
    sr, sc = lab.inicio
    mr, mc = lab.meta
    c.setFillColor(AZUL)
    c.circle(ox + sc * cel + cel / 2, oy + (n - 1 - sr) * cel + cel / 2, 8, fill=1, stroke=0)
    c.setStrokeColor(VERDE)
    c.setLineWidth(2.4)
    c.circle(ox + mc * cel + cel / 2, oy + (n - 1 - mr) * cel + cel / 2, 10, fill=0, stroke=1)
    c.circle(ox + mc * cel + cel / 2, oy + (n - 1 - mr) * cel + cel / 2, 4.5, fill=0, stroke=1)
    xl = ox + n * cel + 50
    for k, txt in enumerate(("Bola (salida)", "Meta", "Pared")):
        yy = oy + (n - 1) * cel - k * 30
        if k == 0:
            c.setFillColor(AZUL)
            c.circle(xl, yy + 4, 8, fill=1, stroke=0)
        elif k == 1:
            c.setStrokeColor(VERDE)
            c.setLineWidth(2.4)
            c.circle(xl, yy + 4, 9, fill=0, stroke=1)
            c.circle(xl, yy + 4, 4, fill=0, stroke=1)
        else:
            c.setStrokeColor(COBRE)
            c.setLineWidth(3)
            c.line(xl - 10, yy + 4, xl + 10, yy + 4)
        c.setFillColor(TINTA)
        c.setFont(TEXTO, 11)
        c.drawString(xl + 22, yy, txt)
    c.setFillColor(SUAVE)
    c.setFont(TEXTO, 10)
    c.drawString(xl, oy + 40, "Así lo verás en la pantalla (6×6).")
    c.drawString(xl, oy + 26, "El laberinto cambia en cada partida.")


# --- Pagina 6: Simbolos ---
def pagina_6(c):
    cabecera(c, "Símbolos", "El Operador ve un símbolo en su pantalla. Tú das los clics.", 6, TOTAL)
    y = H - 112
    y = titulo_seccion(c, "Qué hacer (3 símbolos)", M, y, ANCHO)
    y = pasos(c, ["El Operador te describe el símbolo: qué formas tiene, cuántas y dónde están.",
                  "Busca la figura igual en el catálogo. El número de debajo son los clics en A.",
                  "El Operador pulsa A esos clics y confirma con B."], y, 11.5)
    y -= 6
    columnas, filas = 5, 5
    cw, ch = ANCHO / columnas, 104
    for k in range(len(simbolos.SIMBOLOS)):
        r_, c_ = divmod(k, columnas)
        x = M + c_ * cw
        yy = y - (r_ + 1) * ch
        caja(c, x + 3, yy + 3, cw - 6, ch - 6, relleno=white if (r_ + c_) % 2 else CAJA, borde=LINEA, radio=8)
        c.setStrokeColor(TINTA)
        c.setFillColor(TINTA)
        simbolos.dibujar_pdf(c, k, x + cw / 2 - 31, yy + 36, 62, 1.7)
        c.setFillColor(PLACA)
        c.roundRect(x + cw / 2 - 20, yy + 8, 40, 24, 12, fill=1, stroke=0)
        c.setFillColor(white)
        c.setFont(TITULO, 20)
        c.drawCentredString(x + cw / 2, yy + 14, str(simbolos.SIMBOLOS[k]["clics"]))


def main():
    os.makedirs(os.path.dirname(SALIDA), exist_ok=True)
    c = canvas.Canvas(SALIDA, pagesize=A4)
    c.setTitle("BitBomb · Manual del Guía")
    c.setAuthor("BitBomb")
    for pagina in (pagina_1, pagina_2, pagina_3, pagina_4, pagina_5, pagina_6):
        pagina(c)
        c.showPage()
    c.save()
    print("Generado:", SALIDA)


if __name__ == "__main__":
    main()
