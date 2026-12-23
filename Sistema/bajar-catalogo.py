#!/usr/bin/env python3
"""
Baja al Banco las fotos de los productos de Sistema/catalogo.json que aún no estén.
Banco/<handle>/1.jpg, 2.jpg... en el mismo orden de Shopify.

Uso:  python3 Sistema/bajar-catalogo.py          (solo lo que falta)
      python3 Sistema/bajar-catalogo.py --todo   (vuelve a bajar todo)
"""
import json, sys, urllib.request
from pathlib import Path
from PIL import Image

RAIZ = Path(__file__).resolve().parent.parent
cat = json.load(open(RAIZ / "Sistema" / "catalogo.json"))
nuevas = 0
for p in cat:
    carpeta = RAIZ / "Banco" / p["handle"]
    carpeta.mkdir(parents=True, exist_ok=True)
    for i, url in enumerate(p.get("fotos", []), 1):
        destino = carpeta / f"{i}.jpg"
        if destino.exists() and "--todo" not in sys.argv:
            continue
        tmp = destino.with_suffix(".tmp")
        urllib.request.urlretrieve(url.split("?")[0] + "?width=1600", tmp)
        Image.open(tmp).convert("RGB").save(destino, quality=90)
        tmp.unlink()
        nuevas += 1
        print(f"✓ {destino.relative_to(RAIZ)}")
print(f"Listo: {nuevas} fotos nuevas.")
