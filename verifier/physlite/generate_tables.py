#!/usr/bin/env python3
"""Generate `_tables.py` for PhysLite from reference data that exists on this machine.

PhysLite itself must stay zero-dependency and instantaneous, so it carries its
reference curves as literal Python. Those literals must not be typed from memory.
This generator derives them from the ASTM G173-03 reference spectrum that ships
inside the Solcore checkout the accepted verifier set already uses, records that
file's SHA-256, and re-derives two curves that PhysLite treats as hard bounds:

  photon_flux_above_gap(Eg)  photons per m^2 per s available to a cell with gap Eg
  sq_efficiency_limit(Eg)    Shockley-Queisser detailed-balance efficiency limit

The second is computed here, not quoted. Its peak is compared against the value
every textbook reports (33.7 % near 1.34 eV) purely as a check that this code is
right; if that check fails the generator refuses to write a table.

Run with any Python 3 that has numpy available, e.g. the Solcore venv:
    python3 generate_tables.py
"""

from __future__ import annotations

import hashlib
import math
import os
import sys

SPECTRUM = os.environ.get(
    "PHYSROUTE_ASTMG173_CSV",
    os.path.join(os.environ.get("PHYSROUTE_WORKSPACES_ROOT", ".."),
                 "solcore", "upstream", "solcore5", "solcore", "light_source", "astmg173.csv"))

H = 6.62607015e-34        # J s, exact
C = 2.99792458e8          # m/s, exact
Q = 1.602176634e-19       # C, exact
KB = 1.380649e-23         # J/K, exact
T_CELL = 298.15           # K. Standard Test Conditions, and the temperature at which the
                          # 33.7 % literature value is quoted (Ruehle 2016). Computing at
                          # 300 K made every bound about 0.08 percentage points too tight,
                          # in the direction that refutes correct claims.

EG_MIN, EG_MAX, EG_STEP = 0.30, 4.00, 0.01


def read_spectrum(path: str) -> tuple[list[float], list[float], str]:
    """Return wavelengths in nm, global-tilt irradiance in W/m^2/nm, and the file hash."""
    with open(path, "rb") as fh:
        raw = fh.read()
    digest = hashlib.sha256(raw).hexdigest()
    lines = raw.decode("utf-8").splitlines()
    lam, irr = [], []
    for line in lines:
        parts = line.split(",")
        if len(parts) < 3:
            continue
        try:
            w = float(parts[0])
            g = float(parts[2])
        except ValueError:
            continue          # the two header lines
        lam.append(w)
        irr.append(g)
    if len(lam) < 1000:
        raise SystemExit(f"only {len(lam)} spectral points parsed from {path}")
    return lam, irr, digest


def trapz(y: list[float], x: list[float]) -> float:
    total = 0.0
    for i in range(1, len(x)):
        total += 0.5 * (y[i] + y[i - 1]) * (x[i] - x[i - 1])
    return total


def cumulative_photon_flux(lam_nm: list[float], irr: list[float]) -> tuple[list[float], list[float]]:
    """Photon flux per nm, and its cumulative integral from the short-wavelength end.

    Photon energy at wavelength lambda is hc/lambda, so the spectral photon flux is
    I(lambda) * lambda / (h c). Integrating from 280 nm up to hc/Eg gives every photon
    a cell of gap Eg can absorb.
    """
    flux = [i * (w * 1e-9) / (H * C) for w, i in zip(lam_nm, irr)]   # photons/m^2/s/nm
    cum = [0.0]
    for k in range(1, len(lam_nm)):
        cum.append(cum[-1] + 0.5 * (flux[k] + flux[k - 1]) * (lam_nm[k] - lam_nm[k - 1]))
    return flux, cum


def interp(x: float, xs: list[float], ys: list[float]) -> float:
    if x <= xs[0]:
        return ys[0]
    if x >= xs[-1]:
        return ys[-1]
    lo, hi = 0, len(xs) - 1
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if xs[mid] <= x:
            lo = mid
        else:
            hi = mid
    span = xs[hi] - xs[lo]
    if span == 0:
        return ys[lo]
    frac = (x - xs[lo]) / span
    return ys[lo] + frac * (ys[hi] - ys[lo])


def blackbody_photon_flux_above(eg_eV: float, temperature: float) -> float:
    """Hemispherical blackbody photon emission above eg, photons per m^2 per s.

    N = 2 pi / (h^3 c^2) * integral_{Eg}^{inf} E^2 / (exp(E/kT) - 1) dE
    Evaluated by the exponential series, which converges quickly because
    Eg / kT is of order 40 at room temperature.
    """
    kT = KB * temperature
    x0 = eg_eV * Q / kT
    total = 0.0
    for n in range(1, 60):
        # integral_{x0}^{inf} x^2 e^{-n x} dx
        term = math.exp(-n * x0) * (x0 * x0 / n + 2.0 * x0 / n ** 2 + 2.0 / n ** 3)
        total += term
        if term < 1e-18 * max(total, 1e-300):
            break
    return 2.0 * math.pi * (kT ** 3) / (H ** 3 * C ** 2) * total


def sq_efficiency(eg_eV: float, jsc_A_per_m2: float, total_irradiance: float) -> tuple[float, float, float]:
    """Detailed-balance efficiency limit, and the voltage and current at the maximum.

    Radiative limit: unity absorptivity above the gap, unity collection, and the only
    recombination channel is radiative emission into the front hemisphere.
    """
    j0 = Q * blackbody_photon_flux_above(eg_eV, T_CELL)
    if j0 <= 0.0 or jsc_A_per_m2 <= 0.0:
        return 0.0, 0.0, 0.0
    vt = KB * T_CELL / Q
    voc = vt * math.log(jsc_A_per_m2 / j0 + 1.0)

    def power(v: float) -> float:
        return v * (jsc_A_per_m2 - j0 * (math.exp(v / vt) - 1.0))

    lo, hi = 0.0, voc
    for _ in range(200):                       # golden-section on a unimodal P(V)
        a = lo + 0.381966 * (hi - lo)
        b = hi - 0.381966 * (hi - lo)
        if power(a) < power(b):
            lo = a
        else:
            hi = b
    vmp = 0.5 * (lo + hi)
    pmax = power(vmp)
    return pmax / total_irradiance, vmp, pmax / vmp if vmp > 0 else 0.0


def main() -> int:
    if not os.path.isfile(SPECTRUM):
        raise SystemExit(f"reference spectrum not found: {SPECTRUM}")
    lam, irr, digest = read_spectrum(SPECTRUM)
    total_irradiance = trapz(irr, lam)
    _, cum = cumulative_photon_flux(lam, irr)

    # A spectrum that does not integrate to the documented AM1.5G constant is not AM1.5G.
    if not (995.0 <= total_irradiance <= 1005.0):
        raise SystemExit(f"integrated irradiance {total_irradiance:.2f} W/m^2 is not AM1.5G")

    egs, fluxes, etas = [], [], []
    n = int(round((EG_MAX - EG_MIN) / EG_STEP)) + 1
    for i in range(n):
        eg = EG_MIN + i * EG_STEP
        lam_cut = H * C / (eg * Q) * 1e9                       # nm
        flux = interp(lam_cut, lam, cum)                       # photons/m^2/s above the gap
        jsc = Q * flux                                         # A/m^2 at unity EQE
        eta, _, _ = sq_efficiency(eg, jsc, total_irradiance)
        egs.append(round(eg, 4))
        fluxes.append(flux)
        etas.append(eta)

    # A BOUND table must never be interpolated in the tight direction. The AM1.5G photon
    # flux has steps at the atmospheric absorption bands -- the O2-A band at 760 nm sits at
    # 1.6335 eV, inside the gap window used for perovskite top cells -- and a straight
    # chord across a 10 meV grid interval cut up to 0.18 % BELOW the true curve there,
    # which is 1800 times the law's own tolerance and refutes correct claims. Each grid
    # point is therefore raised to the maximum of the true curve over its neighbourhood,
    # so linear interpolation is guaranteed to be an upper envelope.
    fine = max(1, int(round(EG_STEP / 0.0005)))
    envelope_flux = list(fluxes)
    envelope_eta = list(etas)
    for i, eg in enumerate(egs):
        lo = eg - EG_STEP if i > 0 else eg
        hi = eg + EG_STEP if i < len(egs) - 1 else eg
        for j in range(2 * fine + 1):
            probe = lo + (hi - lo) * j / (2 * fine)
            if probe < EG_MIN or probe > EG_MAX:
                continue
            lam_p = H * C / (probe * Q) * 1e9
            f_p = interp(lam_p, lam, cum)
            e_p, _, _ = sq_efficiency(probe, Q * f_p, total_irradiance)
            envelope_flux[i] = max(envelope_flux[i], f_p)
            envelope_eta[i] = max(envelope_eta[i], e_p)
    fluxes, etas = envelope_flux, envelope_eta

    peak = max(range(len(etas)), key=lambda i: etas[i])
    peak_eta, peak_eg = etas[peak], egs[peak]
    # Self-check against the universally reported Shockley-Queisser maximum. This is a
    # test of this generator, not a value copied into the table.
    if not (0.330 <= peak_eta <= 0.342 and 1.30 <= peak_eg <= 1.40):
        raise SystemExit(f"detailed-balance peak {peak_eta:.4f} at {peak_eg:.2f} eV does not "
                         f"reproduce the known 33.7 % near 1.34 eV; refusing to emit a table")

    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_tables.py")
    with open(out, "w", encoding="utf-8") as fh:
        fh.write('"""Reference curves for PhysLite. GENERATED — do not edit by hand.\n\n')
        fh.write("Produced by generate_tables.py from the ASTM G173-03 reference spectrum\n")
        fh.write("bundled with the Solcore checkout in this repository.\n\n")
        fh.write(f"  source            {SPECTRUM}\n")
        fh.write(f"  source sha256     {digest}\n")
        fh.write(f"  spectral points   {len(lam)} from {lam[0]:.1f} to {lam[-1]:.1f} nm\n")
        fh.write(f"  integrated AM1.5G {total_irradiance:.4f} W/m^2\n")
        fh.write(f"  cell temperature  {T_CELL:.1f} K\n")
        fh.write(f"  detailed-balance peak {peak_eta * 100:.2f} % at {peak_eg:.2f} eV\n")
        fh.write("  the two curves are UPPER ENVELOPES: each grid point carries the\n")
        fh.write("  maximum of the true curve over its neighbourhood, so linear\n")
        fh.write("  interpolation can never fall below the real bound\n")
        fh.write('"""\n\n')
        fh.write(f"SPECTRUM_SOURCE = {SPECTRUM!r}\n")
        fh.write(f"SPECTRUM_SHA256 = {digest!r}\n")
        fh.write(f"TOTAL_IRRADIANCE_W_PER_M2 = {total_irradiance!r}\n")
        fh.write(f"CELL_TEMPERATURE_K = {T_CELL!r}\n")
        fh.write(f"SQ_PEAK = ({peak_eta!r}, {peak_eg!r})\n\n")
        fh.write("# bandgap in eV\n")
        fh.write("BANDGAP_eV = [\n")
        for i in range(0, len(egs), 10):
            fh.write("    " + ", ".join(f"{v!r}" for v in egs[i:i + 10]) + ",\n")
        fh.write("]\n\n")
        fh.write("# photons per m^2 per s with energy above the gap, AM1.5G\n")
        fh.write("PHOTON_FLUX_ABOVE_GAP = [\n")
        for i in range(0, len(fluxes), 5):
            fh.write("    " + ", ".join(f"{v!r}" for v in fluxes[i:i + 5]) + ",\n")
        fh.write("]\n\n")
        fh.write("# Shockley-Queisser detailed-balance efficiency limit, fraction not percent\n")
        fh.write("SQ_EFFICIENCY_LIMIT = [\n")
        for i in range(0, len(etas), 5):
            fh.write("    " + ", ".join(f"{v!r}" for v in etas[i:i + 5]) + ",\n")
        fh.write("]\n")

    print(f"wrote {out}")
    print(f"  AM1.5G integrated irradiance {total_irradiance:.4f} W/m^2")
    print(f"  detailed-balance peak {peak_eta * 100:.3f} % at {peak_eg:.2f} eV")
    for eg in (1.12, 1.34, 1.42, 1.70):
        i = min(range(len(egs)), key=lambda k: abs(egs[k] - eg))
        print(f"  Eg={egs[i]:.2f} eV  Jsc_max={Q * fluxes[i] / 10:.2f} mA/cm^2  "
              f"eta_max={etas[i] * 100:.2f} %")
    return 0


if __name__ == "__main__":
    sys.exit(main())
