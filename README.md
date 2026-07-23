# Smarlin Open Property Graph — Puerto Rico

Repositorio independiente para construir un índice inmobiliario de Puerto Rico
desde fuentes públicas y reutilizables, preparar datos de relevancia y entrenar
un reranker especializado para Smarlin.

## Qué incluye

- colector paginado del parcelario público del CRIM;
- perfiles municipales de vivienda del U.S. Census;
- colector genérico de Schema.org JSON-LD para sitios expresamente aprobados;
- política que bloquea fuentes sin licencia/condiciones revisadas;
- procedencia, atribución, fecha y hash por registro;
- almacenamiento local en SQLite;
- normalización y scoring conservador de duplicados;
- creación de pares de relevancia con weak supervision;
- validación del dataset;
- entrenamiento en Hugging Face con Trackio;
- endpoint `/rank` para conectarlo a Smarlin.

## Qué no hace

- no evade login, CAPTCHA, `robots.txt` ni límites de acceso;
- no presume que todo contenido visible en Internet puede reutilizarse;
- no descarga fotografías de anuncios por defecto;
- no afirma tener todas las propiedades activas de Puerto Rico;
- no usa registros crudos como si fueran etiquetas de relevancia confiables.

## Arquitectura

```text
CRIM + Census + fuentes abiertas/aprobadas
                    |
                    v
       normalización + procedencia
                    |
                    v
            SQLite / export JSONL
                    |
                    v
      revisión humana + dataset ranking
                    |
                    v
        Smarlin-PR-Reranker (HF)
                    |
                    v
              API privada /rank
```

## Inicio rápido

El núcleo de ingesta usa únicamente la biblioteca estándar de Python:

```bash
git clone <este-repositorio>
cd smarlin-open-property-graph
export PYTHONPATH=src

python -m smarlin_open_graph.cli init-db
python -m smarlin_open_graph.cli ingest-crim --limit 1000
python -m smarlin_open_graph.cli ingest-census
python -m smarlin_open_graph.cli build-dataset --max-pairs 5000
python training/validate_dataset.py \
  data/training/train.jsonl \
  data/training/validation.jsonl
```

El `--limit` permite hacer una prueba controlada. Para una recolección completa,
omitirlo; el colector pagina respetando el máximo del servicio.

## Fuentes

Las fuentes están declaradas en `config/sources.json`. El registro inicial
incluye:

| Fuente | Uso | Estado inicial |
| --- | --- | --- |
| CRIM Parcelario 2018 | polígonos e ID catastral | habilitada |
| Census ACS 2024 PR | contexto municipal | habilitada |
| OpenStreetMap | servicios y entorno | deshabilitada hasta configurar carga responsable |

Para agregar un portal HTML, primero revisar términos y licencia. Luego declarar
una fuente `public_html_jsonld` con `terms_approved: true`. El colector valida
también `robots.txt`.

## Dataset y entrenamiento

El primer dataset generado contiene columnas:

```text
query, property_id, property_text, label, split, generation_method
```

Es un bootstrap con etiquetas débiles. Debe revisarse con Kelvin antes de
entrenar el modelo de producción.

Subirlo como dataset privado:

```bash
export HF_TOKEN=...
uv run scripts/push_dataset.py
```

Entrenamiento local:

```bash
export HF_TOKEN=...
uv run training/train_reranker.py \
  --hub-model-id Beor/smarlin-pr-reranker
```

El entrenamiento usa
`tomaarsen/Qwen3-Reranker-0.6B-seq-cls`, reporta métricas a Trackio y guarda el
resultado en un repositorio privado de Hugging Face.

Para Hugging Face Jobs, publicar primero este script en un repositorio accesible
y ejecutarlo mediante su URL; los jobs remotos no pueden leer rutas locales.

## Servicio de inferencia

```bash
export MODEL_ID=Beor/smarlin-pr-reranker
docker build -t smarlin-pr-reranker serving
docker run --rm -p 8000:8000 \
  -e MODEL_ID="$MODEL_ID" \
  smarlin-pr-reranker
```

El contrato y el ejemplo de Next.js están en
[`docs/INTEGRATION.md`](docs/INTEGRATION.md).

## Pruebas

```bash
PYTHONPATH=src python -m unittest discover -s tests -v
```

Las pruebas no acceden a Internet: simulan las respuestas externas para validar
paginación, procedencia, robots, normalización, almacenamiento y dataset.

## Próximas etapas

1. auditar y añadir fuentes públicas específicas;
2. ejecutar la ingesta completa del CRIM;
3. enriquecer parcelas con riesgos y puntos de interés;
4. revisar 1.000–5.000 pares con un broker;
5. entrenar y medir el reranker;
6. desplegar el endpoint privado y conectarlo con Smarlin.

