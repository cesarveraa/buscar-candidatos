# Buscar candidatos

Completa un listado de candidatos a elecciones de Bolivia con enlaces a fuentes públicas: páginas oficiales, prensa y perfiles. Ordena cada enlace según qué tan probable es que hable de esa persona y no de un homónimo.

## Estado

Es un proyecto personal de junio de 2025. Tenía un dataset de candidatos a las elecciones generales de ese año y quería completarlo con sus fuentes públicas. Lo dejé por falta de tiempo.

En diciembre de 2026 lo retomé y agregué:

- Un nivel de confianza para cada enlace, según el partido, el tipo de sitio y el contexto electoral.
- Solo 2 búsquedas por persona, para cuidar el saldo de SerpApi.
- Reintentos y la opción de continuar donde quedó.
- Pruebas automáticas.

Las pruebas automáticas pasan, con respuestas simuladas. **Falta probar esta versión con búsquedas reales de SerpApi.**

## Cómo decide

| Confianza | Condición |
| --- | --- |
| Alta | Una fuente oficial o de prensa menciona a la persona y a su organización política |
| Media | Otra fuente menciona a ambas, o una fuente fiable la menciona en un contexto electoral |
| Baja | Solo coincide el nombre; puede ser otra persona |

Si el nombre no aparece casi completo, el resultado se descarta. Incluso con confianza alta, alguien debe revisar el enlace antes de publicar algo.

## Usarlo

Requiere Python 3.12 o posterior y una clave de [SerpApi](https://serpapi.com/).

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
export SERPAPI_KEY="tu-clave"
python buscar_candidatos.py candidatos.csv resultados.csv --limite 5
```

El CSV de entrada necesita `Nombre completo` y `Organización política`; `Departamento` ayuda a afinar la búsqueda. Hay un modelo en [`ejemplo.csv`](ejemplo.csv). Si se interrumpe, al repetir el comando sigue con quienes faltan.

```bash
pip install pytest && python -m pytest
```

## Uso responsable

Está pensado para personas que se postulan a un cargo público y solo reúne enlaces sobre su candidatura. Ignora las columnas de CI y fecha de nacimiento, y no busca teléfonos, correos ni direcciones. No lo uses para investigar a particulares. El listado original no está en el repositorio.

## Contacto

Cesar Vera: [LinkedIn](https://www.linkedin.com/in/cesar-mateo-vera) o [cesar.vera.andrade@gmail.com](mailto:cesar.vera.andrade@gmail.com).
