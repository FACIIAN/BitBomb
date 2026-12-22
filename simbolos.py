"""Simbolos del modulo "Simbolos": el Operador ve uno en la OLED, lo describe al
Guia y este busca en el manual cuantos clics hay que dar.

Cada símbolo es una lista de formas dibujadas sobre un cuadrado de 1x1. Los mismos datos se
dibujan en la OLED (PIL), en el manual web (SVG) y en el PDF (reportlab), así que siempre
coinciden. Formas:
    ("poli", [(x, y), ...], relleno)      polígono cerrado
    ("rect", x1, y1, x2, y2, relleno)     rectángulo
    ("circ", cx, cy, radio, relleno)      círculo
    ("lin", x1, y1, x2, y2)               línea
    ("x", cx, cy, tamaño)                 aspa (dos líneas cruzadas)
"""
import math


def _regular(n, cx, cy, r, giro=-math.pi / 2):
    return [(round(cx + r * math.cos(giro + k * 2 * math.pi / n), 4),
             round(cy + r * math.sin(giro + k * 2 * math.pi / n), 4)) for k in range(n)]


def _estrella(cx, cy, grande, pequeno):
    pts = []
    for k in range(10):
        ang = -math.pi / 2 + k * math.pi / 5
        radio = grande if k % 2 == 0 else pequeno
        pts.append((round(cx + radio * math.cos(ang), 4), round(cy + radio * math.sin(ang), 4)))
    return pts


def _tri(cx, cy, r, abajo=False):
    """Triángulo equilátero de radio r (apuntando arriba o abajo)."""
    return _regular(3, cx, cy, r, math.pi / 2 if abajo else -math.pi / 2)


def poli(pts, relleno=False):
    return ("poli", pts, relleno)


def circ(cx, cy, r, relleno=False):
    return ("circ", cx, cy, r, relleno)


def punto(cx, cy, r=.05):
    return ("circ", cx, cy, r, True)


def rect(x1, y1, x2, y2, relleno=False):
    return ("rect", x1, y1, x2, y2, relleno)


def lin(x1, y1, x2, y2):
    return ("lin", x1, y1, x2, y2)


def aspa(cx, cy, t):
    return ("x", cx, cy, t)


def cruz(cx, cy, t):
    return [lin(cx - t, cy, cx + t, cy), lin(cx, cy - t, cx, cy + t)]


# 25 símbolos: cada uno mezcla varias formas (a propósito, para que cueste describirlos).
# (nombre, clics, formas)
_DEFINICION = [
    ("Triángulo con un círculo dentro y dos X arriba", 5, [
        poli(_tri(.5, .6, .4)), circ(.5, .64, .12), aspa(.1, .1, .06), aspa(.9, .1, .06)]),
    ("Cuadrado con un triángulo grande y un punto dentro", 6, [
        rect(.08, .08, .92, .92), poli(_tri(.5, .56, .32)), punto(.5, .62, .06)]),
    ("Círculo con un cuadrado dentro y tres puntos debajo", 3, [
        circ(.5, .38, .34), rect(.36, .24, .64, .52), punto(.3, .9), punto(.5, .9), punto(.7, .9)]),
    ("Estrella con un círculo dentro y una raya debajo", 7, [
        poli(_estrella(.5, .46, .44, .18)), circ(.5, .5, .09, True), lin(.22, .96, .78, .96)]),
    ("Pentágono con un triángulo invertido dentro y dos puntos", 2, [
        poli(_regular(5, .5, .54, .44)), poli(_tri(.5, .5, .2, True)), punto(.12, .5, .04), punto(.88, .5, .04)]),
    ("Rombo con una X dentro y un círculo en cada vértice", 4, [
        poli([(.5, .14), (.86, .5), (.5, .86), (.14, .5)]), aspa(.5, .5, .1),
        circ(.5, .07, .06), circ(.93, .5, .06), circ(.5, .93, .06), circ(.07, .5, .06)]),
    ("Dos cuadrados, uno dentro del otro, con una cruz", 8, [
        rect(.06, .06, .94, .94), rect(.26, .26, .74, .74)] + cruz(.5, .5, .15)),
    ("Anillo (dos círculos) con un triángulo dentro", 1, [
        circ(.5, .5, .44), circ(.5, .5, .32), poli(_tri(.5, .54, .17), True)]),
    ("Triángulo con tres círculos pequeños dentro", 9, [
        poli(_tri(.5, .6, .42)), circ(.5, .52, .07), circ(.36, .74, .07), circ(.64, .74, .07)]),
    ("Hexágono con una estrella pequeña dentro", 3, [
        poli(_regular(6, .5, .5, .45, 0)), poli(_estrella(.5, .52, .24, .1), True)]),
    ("Reloj de arena con un círculo en el centro", 6, [
        poli([(.16, .06), (.84, .06), (.5, .5)]), poli([(.16, .94), (.84, .94), (.5, .5)]),
        circ(.5, .5, .1, True)]),
    ("Estrella de seis puntas con un punto", 2, [
        poli(_tri(.5, .52, .46)), poli(_tri(.5, .48, .46, True)), punto(.5, .5, .06)]),
    ("Cuadrado con las dos diagonales y un círculo en el centro", 7, [
        rect(.08, .08, .92, .92), lin(.08, .08, .92, .92), lin(.08, .92, .92, .08), circ(.5, .5, .14, True)]),
    ("Círculo con dos rayas horizontales", 5, [
        circ(.5, .5, .44), lin(.14, .38, .86, .38), lin(.14, .62, .86, .62)]),
    ("Triángulo con una raya a media altura y un punto debajo", 4, [
        poli(_tri(.5, .58, .44)), lin(.3, .52, .7, .52), punto(.5, .72, .06)]),
    ("Pentágono con un punto en cada vértice", 8, [
        poli(_regular(5, .5, .54, .36))] + [punto(x, y, .06) for x, y in _regular(5, .5, .54, .43)]),
    ("Octágono con un círculo dentro y una raya vertical", 1, [
        poli(_regular(8, .5, .5, .46, math.pi / 8)), circ(.5, .5, .2), lin(.5, .06, .5, .94)]),
    ("Círculo con un triángulo encima", 9, [
        circ(.5, .64, .32), poli(_tri(.5, .16, .13), True)]),
    ("Dos círculos, uno sobre otro, cada uno con un punto", 2, [
        circ(.5, .26, .2), punto(.5, .26, .07), circ(.5, .74, .2), punto(.5, .74, .07)]),
    ("Cuadrado con un círculo en cada esquina por dentro", 6, [
        rect(.06, .06, .94, .94), circ(.24, .24, .09), circ(.76, .24, .09), circ(.24, .76, .09), circ(.76, .76, .09)]),
    ("Estrella con tres rayas debajo", 3, [
        poli(_estrella(.5, .36, .34, .14)), lin(.28, .8, .72, .8), lin(.28, .88, .72, .88), lin(.28, .96, .72, .96)]),
    ("Rombo con un cuadrado dentro y dos puntos", 7, [
        poli([(.5, .04), (.96, .5), (.5, .96), (.04, .5)]), rect(.38, .38, .62, .62, True), punto(.5, .17, .05), punto(.5, .83, .05)]),
    ("Dos triángulos juntos con una raya debajo", 4, [
        poli(_tri(.27, .38, .27)), poli(_tri(.73, .38, .27)), lin(.06, .86, .94, .86)]),
    ("Círculo con una X dentro y un punto encima", 8, [
        circ(.5, .6, .34), aspa(.5, .6, .16), punto(.5, .08, .06)]),
    ("Pentágono con un círculo dentro y una raya que lo cruza", 5, [
        poli(_regular(5, .5, .54, .44)), circ(.5, .56, .16), lin(.12, .12, .88, .92)]),
]

SIMBOLOS = [{"nombre": n, "clics": c, "formas": f} for n, c, f in _DEFINICION]
CLICS = [s["clics"] for s in SIMBOLOS]


def _puntos(forma, ox, oy, lado):
    """Convierte las coordenadas 0..1 de una forma a píxeles."""
    return [(ox + x * lado, oy + y * lado) for x, y in forma]


# --- OLED (PIL) ---
def dibujar_pil(d, indice, ox, oy, lado, color="white", grosor=2):
    """Dibuja el símbolo en un ImageDraw de PIL (la pantalla OLED)."""
    for f in SIMBOLOS[indice]["formas"]:
        tipo = f[0]
        if tipo == "poli":
            pts = _puntos(f[1], ox, oy, lado)
            if f[2]:
                d.polygon(pts, fill=color)
            d.line(pts + [pts[0]], fill=color, width=grosor, joint="curve")
        elif tipo == "rect":
            caja = (ox + f[1] * lado, oy + f[2] * lado, ox + f[3] * lado, oy + f[4] * lado)
            d.rectangle(caja, outline=color, width=grosor, fill=color if f[5] else None)
        elif tipo == "circ":
            cx, cy, r = ox + f[1] * lado, oy + f[2] * lado, f[3] * lado
            d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=color, width=grosor,
                      fill=color if f[4] else None)
        elif tipo == "lin":
            d.line((ox + f[1] * lado, oy + f[2] * lado, ox + f[3] * lado, oy + f[4] * lado),
                   fill=color, width=grosor)
        elif tipo == "x":
            cx, cy, t = ox + f[1] * lado, oy + f[2] * lado, f[3] * lado
            d.line((cx - t, cy - t, cx + t, cy + t), fill=color, width=grosor)
            d.line((cx - t, cy + t, cx + t, cy - t), fill=color, width=grosor)


# --- Web (SVG) ---
def svg(indice, lado=64, grosor=2.4):
    """Devuelve el símbolo como SVG (hereda el color del texto: currentColor)."""
    return svg_formas(SIMBOLOS[indice]["formas"], lado, grosor, SIMBOLOS[indice]["nombre"])


def svg_formas(formas, lado=64, grosor=2.4, etiqueta=""):
    partes = []
    s = lado
    for f in formas:
        tipo = f[0]
        if tipo == "poli":
            pts = " ".join(f"{x * s:.1f},{y * s:.1f}" for x, y in f[1])
            partes.append(f'<polygon points="{pts}" fill="{"currentColor" if f[2] else "none"}"/>')
        elif tipo == "rect":
            partes.append(f'<rect x="{f[1] * s:.1f}" y="{f[2] * s:.1f}" width="{(f[3] - f[1]) * s:.1f}" '
                          f'height="{(f[4] - f[2]) * s:.1f}" fill="{"currentColor" if f[5] else "none"}"/>')
        elif tipo == "circ":
            partes.append(f'<circle cx="{f[1] * s:.1f}" cy="{f[2] * s:.1f}" r="{f[3] * s:.1f}" '
                          f'fill="{"currentColor" if f[4] else "none"}"/>')
        elif tipo == "lin":
            partes.append(f'<line x1="{f[1] * s:.1f}" y1="{f[2] * s:.1f}" x2="{f[3] * s:.1f}" y2="{f[4] * s:.1f}"/>')
        elif tipo == "x":
            cx, cy, t = f[1] * s, f[2] * s, f[3] * s
            partes.append(f'<path d="M{cx - t:.1f} {cy - t:.1f}L{cx + t:.1f} {cy + t:.1f}M{cx - t:.1f} {cy + t:.1f}L{cx + t:.1f} {cy - t:.1f}"/>')
    return (f'<svg viewBox="0 0 {lado} {lado}" width="{lado}" height="{lado}" fill="none" stroke="currentColor" '
            f'stroke-width="{grosor}" stroke-linejoin="round" stroke-linecap="round" role="img" '
            f'aria-label="{etiqueta}">{"".join(partes)}</svg>')


# --- PDF (reportlab) ---
def dibujar_pdf(c, indice, ox, oy, lado, grosor=1.7):
    """Dibuja el símbolo en un canvas de reportlab. (ox, oy) = esquina inferior izquierda."""
    dibujar_pdf_formas(c, SIMBOLOS[indice]["formas"], ox, oy, lado, grosor)


def dibujar_pdf_formas(c, formas, ox, oy, lado, grosor=1.7):
    c.setLineWidth(grosor)
    c.setLineJoin(1)
    c.setLineCap(1)

    def X(x):
        return ox + x * lado

    def Y(y):
        return oy + (1 - y) * lado

    for f in formas:
        tipo = f[0]
        if tipo == "poli":
            p = c.beginPath()
            p.moveTo(X(f[1][0][0]), Y(f[1][0][1]))
            for x, y in f[1][1:]:
                p.lineTo(X(x), Y(y))
            p.close()
            c.drawPath(p, stroke=1, fill=1 if f[2] else 0)
        elif tipo == "rect":
            c.rect(X(f[1]), Y(f[4]), (f[3] - f[1]) * lado, (f[4] - f[2]) * lado, stroke=1, fill=1 if f[5] else 0)
        elif tipo == "circ":
            c.circle(X(f[1]), Y(f[2]), f[3] * lado, stroke=1, fill=1 if f[4] else 0)
        elif tipo == "lin":
            c.line(X(f[1]), Y(f[2]), X(f[3]), Y(f[4]))
        elif tipo == "x":
            t = f[3] * lado
            c.line(X(f[1]) - t, Y(f[2]) + t, X(f[1]) + t, Y(f[2]) - t)
            c.line(X(f[1]) - t, Y(f[2]) - t, X(f[1]) + t, Y(f[2]) + t)
