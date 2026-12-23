#!/usr/bin/env python3
"""
Publicador MÜZA (corre solo en GitHub cada 15 minutos).

Revisa Automatizacion/schedule.json y publica lo que ya llegó a su hora y no se ha
publicado: Instagram (@muzainspira) y la página de Facebook MÜZA.

- tipo "imagen": una foto con caption en Instagram y en Facebook.
- tipo "carrusel": varias fotos con caption en Instagram y en Facebook.
- tipo "historia": historia de Instagram (y de Facebook si se puede).

Una entrada con "pausado": true no sale. Si una pieza falla se anota el error y se
intenta máximo 3 veces; la corrida queda en rojo en GitHub y llega un correo de aviso.

Secretos en GitHub (Settings > Secrets and variables > Actions):
  META_PAGE_TOKEN   token de la página MÜZA (lo genera Salo; Claude nunca lo maneja)
  META_PAGE_ID      1015381351647679
  IG_USER_ID        17841469294849194
  IG_ACCESS_TOKEN   opcional: solo si se usa el inicio de sesión de Instagram
"""
import json, os, time, datetime, urllib.request, urllib.parse, urllib.error
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
SCHED = RAIZ / "Automatizacion" / "schedule.json"
ERRORES = RAIZ / "Automatizacion" / "errores_corrida.txt"
LOG = RAIZ / "Automatizacion" / "publicaciones.log"
GV = "v21.0"
MAX_INTENTOS = 3


def log(m):
    linea = f"[{datetime.datetime.now():%Y-%m-%d %H:%M:%S}] {m}"
    print(linea)
    with open(LOG, "a") as f:
        f.write(linea + "\n")

def http(url, data=None):
    body = urllib.parse.urlencode(data).encode() if data is not None else None
    req = urllib.request.Request(url, data=body)
    try:
        with urllib.request.urlopen(req, timeout=90) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        detalle = e.read().decode(errors="replace")[:400]
        raise RuntimeError(f"HTTP {e.code}: {detalle}")

def url_publica(rel):
    repo = os.environ["GITHUB_REPOSITORY"]
    ref = os.environ.get("GITHUB_REF_NAME", "main")
    return f"https://raw.githubusercontent.com/{repo}/{ref}/" + urllib.parse.quote(rel)

def comprobar_url(u):
    for i in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, method="HEAD"), timeout=30) as r:
                if r.status == 200:
                    return
        except Exception as e:
            ultimo = e
        time.sleep(5)
    raise RuntimeError(f"La imagen no abre desde GitHub: {u} ({ultimo})")

class Meta:
    def __init__(self):
        self.page_id = os.environ.get("META_PAGE_ID", "")
        self.page_token = os.environ.get("META_PAGE_TOKEN", "")
        self.ig_id = os.environ.get("IG_USER_ID", "")
        self.ig_token = os.environ.get("IG_ACCESS_TOKEN", "")
        if self.ig_token:
            self.ig_host, self.tok = "https://graph.instagram.com", self.ig_token
        else:
            self.ig_host, self.tok = "https://graph.facebook.com", self.page_token
        self.listo = bool(self.ig_id and self.tok)

    # Instagram
    def _cont(self, datos):
        datos["access_token"] = self.tok
        return http(f"{self.ig_host}/{GV}/{self.ig_id}/media", datos)["id"]

    def _esperar(self, cid, limite=180):
        t = time.time()
        while time.time() - t < limite:
            r = http(f"{self.ig_host}/{GV}/{cid}?fields=status_code&access_token={self.tok}")
            if r.get("status_code") == "FINISHED":
                return
            if r.get("status_code") == "ERROR":
                raise RuntimeError(f"Instagram rechazó el contenido: {r}")
            time.sleep(4)
        raise RuntimeError("Instagram tardó demasiado en procesar")

    def _publicar(self, cid):
        return http(f"{self.ig_host}/{GV}/{self.ig_id}/media_publish",
                    {"creation_id": cid, "access_token": self.tok})["id"]

    def ig_imagen(self, url, caption):
        c = self._cont({"image_url": url, "caption": caption}); self._esperar(c); return self._publicar(c)

    def ig_carrusel(self, urls, caption):
        hijos = [self._cont({"image_url": u, "is_carousel_item": "true"}) for u in urls]
        for h in hijos:
            self._esperar(h)
        c = self._cont({"media_type": "CAROUSEL", "children": ",".join(hijos), "caption": caption})
        self._esperar(c); return self._publicar(c)

    def ig_historia(self, url):
        c = self._cont({"image_url": url, "media_type": "STORIES"}); self._esperar(c); return self._publicar(c)

    # Facebook
    def fb_ok(self):
        return bool(self.page_id and self.page_token)

    def fb_imagen(self, url, caption):
        return http(f"https://graph.facebook.com/{GV}/{self.page_id}/photos",
                    {"url": url, "message": caption, "published": "true", "access_token": self.page_token})["id"]

    def fb_carrusel(self, urls, caption):
        ids = [http(f"https://graph.facebook.com/{GV}/{self.page_id}/photos",
                    {"url": u, "published": "false", "access_token": self.page_token})["id"] for u in urls]
        datos = {"message": caption, "access_token": self.page_token}
        for i, pid in enumerate(ids):
            datos[f"attached_media[{i}]"] = json.dumps({"media_fbid": pid})
        return http(f"https://graph.facebook.com/{GV}/{self.page_id}/feed", datos)["id"]

    def fb_historia(self, url):
        pid = http(f"https://graph.facebook.com/{GV}/{self.page_id}/photos",
                   {"url": url, "published": "false", "access_token": self.page_token})["id"]
        return http(f"https://graph.facebook.com/{GV}/{self.page_id}/photo_stories",
                    {"photo_id": pid, "access_token": self.page_token})


def publicar(meta, it):
    urls = [url_publica(a) for a in it["archivos"]]
    for u in urls:
        comprobar_url(u)
    tipo = it.get("tipo", "imagen")
    hecho = it.setdefault("hecho", {})
    if not hecho.get("instagram"):
        if tipo == "historia":
            hecho["instagram"] = meta.ig_historia(urls[0])
        elif tipo == "carrusel":
            hecho["instagram"] = meta.ig_carrusel(urls, it["caption"])
        else:
            hecho["instagram"] = meta.ig_imagen(urls[0], it["caption"])
        log(f"   Instagram OK ({hecho['instagram']})")
    if meta.fb_ok() and not hecho.get("facebook") and not hecho.get("facebook_omitido"):
        try:
            if tipo == "historia":
                r = meta.fb_historia(urls[0]); hecho["facebook"] = str(r.get("post_id") or r.get("id") or r)
            elif tipo == "carrusel":
                hecho["facebook"] = meta.fb_carrusel(urls, it["caption"])
            else:
                hecho["facebook"] = meta.fb_imagen(urls[0], it["caption"])
            log(f"   Facebook OK ({hecho['facebook']})")
        except Exception as e:
            # Instagram ya salió: Facebook no se reintenta para no duplicar en Instagram.
            hecho["facebook_omitido"] = str(e)[:300]
            log(f"   Facebook omitido: {e}")

def probar():
    """Revisa la conexión con Meta sin publicar nada."""
    m = Meta()
    if not m.listo:
        print("::error::Faltan los secretos META_PAGE_TOKEN e IG_USER_ID.")
        raise SystemExit(1)
    ig = http(f"{m.ig_host}/{GV}/{m.ig_id}?fields=username,media_count&access_token={m.tok}")
    print(f"Instagram OK: @{ig.get('username')} ({ig.get('media_count')} publicaciones)")
    lim = http(f"{m.ig_host}/{GV}/{m.ig_id}/content_publishing_limit?access_token={m.tok}")
    print(f"Límite de publicación de hoy: {lim}")
    yo = http(f"https://graph.facebook.com/{GV}/me?fields=id,name&access_token={m.page_token}")
    if yo.get("id") != m.page_id:
        print(f"::error::META_PAGE_TOKEN no es el token de la página MÜZA (es de: {yo.get('name')}). Vuelve a correr conectar-meta.py y pega lo que deja copiado.")
        raise SystemExit(1)
    print("Token de página MÜZA OK")
    if m.fb_ok():
        pg = http(f"https://graph.facebook.com/{GV}/{m.page_id}?fields=name,fan_count&access_token={m.page_token}")
        print(f"Facebook OK: {pg.get('name')}")

def main():
    import sys
    if "--probar" in sys.argv:
        return probar()
    sched = json.load(open(SCHED))
    from zoneinfo import ZoneInfo
    ahora = datetime.datetime.now(ZoneInfo("America/Bogota")).replace(tzinfo=None)
    meta = None
    pendientes = 0
    for it in sched["items"]:
        if it.get("publicado") or it.get("pausado") or it.get("intentos", 0) >= MAX_INTENTOS:
            continue
        if datetime.datetime.strptime(it["cuando"], "%Y-%m-%d %H:%M") > ahora:
            continue
        # Una pieza con más de 36 horas de atraso no sale sola (evita ráfagas tras una pausa larga).
        if ahora - datetime.datetime.strptime(it["cuando"], "%Y-%m-%d %H:%M") > datetime.timedelta(hours=36):
            it["pausado"] = True
            it["ultimo_error"] = f"{ahora:%Y-%m-%d %H:%M} se pausó sola: llevaba más de 36 h de atraso"
            log(f"⏸ {it['id']} pausada por atraso")
            continue
        pendientes += 1
        meta = meta or Meta()
        if not meta.listo:
            print("::warning::Faltan los secretos META_PAGE_TOKEN e IG_USER_ID en GitHub; no se publica nada todavía.")
            return
        log(f"▶ {it['id']} [{it.get('tipo')}] programada {it['cuando']}")
        try:
            publicar(meta, it)
            it["publicado"] = True
            it["publicado_en"] = ahora.strftime("%Y-%m-%d %H:%M")
        except Exception as e:
            it["intentos"] = it.get("intentos", 0) + 1
            it["ultimo_error"] = f"{ahora:%Y-%m-%d %H:%M} {str(e)[:300]}"
            log(f"✗ {it['id']}: {e}")
            with open(ERRORES, "a") as f:
                f.write(f"{it['id']} (intento {it['intentos']} de {MAX_INTENTOS}): {e}\n")
        json.dump(sched, open(SCHED, "w"), ensure_ascii=False, indent=2)
    if not pendientes:
        print("Nada pendiente a esta hora.")

if __name__ == "__main__":
    main()
