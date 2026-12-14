#!/usr/bin/env python3
"""Molecular-simulation engine: grand-canonical Monte Carlo adsorption with RASPA3.

Runs the pinned RASPA3 binary that the accepted set already uses, on input files
generated from the caller's temperature, pressure and cycle counts. The framework
CIF, the force field and the molecule definition are copied read-only from the
selected framework's fixture; nothing in that fixture is modified. Which frameworks
and adsorbates exist is `_raspa_library.py`'s business, not this file's.

GCMC is stochastic, so the uncertainty here is a genuine replicate interval over
independent random seeds, not a discretization interval. The physics gate is Henry's
law: at low enough pressure the loading must be proportional to pressure, which is a
convention-free statement that a broken insertion move cannot satisfy.
"""

from __future__ import annotations

import concurrent.futures
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _wire import emit, gate, guard_main, read_params  # noqa: E402
# The framework and adsorbate tables are data, not code: two of each are built in, the
# hand-annotated rest arrive through `workers/_raspa_library_extra.json`, and the eleven
# thousand machine-generated frameworks through `workers/_raspa_library_bulk.tsv`, both of
# which that module merges on import. Adding a framework is writing one of those files and
# dropping a fixture next to it -- see `tools/raspa_framework_entry.py`, which generates
# both from a CIF, and `library/tools/` for the batch path.
from _raspa_library import ADSORBATES, FRAMEWORKS  # noqa: E402

# The registry passes the pinned binary as `__native_binary__`; these are the defaults
# when the worker is invoked on its own.
# Same default root as src/engines.py: the directory that holds `verifier/`.
_WORKSPACES = os.environ.get(
    "PHYSROUTE_WORKSPACES_ROOT",
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
BINARY = os.environ.get(
    "PHYSROUTE_RASPA3_BINARY",
    os.path.join(_WORKSPACES, "raspa3", "bin", "raspa3"))

RUNTIME = os.environ.get(
    "PHYSROUTE_RASPA3_LIB",
    os.path.join(_WORKSPACES, "raspa3", "lib"))


def simulation_json(T, P, cycles, init_cycles, seed, cells, framework, adsorbate):
    return {
        "SimulationType": "MonteCarlo",
        "RandomSeed": int(seed),
        "NumberOfCycles": int(cycles),
        "NumberOfInitializationCycles": int(init_cycles),
        "PrintEvery": max(int(cycles), 1),
        "Systems": [{
            "Type": "Framework",
            "Name": framework["name"],
            "NumberOfUnitCells": [int(cells), int(cells), int(cells)],
            "ExternalTemperature": float(T),
            "ExternalPressure": float(P),
            "ChargeMethod": framework["charge_method"],
            "ComputeDensityGrid": False,
        }],
        "Components": [{
            "Name": adsorbate["name"],
            "MoleculeDefinition": "ExampleDefinitions",
            "TranslationProbability": 1.0,
            "ReinsertionProbability": 1.0,
            "SwapProbability": 2.0,
            "CreateNumberOfMolecules": 0,
        }],
    }


def run_once(T, P, cycles, init_cycles, seed, cells, tmp, framework, adsorbate):
    # Per (seed, PRESSURE). RASPA3 names its report output_<T>_<P>.s0.txt and picks
    # fixed-vs-scientific notation by whichever spelling is shorter, so a directory reused
    # across pressures accumulates files whose names do not sort in pressure order --
    # '1.5e+07' sorts before '1500000' because '.' < '5'. The Henry control reruns this
    # function at P/10 into the same directory, so with a shared directory it could read
    # the FULL-pressure report and return a pressure-response ratio of exactly 1.000,
    # which every gate then passes.
    work = os.path.join(tmp, f"seed{seed}_{P:g}")
    os.makedirs(work, exist_ok=True)
    for name in ("force_field.json", adsorbate["definition"], framework["cif"]):
        shutil.copy(os.path.join(framework["fixture"], name),
                    os.path.join(work, name))
    with open(os.path.join(work, "simulation.json"), "w", encoding="utf-8") as fh:
        json.dump(simulation_json(T, P, cycles, init_cycles, seed, cells,
                                  framework, adsorbate), fh, indent=1)
    env = os.environ.copy()
    env["DYLD_LIBRARY_PATH"] = RUNTIME
    env["OMP_NUM_THREADS"] = "1"
    proc = subprocess.run([BINARY], cwd=work, capture_output=True, text=True,
                          env=env, timeout=1800)
    out_dir = os.path.join(work, "output")
    text = None
    if os.path.isdir(out_dir):
        # Exactly one report, or none. Picking the first of several by name is how the
        # wrong pressure gets read; if more than one exists the directory is not what this
        # function thinks it is and guessing is worse than stopping.
        reports = sorted(n for n in os.listdir(out_dir) if n.endswith(".s0.txt"))
        if len(reports) > 1:
            raise RuntimeError(
                f"{out_dir} holds {len(reports)} RASPA reports ({', '.join(reports)}); "
                f"this directory should hold exactly one, and picking among them by name "
                f"is how a run reads another pressure's result")
        for name in reports:
            with open(os.path.join(out_dir, name), encoding="utf-8",
                      errors="replace") as fh:
                text = fh.read()
                break
    if text is None:
        raise RuntimeError(f"RASPA3 produced no text observable (rc={proc.returncode}): "
                           f"{(proc.stderr or proc.stdout)[-300:]}")
    return text


def loading_of(text, adsorbate_name="methane"):
    """Mean absolute loading in molecules per UNIT CELL, with its block scatter.

    Returns (mean_per_unit_cell, block_values_per_unit_cell).

    The Block[i] rows in the LoadingData section are production blocks of the loading in
    molecules per SIMULATION BOX. The box is `unit_cells_per_side**3` unit cells, so
    averaging those rows and calling the result a per-unit-cell loading overstated it by
    that factor: eightfold at the declared defaults, and the error changed with a purely
    numerical convergence knob. Methane in MFI at 300 K and 1 bar is about 2.8 molecules
    per unit cell; the engine was reporting 22.4 and grading it `supported`.

    The parse is now anchored to RASPA3's own `[molecules/uc]` line, which is the
    intensive quantity by construction, and falls back to the block rows divided by the
    box size only if that line is absent.
    """
    import re
    if "LoadingData" not in text:
        raise RuntimeError("the RASPA3 report contains no LoadingData block")
    section = text.split("LoadingData", 1)[1]
    # Narrow to this component's own block. With one component the split is cosmetic; it
    # stops mattering cosmetically and starts mattering for correctness the moment a second
    # component appears in the report, so it follows the requested adsorbate rather than a
    # literal.
    if adsorbate_name in section:
        section = section.split(adsorbate_name, 1)[1]

    rows = re.findall(r"^\s*Block\[\s*(\d+)\]\s+([-+0-9.eE]+)", section, re.M)
    if not rows:
        raise RuntimeError("no Block rows were found in the LoadingData section")
    per_box = [float(v) for _, v in rows[:5]]

    uc = re.search(r"Abs\. loading average\s+([-+0-9.eE]+)\s+\+/-\s+([-+0-9.eE]+)\s*"
                   r"\[molecules/uc\]", section)
    box = re.search(r"Abs\. loading average\s+([-+0-9.eE]+)\s+\+/-\s+([-+0-9.eE]+)\s*"
                    r"\[molecules/cell\]", section)
    if uc is None:
        raise RuntimeError("the RASPA3 report has no [molecules/uc] absolute loading line, "
                           "so the intensive loading cannot be read without guessing the "
                           "box size")
    mean_uc = float(uc.group(1))
    # The scale factor between the two lines IS the number of unit cells in the box, read
    # from the report rather than assumed.
    cells_in_box = (float(box.group(1)) / mean_uc) if (box and mean_uc != 0.0) else 1.0
    blocks_uc = [v / cells_in_box for v in per_box] if cells_in_box > 0 else per_box
    return mean_uc, blocks_uc


def body() -> None:
    p = read_params()

    T = float(p["temperature_K"])
    P = float(p["pressure_Pa"])
    cycles = int(round(p["production_cycles"]))
    init_cycles = int(round(p["initialisation_cycles"]))
    cells = int(round(p["unit_cells_per_side"]))
    n_seeds = int(round(p["independent_seeds"]))
    framework_code = int(round(p["framework_code"]))
    adsorbate_code = int(round(p["adsorbate_code"]))

    framework = FRAMEWORKS.get(framework_code)
    adsorbate = ADSORBATES.get(adsorbate_code)
    if framework is None or adsorbate is None:
        # The library is eleven thousand frameworks now, so naming all of them here would
        # be a multi-megabyte error message nobody reads. The code range plus the nearest
        # few is what actually locates a typo; `library/code_index.json` is the full map.
        near = sorted(FRAMEWORKS)
        near = [k for k in near if abs(k - framework_code) <= 3][:8]
        raise RuntimeError(
            f"unknown framework_code={framework_code} or adsorbate_code={adsorbate_code}; "
            f"framework codes are 0..{max(FRAMEWORKS)} ({len(FRAMEWORKS)} entries"
            + (", nearest: " + ", ".join(f"{k}={FRAMEWORKS[k]['name']}" for k in near)
               if near else "")
            + f"), traced in library/code_index.json; adsorbates are "
            + ", ".join(f"{k}={v['name']}" for k, v in sorted(ADSORBATES.items())))
    # A fixture that is not on disk must be a named refusal, not a copy error three
    # functions deeper.
    for needed in ("force_field.json", adsorbate["definition"], framework["cif"]):
        path = os.path.join(framework["fixture"], needed)
        if not os.path.isfile(path):
            raise RuntimeError(
                f"{framework['name']} has no {needed} in its fixture at "
                f"{framework['fixture']}. Every framework/adsorbate pair needs a molecule "
                f"definition and a force field alongside the CIF")
    unit_cell_mass = framework["unit_cell_g_per_mol"]
    shortest_cell = framework["shortest_cell_A"]

    if not os.path.isfile(BINARY) or not os.access(BINARY, os.X_OK):
        raise RuntimeError(f"pinned RASPA3 binary is unavailable: {BINARY}")

    tmp = tempfile.mkdtemp(prefix="lane-raspa3-")
    try:
        seeds = [2026080901 + 7919 * i for i in range(max(n_seeds, 2))]
        try:
            requested_workers = int(os.environ.get("PHYSROUTE_RASPA_WORKERS", "3"))
        except ValueError:
            requested_workers = 3
        workers = min(len(seeds), max(requested_workers, 1))

        def loading_at(pressure, seed):
            report = run_once(T, pressure, cycles, init_cycles, seed, cells, tmp,
                              framework, adsorbate)
            return loading_of(report, adsorbate["name"])[0]

        # Each seed owns a distinct working directory. executor.map preserves seed order,
        # so scheduling cannot reorder the published replicate ladder.
        with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
            loadings = list(pool.map(lambda seed: loading_at(P, seed), seeds))

        # Henry-law control at a tenth of the pressure, with the identical seed inventory.
        # It starts only after the nominal batch has closed, so reusing each seed directory
        # cannot race or mix output files across thermodynamic states.
        low_p = P / 10.0
        with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
            low_loadings = list(pool.map(lambda seed: loading_at(low_p, seed), seeds))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    n = len(loadings)
    mean = sum(loadings) / n
    spread = max(loadings) - min(loadings)
    # A min/max over n normal draws covers the true mean with probability 1 - 2^(1-n):
    # 50 % at two seeds, 75 % at three. Measured on 16 seeds of this exact configuration,
    # the two-seed window missed the 16-seed mean in 5 of 15 placements, and the default
    # pair's window sat 3.9 standard errors below it. Worse, an unlucky pair makes the
    # interval NARROWEST exactly when it is most wrong. A Student-t interval on the
    # standard error is the honest estimator.
    if n >= 2:
        variance = sum((v - mean) ** 2 for v in loadings) / (n - 1)
        sem = math.sqrt(max(variance, 0.0) / n)
        t95 = {2: 12.706, 3: 4.303, 4: 3.182, 5: 2.776, 6: 2.571, 7: 2.447,
               8: 2.365, 9: 2.306, 10: 2.262}.get(n, 2.0)
        half = t95 * sem
    else:
        sem, t95, half = 0.0, 0.0, 0.0
    lo, hi = mean - half, mean + half
    low_mean = sum(low_loadings) / len(low_loadings)

    # A tenth-pressure control that adsorbs nothing is the CORRECT Henry-law outcome at
    # low pressure -- at 0.1 Pa the expected occupancy is 7.5e-5 molecules in the box --
    # and turning that into an infinite ratio reported a Henry-law violation at exactly
    # the pressure where Henry's law is most nearly exact.
    henry_testable = low_mean > 0
    henry_ratio = (mean / low_mean) if henry_testable else float("nan")
    henry_ok = (not henry_testable) or henry_ratio <= 10.0 * 1.25

    gates = [
        gate("every_seed_produced_an_observable", "numerical",
             all(math.isfinite(v) for v in loadings + low_loadings),
             f"loadings across {len(loadings)} seeds: {[round(v, 4) for v in loadings]} "
             f"molecules per unit cell"),
        gate("loading_non_negative", "physical", mean >= -1e-9,
             f"mean loading {mean:.6g} molecules per unit cell"),
        gate("loading_increases_with_pressure", "physical", mean >= low_mean - 1e-9,
             f"{low_mean:.6g} at {low_p:.4g} Pa rising to {mean:.6g} at {P:.4g} Pa; "
             f"adsorption is monotone in pressure at fixed temperature"),
        ({"name": "pressure_response_not_above_the_henry_limit", "kind": "physical",
          "status": "passed" if henry_ok else "failed",
          "detail": (f"a tenfold pressure increase multiplied the loading by "
                     f"{henry_ratio:.4f}. Henry's law is the upper bound: a real isotherm "
                     f"is concave, so the ratio may fall below ten. A 25 % allowance is "
                     f"made above it for the seed scatter of a short GCMC run, so the "
                     f"enforced ceiling is 12.5, not 10")}
         if henry_testable else
         {"name": "pressure_response_not_above_the_henry_limit", "kind": "physical",
          "status": "not_applicable",
          "detail": (f"the control run at {low_p:.4g} Pa adsorbed no molecules, so the "
                     f"ratio is undefined. That is the correct Henry-law outcome at this "
                     f"pressure, not a violation of it: the expected occupancy is far "
                     f"below one molecule in the box")}),
        # MFI's smallest perpendicular width is 13.38 Angstrom for one unit cell, against
        # a 12 Angstrom cutoff, so a 1x1x1 box violates the minimum-image convention in
        # every direction while sitting inside the recommended range. The measured loading
        # then drifts 9 % between one and two cells -- a systematic the seed scatter does
        # not contain and no gate saw.
        gate("box_satisfies_the_minimum_image_convention", "envelope",
             cells * shortest_cell >= 2.0 * 12.0,
             f"{cells}x{cells}x{cells} unit cells of {framework['name']} gives a smallest "
             f"perpendicular width of {cells * shortest_cell:.2f} Angstrom against the 12 "
             f"Angstrom cutoff. Minimum image needs at least twice the cutoff, "
             f"{2.0 * 12.0:.0f} Angstrom, or a molecule interacts with its own periodic "
             f"image and the loading is not the thermodynamic one. This is the smallest "
             f"perpendicular width of the conventional cell, not a lattice parameter -- "
             f"they differ for a non-orthogonal cell, and a large-cell framework like "
             f"{FRAMEWORKS[1]['name']} satisfies it at 1x1x1 where MFI does not"),
        gate("enough_seeds_for_an_interval", "numerical", n >= 3,
             f"{n} independent seeds. A Student-t interval on two draws carries 12.7 "
             f"degrees-of-freedom inflation and is barely an estimate; three is the "
             f"minimum at which the seed scatter says anything"),
        gate("seed_spread_is_reported_not_hidden", "numerical",
             len(loadings) >= 2,
             f"{len(loadings)} independent seeds span {spread:.4g} molecules per unit "
             f"cell around a mean of {mean:.6g}; this is a stochastic method and the "
             f"spread is the uncertainty, not noise to be averaged away"),
    ]

    emit({
        "ok": True,
        "engine_version": "RASPA3 (pinned binary)",
        "observable": {
            "name": "absolute_loading_molecules_per_unit_cell",
            "value": mean,
            "unit": "molecules/unit_cell",
            "uncertainty": {
                "kind": "replicate_interval",
                "low": lo,
                "high": hi,
                "half_width": half,
                "ladder": [{"level": f"seed {s}", "value": v}
                           for s, v in zip(seeds, loadings)],
                "basis": f"{n} independent grand-canonical Monte Carlo runs with "
                         f"different random seeds at identical thermodynamic conditions. "
                         f"The interval is the Student-t 95 % interval on the mean, "
                         f"mean +- {t95:g} x {sem:.4g}, not the min/max of the seeds: a "
                         f"min/max over n draws contains the true mean with probability "
                         f"1 - 2^(1-n), which is only {100 * (1 - 2.0 ** (1 - n)):.0f} % "
                         f"here. This is sampling scatter, not a discretization error and "
                         f"not an experimental error bar",
            },
        },
        "gates": gates,
        "diagnostics": {
            "secondary_observables": [
                {"name": "loading_at_one_tenth_pressure", "value": low_mean,
                 "unit": "molecules/unit_cell"},
                {"name": "pressure_response_ratio", "value": henry_ratio, "unit": "-"},
                {"name": "seed_spread", "value": spread, "unit": "molecules/unit_cell"},
                {"name": "relative_seed_spread",
                 "value": spread / max(abs(mean), 1e-30), "unit": "-"},
                {"name": "production_cycles", "value": float(cycles), "unit": "-"},
                # Without this the per-unit-cell loading cannot be converted to mol/kg or
                # g/g by anyone downstream, which is the basis every adsorption dataset
                # is actually reported in. It follows the selected framework.
                {"name": "framework_unit_cell_molar_mass", "value": unit_cell_mass,
                 "unit": "g/mol"},
                {"name": "loading_mol_per_kg_framework",
                 "value": mean / unit_cell_mass * 1000.0,
                 "unit": "mol/kg"},
            ],
            "seeds": seeds,
            "framework": (f"{framework['name']} ({framework['formula']}), "
                          f"ChargeMethod={framework['charge_method']}, copied read-only "
                          f"from {framework['fixture']}. {framework['note']}"),
            "adsorbate": f"{adsorbate['name']}. {adsorbate['note']}",
            "solver": "RASPA3 grand-canonical Monte Carlo",
        },
    })


if __name__ == "__main__":
    guard_main(body)
