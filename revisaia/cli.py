"""Ingesta y revisión local de planillas de certificaciones del CINJ."""
import argparse
from contextlib import closing
import json
from pathlib import Path

from revisaia import config, reglas
from revisaia.almacenamiento import connect
from revisaia.evaluacion import (buscar_lote, es_referencia_por_regla, evaluar_reglas, evaluate,
                                 formatear, leer_referencia)
from revisaia.ia import process_ai
from revisaia.ingesta import INGEST_ERRORS, daily, ingest, reject
from revisaia.taxonomia import cargar_taxonomia


def mostrar_reglas():
    """Valida el catálogo y la taxonomía y los imprime: sirve para comprobar un cambio."""
    catalogo = reglas.cargar()
    for d in catalogo:
        metodo = d.metodo + ("+IA" if d.respaldo_ia else "")
        estado = "" if d.activa else "  (desactivada)"
        print(f"{d.control:8} {metodo:5} {d.severidad:12} {d.nombre}{estado}")
    tipos = cargar_taxonomia(reglas.nombres(catalogo))
    print()
    for t in tipos:
        print(f"{t.nombre:26} {', '.join(t.reglas) or '(sin reglas)'}")
    sin_tipo = set(reglas.nombres(catalogo)) - {r for t in tipos for r in t.reglas}
    if sin_tipo:
        print(f"\nReglas sin tipo de error: {', '.join(sorted(sin_tipo))}")


def evaluar(conn, ruta, lote):
    """Matriz por regla si la hoja Referencia trae reglas o tipos de error; si no, la
    comparación de la muestra sintética de cuatro columnas."""
    data = ruta.read_bytes()
    if not es_referencia_por_regla(data):
        print(json.dumps(evaluate(conn, ruta), ensure_ascii=False, indent=2))
        return
    nombres = reglas.nombres(reglas.cargar())
    tipos = cargar_taxonomia(nombres)
    referencia = leer_referencia(data, tipos)
    lote_hallado = buscar_lote(conn, data, referencia.ids, lote)
    print(formatear(evaluar_reglas(conn, lote_hallado, referencia, nombres, tipos)))


def main(argv=None):
    cli = argparse.ArgumentParser(prog="python -m revisaia", description=__doc__)
    cli.add_argument("accion", choices=["importar", "diario", "ia", "evaluar", "reglas"])
    cli.add_argument("ruta", type=Path, nargs="?")
    cli.add_argument("--modelo", default=config.MODEL)
    cli.add_argument("--limite", type=int, default=0, help="Máximo de casos IA, 0 procesa todos")
    cli.add_argument("--lote", help="evaluar: comienzo del hash del lote, si no es la misma planilla")
    args = cli.parse_args(argv)
    if args.limite < 0 or (args.accion in ("importar", "evaluar") and args.ruta
                           and not args.ruta.is_file()) or (args.accion == "importar" and not args.ruta):
        cli.error("Compruebe la ruta y el límite")
    if args.accion == "reglas":
        mostrar_reglas()
        return
    with closing(connect()) as conn:
        if args.accion == "importar":
            try:
                print(ingest(conn, args.ruta.name, args.ruta.read_bytes()))
            except INGEST_ERRORS as exc:
                print(f"Rechazado: {reject(conn, args.ruta.name, exc)}")
                raise SystemExit(1)
        elif args.accion == "evaluar":
            try:
                evaluar(conn, args.ruta or config.MUESTRA, args.lote)
            except (OSError, ValueError, KeyError) as exc:
                print(f"No se pudo evaluar: {exc}")
                raise SystemExit(1)
        else:
            scan = daily(conn, args.ruta or config.DATA / "entrada") if args.accion == "diario" else {}
            result = process_ai(conn, args.modelo, args.limite)
            print(scan, result)
            raise SystemExit(int(bool(scan.get("Rechazado") or result.get("Errores pendientes")
                                      or result.get("Consultas con error"))))
