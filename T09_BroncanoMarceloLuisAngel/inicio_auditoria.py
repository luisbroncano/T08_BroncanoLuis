#!/usr/bin/env python3
"""Auditoria reproducible de calidad y particion por viga para el Test 09 U4.

Uso:
    python inicio_auditoria.py

Entradas (en el mismo directorio):
    datos_calidad_test09.csv

Salidas:
    datos_limpios.csv
    reporte_calidad.json
    particiones.json
    auditoria_filas.csv

No imputa datos, no entrena modelos y no genera resultados ANSYS/MAPDL.
"""
from __future__ import annotations

import json
import random
from datetime import date
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent
INPUT_CSV = BASE_DIR / "datos_calidad_test09.csv"
OUTPUT_CSV = BASE_DIR / "datos_limpios.csv"
QUALITY_JSON = BASE_DIR / "reporte_calidad.json"
SPLITS_JSON = BASE_DIR / "particiones.json"
ROW_AUDIT_CSV = BASE_DIR / "auditoria_filas.csv"

SEED = 42
SPLIT_SIZES = {"train": 10, "validation": 2, "test": 2}
REQUIRED_COLUMNS = [
    "beam_id", "case_id", "L_m", "b_m", "h_m", "E_Pa", "P_N",
    "nu", "delta_valor", "origen", "unidad_delta",
]
NUMERIC_COLUMNS = ["L_m", "b_m", "h_m", "E_Pa", "P_N", "nu", "delta_valor"]
GEOMETRY_COLUMNS = ["L_m", "b_m", "h_m"]


def json_safe(value: Any) -> Any:
    """Convierte escalares NumPy/Pandas a tipos JSON nativos."""
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        return float(value)
    if pd.isna(value):
        return None
    return value


def row_ref(row: pd.Series, data_row: int) -> dict[str, Any]:
    """Referencia filas por numero de datos (1-based) y linea fisica del CSV."""
    return {
        "fila_datos_1based": int(data_row),
        "linea_csv_con_encabezado": int(data_row + 1),
        "beam_id": json_safe(row.get("beam_id")),
        "case_id": json_safe(row.get("case_id")),
    }


def main() -> None:
    if not INPUT_CSV.exists():
        raise FileNotFoundError(f"No se encontro el CSV de entrada: {INPUT_CSV}")

    df = pd.read_csv(INPUT_CSV)
    missing_columns = sorted(set(REQUIRED_COLUMNS) - set(df.columns))
    extra_columns = sorted(set(df.columns) - set(REQUIRED_COLUMNS))
    if missing_columns:
        raise ValueError(f"Faltan columnas obligatorias: {missing_columns}")

    original_rows = len(df)
    numeric = pd.DataFrame(index=df.index)
    parse_errors: dict[str, list[int]] = {}
    non_finite: dict[str, list[int]] = {}
    for col in NUMERIC_COLUMNS:
        converted = pd.to_numeric(df[col], errors="coerce")
        parse_mask = df[col].notna() & converted.isna()
        finite_mask = converted.notna() & ~np.isfinite(converted.astype(float))
        if parse_mask.any():
            parse_errors[col] = [int(i + 1) for i in df.index[parse_mask]]
        if finite_mask.any():
            non_finite[col] = [int(i + 1) for i in df.index[finite_mask]]
        numeric[col] = converted

    missing_by_column = {str(k): int(v) for k, v in df.isna().sum().items()}
    missing_cells_total = int(df.isna().sum().sum())
    missing_row_mask = df.isna().any(axis=1)

    exact_duplicate_mask = df.duplicated(keep="first")
    repeated_key_mask = df.duplicated(subset=["beam_id", "case_id"], keep=False)
    repeated_key_groups = []
    if repeated_key_mask.any():
        for (beam, case), group in df.loc[repeated_key_mask].groupby(["beam_id", "case_id"], dropna=False):
            if len(group.drop_duplicates()) > 1:
                repeated_key_groups.append({
                    "beam_id": json_safe(beam),
                    "case_id": json_safe(case),
                    "filas_datos_1based": [int(i + 1) for i in group.index],
                    "accion": "requiere_revision_manual; no se elimina automaticamente",
                })
    if repeated_key_groups:
        raise ValueError(
            "Hay claves beam_id/case_id repetidas con contenido distinto. "
            "Se detiene el proceso para evitar eliminar mediciones en conflicto."
        )

    valid_units = {"m", "mm"}
    unit_values = set(df["unidad_delta"].dropna().astype(str).str.strip().unique())
    unknown_units = sorted(unit_values - valid_units)
    if df["unidad_delta"].isna().any() or unknown_units:
        raise ValueError(f"Unidades delta no reconocidas o faltantes: {unknown_units}")

    geometry_invalid_mask = pd.Series(False, index=df.index)
    for col in GEOMETRY_COLUMNS:
        geometry_invalid_mask |= numeric[col].notna() & (numeric[col] <= 0)
    material_invalid_mask = numeric["E_Pa"].notna() & (numeric["E_Pa"] <= 0)
    poisson_invalid_mask = numeric["nu"].notna() & ~numeric["nu"].between(-1, 0.5, inclusive="neither")
    parse_or_nonfinite_mask = pd.Series(False, index=df.index)
    for col in NUMERIC_COLUMNS:
        parse_or_nonfinite_mask |= numeric[col].isna() & df[col].notna()
        parse_or_nonfinite_mask |= ~np.isfinite(numeric[col].astype(float)) & numeric[col].notna()

    rejection_masks = {
        "duplicado_exacto_copia": exact_duplicate_mask,
        "valores_faltantes": missing_row_mask,
        "geometria_imposible": geometry_invalid_mask,
        "propiedad_material_invalida": material_invalid_mask,
        "coeficiente_poisson_invalido": poisson_invalid_mask,
        "valor_numerico_no interpretable": parse_or_nonfinite_mask,
    }
    rejected_union = pd.Series(False, index=df.index)
    for mask in rejection_masks.values():
        rejected_union |= mask
    keep_mask = ~rejected_union

    unit_series = df["unidad_delta"].astype(str).str.strip()
    factor = unit_series.map({"m": 1000.0, "mm": 1.0})
    delta_mm_all = numeric["delta_valor"] * factor

    cleaned = df.loc[keep_mask, [c for c in df.columns if c not in {"delta_valor", "unidad_delta"}]].copy()
    cleaned.insert(len(cleaned.columns), "delta_mm", delta_mm_all.loc[keep_mask].astype(float))
    cleaned.to_csv(OUTPUT_CSV, index=False, float_format="%.12g")

    audit_records = []
    for idx, row in df.iterrows():
        reasons = [name for name, mask in rejection_masks.items() if bool(mask.loc[idx])]
        audit_records.append({
            "fila_datos_1based": int(idx + 1),
            "linea_csv_con_encabezado": int(idx + 2),
            "beam_id": row.get("beam_id"),
            "case_id": row.get("case_id"),
            "unidad_delta_original": row.get("unidad_delta"),
            "delta_valor_original": row.get("delta_valor"),
            "delta_mm_calculada": (float(delta_mm_all.loc[idx]) if pd.notna(delta_mm_all.loc[idx]) else None),
            "hallazgos": ";".join(reasons),
            "decision": "rechazada" if reasons else "conservada",
        })
    pd.DataFrame(audit_records).to_csv(ROW_AUDIT_CSV, index=False)

    beam_ids = sorted(df["beam_id"].dropna().astype(str).unique().tolist())
    if len(beam_ids) != sum(SPLIT_SIZES.values()):
        raise ValueError(
            f"Se esperaban {sum(SPLIT_SIZES.values())} vigas para split 10/2/2, "
            f"pero hay {len(beam_ids)}. Revise SPLIT_SIZES y justifique la muestra."
        )
    shuffled_ids = beam_ids.copy()
    random.Random(SEED).shuffle(shuffled_ids)
    train_ids = sorted(shuffled_ids[:SPLIT_SIZES["train"]])
    validation_ids = sorted(shuffled_ids[SPLIT_SIZES["train"]:SPLIT_SIZES["train"] + SPLIT_SIZES["validation"]])
    test_ids = sorted(shuffled_ids[-SPLIT_SIZES["test"]:])
    split_ids = {"train": train_ids, "validation": validation_ids, "test": test_ids}

    intersections = {
        "train_validation": sorted(set(train_ids) & set(validation_ids)),
        "train_test": sorted(set(train_ids) & set(test_ids)),
        "validation_test": sorted(set(validation_ids) & set(test_ids)),
    }
    union_ids = set(train_ids) | set(validation_ids) | set(test_ids)
    if any(intersections.values()) or union_ids != set(beam_ids):
        raise AssertionError("La particion no es disjunta o no cubre todas las vigas.")

    split_payload = {
        "fecha_generacion": date.today().isoformat(),
        "unidad_experimental": "beam_id (viga completa; no la fila individual)",
        "metodo": "Permutacion determinista de IDs ordenados con random.Random(seed), luego asignacion 10/2/2.",
        "semilla": SEED,
        "tamano_por_vigas": SPLIT_SIZES,
        "particiones": {
            name: {
                "beam_ids": ids,
                "numero_vigas": len(ids),
                "numero_filas_limpias": int(cleaned["beam_id"].astype(str).isin(ids).sum()),
            }
            for name, ids in split_ids.items()
        },
        "intersecciones": intersections,
        "cobertura": {
            "numero_vigas_originales": len(beam_ids),
            "numero_vigas_asignadas": len(union_ids),
            "todos_los_ids_asignados_una_vez": union_ids == set(beam_ids),
        },
        "limitacion_estadistica": (
            "La particion evita fuga entre casos de una misma viga, pero validation y test "
            "contienen solo 2 vigas cada uno. Por tanto, las metricas tendrian alta variabilidad "
            "y no sustentan una estimacion estable de generalizacion a la poblacion de estructuras. "
            "La particion sirve para verificar el flujo y la ausencia de solapamiento; se requiere "
            "una muestra mayor de vigas independientes para una evaluacion robusta."
        ),
    }
    SPLITS_JSON.write_text(json.dumps(split_payload, ensure_ascii=False, indent=2), encoding="utf-8")

    reread = pd.read_csv(OUTPUT_CSV)
    after_missing_cells = int(reread.isna().sum().sum())
    after_exact_duplicates = int(reread.duplicated().sum())
    after_invalid_geometry = int(((reread["L_m"] <= 0) | (reread["b_m"] <= 0) | (reread["h_m"] <= 0)).sum())
    converted_mask = keep_mask & unit_series.eq("m")

    rejected_details = []
    for idx, row in df.loc[rejected_union].iterrows():
        reasons = [name for name, mask in rejection_masks.items() if bool(mask.loc[idx])]
        rejected_details.append({**row_ref(row, int(idx + 1)), "motivos": reasons})

    quality = {
        "actividad": "Unidad 4 - Test semanal de auditoria y limpieza de datos estructurales",
        "fecha_generacion": date.today().isoformat(),
        "archivo_entrada": INPUT_CSV.name,
        "archivo_salida": OUTPUT_CSV.name,
        "politica": {
            "faltantes": "No imputar. Rechazar la fila si falta cualquier campo de entrada requerido para interpretarla/reproducirla.",
            "duplicados": "Eliminar solo copias exactas posteriores; conservar la primera ocurrencia. Duplicados no identicos de beam_id/case_id detienen el proceso para revision manual.",
            "geometria": "Rechazar si L_m, b_m o h_m es menor o igual a cero.",
            "material": "Rechazar E_Pa menor o igual a cero y nu fuera del intervalo fisicamente admisible (-1, 0.5) para material isotropo lineal.",
            "unidades": "delta_valor se convierte a delta_mm usando unidad_delta: m x 1000; mm x 1. No se estiman factores a partir de los datos.",
            "otros": "No se eliminan observaciones por ser estadisticamente extremas; se exige valor numerico finito y unidad reconocida.",
            "deflexion_faltante": "No se rellena ni se reconstruye; se rechaza la fila.",
        },
        "conteos": {
            "filas_originales": original_rows,
            "celdas_faltantes_originales": missing_cells_total,
            "filas_con_al_menos_un_faltante": int(missing_row_mask.sum()),
            "faltantes_por_columna": missing_by_column,
            "duplicados_exactos_excedentes": int(exact_duplicate_mask.sum()),
            "filas_con_geometria_imposible": int(geometry_invalid_mask.sum()),
            "filas_con_E_Pa_invalido": int(material_invalid_mask.sum()),
            "filas_con_nu_invalido": int(poisson_invalid_mask.sum()),
            "filas_con_error_numerico": int(parse_or_nonfinite_mask.sum()),
            "unidades_originales": {str(k): int(v) for k, v in unit_series.value_counts().sort_index().items()},
            "filas_m_convertidas_a_mm_y_conservadas": int(converted_mask.sum()),
            "filas_afectadas_unicas_rechazadas": int(rejected_union.sum()),
            "filas_finales": int(keep_mask.sum()),
            "vigas_originales": int(df["beam_id"].nunique()),
            "vigas_finales": int(reread["beam_id"].nunique()),
            "celdas_faltantes_despues": after_missing_cells,
            "duplicados_exactos_despues": after_exact_duplicates,
            "filas_geometria_invalida_despues": after_invalid_geometry,
        },
        "filas_rechazadas": rejected_details,
        "conversiones_m_a_mm": [
            {
                **row_ref(df.loc[idx], int(idx + 1)),
                "delta_original_m": float(numeric.loc[idx, "delta_valor"]),
                "delta_mm": float(delta_mm_all.loc[idx]),
                "factor": 1000,
            }
            for idx in df.index[converted_mask]
        ],
        "archivos_generados": [OUTPUT_CSV.name, SPLITS_JSON.name, ROW_AUDIT_CSV.name],
        "nota_origen": (
            "La columna origen del CSV declara sintetico_analitico_con_cortante. "
            "No se atribuyen estos registros a ensayos experimentales ni a una ejecucion ANSYS/MAPDL."
        ),
        "columnas_extra_entrada": extra_columns,
        "errores_parseo_numerico": parse_errors,
        "valores_no_finitos": non_finite,
    }
    QUALITY_JSON.write_text(json.dumps(quality, ensure_ascii=False, indent=2), encoding="utf-8")

    assert len(reread) == int(keep_mask.sum())
    assert after_missing_cells == 0
    assert after_exact_duplicates == 0
    assert after_invalid_geometry == 0
    assert "delta_mm" in reread.columns
    assert "delta_valor" not in reread.columns and "unidad_delta" not in reread.columns
    assert np.isfinite(reread["delta_mm"].to_numpy(dtype=float)).all()

    print("Auditoria terminada correctamente")
    print(f"Filas originales: {original_rows}")
    print(f"Filas finales: {len(reread)}")
    print(f"Filas rechazadas unicas: {int(rejected_union.sum())}")
    print(f"Conversiones m -> mm conservadas: {int(converted_mask.sum())}")
    print(f"Vigas: {len(beam_ids)}; particion por viga train/validation/test = 10/2/2")
    print(f"Salidas: {OUTPUT_CSV.name}, {QUALITY_JSON.name}, {SPLITS_JSON.name}, {ROW_AUDIT_CSV.name}")


if __name__ == "__main__":
    main()
