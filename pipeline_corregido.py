"""Auditoría reproducible. Ejecutar con Python 3 desde cualquier directorio."""
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.model_selection import GroupShuffleSplit, train_test_split
from sklearn.preprocessing import StandardScaler

DATOS = Path(__file__).with_name("datos_vigas_test08.csv")
VARIABLES = ["L_m", "b_m", "h_m", "E_Pa", "P_N"]


def ids(filas):
    return " ".join(sorted(filas))


def main():
    df = pd.read_csv(DATOS)
    grupos = df["beam_id"]
    assert len(df) == 60 and grupos.nunique() == 12
    assert grupos.value_counts().eq(5).all()
    assert not df.duplicated(["beam_id", "case_id"]).any()
    assert df.groupby("beam_id")[["L_m", "b_m", "h_m", "E_Pa"]].nunique().eq(1).all().all()

    # Reproducir la selección de filas del original para medir el solapamiento.
    a, b = train_test_split(grupos, test_size=0.2, random_state=7)
    comunes = set(a) & set(b)
    print(f"Original: {len(a)}/{len(b)} filas; {len(comunes)} vigas compartidas: {ids(comunes)}")

    split = GroupShuffleSplit(n_splits=1, test_size=0.2, random_state=7)
    i, j = next(split.split(df, groups=grupos))
    train, test = df.iloc[i], df.iloc[j]
    gt, ge = set(train.beam_id), set(test.beam_id)
    assert gt.isdisjoint(ge), f"Fuga entre grupos: {ids(gt & ge)}"
    assert gt | ge == set(grupos)
    print(f"Train ({len(train)} filas): {ids(gt)}")
    print(f"Test ({len(test)} filas): {ids(ge)}")
    print("Intersección train/test: 0 vigas. Cobertura: 12/12.")

    x_train, x_test = train[VARIABLES], test[VARIABLES]
    scaler = StandardScaler().fit(x_train)
    z_train, z_test = scaler.transform(x_train), scaler.transform(x_test)
    assert scaler.n_samples_seen_ == len(train)
    np.testing.assert_allclose(scaler.mean_, x_train.mean())
    np.testing.assert_allclose(scaler.var_, x_train.var(ddof=0))
    assert np.isfinite(z_train).all() and np.isfinite(z_test).all()
    print(f"Escalador: {scaler.n_samples_seen_} filas; media y varianza verificadas en train.")
    print(f"Media de L (m): train={scaler.mean_[0]:.6f}; global={df.L_m.mean():.6f}")

    # Referencia sin parámetros ajustados. Solo la comparación final usa etiquetas.
    inercia = test.b_m * test.h_m**3 / 12
    flecha_mm = 1000 * test.P_N * test.L_m**3 / (3 * test.E_Pa * inercia)
    errores = (flecha_mm - test.delta_mm).abs()
    for viga, mae in errores.groupby(test.beam_id).mean().items():
        print(f"MAE Euler-Bernoulli {viga}: {mae:.6f} mm")
    print(f"MAE Euler-Bernoulli test: {errores.mean():.6f} mm")


if __name__ == "__main__":
    main()
