"""Fit and audit the two CatMAP-style transition-state scaling relations."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Iterable

import numpy as np

from config import CATMAP_FORMATION_E_EV


@dataclass(frozen=True)
class LinearFit:
    name: str
    slope: float
    intercept_eV: float
    rmse_eV: float
    loo_rmse_eV: float
    max_abs_residual_eV: float
    r_squared: float
    covariance: list[list[float]]
    metals: list[str]
    residuals_eV: dict[str, float]
    loo_residuals_eV: dict[str, float]

    def predict(self, descriptor_eV: float) -> float:
        return self.slope * float(descriptor_eV) + self.intercept_eV

    def to_dict(self) -> dict:
        return asdict(self)


def _fit(name: str, rows: Iterable[tuple[str, float, float]]) -> LinearFit:
    data = list(rows)
    metals = [row[0] for row in data]
    x = np.asarray([row[1] for row in data], dtype=float)
    y = np.asarray([row[2] for row in data], dtype=float)
    design = np.column_stack([x, np.ones_like(x)])
    beta, _, _, _ = np.linalg.lstsq(design, y, rcond=None)
    predicted = design @ beta
    residual = y - predicted
    dof = max(len(y) - 2, 1)
    sigma2 = float(np.dot(residual, residual) / dof)
    covariance = sigma2 * np.linalg.pinv(design.T @ design)
    loo_residuals: dict[str, float] = {}
    for index, metal in enumerate(metals):
        mask = np.arange(len(y)) != index
        loo_beta, _, _, _ = np.linalg.lstsq(design[mask], y[mask], rcond=None)
        loo_residuals[metal] = float(y[index] - design[index] @ loo_beta)
    ss_total = float(np.dot(y - y.mean(), y - y.mean()))
    return LinearFit(
        name=name,
        slope=float(beta[0]),
        intercept_eV=float(beta[1]),
        rmse_eV=float(np.sqrt(np.mean(residual**2))),
        loo_rmse_eV=float(
            np.sqrt(np.mean(np.asarray(list(loo_residuals.values())) ** 2))
        ),
        max_abs_residual_eV=float(np.max(np.abs(residual))),
        r_squared=1.0 - float(np.dot(residual, residual)) / ss_total,
        covariance=covariance.tolist(),
        metals=metals,
        residuals_eV={metal: float(value) for metal, value in zip(metals, residual)},
        loo_residuals_eV=loo_residuals,
    )


def fit_relations() -> dict[str, LinearFit]:
    table = CATMAP_FORMATION_E_EV
    o_co_metals = sorted(set(table["TS_O_CO"]) & set(table["O"]) & set(table["CO"]))
    o_o_metals = sorted(set(table["TS_O_O"]) & set(table["O"]))
    o_co = _fit(
        "TS(O-CO) = slope * [E(O*) + E(CO*)] + intercept",
        (
            (metal, table["O"][metal] + table["CO"][metal], table["TS_O_CO"][metal])
            for metal in o_co_metals
        ),
    )
    o_o = _fit(
        "TS(O-O) = slope * [2 E(O*)] + intercept",
        (
            (metal, 2.0 * table["O"][metal], table["TS_O_O"][metal])
            for metal in o_o_metals
        ),
    )
    return {"O_CO": o_co, "O_O": o_o}


def literature_adsorption_energies(metal: str) -> dict[str, float]:
    table = CATMAP_FORMATION_E_EV
    return {
        "CO": float(table["CO"][metal] - table["gas"]["CO"]),
        "O": float(table["O"][metal] - 0.5 * table["gas"]["O2"]),
    }


def bootstrap_relations(
    rng: np.random.Generator,
    count: int,
) -> list[dict[str, tuple[float, float]]]:
    """Pairs bootstrap of source-metal rows; returns slope/intercept samples."""

    table = CATMAP_FORMATION_E_EV
    definitions = {
        "O_CO": [
            (table["O"][m] + table["CO"][m], table["TS_O_CO"][m])
            for m in sorted(set(table["TS_O_CO"]) & set(table["O"]) & set(table["CO"]))
        ],
        "O_O": [
            (2.0 * table["O"][m], table["TS_O_O"][m])
            for m in sorted(set(table["TS_O_O"]) & set(table["O"]))
        ],
    }
    output: list[dict[str, tuple[float, float]]] = []
    while len(output) < count:
        sample: dict[str, tuple[float, float]] = {}
        valid = True
        for name, rows in definitions.items():
            indices = rng.integers(0, len(rows), size=len(rows))
            x = np.asarray([rows[index][0] for index in indices], dtype=float)
            y = np.asarray([rows[index][1] for index in indices], dtype=float)
            if np.ptp(x) < 1.0e-8:
                valid = False
                break
            slope, intercept = np.polyfit(x, y, 1)
            sample[name] = (float(slope), float(intercept))
        if valid:
            output.append(sample)
    return output

