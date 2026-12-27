import argparse, db
from pathlib import Path

if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Verifica y recupera una copia en una carpeta nueva."
    )
    parser.add_argument("origen", type=Path)
    parser.add_argument("destino", type=Path)
    args = parser.parse_args()
    db.recover(args.origen, args.destino)
    print("Copia recuperada y verificada:", args.destino / "workshop.db")
