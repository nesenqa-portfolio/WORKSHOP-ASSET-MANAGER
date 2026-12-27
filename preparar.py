"""Instala dentro de .venv sin depender de Activate.ps1 ni de archivos .bat."""

import argparse, subprocess, sys, venv, os
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description="Instalar Workshop Asset Manager y abrir la terminal")
    parser.add_argument("--demo", action="store_true", help="Iniciar práctica")
    parser.add_argument("--solo-instalar", action="store_true")
    parser.add_argument(
        "--analisis",
        action="store_true",
        help="Instalar también el visor opcional de informes",
    )
    args = parser.parse_args()
    if sys.version_info[:2] != (3, 12):
        sys.exit("Ejecuta con Python 3.12: py -3.12 preparar.py --demo")
    root = Path(__file__).resolve().parent
    target = root / ".venv"
    py = target / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if not py.exists():
        print("Creando entorno local de Workshop Asset Manager...", flush=True)
        venv.create(target, with_pip=True)
    if subprocess.call(
        [str(py), "-c", "import sys;sys.exit(sys.version_info[:2]!=(3,12))"]
    ):
        sys.exit(
            "El entorno .venv no es de Python 3.12. Usa una carpeta extraída nueva."
        )
    subprocess.run(
        [
            str(py),
            "-m",
            "pip",
            "install",
            "-r",
            "requirements-analisis.txt" if args.analisis else "requirements.txt",
        ],
        cwd=root,
        check=True,
    )
    if not args.solo_instalar:
        subprocess.run(
            [str(py), "iniciar.py"] + (["--demo"] if args.demo else []),
            cwd=root,
            check=True,
        )


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError:
        sys.exit(
            "La instalación o el arranque falló. Revisa el mensaje anterior y vuelve a intentar."
        )
    except KeyboardInterrupt:
        pass
