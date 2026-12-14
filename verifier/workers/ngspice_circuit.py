#!/usr/bin/env python3
"""Device readout engine: native ngspice two-diode photovoltaic cell.

Runs the pinned ngspice-46 binary on a netlist generated from the caller's
device parameters and extracts Voc, Jsc, fill factor and maximum power, with a
sweep-density refinement ladder and an independent analytic cross-check.
"""

from __future__ import annotations

import math
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _wire import (emit, gate, guard_main, read_params, reference_gate,  # noqa: E402
                   refinement_uncertainty, widen_to)

K_B = 1.3806503e-23           # ngspice-46 const.h
Q_E = 1.6021918e-19           # ngspice-46 const.h (CHARGE)


def spice(value: float) -> str:
    return f"{float(value):.16g}"


TNOM_C = 27.0
TNOM_K = TNOM_C + 273.15
EG_EV = 1.11          # ngspice diode model default
XTI = 3.0             # ngspice diode model default


def ngspice_is_at(is_ref: float, n: float, t_k: float) -> float:
    """ngspice's own diode saturation-current temperature law, so the independent
    reference solves the same device the simulator does."""
    if is_ref <= 0:
        return 0.0
    vt = K_B * t_k / Q_E
    ratio = t_k / TNOM_K
    return is_ref * math.exp((ratio - 1.0) * EG_EV / (n * vt)) * ratio ** (XTI / n)


def netlist(dev: dict, vmin: float, vmax: float, step: float) -> str:
    tc = dev["T_K"] - 273.15
    lines = [
        "* physroute candidate lane: two-diode photovoltaic cell",
        f".options numdgt=15 reltol=1e-10 abstol=1e-16 vntol=1e-12 gmin=1e-18 tnom={spice(TNOM_C)}",
        f".temp {spice(tc)}",
        f".model D1MODEL D(IS={spice(dev['I01'])} N={spice(dev['n1'])} TNOM={spice(TNOM_C)})",
    ]
    if dev["I02"] > 0:
        lines.append(f".model D2MODEL D(IS={spice(dev['I02'])} N={spice(dev['n2'])} TNOM={spice(TNOM_C)})")
    lines += [
        "D1 i 0 D1MODEL",
    ]
    if dev["I02"] > 0:
        lines.append("D2 i 0 D2MODEL")
    lines += [
        f"RSH i 0 {spice(dev['Rsh_ohm'])}",
        f"IPH 0 i {spice(dev['Iph_A'])}",
        f"RS i p {spice(max(dev['Rs_ohm'], 1e-12))}",
        "VTERM 0 p 0",
        f".dc VTERM {spice(-vmax)} {spice(-vmin)} {spice(step)}",
        ".print dc v(p) i(VTERM)",
        ".end",
        "",
    ]
    return "\n".join(lines)


def parse(path: str) -> list[tuple[float, float]]:
    rows = []
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            parts = line.split()
            if len(parts) < 3:
                continue
            try:
                idx = int(parts[0])
            except ValueError:
                continue
            try:
                vals = [float(x) for x in parts[1:4]]
            except ValueError:
                continue
            if len(vals) < 3:
                continue
            _sweep, v_p, i_term = vals[0], vals[1], vals[2]
            rows.append((v_p, i_term))
    rows.sort(key=lambda r: r[0])
    return rows


def run_sweep(binary: str, dev: dict, vmin: float, vmax: float, step: float, tmp: str, tag: str):
    cir = os.path.join(tmp, f"{tag}.cir")
    out = os.path.join(tmp, f"{tag}.out")
    with open(cir, "w", encoding="utf-8") as fh:
        fh.write(netlist(dev, vmin, vmax, step))
    proc = subprocess.run([binary, "-b", "-o", out, cir], capture_output=True, text=True, timeout=300)
    if not os.path.exists(out):
        raise RuntimeError(f"ngspice produced no output ({proc.returncode}): {proc.stderr[-300:]}")
    rows = parse(out)
    if len(rows) < 10:
        raise RuntimeError(f"ngspice returned only {len(rows)} usable rows")
    # A TRUNCATED sweep is the dangerous case, not an empty one. At certain photocurrents
    # ngspice-46 aborts its operating point part-way through -- "Dynamic gmin stepping
    # failed", "timestep too small" -- and writes the rows it managed before giving up.
    # Measured at exactly 390 A/m^2: 7283 of 20001 requested points, all of them ABOVE the
    # open-circuit voltage. `extract` then found no zero crossing, fell back to
    # two-point extrapolation from V = 0.869 back to zero, and produced a short-circuit
    # current 19 times the photocurrent it had been given. The downstream gates caught it,
    # but the engine had no idea its own input file had been abandoned.
    expected = int(round((vmax - vmin) / step)) + 1
    if len(rows) < 0.9 * expected:
        raise RuntimeError(
            f"ngspice wrote {len(rows)} of {expected} requested sweep points and stopped: "
            f"the operating point failed part-way through, so the rows that exist cover "
            f"only part of the voltage range. Solver output: "
            f"{(proc.stdout or proc.stderr or '')[-300:]}")
    return rows


def extract(rows, area_m2):
    v = [r[0] for r in rows]
    j = [r[1] / area_m2 for r in rows]      # I(VTERM) flows 0 -> p, so J(0) = -Jsc
    # The sweep starts at V = 0, but ngspice may place that point at +1e-17 rather than
    # exactly zero, so bracketing alone is not enough; fall back to a two-point
    # extrapolation from the lowest-voltage samples.
    jsc = None
    for i in range(len(v)):
        if abs(v[i]) < 1e-12:
            jsc = -j[i]
            break
    if jsc is None:
        for i in range(len(v) - 1):
            if v[i] <= 0.0 <= v[i + 1] and v[i + 1] != v[i]:
                w = (0.0 - v[i]) / (v[i + 1] - v[i])
                jsc = -(j[i] + w * (j[i + 1] - j[i]))
                break
    if jsc is None and len(v) >= 2:
        order = sorted(range(len(v)), key=lambda i: abs(v[i]))[:2]
        a, b = order[0], order[1]
        if v[b] != v[a]:
            slope = (j[b] - j[a]) / (v[b] - v[a])
            jsc = -(j[a] - slope * v[a])
        else:
            jsc = -j[a]
    voc = None
    for i in range(len(v) - 1):
        if j[i] <= 0.0 <= j[i + 1] and v[i] >= 0.0:
            w = (0.0 - j[i]) / (j[i + 1] - j[i]) if j[i + 1] != j[i] else 0.0
            voc = v[i] + w * (v[i + 1] - v[i])
            break
    pmax, vmp, jmp = 0.0, float("nan"), float("nan")
    for vi, ji in zip(v, j):
        power = -vi * ji          # generated power density
        if vi >= 0 and power > pmax:
            pmax, vmp, jmp = power, vi, -ji
    ff = pmax / (voc * jsc) if (voc and jsc and voc > 0 and jsc > 0) else float("nan")
    return {"jsc": jsc, "voc": voc, "pmax": pmax, "vmp": vmp, "jmp": jmp, "ff": ff,
            "v": v, "j": j}


def body() -> None:
    p = read_params()
    binary = p.get("__native_binary__")
    if not binary or not os.path.exists(binary):
        raise RuntimeError(f"pinned ngspice binary is unavailable: {binary}")

    area_cm2 = float(p["area_cm2"])
    area_m2 = area_cm2 * 1e-4
    T = float(p["temperature_K"])
    jsc_in = float(p["photocurrent_density_A_per_m2"])
    dev = {
        "T_K": T,
        "I01": float(p["j01_A_per_m2"]) * area_m2,
        "I02": float(p["j02_A_per_m2"]) * area_m2,
        "n1": float(p["ideality_1"]),
        "n2": float(p["ideality_2"]),
        "Rsh_ohm": float(p["shunt_resistance_ohm_cm2"]) / area_cm2,
        "Rs_ohm": float(p["series_resistance_ohm_cm2"]) / area_cm2,
        "Iph_A": jsc_in * area_m2,
    }

    vt = K_B * T / Q_E
    voc_est = dev["n1"] * vt * math.log(
        max(dev["Iph_A"] / max(ngspice_is_at(dev["I01"], dev["n1"], T), 1e-300), 1.0) + 1.0)
    vmax = max(min(voc_est * 1.4 + 0.15, 5.0), 0.3)

    ladder, labels, results = [], [], []
    tmp = tempfile.mkdtemp(prefix="lane-ngspice-")
    bracket_attempts = []
    try:
        # widen the window until the sweep actually brackets the open-circuit point
        for attempt in range(4):
            probe = run_sweep(binary, dev, 0.0, vmax, vmax / 2000.0, tmp, f"probe{attempt}")
            trial = extract(probe, area_m2)
            bracket_attempts.append({"vmax": vmax, "bracketed": trial["voc"] is not None})
            if trial["voc"] is not None:
                break
            vmax = min(vmax * 2.0, 5.0)
        for n_pts, tag in ((2001, "coarse"), (8001, "medium"), (20001, "fine")):
            step = vmax / (n_pts - 1)
            rows = run_sweep(binary, dev, 0.0, vmax, step, tmp, tag)
            res = extract(rows, area_m2)
            results.append({k: res[k] for k in ("jsc", "voc", "pmax", "vmp", "jmp", "ff")})
            ladder.append(res["voc"] if res["voc"] is not None else float("nan"))
            labels.append(f"{n_pts} sweep points")
            final = res
    finally:
        import shutil
        shutil.rmtree(tmp, ignore_errors=True)

    voc = final["voc"]
    jsc = final["jsc"]
    ff = final["ff"]
    pmax = final["pmax"]

    # independent single-diode implicit Voc (ignores Rs, which does not move Voc)
    i01_t = ngspice_is_at(dev["I01"], dev["n1"], T)
    i02_t = ngspice_is_at(dev["I02"], dev["n2"], T) if dev["I02"] > 0 else 0.0

    def implicit_voc():
        lo, hi = 0.0, 5.0
        def f(V):
            i1 = i01_t * math.expm1(V / (dev["n1"] * vt))
            i2 = i02_t * math.expm1(V / (dev["n2"] * vt)) if i02_t > 0 else 0.0
            return dev["Iph_A"] - i1 - i2 - V / dev["Rsh_ohm"]
        if f(lo) < 0:
            return float("nan")
        for _ in range(200):
            mid = 0.5 * (lo + hi)
            if f(mid) > 0:
                lo = mid
            else:
                hi = mid
        return 0.5 * (lo + hi)

    voc_ref = implicit_voc()
    voc_dev = abs(voc - voc_ref) / max(abs(voc_ref), 1e-12) if voc else float("inf")

    def num(x, spec=".9g"):
        return format(x, spec) if isinstance(x, (int, float)) and math.isfinite(x) else "not extracted"

    gates = [
        gate("sweep_bracketed_open_circuit", "numerical",
             voc is not None and math.isfinite(voc),
             f"Voc={num(voc)} V after {len(bracket_attempts)} window attempt(s), "
             f"final sweep span 0..{vmax:.4g} V"),
        gate("jsc_matches_input_photocurrent", "physical",
             jsc is not None and abs(jsc - jsc_in) / max(abs(jsc_in), 1e-12) < 5e-3,
             f"extracted Jsc={num(jsc)} vs input {jsc_in:.9g} A/m^2"),
        gate("open_circuit_voltage_positive", "physical", bool(voc and voc > 0),
             f"Voc={num(voc)} V"),
        gate("fill_factor_in_unit_interval", "physical", bool(ff and 0.0 < ff < 1.0),
             f"FF={num(ff, '.6g')}"),
        gate("maximum_power_non_negative", "physical", pmax >= 0.0, f"Pmax={pmax:.6g} W/m^2"),
        gate("voc_matches_implicit_diode_equation", "physical", voc_dev < 5e-3,
             f"ngspice Voc={num(voc)} V, implicit solution={num(voc_ref)} V (relative {voc_dev:.3e})"),
        gate("sweep_density_converged", "numerical",
             all(math.isfinite(v) for v in ladder[-2:])
             and abs(ladder[-1] - ladder[-2]) / max(abs(ladder[-1]), 1e-300) < 1e-4,
             f"Voc across sweep ladder: {[f'{v:.9g}' for v in ladder]}"),
    ]

    # If the sweep never bracketed the open-circuit point, every downstream physical
    # check is meaningless; mark them not_applicable so the verdict is an honest
    # abstention rather than a claim that the physics is contradicted.
    if voc is None or not math.isfinite(voc):
        keep = {"sweep_bracketed_open_circuit", "sweep_density_converged"}
        gates = [
            g if g["name"] in keep or g["kind"] != "physical"
            else {**g, "status": "not_applicable",
                  "detail": g["detail"] + " (not evaluated: no open-circuit point was extracted)"}
            for g in gates
        ]

    unc = refinement_uncertainty(ladder, labels, "open-circuit voltage")
    widen_to(unc, voc_ref if math.isfinite(voc_ref) else None)
    gates.append(reference_gate("refinement_ladder_is_a_usable_error_estimate",
                                unc,
                                voc_ref if math.isfinite(voc_ref) else None,
                                "implicit two-diode open-circuit voltage", value=voc))

    emit({
        "ok": True,
        "engine_version": "ngspice-46 (pinned binary)",
        "observable": {
            "name": "open_circuit_voltage_V",
            "value": voc,
            "unit": "V",
            "uncertainty": unc,
        },
        "gates": gates,
        "diagnostics": {
            "secondary_observables": [
                {"name": "short_circuit_current_density", "value": jsc, "unit": "A/m^2"},
                {"name": "fill_factor", "value": ff, "unit": "-"},
                {"name": "maximum_power_density", "value": pmax, "unit": "W/m^2"},
                {"name": "voltage_at_max_power", "value": final["vmp"], "unit": "V"},
                {"name": "current_density_at_max_power", "value": final["jmp"], "unit": "A/m^2"},
                {"name": "implicit_reference_voc", "value": voc_ref, "unit": "V"},
                {"name": "thermal_voltage", "value": vt, "unit": "V"},
                {"name": "saturation_current_density_at_operating_T",
                 "value": i01_t / (area_cm2 * 1e-4), "unit": "A/m^2"},
                {"name": "efficiency_at_1000_W_per_m2", "value": pmax / 1000.0, "unit": "-"},
            ],
            "sweep_ladder": results,
            "window_attempts": bracket_attempts,
            "device_lumped": dev,
            "solver": "native ngspice-46 .dc sweep",
        },
    })


if __name__ == "__main__":
    guard_main(body)
