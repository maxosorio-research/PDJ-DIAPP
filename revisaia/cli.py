"""Ingesta y revisión local de planillas anonimizadas del CINJ."""
import argparse
from contextlib import closing
import json
from pathlib import Path

from revisaia import config
from revisaia.almacenamiento import connect
from revisaia.evaluacion import evaluate
from revisaia.ia import process_ai
from revisaia.ingesta import daily, ingest


def main(argv=None):
    cli = argparse.ArgumentParser(prog="python -m revisaia", description=__doc__)
    cli.add_argument("accion", choices=["importar", "diario", "ia", "evaluar"])
    cli.add_argument("ruta", type=Path, nargs="?")
    cli.add_argument("--modelo", default=config.MODEL)
    cli.add_argument("--limite", type=int, default=0, help="Máximo de filas IA, 0 procesa todas")
    args = cli.parse_args(argv)
    if args.limite < 0 or (args.accion == "importar" and not args.ruta):
        cli.error("Compruebe la ruta y el límite")
    with closing(connect()) as conn:
        if args.accion == "importar":
            print(ingest(conn, args.ruta.name, args.ruta.read_bytes()))
        elif args.accion == "evaluar":
            results = evaluate(conn, args.ruta or config.MUESTRA)
            print(json.dumps(results, ensure_ascii=False, indent=2))
        else:
            scan = daily(conn, args.ruta or config.DATA / "entrada") if args.accion == "diario" else {}
            result = process_ai(conn, args.modelo, args.limite)
            print(scan, result)
            raise SystemExit(int(bool(scan.get("Rechazado") or result.get("Errores pendientes"))))
