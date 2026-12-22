"""Punto de entrada de BitBomb: lanza los procesos web, logger y el motor."""
import multiprocessing as mp
import socket

import config
from logger_proc import correr_logger
from web import correr_web


def ip_local():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


def main():
    mp.set_start_method("spawn")
    q_estado = mp.Queue(maxsize=200)   # motor -> web
    q_cmd = mp.Queue()                 # web -> motor
    q_log = mp.Queue()                 # motor -> logger

    web = mp.Process(target=correr_web, args=(q_estado, q_cmd), daemon=True, name="web")
    logger = mp.Process(target=correr_logger, args=(q_log,), name="logger")
    web.start()
    logger.start()

    from motor import Motor  # importamos despues de lanzar los procesos hijos (spawn)
    motor = Motor(q_estado, q_cmd, q_log, ip=f"{ip_local()}:{config.PUERTO_WEB}")
    print(f"BitBomb listo. Guía: http://{ip_local()}:{config.PUERTO_WEB}"
          f"{'   [MODO SIMULADO]' if config.SIMULADO else ''}")
    try:
        motor.iniciar()
        motor.esperar()
    except KeyboardInterrupt:
        print("\nCerrando...")
    finally:
        motor.cerrar()
        q_log.put("FIN")
        logger.join(5)
        web.terminate()
        web.join(2)


if __name__ == "__main__":
    main()
