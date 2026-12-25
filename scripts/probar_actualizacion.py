import re
from pathlib import Path
from urllib.parse import urlparse, parse_qs

from playwright.sync_api import sync_playwright


# ==========================================
# CONFIGURACION
# ==========================================

PAGINA = "https://tctelevision.com/envivo/"

ARCHIVO = Path("IPTV MASTER1.m3u8")

CANAL_ID = "Tc Television HD.ec"

TIEMPO_ESPERA = 30000


# ==========================================
# IDENTIFICAR URL M3U8
# ==========================================

def es_m3u8_correcto(url):

    datos = urlparse(url)

    return (
        datos.scheme == "https"
        and datos.hostname == "cdndirector.dailymotion.com"
        and datos.path.startswith("/cdn/live/video/")
        and datos.path.endswith(".m3u8")
        and bool(parse_qs(datos.query).get("sec"))
    )


# ==========================================
# EXTRAER URL AUTOMATICAMENTE
# ==========================================

def extraer_m3u8():

    enlaces = []

    print("\nBuscando M3U8 de TC Television...")

    with sync_playwright() as p:

        navegador = p.chromium.launch(
            headless=True,
            args=[
                "--autoplay-policy=no-user-gesture-required"
            ]
        )

        contexto = navegador.new_context(
            viewport={
                "width": 1366,
                "height": 768
            }
        )

        pagina = contexto.new_page()

   
