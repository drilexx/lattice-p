"""Lectura de la API pública de Polymarket. Solo consulta: no usa claves ni opera."""
import gzip, json, threading, time, urllib.error, urllib.parse, urllib.request

GAMMA = "https://gamma-api.polymarket.com"
DATA = "https://data-api.polymarket.com"
_candado, _ultimo, PAUSA = threading.Lock(), [0.0], 0.07  # ~14 consultas/s; el límite publicado es 20/s


def pedir(url, **parametros):
    if parametros:
        url += "?" + urllib.parse.urlencode(parametros)
    for intento in range(4):
        with _candado:
            time.sleep(max(0, _ultimo[0] + PAUSA - time.time()))
            _ultimo[0] = time.time()
        try:
            r = urllib.request.Request(url, headers={"User-Agent": "research-client/1.0", "Accept-Encoding": "gzip"})
            with urllib.request.urlopen(r, timeout=30) as x:
                b = x.read()
                return json.loads(gzip.decompress(b) if x.headers.get("Content-Encoding") == "gzip" else b)
        except urllib.error.HTTPError as e:
            if e.code != 429 and e.code < 500:  # un pedido mal hecho no se arregla repitiéndolo
                raise RuntimeError(f"{e.code}: {e.read()[:200]!r}") from e
        except (OSError, ValueError):
            pass
        time.sleep(2 * (intento + 1))
    raise RuntimeError(f"Sin respuesta: {url[:120]}")


def eventos(etiqueta_id, desde, hasta, limite):
    return pedir(f"{GAMMA}/events", closed="true", tag_id=etiqueta_id, end_date_min=desde, end_date_max=hasta,
                 order="volume", ascending="false", limit=limite)


def historial(token):
    """Precio del «Sí» cada 12 horas: la resolución que Polymarket conserva de forma permanente."""
    puntos, cursor = [], None
    while True:
        extra = {"cursor": cursor} if cursor else {}
        r = pedir(f"{DATA}/v2/prices-history", token_id=token, interval="max", bucket_seconds=43200, **extra)
        puntos += [(int(p["timestamp"]), float(p["price"])) for p in r["data"]]
        nuevo = r.get("next_cursor") or (r.get("pagination") or {}).get("next_cursor")
        if not nuevo or nuevo == cursor or not r["data"]:
            return puntos
        cursor = nuevo
