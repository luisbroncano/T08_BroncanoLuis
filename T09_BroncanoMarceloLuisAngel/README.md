# T09 — Auditoría y limpieza de datos estructurales (Unidad 4)

**Estudiante:** Luis Angel Broncano Marcelo  
**Carrera:** Ingeniería Civil en Obras Civiles — Universidad de Santiago de Chile  
**Fecha:** 10 de diciembre de 2026

## Evidencia publicada

Este directorio reúne el código fuente y los archivos de datos para reproducir la auditoría solicitada en el Test 2 U4.

- `datos_calidad_test09.csv`: archivo original, preservado sin modificaciones.
- `datos_limpios.csv`: salida homogénea con una única columna de deflexión `delta_mm`.
- `inicio_auditoria.py`: procedimiento reproducible de auditoría y generación de salidas.
- `reporte_calidad.json`: política, conteos y filas rechazadas.
- `particiones.json`: particiones por `beam_id` y verificación de intersecciones.
- `auditoria_filas.csv`: trazabilidad por fila.
- `informe.tex` y `referencias.bib`: fuentes del informe técnico.

El PDF y el ZIP son los productos de evidencia para Moodle y se mantienen como archivos de entrega separados.

## Reproducción

Instalar dependencias y ejecutar en este directorio:

```bash
python -m pip install pandas numpy
python inicio_auditoria.py
```

El script genera los archivos limpios y los reportes JSON/CSV; no imputa mediciones ni entrena una red.

## Resultado auditado

- Filas originales: **71**; filas limpias: **67**.
- Filas rechazadas únicas: **4**.
- Deflexiones válidas convertidas de m a mm: **7**.
- Vigas independientes: **14**, particionadas 10/2/2 (train/validation/test), sin intersecciones.
- La partición de validation y test es pequeña y no sustenta estimaciones estadísticas estables.

El campo `origen` identifica los datos como `sintetico_analitico_con_cortante`. No se atribuyen a ensayos reales ni a una ejecución ANSYS/MAPDL. Se declara el uso de IA en el informe, sin emplearla como validación numérica.
