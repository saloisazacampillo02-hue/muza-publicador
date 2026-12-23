#!/usr/bin/env python3
"""
Generador de piezas MÜZA.

Lee una semana (Semanas/AAAA-MM-DD.json), dibuja cada pieza con las fotos reales
del Banco y los precios del catálogo, las guarda en Piezas/<semana>/ y las agrega a
Automatizacion/schedule.json para que el publicador las suba solas a su hora.

Uso:
  python3 Sistema/generar-piezas.py Semanas/2026-12-23.json            # dibuja y programa
  python3 Sistema/generar-piezas.py Semanas/2026-12-23.json --solo-dibujar
"""
import json, sys, re, datetime
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

RAIZ = Path(__file__).resolve().parent.parent
FUENTES = RAIZ / "Sistema" / "fuentes"
BANCO = RAIZ / "Banco"
CATALOGO = RAIZ / "Sistema" / "catalogo.json"
SCHED = RAIZ / "Automatizacion" / "schedule.json"

# Identidad visual MÜZA
NEGRO = (20, 18, 16)        # #141210
CREMA = (246, 241, 231)     # #F6F1E7
ARENA = (232, 220, 200)     # #E8DCC8
ORO = (200, 169, 126)       # #C8A97E
ORO_CLARO = (232, 204, 152) # #E8CC98

COLECCIONES = {
    "Dorada": "Piezas protagonistas para la noche",
    "Esencia": "Fino, ligero y para todos los días",
    "Eterna": "Para el sí y para quien lo acompaña",
    "Para él": "Pulseras, topos y cadenas para él",
    "Dúos": "Una para ella, una para él",
    "Fe": "Tu fe en oro laminado 18K",
}
PALABRAS_PROHIBIDAS = ["joyería", "joyeria", "joya ", "joyas"]


def fuente(nombre, tam, peso="Regular"):
    f = ImageFont.truetype(str(FUENTES / nombre), tam)
    try:
        f.set_variation_by_name(peso)
    except Exception:
        pass
    return f

def cormorant(t, p="Medium"): return fuente("Cormorant Garamond.ttf", t, p)
def jost(t, p="Regular"): return fuente("Jost.ttf", t, p)

def pesos(v):
    return "$" + f"{int(v):,}".replace(",", ".")

def espaciado(d, centro_x, y, texto, f, color, track=0):
    anchos = [d.textlength(c, font=f) for c in texto]
    total = sum(anchos) + track * (len(texto) - 1)
    x = centro_x - total / 2
    for c, w in zip(texto, anchos):
        d.text((x, y), c, font=f, fill=color)
        x += w + track
    return total

def partir(d, texto, f, ancho_max):
    palabras, lineas, actual = texto.split(), [], ""
    for p in palabras:
        prueba = (actual + " " + p).strip()
        if d.textlength(prueba, font=f) <= ancho_max:
            actual = prueba
        else:
            if actual:
                lineas.append(actual)
            actual = p
    if actual:
        lineas.append(actual)
    return lineas

def foto(handle, n, W, H, ancla_y=0.5):
    p = BANCO / handle / f"{n}.jpg"
    if not p.exists():
        raise SystemExit(f"Falta la foto {p}. Corre Sistema/bajar-catalogo.py")
    im = Image.open(p).convert("RGB")
    r = max(W / im.width, H / im.height)
    im = im.resize((round(im.width * r), round(im.height * r)), Image.LANCZOS)
    l = (im.width - W) // 2
    t = int((im.height - H) * ancla_y)
    return im.crop((l, t, l + W, t + H))

def degradado(im, desde, hasta=1.0, fuerza=245, color=NEGRO):
    W, H = im.size
    g = Image.new("L", (1, H))
    for y in range(H):
        f = (y / H - desde) / max(hasta - desde, 1e-6)
        a = 0 if f <= 0 else min(fuerza, int(fuerza * min(f, 1) ** 0.85 * 1.15))
        g.putpixel((0, y), a)
    g = g.resize((W, H))
    return Image.composite(Image.new("RGB", (W, H), color), im, g)

def sombra_arriba(im, alto=0.16, fuerza=190, color=NEGRO):
    W, H = im.size
    if color != NEGRO:
        fuerza, alto = 110, 0.12
    g = Image.new("L", (1, H))
    for y in range(H):
        f = 1 - y / (H * alto)
        g.putpixel((0, y), int(fuerza * f ** 1.5) if f > 0 else 0)
    return Image.composite(Image.new("RGB", (W, H), color), im, g.resize((W, H)))

def producto_de(cat, handle):
    for p in cat:
        if p["handle"] == handle:
            return p
    raise SystemExit(f"El producto '{handle}' no está en el catálogo")

def coleccion_de(prod):
    for c in prod["colecciones"]:
        if c in COLECCIONES:
            return c
    return ""

def marca(d, W, y, tam=30, color=ORO):
    espaciado(d, W / 2, y, "MÜZA", cormorant(tam, "Medium"), color, 10)

TONOS = {
    "oscuro": {"fondo": NEGRO, "texto": CREMA, "suave": ARENA, "acento": ORO_CLARO, "linea": ORO, "marca": ORO},
    "claro": {"fondo": (240, 232, 218), "texto": NEGRO, "suave": (103, 94, 85), "acento": (126, 100, 64), "linea": (156, 127, 82), "marca": (126, 100, 64)},
}

def tema(pz):
    return TONOS[pz.get("tono", "claro")]

# ---------------- Plantillas de feed (1080 x 1350) ----------------

def p_producto(pz, cat):
    T = tema(pz)
    W, H = 1080, 1350
    prod = producto_de(cat, pz["producto"])
    im = degradado(foto(prod["handle"], pz.get("foto", 1), W, H, pz.get("ancla", 0.45)), 0.52, color=T["fondo"])
    d = ImageDraw.Draw(im)
    col = pz.get("etiqueta") or ("COLECCIÓN " + coleccion_de(prod).upper()).strip()
    espaciado(d, W / 2, 1000, col, jost(24, "Regular"), T["acento"], 8)
    espaciado(d, W / 2, 1035, pz.get("titulo") or prod["titulo"], cormorant(120, "Medium"), T["texto"], 20)
    d.line([(W / 2 - 40, 1192), (W / 2 + 40, 1192)], fill=T["linea"], width=2)
    sub = pz.get("subtitulo", "")
    if sub:
        espaciado(d, W / 2, 1212, sub, jost(30, "Light"), T["texto"], 1)
    marca(d, W, 1282, color=T["marca"])
    return im

def p_coleccion(pz, cat):
    T = tema(pz)
    W, H = 1080, 1350
    prod = producto_de(cat, pz["producto"])
    nombre = pz.get("coleccion") or coleccion_de(prod)
    im = degradado(foto(prod["handle"], pz.get("foto", 1), W, H, pz.get("ancla", 0.45)), 0.50, color=T["fondo"])
    d = ImageDraw.Draw(im)
    espaciado(d, W / 2, 1000, "COLECCIÓN", jost(26, "Regular"), T["acento"], 9)
    espaciado(d, W / 2, 1035, nombre.upper(), cormorant(128, "Medium"), T["texto"], 22)
    d.line([(W / 2 - 40, 1200), (W / 2 + 40, 1200)], fill=T["linea"], width=2)
    espaciado(d, W / 2, 1220, pz.get("subtitulo") or COLECCIONES.get(nombre, ""), jost(30, "Light"), T["texto"], 1)
    marca(d, W, 1284, color=T["marca"])
    return im

def p_precio(pz, cat):
    T = tema(pz)
    W, H = 1080, 1350
    prod = producto_de(cat, pz["producto"])
    im = degradado(foto(prod["handle"], pz.get("foto", 1), W, H, pz.get("ancla", 0.42)), 0.46, color=T["fondo"])
    d = ImageDraw.Draw(im)
    espaciado(d, W / 2, 930, pz.get("titulo") or prod["titulo"], cormorant(110, "Medium"), T["texto"], 18)
    d.line([(W / 2 - 40, 1078), (W / 2 + 40, 1078)], fill=T["linea"], width=2)
    fp = cormorant(66, "SemiBold")
    precio = pesos(prod["precio"])
    if prod.get("antes") and prod["antes"] > prod["precio"]:
        fa = jost(32, "Light")
        antes = pesos(prod["antes"])
        wa, wp = d.textlength(antes, font=fa), d.textlength(precio, font=fp)
        x = W / 2 - (wa + 30 + wp) / 2
        d.text((x, 1120), antes, font=fa, fill=T["suave"])
        d.line([(x - 2, 1140), (x + wa + 2, 1140)], fill=T["suave"], width=2)
        d.text((x + wa + 30, 1098), precio, font=fp, fill=T["acento"])
    else:
        espaciado(d, W / 2, 1098, precio, fp, T["acento"])
    espaciado(d, W / 2, 1200, pz.get("subtitulo") or "Envío gratis · Pago contra entrega", jost(28, "Regular"), T["texto"], 1)
    marca(d, W, 1282, color=T["marca"])
    return im

def p_info(pz, cat):
    """Pieza de valor o confianza: foto arriba, texto sobre negro abajo."""
    T = tema(pz)
    W, H = 1080, 1350
    prod = producto_de(cat, pz["producto"])
    im = Image.new("RGB", (W, H), T["fondo"])
    arriba = degradado(foto(prod["handle"], pz.get("foto", 1), W, 640, pz.get("ancla", 0.45)), 0.55, 1.0, 255, T["fondo"])
    im.paste(arriba, (0, 0))
    d = ImageDraw.Draw(im)
    ft = cormorant(70, "Medium")
    fb = jost(31, "Light")
    t_lineas = partir(d, pz["titulo"], ft, 940)[:3]
    c_lineas = [partir(d, l, fb, 880) for l in pz.get("texto", [])[:5]]
    alto = len(t_lineas) * 82 + 16 + 36 + sum(len(c) * 44 + 12 for c in c_lineas)
    y = 680 + max(0, (1240 - 680 - alto) // 2)
    espaciado(d, W / 2, y - 52, (pz.get("etiqueta") or "").upper(), jost(24), T["acento"], 8)
    for ln in t_lineas:
        espaciado(d, W / 2, y, ln, ft, T["texto"])
        y += 82
    y += 16
    d.line([(W / 2 - 40, y), (W / 2 + 40, y)], fill=T["linea"], width=2)
    y += 36
    for c in c_lineas:
        for ln in c:
            espaciado(d, W / 2, y, ln, fb, T["suave"])
            y += 44
        y += 12
    marca(d, W, 1282, color=T["marca"])
    return im

# ---------------- Plantillas de historia (1080 x 1920) ----------------
# Zona segura: nada importante en los 250 px de arriba ni en los 340 de abajo.

def h_producto(pz, cat):
    T = tema(pz)
    W, H = 1080, 1920
    prod = producto_de(cat, pz["producto"])
    im = degradado(foto(prod["handle"], pz.get("foto", 1), W, H, pz.get("ancla", 0.35)), 0.40, 0.66, 250, T["fondo"])
    im = sombra_arriba(im, color=T["fondo"])
    d = ImageDraw.Draw(im)
    marca(d, W, 150, 34, color=T["marca"])
    col = pz.get("etiqueta") or ("COLECCIÓN " + coleccion_de(prod).upper()).strip()
    espaciado(d, W / 2, 1180, col, jost(26), T["acento"], 8)
    espaciado(d, W / 2, 1217, pz.get("titulo") or prod["titulo"], cormorant(130, "Medium"), T["texto"], 20)
    d.line([(W / 2 - 40, 1385), (W / 2 + 40, 1385)], fill=T["linea"], width=2)
    y = 1410
    if pz.get("con_precio", True):
        espaciado(d, W / 2, y, pesos(prod["precio"]), cormorant(64, "SemiBold"), T["acento"])
        y += 92
    espaciado(d, W / 2, y, pz.get("subtitulo") or "Envío gratis · Pago contra entrega", jost(30), T["texto"], 1)
    espaciado(d, W / 2, y + 50, "Link en la biografía", jost(28, "Light"), T["suave"], 2)
    return im

def h_duo(pz, cat):
    T = tema(pz)
    W, H = 1080, 1920
    a, b = [producto_de(cat, h) for h in pz["productos"]]
    fa, fbb = (pz.get("fotos") or [1, 1])[:2]
    im = Image.new("RGB", (W, H), T["fondo"])
    d = ImageDraw.Draw(im)
    marca(d, W, 150, 34, color=T["marca"])
    ft = cormorant(80, "Medium")
    y = 260
    for ln in partir(d, pz["titulo"], ft, 940)[:2]:
        espaciado(d, W / 2, y, ln, ft, T["texto"])
        y += 92
    top = 470
    for i, (p, n) in enumerate([(a, fa), (b, fbb)]):
        x = 60 + i * 500
        im.paste(foto(p["handle"], n, 460, 860), (x, top))
        d.ellipse([(x + 20, top + 20), (x + 92, top + 92)], fill=T["fondo"], outline=T["linea"], width=2)
        espaciado(d, x + 56, top + 22, str(i + 1), cormorant(50, "SemiBold"), T["acento"])
        espaciado(d, x + 230, top + 885, p["titulo"], cormorant(56, "Medium"), T["texto"], 8)
    espaciado(d, W / 2, 1490, pz.get("subtitulo") or "Responde 1 o 2 por mensaje", jost(34), T["acento"], 1)
    return im

def h_frase(pz, cat):
    T = tema(pz)
    W, H = 1080, 1920
    im = Image.new("RGB", (W, H), T["fondo"])
    if pz.get("producto"):
        prod = producto_de(cat, pz["producto"])
        f = foto(prod["handle"], pz.get("foto", 1), W, 1120, pz.get("ancla", 0.4))
        im.paste(sombra_arriba(degradado(f, 0.55, 1.0, 255, T["fondo"]), 0.2, color=T["fondo"]), (0, 0))
    d = ImageDraw.Draw(im)
    marca(d, W, 150, 34, color=T["marca"])
    y0 = 1100 if pz.get("producto") else 760
    if pz.get("etiqueta"):
        espaciado(d, W / 2, y0, pz["etiqueta"].upper(), jost(26), T["acento"], 8)
    ft = cormorant(84, "Medium")
    y = y0 + 60
    for ln in partir(d, pz["titulo"], ft, 920)[:4]:
        espaciado(d, W / 2, y, ln, ft, T["texto"])
        y += 98
    y += 20
    d.line([(W / 2 - 40, y), (W / 2 + 40, y)], fill=T["linea"], width=2)
    y += 40
    for linea in pz.get("texto", [])[:3]:
        for ln in partir(d, linea, jost(32, "Light"), 900):
            espaciado(d, W / 2, y, ln, jost(32, "Light"), T["suave"], 1)
            y += 46
    return im

PLANTILLAS = {
    "producto": p_producto, "coleccion": p_coleccion, "precio": p_precio, "info": p_info,
    "historia_producto": h_producto, "historia_duo": h_duo, "historia_frase": h_frase,
}

def revisar(pz):
    """Reglas fijas de MÜZA antes de programar."""
    errores = []
    partes = [pz] + list(pz.get("laminas", []))
    texto = " ".join(" ".join(str(x.get(k, "")) for k in ("caption", "hashtags", "titulo", "subtitulo", "etiqueta")) + " " + " ".join(x.get("texto", [])) for x in partes)
    for p in PALABRAS_PROHIBIDAS:
        if p in texto.lower():
            errores.append(f"usa '{p.strip()}' (MÜZA dice 'accesorios')")
    if "—" in texto:
        errores.append("usa el carácter —")
    if re.search(r"\bMUZA\b|\bMusa\b|\bMUSA\b", texto):
        errores.append("el nombre se escribe MÜZA")
    if pz["tipo"] in ("imagen", "carrusel") and not pz.get("caption"):
        errores.append("falta el caption")
    if pz["tipo"] == "carrusel":
        n = len(pz.get("laminas", []))
        if not 2 <= n <= 10:
            errores.append(f"el carrusel tiene {n} láminas (van de 2 a 10)")
        for i, l in enumerate(pz.get("laminas", []), 1):
            if l.get("plantilla") not in ("producto", "coleccion", "precio", "info"):
                errores.append(f"la lámina {i} usa una plantilla que no es de feed")
    elif pz.get("plantilla") not in PLANTILLAS:
        errores.append("plantilla desconocida")
    if pz["tipo"] in ("imagen", "carrusel"):
        n = len(re.findall(r"#\w+", pz.get("hashtags", "")))
        if not 5 <= n <= 12:
            errores.append(f"tiene {n} hashtags (van de 5 a 12)")
    try:
        datetime.datetime.strptime(pz["cuando"], "%Y-%m-%d %H:%M")
    except Exception:
        errores.append("fecha 'cuando' mal escrita (AAAA-MM-DD HH:MM)")
    return errores

def main():
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    ruta = Path(sys.argv[1])
    if not ruta.is_absolute():
        ruta = RAIZ / ruta
    semana = json.load(open(ruta))
    cat = json.load(open(CATALOGO))
    nombre_sem = ruta.stem
    destino = RAIZ / "Piezas" / nombre_sem
    destino.mkdir(parents=True, exist_ok=True)

    # Variación de marca: se alterna beige (claro) y negro (oscuro), feed e historias por separado.
    # El feed (imágenes y carruseles) lleva una cuenta y las historias otra.
    cuenta = {"feed": 0, "historia": 0}
    for pz in sorted(semana["piezas"], key=lambda x: x["cuando"]):
        grupo = "historia" if pz["tipo"] == "historia" else "feed"
        if "tono" not in pz:
            pz["tono"] = "claro" if cuenta[grupo] % 2 == 0 else "oscuro"
        cuenta[grupo] += 1
        if pz["tipo"] == "carrusel":
            otro = "oscuro" if pz["tono"] == "claro" else "claro"
            for i, l in enumerate(pz.get("laminas", [])):
                l.setdefault("tono", pz["tono"] if i % 2 == 0 else otro)

    problemas = {}
    for pz in semana["piezas"]:
        e = revisar(pz)
        if e:
            problemas[pz["id"]] = e
    if problemas:
        for k, v in problemas.items():
            print(f"✗ {k}: " + "; ".join(v))
        raise SystemExit("Corrige la semana antes de programar.")

    sched = json.load(open(SCHED)) if SCHED.exists() else {"zona": "America/Bogota", "items": []}
    ya = {it["id"]: it for it in sched["items"]}
    from zoneinfo import ZoneInfo
    ahora = datetime.datetime.now(ZoneInfo("America/Bogota")).replace(tzinfo=None)
    for pz in semana["piezas"]:
        if pz["tipo"] == "carrusel":
            archivos = []
            for i, l in enumerate(pz["laminas"], 1):
                a = destino / f"{pz['id']} {i}.jpg"
                PLANTILLAS[l["plantilla"]](l, cat).save(a, quality=92)
                archivos.append(a)
                print(f"✓ {a.relative_to(RAIZ)}")
        else:
            archivo = destino / f"{pz['id']}.jpg"
            PLANTILLAS[pz["plantilla"]](pz, cat).save(archivo, quality=92)
            archivos = [archivo]
            print(f"✓ {archivo.relative_to(RAIZ)}")
        if "--solo-dibujar" in sys.argv:
            continue
        if datetime.datetime.strptime(pz["cuando"], "%Y-%m-%d %H:%M") <= ahora:
            print(f"   (no se programa: la hora {pz['cuando']} ya pasó)")
            continue
        item = {
            "id": pz["id"], "cuando": pz["cuando"], "tipo": pz["tipo"],
            "archivos": [str(a.relative_to(RAIZ)) for a in archivos],
            "caption": (pz.get("caption", "").rstrip() + ("\n\n" + pz["hashtags"] if pz.get("hashtags") else "")).strip(),
            "pilar": pz.get("pilar", ""), "intencion": pz.get("intencion", ""),
            "publicado": False,
        }
        viejo = ya.get(pz["id"])
        if viejo and viejo.get("publicado"):
            print("   (ya estaba publicada, no se toca)")
            continue
        if viejo and viejo.get("pausado"):
            item["pausado"] = True
        ya[pz["id"]] = item
    if "--solo-dibujar" not in sys.argv:
        sched["items"] = sorted(ya.values(), key=lambda x: x["cuando"])
        SCHED.parent.mkdir(exist_ok=True)
        json.dump(sched, open(SCHED, "w"), ensure_ascii=False, indent=2)
        print(f"Programadas: {sum(1 for i in sched['items'] if not i.get('publicado'))} piezas pendientes en schedule.json")

if __name__ == "__main__":
    main()
