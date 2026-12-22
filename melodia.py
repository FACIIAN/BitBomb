"""Hava Nagila (melodía tradicional) como lista de notas.

La usa el zumbador en el menú de niveles (hardware.py) y el script de prueba
hava_nagila.py. Cada elemento es (frecuencia en Hz o None si es silencio, segundos).

Nota: solo suenan notas distintas si el zumbador admite tonos distintos por PWM.
Uno ACTIVO pitaría siempre igual (con el ritmo correcto pero sin melodía)."""
import math
import struct
import wave

BPM = 130           # negras por minuto (la transcripción original marca 120)
PAUSA_FINAL = 3.0   # silencio entre una repetición y la siguiente

# --- Notas (freq = 440 * 2^((midi-69)/12)) ---
MIDI = {"D4": 62, "E4": 64, "F4": 65, "G#4": 68, "A4": 69, "B4": 71, "C5": 72}
FREQ = {n: 440.0 * 2 ** ((m - 69) / 12) for n, m in MIDI.items()}

# --- Melodia en La menor armonica (duracion en corcheas) ---
T = 2 / 3  # corchea de tresillo (3 notas en el tiempo de 2 corcheas)

PARTE1 = [("E4", 2), ("E4", 2), (None, 1), ("G#4", 1), ("F4", 1), ("E4", 1),     # Ha-va na-gi-la
          ("G#4", 2), ("G#4", 2), (None, 1), ("B4", 1), ("A4", 1), ("G#4", 1),   # ha-va na-gi-la
          ("A4", 2), ("A4", 2), (None, 1), ("C5", 1), ("B4", 1), ("A4", 1)]      # ha-va na-gi-la
FIN_A = [("G#4", 2), ("F4", T), ("E4", T), ("F4", T), ("G#4", 4)]                # ve-nis-me-cha (1ª vez)
FIN_B = [("G#4", 2), ("F4", T), ("E4", T), ("F4", T), ("E4", 4)]                 # ve-nis-me-cha (2ª vez)

PARTE2 = [("G#4", 1), ("G#4", 2), ("F4", 1), ("E4", 1), ("E4", 1), ("E4", 2),    # Ha-va ne-ra-ne-na
          ("F4", 1), ("F4", 2), ("E4", 1), ("D4", 1), ("D4", 1), ("D4", 2),
          ("D4", 2), ("F4", 1.5), ("E4", 0.5), ("D4", 1), ("D4", 1), ("A4", 2)]

_URU = [("A4", T), ("A4", T), ("A4", T), ("C5", 1.5), ("B4", 0.5),
        ("A4", 1), ("C5", 1), ("B4", 1), ("A4", 1)]
PARTE3 = ([("A4", 4), ("A4", 4), ("A4", 2), ("A4", 2), ("A4", 2), ("A4", 2)]     # U-ru, u-ru a-chim
          + _URU + _URU + [("A4", 4)])                                           # u-ru a-chim b'lev sa-me-ach

PARTITURA = (PARTE1 + FIN_A + PARTE1 + FIN_B +
             PARTE2 + FIN_A + PARTE2 + FIN_B +
             PARTE3)

CORCHEA = 60.0 / BPM / 2

# Lista lista para tocar: (Hz | None, segundos); termina con un silencio
MELODIA = ([(FREQ[n] if n else None, d * CORCHEA) for n, d in PARTITURA]
           + [(None, PAUSA_FINAL)])


def generar_wav(ruta):
    """Escribe la melodía como onda cuadrada (suena parecido a un zumbador)."""
    sr = 22050
    muestras = bytearray()
    for freq, dur in MELODIA:
        n = int(sr * dur)
        if freq is None:
            muestras += b"\x00\x00" * n
            continue
        sonando = int(n * 0.88)
        for i in range(n):
            if i < sonando:
                v = 0.25 if math.sin(2 * math.pi * freq * i / sr) >= 0 else -0.25
            else:
                v = 0.0
            muestras += struct.pack("<h", int(v * 32767))
    with wave.open(ruta, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(bytes(muestras))
    return ruta


# --- Melodia de victoria: Oda a la alegria (una octava arriba para el zumbador) ---
_NOTAS_ODA = {"C": 523.25, "D": 587.33, "E": 659.25, "F": 698.46, "G": 783.99, "A": 880.0}
_PULSO = 60.0 / 140            # una negra a 140 por minuto


def _oda():
    frase1 = "E E F G G F E D C C D E E D D".split()
    frase2 = "E E F G G F E D C C D E D C C".split()
    # duración en negras de cada nota (las dos frases acaban con una negra con puntillo y una corchea)
    dur1 = [1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1.5, .5, 2]
    dur2 = [1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1.5, .5, 2]
    notas = []
    for frase, dur in ((frase1, dur1), (frase2, dur2)):
        notas += [(_NOTAS_ODA[n], d * _PULSO) for n, d in zip(frase, dur)]
    notas += [(1046.5, 1.5 * _PULSO)]        # remate: un Do agudo
    return notas


VICTORIA = _oda()


# --- Sonido de acierto al pasar un modulo (sol - do - mi) ---
CORRECTO = [(784.0, 0.09), (1046.5, 0.09), (1318.5, 0.28)]
