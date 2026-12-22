"""Configuracion de BitBomb (pines, tiempos y reglas).

Se puede sobrescribir con variables de entorno para probar rapido sin tocar codigo
(por ejemplo: BITBOMB_TIEMPOS="20,20,30,30")."""
import os


def _num(nombre, defecto):
    return type(defecto)(float(os.environ.get(nombre, defecto)))


def _si(nombre, defecto="0"):
    return os.environ.get(nombre, defecto) == "1"


# BITBOMB_SIM=1 -> sin GPIO: botones por teclado, LEDs/OLED/zumbador por consola
SIMULADO = _si("BITBOMB_SIM")
DEBUG = _si("BITBOMB_DEBUG")        # expone las soluciones (SOLO para pruebas automáticas)
VERBOSO = _si("BITBOMB_VERBOSO")    # en simulación, escribe también cada tic del reloj

# Pines BCM (cableado real del grupo)
PIN_BTN_A = 17      # pin físico 11
PIN_BTN_B = 27      # pin físico 13
PIN_LED_A = 22      # pin físico 15 (Grove)
PIN_LED_B = 23      # pin físico 16 (Grove)
PIN_LED_ROJO = 6    # pin físico 31
PIN_LED_VERDE = 13  # pin físico 33
PIN_LED_AZUL = 5    # pin físico 29
PIN_ZUMBADOR = 18   # pin físico 12

OLED_DIRECCION = 0x3C   # comprobar con: sudo i2cdetect -y 1
OLED_ANCHO = 128
OLED_ALTO = 64

# Reglas del juego
NIVEL_MAX = 4
# Segundos de cada nivel (nivel 1, 2, 3, 4). Para pruebas: BITBOMB_TIEMPOS="20,20,30,30"
TIEMPO_NIVEL = [int(x) for x in os.environ.get("BITBOMB_TIEMPOS", "90,120,180,270").split(",")]
PENALIZACION = _num("BITBOMB_PENALIZACION", 5)          # segundos que resta cada error
PAUSA_ENTRE_MINIJUEGOS = _num("BITBOMB_PAUSA", 2)
MEMORIA_INICIAL = 3
MEMORIA_MAXIMA = 8
SEG_ABORTAR = _num("BITBOMB_SEG_ABORTAR", 3)            # mantener A+B este tiempo para abortar
SEG_PANTALLA_FINAL = _num("BITBOMB_SEG_FINAL", 5)       # cuánto se ve el resultado antes del menú
SEG_FINAL_COMPLETO = _num("BITBOMB_SEG_COMPLETO", 16)   # al completar los 4 niveles (suena la melodía, ~14 s)
SEG_SPLASH = _num("BITBOMB_SEG_SPLASH", 3)              # pantalla de arranque con la IP

# Módulos que pueden salir (por defecto todos). Para pruebas: BITBOMB_MODULOS="laberinto,simbolos"
MODULOS = [x for x in os.environ.get("BITBOMB_MODULOS", "").split(",") if x]

# Progreso: los niveles se desbloquean de uno en uno
DESBLOQUEAR_TODO = _si("BITBOMB_DESBLOQUEAR")           # abre todos los niveles para demo/pruebas

# Música del menú (Hava Nagila por el zumbador)
MUSICA_MENU = _si("BITBOMB_MUSICA", "1")

# Web y base de datos
PUERTO_WEB = _num("BITBOMB_PUERTO", 5000)
DB = os.environ.get("BITBOMB_DB", os.path.join(os.path.dirname(os.path.abspath(__file__)), "bitbomb.db"))
