"""Pruebas sin internet y con personas inventadas."""
import csv

import pytest

import buscar_candidatos as b

ANA = {"nombre": "Ana María Prueba Ejemplo", "organizacion": "Partido Ficticio del Sur", "departamento": "Tarija", "cargo": "TITULAR"}


def test_normaliza_tildes_y_enies():
    assert b.normalizar("  Íñigo  PEÑA-Ríos ") == "inigo pena rios"


@pytest.mark.parametrize("url,tipo", [
    ("https://www.oep.org.bo/x", "oficial"), ("https://aduana.gob.bo", "oficial"), ("https://eldeber.com.bo/a", "prensa"),
    ("https://m.facebook.com/a", "red social"), ("https://gob.bo.ejemplo.com", "otra"), ("https://netflix.com", "otra")])
def test_tipo_de_fuente(url, tipo):
    assert b.tipo_de_fuente(url) == tipo


@pytest.mark.parametrize("titulo,url,esperado", [
    ("Ana Prueba Ejemplo, candidata del Partido Ficticio del Sur", "https://eldeber.com.bo/1", "alta"),
    ("Ana María Prueba Ejemplo, Partido Ficticio del Sur", "https://facebook.com/1", "media"),
    ("Elecciones: Ana María Prueba Ejemplo, candidata", "https://eldeber.com.bo/1", "media"),
    ("Ana María Prueba Ejemplo", "https://linkedin.com/in/1", "baja"),
    ("Ana Ejemplo, Partido Ficticio del Sur", "https://eldeber.com.bo/1", None),
    ("Partido Ficticio del Sur presenta su lista", "https://eldeber.com.bo/1", None)])
def test_confianza(titulo, url, esperado):
    assert b.evaluar(ANA, titulo, "", url) == esperado


def test_ordena_y_no_repite():
    def buscar(_):
        return [("Ana María Prueba Ejemplo", "", "https://linkedin.com/1"), ("Otra persona", "", "https://x.com/2"),
                ("Ana María Prueba Ejemplo", "Partido Ficticio del Sur", "https://oep.org.bo/3"),
                ("Ana María Prueba Ejemplo", "", "javascript:alert(1)")]
    assert [(r["confianza"], r["tipo"]) for r in b.procesar(ANA, buscar)] == [("alta", "oficial"), ("baja", "red social")]


def escribir(ruta, personas):
    with ruta.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["Nombre completo", "CI", "Fecha nacimiento", "Organización política", "Departamento", "Cargo"])
        w.writerows([n, "999", "1990-01-01", "Partido Ficticio", "Oruro", "SUPLENTE"] for n in personas)


def test_ignora_ci_y_continua_donde_quedo(tmp_path):
    entrada, salida, vistas = tmp_path / "e.csv", tmp_path / "s.csv", []
    escribir(entrada, ["Uno Prueba", "Dos Prueba", "Tres Prueba"])
    buscar = lambda q: vistas.append(q) or []
    b.ejecutar(entrada, salida, buscar, limite=2)
    b.ejecutar(entrada, salida, buscar)
    assert len(vistas) == 6 and not any("999" in q or "1990" in q for q in vistas)
    with salida.open(encoding="utf-8") as f:
        filas = list(csv.DictReader(f))
    assert [r["nombre"] for r in filas] == ["Uno Prueba", "Dos Prueba", "Tres Prueba"]
    assert {r["tipo"] for r in filas} == {"sin resultados"}


def test_exige_organizacion(tmp_path):
    ruta = tmp_path / "e.csv"
    ruta.write_text("Nombre\nAlguien Cualquiera\n", encoding="utf-8")
    with pytest.raises(ValueError):
        b.leer_candidatos(ruta)


def test_formulas_neutralizadas():
    assert b.seguro("=1+1") == "'=1+1" and b.seguro("Ana") == "Ana"


class Respuesta:
    def __init__(self, codigo, datos=None):
        self.status_code, self._datos = codigo, datos

    def json(self):
        return self._datos


def test_serpapi(monkeypatch):
    monkeypatch.setattr(b.time, "sleep", lambda _: None)
    datos = {"organic_results": [{"title": "T", "snippet": "S", "link": "https://a.bo"}, {"title": "sin enlace"}]}
    respuestas = [Respuesta(500), Respuesta(200, datos)]
    monkeypatch.setattr(b.requests, "get", lambda *a, **k: respuestas.pop(0))
    assert b.buscar_serpapi("q", "clave-falsa") == [("T", "S", "https://a.bo")]

    def caida(*a, **k):
        raise b.requests.ConnectionError("https://serpapi.com/?api_key=clave-falsa")
    monkeypatch.setattr(b.requests, "get", caida)
    with pytest.raises(RuntimeError) as error:
        b.buscar_serpapi("q", "clave-falsa")
    assert "clave-falsa" not in str(error.value)
