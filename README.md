# MÜZA · Publicador automático

Publica solo en Instagram (@muzainspira) y en la página de Facebook MÜZA.

- `Semanas/AAAA-MM-DD.json`: la semana (pieza por pieza: hora, plantilla, producto, foto, textos, caption y hashtags).
- `Sistema/generar-piezas.py`: dibuja las piezas con las fotos del `Banco/` y los precios de `Sistema/catalogo.json`, revisa las reglas de MÜZA y las agrega a `Automatizacion/schedule.json`.
- `Piezas/`: las imágenes listas.
- `Automatizacion/publicar.py` + `.github/workflows/publicar.yml`: GitHub revisa cada 15 minutos y publica lo que ya llegó a su hora.
- `Herramientas/conectar-meta.py`: conecta la página MÜZA (lo corre Salo una vez; el token nunca se muestra).

Pausar una pieza: en `schedule.json` agregarle `"pausado": true`. Pausar todo: desactivar el flujo en GitHub (Actions > Publicar MÜZA > Disable workflow).
