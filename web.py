"""Proceso web (Flask): interfaz del Guia con menu, manual y ranking.

Corre en su propio proceso para no bloquear la bomba si falla la red.
Recibe estados por q_estado y los manda al navegador con Server-Sent Events (SSE);
las acciones del Guia vuelven al motor por q_cmd."""
import json
import logging
import os
import signal
import sqlite3
import threading

from flask import Flask, Response, jsonify, render_template_string, request, send_from_directory

import config
import manual
import simbolos

AQUI = os.path.dirname(os.path.abspath(__file__))
PAGINA = open(os.path.join(AQUI, "templates", "guia.html"), encoding="utf-8").read()

ESTILO = """
:root{--mask:#0b3a33;--ink:#eef2e3;--mut:#9fbdb1;--cu:#e0a93e;--r:#ff4d4d;--g:#4dffa0;--b:#4cc2ff}
*{box-sizing:border-box}
body{margin:0;background:var(--mask);color:var(--ink);font-family:Bahnschrift,"DIN Alternate","Roboto Condensed","Arial Narrow",system-ui,sans-serif}
main{max-width:880px;margin:0 auto;padding:1.5rem 1.2rem 3rem}
a{color:var(--cu)}h1{font-size:2.2rem;margin:.2rem 0 1rem;letter-spacing:.02em}
table{border-collapse:collapse;width:100%}
td,th{padding:.55rem .6rem;border-bottom:1px solid rgba(238,242,227,.2);text-align:center}
th{color:var(--mut);font-weight:600}
.ok{color:var(--g)}.mal{color:var(--r)}.mut{color:var(--mut)}
nav a{margin-right:1rem}
"""

RANKING = """<!doctype html><html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>BitBomb · Ranking</title>
<style>{{ estilo|safe }}</style></head><body><main>
<nav><a href="/">← Volver al menú</a></nav>
<h1>Ranking</h1>
<p class="mut">Mejores intentos: primero los superados, con menos errores y en menos tiempo.</p>
<p>{% for n in range(1, niveles + 1) %}<a href="/ranking?nivel={{n}}"
  {% if n == nivel %}style="font-weight:700;text-decoration:none;color:var(--ink)"{% endif %}>Nivel {{n}}</a> &nbsp;{% endfor %}
  <a href="/ranking?nivel=0" {% if nivel == 0 %}style="font-weight:700;text-decoration:none;color:var(--ink)"{% endif %}>Todos</a></p>
<table><tr><th>#</th><th>Fecha</th><th>Nivel</th><th>Resultado</th><th>Errores</th><th>Tiempo</th></tr>
{% for p in filas %}<tr><td>{{loop.index}}</td><td>{{p[0]}}</td><td>{{p[1]}}</td>
<td class="{{ 'ok' if p[2] == 'superado' else 'mal' if p[2] == 'explotada' else 'mut' }}">{{p[2]}}</td>
<td>{{p[3]}}</td><td>{{p[4]//60}}:{{'%02d' % (p[4]%60)}}</td></tr>
{% else %}<tr><td colspan="6" class="mut">Todavía no hay partidas.</td></tr>{% endfor %}
</table></main></body></html>"""

MANUAL = """<!doctype html><html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>BitBomb · Manual del Guía</title>
<style>
body{font-family:Bahnschrift,"DIN Alternate","Arial Narrow",system-ui,sans-serif;max-width:860px;margin:2rem auto;padding:0 1rem;color:#14231f;background:#fff}
h1{margin-bottom:0}h2{margin-top:2rem;border-bottom:3px solid #14231f;padding-bottom:.2rem}
table{border-collapse:collapse;margin:.5rem 0}td,th{border:1px solid #888;padding:.3rem .7rem;text-align:center}
code{font-size:1.1em}.nav{font-size:.95rem}
@media print{.nav{display:none}h2{break-after:avoid}section{break-inside:avoid}}
</style></head><body>
<p class="nav"><a href="/">← Menú</a> · <a href="/manual.pdf">Manual en PDF para imprimir</a></p>
<h1>BitBomb · Manual del Guía</h1>
<p>Busca la sección con el nombre del minijuego que ves en pantalla. Hablad claro y rápido.</p>
<section><h2>Morse</h2><ul>{% for r in rm %}<li>{{r}}</li>{% endfor %}</ul>
<table><tr>{% for l,s in morse.items() %}<td><b>{{l}}</b><br><code>{{s}}</code></td>{% if loop.index % 4 == 0 %}</tr><tr>{% endif %}{% endfor %}</tr></table></section>
<section><h2>Binario a decimal</h2><ul>{% for r in rb %}<li>{{r}}</li>{% endfor %}</ul></section>
<section><h2>Cuál de los dos</h2><ul>{% for r in rc %}<li>{{r}}</li>{% endfor %}</ul>
<table><tr><th>LED A</th><th>LED B</th>{% for c in codigos %}<th>{{c}}</th>{% endfor %}</tr>
{% for (a,b),v in tabla.items() %}<tr><td>{{est[a]}}</td><td>{{est[b]}}</td>{% for x in v %}<td>{{x}}</td>{% endfor %}</tr>{% endfor %}</table></section>
<section><h2>Memoria</h2><ul>{% for r in rme %}<li>{{r}}</li>{% endfor %}</ul></section>
<section><h2>Laberinto</h2><ul>{% for r in rl %}<li>{{r}}</li>{% endfor %}</ul></section>
<section><h2>Símbolos</h2><ul>{% for r in rs %}<li>{{r}}</li>{% endfor %}</ul>{{ tabla_simbolos|safe }}</section>
</body></html>"""


def galeria_simbolos():
    """Catálogo: la figura completa y, debajo, sus clics."""
    celdas = "".join(
        '<figure style="margin:0;text-align:center;border:1px solid #b9c9c0;border-radius:8px;padding:.4rem .2rem">'
        + simbolos.svg(k, 64, 2.4)
        + f'<figcaption style="font-size:1.8rem;font-weight:700;color:#0b3a33">{s["clics"]}</figcaption></figure>'
        for k, s in enumerate(simbolos.SIMBOLOS))
    return f'<div style="display:grid;grid-template-columns:repeat(5,1fr);gap:.6rem;max-width:560px">{celdas}</div>'


def correr_web(q_estado, q_cmd):
    signal.signal(signal.SIGINT, signal.SIG_IGN)
    logging.getLogger("werkzeug").setLevel(logging.ERROR)
    app = Flask(__name__)
    estado = {"fase": "menu", "nivel_sel": 1, "nivel": 1, "superado": 0, "desbloqueado": 1,
              "niveles": config.NIVEL_MAX, "tiempos": config.TIEMPO_NIVEL, "penalizacion": config.PENALIZACION,
              "completo": False, "todos": False, "puzzle": 0, "tiempo": 0,
              "errores": 0, "total_mj": 0, "idx": 0, "nombre": "", "mj": {},
              "flash": {"tipo": "", "n": 0}, "musica": config.MUSICA_MENU}
    cond = threading.Condition()
    version = [0]

    def lector():
        while True:
            s = q_estado.get()
            with cond:
                estado.clear()
                estado.update(s)
                version[0] += 1
                cond.notify_all()

    threading.Thread(target=lector, daemon=True).start()

    def enviar(cmd):
        try:
            q_cmd.put_nowait(cmd)
        except Exception:
            pass
        return jsonify(ok=True)

    def cuerpo():
        return request.get_json(force=True, silent=True) or {}

    @app.get("/")
    def inicio():
        return PAGINA

    @app.get("/api/eventos")
    def eventos():
        def gen():
            v = -1
            while True:
                with cond:
                    cond.wait_for(lambda: version[0] != v, timeout=15)
                    snap, v = dict(estado), version[0]
                yield f"data: {json.dumps(snap)}\n\n"
        return Response(gen(), mimetype="text/event-stream",
                        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})

    @app.post("/api/start")
    def start():
        return enviar(("start", int(cuerpo().get("nivel", 1))))

    @app.post("/api/abort")
    def abort():
        return enviar(("abort",))

    @app.post("/api/texto")
    def texto():
        return enviar(("texto", str(cuerpo().get("texto", ""))[:10]))

    @app.post("/api/reset")
    def reset():
        return enviar(("reset",))

    @app.post("/api/desbloquear")
    def desbloquear():
        return enviar(("desbloquear", bool(cuerpo().get("on", True))))

    @app.post("/api/musica")
    def musica():
        return enviar(("musica", bool(cuerpo().get("on", True))))

    @app.get("/manual")
    def ver_manual():
        return render_template_string(
            MANUAL, morse=manual.MORSE, rm=manual.REGLAS_MORSE, rb=manual.REGLAS_BINARIO,
            rc=manual.REGLAS_CUAL, rme=manual.REGLAS_MEMORIA, tabla=manual.TABLA_CUAL,
            codigos=manual.CODIGOS, est=manual.ESTADOS_LED, rl=manual.REGLAS_LABERINTO,
            rs=manual.REGLAS_SIMBOLOS, tabla_simbolos=galeria_simbolos())

    @app.get("/manual.pdf")
    def manual_pdf():
        carpeta = os.path.join(AQUI, "static")
        nombre = "BitBomb_Manual_del_Guia.pdf"
        if not os.path.exists(os.path.join(carpeta, nombre)):
            return "El PDF todavía no está generado (python tools/generar_manual_pdf.py).", 404
        return send_from_directory(carpeta, nombre)

    @app.get("/ranking")
    def ranking():
        try:
            nivel = int(request.args.get("nivel", 0))
        except ValueError:
            nivel = 0
        filas = []
        try:
            con = sqlite3.connect(f"file:{config.DB}?mode=ro", uri=True)
            filtro = "WHERE nivel = ?" if nivel else ""
            filas = con.execute(
                "SELECT fecha, nivel, resultado, errores, duracion FROM intentos "
                f"{filtro} ORDER BY (resultado='superado') DESC, errores ASC, duracion ASC LIMIT 20",
                (nivel,) if nivel else ()).fetchall()
            con.close()
        except sqlite3.Error:
            pass
        return render_template_string(RANKING, estilo=ESTILO, filas=filas, nivel=nivel,
                                      niveles=config.NIVEL_MAX)

    app.run(host="0.0.0.0", port=config.PUERTO_WEB, threaded=True, debug=False)
