#!/usr/bin/env python3
"""
Lo corre GitHub antes de publicar. Busca semanas nuevas o cambiadas en Semanas/,
baja las fotos que falten del catálogo de Shopify, dibuja las piezas y las programa.
Una semana ya preparada no se vuelve a dibujar salvo que su archivo cambie.
"""
import hashlib, json, subprocess, sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
SCHED = RAIZ / "Automatizacion" / "schedule.json"

def main():
    sched = json.load(open(SCHED))
    hechas = sched.setdefault("semanas", {})
    pendientes = []
    for f in sorted((RAIZ / "Semanas").glob("*.json")):
        h = hashlib.sha1(f.read_bytes()).hexdigest()
        if hechas.get(f.name) != h:
            pendientes.append((f, h))
    if not pendientes:
        print("No hay semanas nuevas.")
        return
    subprocess.run([sys.executable, str(RAIZ / "Sistema" / "bajar-catalogo.py")], check=True)
    for f, h in pendientes:
        print(f"== Preparando {f.name}")
        subprocess.run([sys.executable, str(RAIZ / "Sistema" / "generar-piezas.py"), str(f)], check=True)
        sched = json.load(open(SCHED))
        sched.setdefault("semanas", {})[f.name] = h
        json.dump(sched, open(SCHED, "w"), ensure_ascii=False, indent=2)

if __name__ == "__main__":
    main()
