"""Prueba del menú en la Raspberry: OLED + botones + LEDs.
A = cambiar nivel, B = 'empezar' (solo anima, no lanza el juego).
Ctrl+C para salir. En portátil: BITBOMB_SIM=1 python test_menu.py"""
import queue
import threading

import hardware as hw


def main():
    hw.iniciar_gpio()
    parar = threading.Event()
    q = queue.Queue()
    botones = hw.Botones(q.put, parar)
    colores = hw.Colores()
    leds = hw.Leds(parar)
    pantalla = hw.Pantalla(parar)
    nivel = 1

    def mostrar_menu():
        colores.poner("azul")
        leds.patron("espera")
        pantalla.menu(nivel, False, 4)

    mostrar_menu()
    print("Menú activo. A = cambiar nivel, B = empezar, Ctrl+C = salir")
    try:
        while True:
            try:
                ev = q.get(timeout=0.5)
            except queue.Empty:
                continue
            if ev == ("btn", "A"):
                nivel = nivel % 4 + 1
                pantalla.menu(nivel, False, 4)
                print("Nivel", nivel)
            elif ev == ("btn", "B"):
                print("Empezar nivel", nivel)
                colores.poner(None)
                leds.patron("inicio", bloquear=True)
                colores.poner("verde")
                pantalla.mensaje(f"NIVEL {nivel}", "¡A jugar!")
                parar.wait(2)
                while not q.empty():
                    q.get_nowait()
                mostrar_menu()
    except KeyboardInterrupt:
        pass
    finally:
        parar.set()
        leds.cerrar()
        colores.poner(None)
        pantalla.limpiar()
        pantalla.cerrar()
        hw.limpiar_gpio()


if __name__ == "__main__":
    main()
