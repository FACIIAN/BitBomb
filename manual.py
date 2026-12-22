"""Datos del manual. La web (/manual) y la versión impresa salen de aquí."""

MORSE = {
    "E": ".", "T": "-",
    "I": "..", "A": ".-", "N": "-.", "M": "--",
    "S": "...", "U": "..-", "R": ".-.", "W": ".--",
    "D": "-..", "K": "-.-", "G": "--.", "O": "---",
}

ESTADOS_LED = {"on": "encendido", "off": "apagado", "blink": "parpadeando"}

CODIGOS = ["00", "01", "10", "11"]

# (estado LED A, estado LED B) -> clics de A para cada código 00, 01, 10, 11
TABLA_CUAL = {
    ("on", "off"):    [3, 5, 2, 6],
    ("on", "blink"):  [4, 1, 7, 2],
    ("off", "on"):    [2, 6, 4, 3],
    ("off", "blink"): [5, 3, 1, 7],
    ("blink", "on"):  [6, 2, 5, 1],
    ("blink", "off"): [1, 4, 3, 5],
}

REGLAS_BINARIO = [
    "El LED A es el primer bit y el LED B el segundo (encendido = 1, apagado = 0). Son 3 bloques de 2 bits.",
    "Anota los 6 bits y pásalos a decimal.",
    "Si el número tiene 1 dígito: ese es el número de clics.",
    "Si tiene 2 dígitos: suma los dos dígitos. Si el número es par, añade +2. Si es impar, añade +3.",
    "El Operador pulsa A esa cantidad de veces y confirma con B.",
]

REGLAS_CUAL = [
    "Hay 3 fases. En cada una, el Operador te dice el estado de los LEDs A y B.",
    "Busca la fila con esa combinación y la columna con el código de 2 dígitos de tu pantalla.",
    "El número donde se cruzan son los clics de A; después el Operador confirma con B.",
]

REGLAS_MEMORIA = [
    "En la ronda 1 dicta las 3 letras al Operador.",
    "En las siguientes rondas solo ves la letra nueva: dicta solo esa.",
    "El Operador debe repetir TODA la secuencia desde el principio.",
    "La secuencia crece hasta 8 letras. Un fallo reinicia con 3 letras nuevas.",
]

REGLAS_MORSE = [
    "Cada letra empieza con el LED B: 1 destello = 1.ª letra, 2 = 2.ª, 3 = 3.ª.",
    "Tras una pausa, el LED A da los símbolos de ESA letra: destello corto = punto, largo = raya.",
    "Busca cada letra en la tabla, teclea las 3 y pulsa Enter. La secuencia se repite en bucle.",
]

REGLAS_LABERINTO = [
    "Ves el laberinto con la salida, la meta y las paredes. El Operador no ve nada de eso.",
    "Dile qué pulsar: A avanza una casilla y B gira la flecha en el sentido del reloj (arriba, derecha, abajo, izquierda).",
    "Si la bola toca una pared o se sale, es un error y vuelve a la salida.",
]

REGLAS_SIMBOLOS = [
    "El Operador ve un símbolo en la pantalla de la bomba y te lo describe con detalle: qué formas tiene, cuántas y dónde están.",
    "Busca en el catálogo la figura que coincide. El número de debajo son los clics que da el Operador en A.",
    "Son 3 símbolos seguidos. El Operador confirma cada uno con B.",
]
