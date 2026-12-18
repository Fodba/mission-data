"""Lancement : python -m mission_data [--port 8765] [--sans-navigateur]"""
from __future__ import annotations

import argparse
import socket
import threading
import webbrowser


def port_libre(depart: int) -> int:
    for port in range(depart, depart + 50):
        with socket.socket() as s:
            try:
                s.bind(("127.0.0.1", port))
                return port
            except OSError:
                continue
    raise RuntimeError("aucun port libre")


def main() -> None:
    parser = argparse.ArgumentParser(description="Mission Data : s'entraîner au machine learning sur n'importe quel CSV")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--sans-navigateur", action="store_true")
    args = parser.parse_args()
    import uvicorn

    port = port_libre(args.port)
    url = f"http://127.0.0.1:{port}/"
    print(f"Mission Data : {url}  (Ctrl+C pour arrêter)")
    if not args.sans_navigateur:
        threading.Timer(1.2, lambda: webbrowser.open(url)).start()
    uvicorn.run("mission_data.serveur:app", host="127.0.0.1", port=port, log_level="warning")


if __name__ == "__main__":
    main()
