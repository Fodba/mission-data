"""Lancement : python -m mission_data [--port 8765] [--sans-navigateur]

Chaque lancement tire un secret (R-SEC-02, docs/securite/menaces.md) : le navigateur s'ouvre sur
`http://127.0.0.1:<port>/?jeton=<secret>`, qui ouvre la session du jeu. Cette adresse n'est affichée que dans la
console ; elle n'est écrite ni dans un fichier ni dans un journal. Un onglet ou un favori d'un lancement
précédent ne fonctionne plus : on relance le jeu.
"""
from __future__ import annotations

import argparse
import secrets
import socket
import threading
import webbrowser


def port_libre(depart: int) -> int:
    """Premier port libre sur 127.0.0.1 à partir de `depart` (50 essais), pour lancer le jeu deux fois."""
    for port in range(depart, depart + 50):
        with socket.socket() as s:
            try:
                s.bind(("127.0.0.1", port))
                return port
            except OSError:
                continue
    raise RuntimeError("aucun port libre")


def main() -> None:
    """Configure le serveur pour ce lancement (port réel, secret), affiche l'adresse, ouvre le navigateur."""
    parser = argparse.ArgumentParser(description="Mission Data : s'entraîner au machine learning sur n'importe quel CSV")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--sans-navigateur", action="store_true")
    args = parser.parse_args()
    print("Mission Data démarre…", flush=True)
    import uvicorn

    from . import serveur

    port = port_libre(args.port)
    secret = secrets.token_urlsafe(32)  # 256 bits
    serveur.configurer(port=port, secret=secret)
    serveur.preparer_lancement()  # bac à sable préparé et noyaux préchauffés pendant que le joueur lit (T23)
    url = f"http://127.0.0.1:{port}/?jeton={secret}"
    print(f"Mission Data : {url}", flush=True)
    print("Cette adresse ne vaut que pour ce lancement. Gardez cette fenêtre ouverte ; Ctrl+C pour arrêter.",
          flush=True)
    if not args.sans_navigateur:
        threading.Timer(1.2, lambda: webbrowser.open(url)).start()
    # Journal d'accès coupé : il écrirait l'adresse à secret (`GET /?jeton=…`) dans la console à chaque échange.
    uvicorn.run(serveur.app, host="127.0.0.1", port=port, log_level="warning", access_log=False)


if __name__ == "__main__":
    main()
