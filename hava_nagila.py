"""Script de prueba para tocar Hava Nagila en el zumbador.

En la Raspberry Pi usa GPIO 18 (pin fisico 12) y en el portatil genera un .wav para probar."""
import os
import sys
import time

import melodia

PIN_ZUMBADOR = 18   # BCM


def tocar_pi():
    import RPi.GPIO as GPIO
    GPIO.setmode(GPIO.BCM)
    GPIO.setwarnings(False)
    GPIO.setup(PIN_ZUMBADOR, GPIO.OUT)
    pwm = GPIO.PWM(PIN_ZUMBADOR, 440)
    pwm.start(0)
    try:
        for freq, dur in melodia.MELODIA[:-1]:      # sin el silencio final
            if freq is None:
                pwm.ChangeDutyCycle(0)
                time.sleep(dur)
                continue
            pwm.ChangeFrequency(freq)
            pwm.ChangeDutyCycle(50)
            time.sleep(dur * 0.88)
            pwm.ChangeDutyCycle(0)      # pequeña pausa para separar notas
            time.sleep(dur * 0.12)
    finally:
        pwm.stop()
        GPIO.cleanup(PIN_ZUMBADOR)


def main():
    forzar_wav = "--wav" in sys.argv or os.environ.get("BITBOMB_SIM") == "1"
    if not forzar_wav:
        try:
            import RPi.GPIO
            print("Tocando Hava Nagila por el zumbador... (Ctrl+C para parar)")
            tocar_pi()
            return
        except ImportError:
            pass
    ruta = melodia.generar_wav(os.path.join(os.path.dirname(os.path.abspath(__file__)), "hava_nagila.wav"))
    print("Generado:", ruta)
    try:
        import winsound
        print("Reproduciendo...")
        winsound.PlaySound(ruta, winsound.SND_FILENAME)
    except ImportError:
        print("Abre el .wav con tu reproductor para escucharlo.")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nParado.")
