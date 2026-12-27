import sys, os, argparse, threading, time, webbrowser, logging
from pathlib import Path


def main():
    p = argparse.ArgumentParser(description="Workshop Asset Manager · Terminal local")
    p.add_argument("--demo", action="store_true", help="Base separada de práctica")
    p.add_argument("--puerto", type=int)
    p.add_argument("--sin-navegador", action="store_true")
    args = p.parse_args()
    os.environ["WORKSHOP_DEMO"] = "1" if args.demo else "0"
    from waitress import create_server
    import db, servidor

    port = args.puerto or (8621 if args.demo else 8620)
    server = create_server(
        servidor.app, host="127.0.0.1", port=port, max_request_body_size=2100000
    )
    db.init()
    if args.demo:
        import demo

        demo.seed()

    def maintenance():
        while True:
            try:
                with db.tx() as c:
                    servidor.ops.expire(c)
                    ready = db.one(c, "SELECT id FROM users")
                if ready:
                    db.backup(True)
            except Exception:
                logging.exception("No se pudo verificar la copia o las reservas.")
            time.sleep(60)

    threading.Thread(target=maintenance, daemon=True).start()
    url = f"http://127.0.0.1:{port}/"
    print(
        "Workshop Asset Manager",
        ("PRÁCTICA" if args.demo else "OPERACIÓN REAL"),
        url,
        "\nBase:",
        db.DB,
        "\nMantén esta terminal abierta. Ctrl+C para salir.",
        flush=True,
    )
    if not args.sin_navegador:
        threading.Timer(0.8, webbrowser.open, args=(url,)).start()
    server.run()


if __name__ == "__main__":
    try:
        main()
    except ModuleNotFoundError as e:
        sys.exit(
            f"Falta {e.name}. Instala con: python -m pip install -r requirements.txt"
        )
    except OSError as e:
        sys.exit(
            f"No se pudo iniciar: {e}. Si el puerto está ocupado, verifica si Workshop Asset Manager ya está abierto."
        )
