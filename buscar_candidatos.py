"""Busca fuentes públicas sobre personas candidatas a un cargo electivo y las ordena por confianza.

Uso: python buscar_candidatos.py candidatos.csv resultados.csv [--limite 5]
Necesita la variable SERPAPI_KEY. Se puede interrumpir y continuar.
"""
import argparse
import csv
import os
import re
import sys
import time
import unicodedata
from pathlib import Path
from urllib.parse import urlparse

import requests

OFICIALES = ("gob.bo", "oep.org.bo")
PRENSA = ("eldeber.com.bo", "la-razon.com", "lapatria.bo", "lostiempos.com", "paginasiete.bo", "eju.tv",
          "opinion.com.bo", "correodelsur.com", "elpais.bo", "ahoraelpueblo.bo", "unitel.bo", "erbol.com.bo")
REDES = ("facebook.com", "instagram.com", "x.com", "twitter.com", "linkedin.com", "youtube.com", "tiktok.com")
ENTRADA = {"nombre": ("nombre completo", "nombre"), "organizacion": ("organizacion politica", "organizacion"),
           "departamento": ("departamento",), "cargo": ("cargo",)}
SALIDA = ["nombre", "organizacion", "departamento", "tipo", "confianza", "titulo", "url"]
SIN_VALOR = {"de", "del", "la", "las", "los", "el", "y", "por", "para"}
ORDEN = {"alta": 0, "media": 1, "baja": 2}


def normalizar(texto):
    sin_tildes = "".join(c for c in unicodedata.normalize("NFD", texto or "") if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", " ", sin_tildes.lower()).strip()


def palabras(texto):
    return [p for p in normalizar(texto).split() if p not in SIN_VALOR]


def leer_candidatos(ruta):
    """Solo toma nombre, organización, departamento y cargo. Ignora CI, fechas de nacimiento y lo demás."""
    with open(ruta, newline="", encoding="utf-8-sig") as f:
        lector = csv.DictReader(f)
        columnas = {normalizar(c): c for c in lector.fieldnames or []}
        usar = {campo: next((columnas[o] for o in opciones if o in columnas), None) for campo, opciones in ENTRADA.items()}
        if not usar["nombre"] or not usar["organizacion"]:
            raise ValueError("El CSV necesita las columnas «Nombre completo» y «Organización política»")
        personas = [{campo: (fila.get(col) or "").strip() if col else "" for campo, col in usar.items()} for fila in lector]
    return [p for p in personas if p["nombre"] and p["organizacion"]]


def consultas(persona):
    base = f'"{persona["nombre"]}"'
    return [f'{base} {persona["organizacion"]} candidato Bolivia',
            f'{base} {persona["departamento"]} elecciones Bolivia'.replace("  ", " ")]


def pertenece(url, dominios):
    servidor = (urlparse(url).hostname or "").lower()
    return any(servidor == d or servidor.endswith("." + d) for d in dominios)


def tipo_de_fuente(url):
    for tipo, dominios in (("oficial", OFICIALES), ("prensa", PRENSA), ("red social", REDES)):
        if pertenece(url, dominios):
            return tipo
    return "otra"


def evaluar(persona, titulo, resumen, url):
    """Devuelve la confianza, o None si el resultado no menciona a la persona.

    El nombre solo no alcanza: hay homónimos. Hace falta que también aparezca su candidatura.
    """
    presentes = set(normalizar(f"{titulo} {resumen}").split())
    nombre = palabras(persona["nombre"])
    faltan = [p for p in nombre if p not in presentes]
    if len(nombre) < 2 or len(faltan) > (1 if len(nombre) >= 4 else 0):  # la prensa suele omitir un nombre
        return None
    organizacion = palabras(persona["organizacion"])
    menciona_org = bool(organizacion) and sum(p in presentes for p in organizacion) >= max(1, round(len(organizacion) * .6))
    electoral = bool(presentes & {"candidato", "candidata", "candidatos", "candidatas", "diputado", "diputada",
                                  "senador", "senadora", "elecciones"})
    fiable = tipo_de_fuente(url) in ("oficial", "prensa")
    if menciona_org and fiable:
        return "alta"
    return "media" if menciona_org or (electoral and fiable) else "baja"


def buscar_serpapi(consulta, clave, cuantos=10):
    for intento in range(3):
        try:
            r = requests.get("https://serpapi.com/search.json", timeout=30, params={
                "engine": "google", "q": consulta, "num": cuantos, "hl": "es", "gl": "bo", "api_key": clave})
        except requests.RequestException:
            r = None  # el mensaje original incluye la URL, y la URL incluye la clave
        if r is not None and r.status_code == 200:
            return [(x.get("title", ""), x.get("snippet", ""), x["link"]) for x in r.json().get("organic_results", []) if x.get("link")]
        if r is not None and r.status_code in (401, 403):
            raise RuntimeError("SerpApi rechazó la clave")
        if intento < 2:
            time.sleep(2 ** intento)
    raise RuntimeError("SerpApi no respondió; revisa la conexión o el saldo de búsquedas")


def procesar(persona, buscar, maximo=10):
    mejores = {}
    for consulta in consultas(persona):
        for titulo, resumen, url in buscar(consulta):
            if urlparse(url).scheme not in ("http", "https"):
                continue
            confianza = evaluar(persona, titulo, resumen, url)
            if confianza and (url not in mejores or ORDEN[confianza] < ORDEN[mejores[url]["confianza"]]):
                mejores[url] = {"nombre": persona["nombre"], "organizacion": persona["organizacion"],
                                "departamento": persona["departamento"], "tipo": tipo_de_fuente(url),
                                "confianza": confianza, "titulo": titulo, "url": url}
    return sorted(mejores.values(), key=lambda r: ORDEN[r["confianza"]])[:maximo]


def seguro(valor):
    """Evita que una hoja de cálculo ejecute como fórmula un texto que vino de internet."""
    return "'" + valor if valor[:1] in ("=", "+", "-", "@", "\t") else valor


def ejecutar(entrada, salida, buscar, limite=None):
    salida = Path(salida)
    hechas = set()
    if salida.exists():
        with salida.open(newline="", encoding="utf-8") as f:
            hechas = {(r["nombre"], r["organizacion"]) for r in csv.DictReader(f)}
    pendientes = [p for p in leer_candidatos(entrada) if (seguro(p["nombre"]), seguro(p["organizacion"])) not in hechas]
    nuevo = not salida.exists() or salida.stat().st_size == 0
    with salida.open("a", newline="", encoding="utf-8") as f:
        escritor = csv.DictWriter(f, fieldnames=SALIDA)
        if nuevo:
            escritor.writeheader()
        for n, persona in enumerate(pendientes[:limite], 1):
            filas = procesar(persona, buscar) or [dict.fromkeys(SALIDA, "") | {
                "nombre": persona["nombre"], "organizacion": persona["organizacion"],
                "departamento": persona["departamento"], "tipo": "sin resultados"}]
            escritor.writerows({k: seguro(v) for k, v in fila.items()} for fila in filas)
            f.flush()
            print(f"{n}/{len(pendientes[:limite])}: {sum(bool(r['url']) for r in filas)} fuentes")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("entrada", type=Path)
    p.add_argument("salida", type=Path)
    p.add_argument("--limite", type=int, help="cuántas personas procesar; cada una gasta 2 búsquedas")
    args = p.parse_args()
    clave = os.environ.get("SERPAPI_KEY")
    if not clave:
        p.error("falta la variable SERPAPI_KEY")
    try:
        ejecutar(args.entrada, args.salida, lambda q: buscar_serpapi(q, clave), args.limite)
    except (RuntimeError, ValueError, OSError) as error:
        sys.exit(f"Error: {error}")


if __name__ == "__main__":
    main()
