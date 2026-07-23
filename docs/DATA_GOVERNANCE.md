# Gobierno de datos

## Principios

- Que una página sea pública no implica permiso automático para extracción
  masiva o entrenamiento.
- Cada registro conserva fuente, URL, fecha, licencia/condiciones, atribución y
  hash del contenido original.
- No se evaden autenticación, CAPTCHA, bloqueos ni límites de velocidad.
- No se recopilan teléfonos, correos u otros datos personales de vendedores.
- Las fotografías no se descargan por defecto.
- Las bajas o correcciones de una fuente deben propagarse al índice.

## Estados aceptados

Una fuente solo se ejecuta si:

- es una API oficial o tiene licencia abierta; y
- sus condiciones fueron revisadas; y
- está habilitada explícitamente en `config/sources.json`.

Para HTML público también se requiere:

- aprobación explícita en el registro;
- permiso de `robots.txt`;
- extracción limitada a metadatos estructurados que la fuente permita reutilizar.

## Calidad

Los pares generados automáticamente son `weak supervision`. Antes de entrenar
un modelo de producción se debe:

1. revisar una muestra estratificada por municipio;
2. corregir falsos positivos y negativos;
3. separar propiedades por ID antes de dividir train/validation;
4. medir NDCG@10, MRR@10 y Recall@10;
5. documentar fecha de corte y cobertura.

