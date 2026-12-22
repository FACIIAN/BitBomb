# BitBomb

Juego cooperativo para dos jugadores montado en una Raspberry Pi 5. Un jugador hace de **Operador** (maneja la "bomba" física: 2 botones, LEDs, zumbador y pantalla OLED) y el otro hace de **Guía** (ve la interfaz web y el manual desde el portátil).

## Instalación y puesta en marcha en la Raspberry Pi 5

```bash
sudo apt install python3-rpi-lgpio python3-pil i2c-tools
python3 -m venv --system-site-packages venv && . venv/bin/activate
pip install flask luma.oled
sudo raspi-config   # Interface Options -> I2C -> activar
sudo i2cdetect -y 1 # comprobar que detecta la OLED en 0x3C
python main.py
```

Al arrancar, la pantalla OLED muestra la IP y puerto del servidor web (`http://IP_DE_LA_PI:5000`) para que el Guía se conecte desde el navegador. Para cerrar limpiamente: `Ctrl+C`.

## Modo simulado (sin Raspberry Pi)

Se puede probar todo el flujo del juego en un portátil simulando GPIO e I2C por consola:

```bash
pip install flask
BITBOMB_SIM=1 python main.py
# En Windows PowerShell:
# $env:BITBOMB_SIM=1; python main.py
```

Controles por teclado en modo simulado: `a` / `b` + Enter para pulsar botón, `ab` para mantener A+B (abortar) y `q` para salir.

## Reglas y funcionamiento

- **Menú inicial** (LED azul, suena *Hava Nagila*): con **A** se cambia de nivel y con **B** se inicia la partida (también se puede elegir desde la web). Los niveles se desbloquean de uno en uno al superarlos y el progreso se guarda en SQLite (`bitbomb.db`). En el menú web hay un botón para desbloquear todos los niveles de golpe (útil para pruebas/demo) y otro para reiniciar el progreso.
- **Niveles**: el nivel *N* genera *N* módulos aleatorios sin repetir entre los 6 disponibles. Tiempos por nivel: 1:30, 2:00, 3:00 y 4:30. En los últimos 10 segundos el tic-tac del zumbador se acelera al doble y la OLED invierte colores.
- **Errores**: cada fallo resta 5 segundos (`PENALIZACION` en `config.py`), suma al contador de errores para el ranking y reinicia el intento actual.
- **Fin de partida**: mantener A+B durante 3 segundos aborta la partida. El LED verde indica nivel superado y el rojo explosión. Al completar el nivel 4 suena la *Oda a la alegría* mientras alternan los LEDs.

### Módulos disponibles

| Módulo | Mecánica |
|---|---|
| Morse | El LED B indica la posición de la letra (1, 2 o 3 parpadeos) y el LED A emite sus puntos y rayas |
| Binario a decimal | El Operador dicta 3 pares de bits con los LEDs; el Guía pasa los 6 bits a decimal y calcula los clics |
| Cuál de los dos | El Operador describe el estado de los LEDs (fijo, apagado o parpadeando) y el Guía cruza con su código en la tabla |
| Memoria | Secuencia de A y B que crece de 3 a 8 pasos; el Operador la repite de memoria |
| Laberinto | El Guía ve el mapa 6x6; el Operador avanza con A y gira 90 grados en sentido horario con B |
| Símbolos | La OLED muestra un símbolo compuesto; el Operador lo describe y el Guía busca los clics en el catálogo |

## Manual del Guía (PDF)

En `static/BitBomb_Manual_del_Guia.pdf` está el manual listo para imprimir (6 páginas A4) y también accesible en `/manual.pdf`. Se genera a partir de `manual.py` y `simbolos.py` ejecutando:

```bash
pip install reportlab
python tools/generar_manual_pdf.py
```

## Estructura del proyecto

| Archivo | Función |
|---|---|
| `main.py` | Punto de entrada: lanza los procesos (`web`, `logger`) y arranca el motor |
| `motor.py` | Máquina de estados, control de tiempo/errores y coordinación entre hilos |
| `hardware.py` | Abstracción de botones, LEDs, zumbador y pantalla OLED (con modo simulado) |
| `minijuegos.py` | Lógica de los 6 módulos |
| `simbolos.py` | Definición de los 25 símbolos y su renderizado para OLED (PIL), web (SVG) y PDF |
| `manual.py` | Tablas y textos del manual compartidos entre la web y el PDF |
| `melodia.py` | Definición de notas para *Hava Nagila*, *Oda a la alegría* y sonido de acierto |
| `web.py`, `templates/guia.html` | Proceso servidor web en Flask con SSE para actualización en tiempo real |
| `logger_proc.py`, `progreso.py` | Proceso logger que escribe en SQLite y módulo de lectura de progreso |
| `config.py` | Pines BCM, tiempos, reglas y variables de entorno |
| `tools/prueba_flujo.py` | Test automático de extremo a extremo en modo simulado |
| `tools/generar_manual_pdf.py` | Script generador del manual en PDF |
| `hava_nagila.py`, `test_menu.py` | Scripts auxiliares para probar zumbador, OLED y botones por separado |

## Arquitectura de procesos e hilos

- **3 procesos** (`multiprocessing` con `spawn`): proceso principal (`Motor` + hardware), proceso `web` (Flask) y proceso `logger` (SQLite). Se comunican mediante 3 colas `multiprocessing.Queue` (`q_estado`, `q_cmd`, `q_log`).
- **Hilos en el proceso principal**: `motor` (bucle de eventos), `timer` (cuenta atrás con plazos de `time.monotonic()`), `guia` (lee `q_cmd`), `boton-A`, `boton-B` (detección de flancos y gesto A+B), `leds`, `zumbador` y `pantalla` (I2C lento aislado en su propio hilo).
- **Sincronización**: `threading.Lock` para proteger `tiempo` y `errores` (y el estado del gesto A+B), `threading.Event` para parada/pausa del reloj, `threading.Condition` para interrupción inmediata de patrones LED y difusión SSE en `web.py`, y `queue.Queue` para paso de mensajes sin bloqueo entre hilos.

## Variables de entorno útiles

- `BITBOMB_DESBLOQUEAR=1`: abre todos los niveles en el menú (práctico para la demo).
- `BITBOMB_MUSICA=0`: desactiva la música del menú.
- `BITBOMB_TIEMPOS="30,40,50,60"`: ajusta los segundos de cada nivel.
- `BITBOMB_PENALIZACION=0`: desactiva la penalización de tiempo al fallar.
- `BITBOMB_MODULOS="laberinto,simbolos"`: restringe los módulos que pueden salir.
