# Integración con Smarlin

El índice y el modelo viven fuera de la aplicación principal. Smarlin consume
solo dos contratos:

1. una búsqueda candidata en la base de datos;
2. un endpoint privado que ordena hasta 100 candidatos.

## Flujo recomendado

1. Next.js interpreta filtros duros: presupuesto, compra/alquiler, municipio y
   tipo de propiedad.
2. Supabase devuelve 30–100 candidatos mediante filtros y similitud vectorial.
3. La API Route envía `query + candidate.text` al endpoint del reranker.
4. Smarlin combina el score del modelo con restricciones verificables.

No se envía toda la base al modelo y el token de Hugging Face nunca se expone
al navegador.

## Contrato del endpoint

Solicitud:

```json
{
  "query": "Casa tranquila cerca de la playa por menos de $300,000",
  "properties": [
    {
      "id": "pr:parcel:123",
      "text": "Casa en Cabo Rojo | 3 habitaciones | riesgo de inundación bajo"
    }
  ]
}
```

Respuesta:

```json
{
  "model": "Beor/smarlin-pr-reranker",
  "results": [
    {"propertyId": "pr:parcel:123", "score": 0.941}
  ]
}
```

## Ejemplo de API Route en Next.js

```ts
export async function POST(request: Request) {
  const { query, candidates } = await request.json();

  const response = await fetch(`${process.env.SMARLIN_RERANKER_URL}/rank`, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${process.env.HF_TOKEN}`,
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      query,
      properties: candidates.map((property: any) => ({
        id: property.id,
        text: property.searchable_text,
      })),
    }),
  });

  if (!response.ok) {
    throw new Error(`Reranker failed: ${response.status}`);
  }

  return Response.json(await response.json());
}
```

Variables privadas:

```dotenv
SMARLIN_RERANKER_URL=https://your-private-endpoint
HF_TOKEN=hf_...
```

Nunca usar el prefijo `NEXT_PUBLIC_` para estas variables.

