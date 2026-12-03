# Test 08 · Diagnóstico de fuga de información
Luis Ángel Broncano Marcelo · Herramientas Computacionales para Ingeniería II · USACH

## Reproducir el análisis
Desde la carpeta extraída, con Python 3.12 (ejecución verificada con 3.12.16):

```sh
python -m pip install -r requirements.txt
python pipeline_corregido.py > salida_nueva.txt
python -c "from pathlib import Path; assert Path('salida_control.txt').read_text(encoding='utf-8').splitlines() == Path('salida_nueva.txt').read_text(encoding='utf-8').splitlines()"
```

Ejecutar Python en modo normal para mantener activas las aserciones. El CSV es el insumo sintético original. El archivo pipeline_para_auditar.py conserva el procedimiento defectuoso para comparación. El script corregido usa la semilla 7 para ambas particiones y verifica grupos, claves, cobertura, escalamiento y valores finitos. El MAE compara las etiquetas del test con una referencia analítica fija, calculada en unidades físicas.

## Informe
T08_BroncanoLuis.tex, main_sections.tex y bibfile.bib son las fuentes del PDF incluido. La adaptación conserva el formato carta, márgenes, título, afiliación, resumen, secciones y citas autor–año de la plantilla suministrada. Usa natbib y BibTeX para la bibliografía. Compilar con pdfLaTeX y BibTeX mediante:

```sh
latexmk -pdf T08_BroncanoLuis.tex
```

## Commit de la entrega
COMMIT.txt identifica el commit que contiene las fuentes, los datos, la salida y el PDF. El PDF adjunto por separado es idéntico al incluido en el ZIP. El archivo entrega.bundle conserva el objeto Git original para recuperar la misma revisión y publicarla en el repositorio de la asignatura. Para comprobarla:

```sh
git clone entrega.bundle verificacion
git -C verificacion rev-parse HEAD
```

El resultado debe coincidir con COMMIT.txt. El cuestionario individual se responde por separado en Moodle.
