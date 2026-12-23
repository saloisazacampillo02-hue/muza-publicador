#!/usr/bin/env python3
"""
Conectar MÜZA con Meta (lo corre Salo una sola vez; Claude nunca ve el token).

1. Abre https://developers.facebook.com/tools/explorer
2. Arriba a la derecha, en "Aplicación de Meta", elige la app de S&S (S&S Solutions Publisher).
3. En "Usuario o página" deja "Token del usuario" y agrega estos permisos:
   pages_show_list, pages_read_engagement, pages_manage_posts,
   instagram_basic, instagram_content_publish, business_management
4. Clic en "Generate Access Token", acepta y marca la página MÜZA y la cuenta @muzainspira.
5. Copia el token que aparece y corre en la Terminal:
       python3 "/Users/salo/Documents/CLAUDE_FACTORY/MÜZA/Publicador/Herramientas/conectar-meta.py"
6. Pega el token (no se ve en pantalla) y dale Enter.

El script lo convierte en un token de página que NO vence, comprueba que puede publicar
en @muzainspira y lo deja copiado en el portapapeles para pegarlo en GitHub como
META_PAGE_TOKEN. No lo guarda en ningún archivo ni lo muestra.
"""
import getpass, json, subprocess, sys, urllib.parse, urllib.request
from pathlib import Path

GV = "v21.0"
PAGE_ID = "1015381351647679"
IG_ID = "17841469294849194"
CANDIDATOS = [
    Path("/Users/salo/Documents/S&S/Herramientas/meta.env"),
    Path("/Users/salo/Documents/S&S/Automatizacion/meta.env"),
    Path("/Users/salo/Documents/S&S/Nube/Automatizacion/meta.env"),
]

def leer_app():
    for p in CANDIDATOS:
        if p.exists():
            d = {}
            for linea in p.read_text().splitlines():
                if "=" in linea and not linea.strip().startswith("#"):
                    k, v = linea.split("=", 1)
                    d[k.strip()] = v.strip()
            if d.get("META_APP_ID") and d.get("META_APP_SECRET"):
                return d["META_APP_ID"], d["META_APP_SECRET"]
    sys.exit("No encontré META_APP_ID y META_APP_SECRET de la app de S&S en meta.env.")

def get(url):
    try:
        with urllib.request.urlopen(url, timeout=60) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        sys.exit("Meta respondió con error: " + e.read().decode(errors="replace")[:300])

def main():
    app_id, app_secret = leer_app()
    corto = getpass.getpass("Pega el token del Graph API Explorer (no se verá) y dale Enter: ").strip()
    if not corto:
        sys.exit("No pegaste ningún token.")
    largo = get(f"https://graph.facebook.com/{GV}/oauth/access_token?" + urllib.parse.urlencode({
        "grant_type": "fb_exchange_token", "client_id": app_id, "client_secret": app_secret,
        "fb_exchange_token": corto}))["access_token"]
    paginas = get(f"https://graph.facebook.com/{GV}/me/accounts?fields=id,name,access_token,instagram_business_account&limit=100&access_token={largo}")["data"]
    pag = next((p for p in paginas if p["id"] == PAGE_ID), None)
    if not pag:
        sys.exit("El token no trae la página MÜZA. Repite el paso 4 marcando la página MÜZA.")
    ig = (pag.get("instagram_business_account") or {}).get("id")
    if ig != IG_ID:
        sys.exit(f"La página no muestra conectada la cuenta @muzainspira (vino: {ig}). Revisa el paso 4.")
    permisos = get(f"https://graph.facebook.com/{GV}/me/permissions?access_token={largo}")["data"]
    dados = {p["permission"] for p in permisos if p.get("status") == "granted"}
    faltan = {"pages_manage_posts", "instagram_content_publish", "pages_read_engagement"} - dados
    if faltan:
        sys.exit("Faltan permisos: " + ", ".join(sorted(faltan)) + ". Repite el paso 3.")
    info = get(f"https://graph.facebook.com/{GV}/debug_token?input_token={pag['access_token']}&access_token={app_id}|{app_secret}")["data"]
    vence = info.get("expires_at", 0)
    subprocess.run("pbcopy", input=pag["access_token"].encode(), check=True)
    print("\n✅ Listo. Página MÜZA y @muzainspira conectadas con permiso para publicar.")
    print("   Vence: " + ("nunca" if not vence else str(vence)))
    print("   El token quedó copiado en el portapapeles (no se muestra ni se guarda).")
    print("   Ahora pégalo en GitHub > muza-publicador > Settings > Secrets and variables > Actions,")
    print("   en el secreto META_PAGE_TOKEN, y avísale a Claude.")

if __name__ == "__main__":
    main()
