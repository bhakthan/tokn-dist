#!/usr/bin/env python3
"""Offline verifier for the Solstice scientific local-compute walkthrough.

Requires Python 3.9+ and uses only the standard library. It checks:
  * the TOKN CLI receipts (toolsvc catalog, introspect modes, version);
  * independent recomputation of the synthetic datasets (quantumsci STO-3G
    integrals and FCI, drugdisc BAR/Zwanzig/Student-t, physai geometry, ridge
    fits and ISO/TS 15066 pre-audit, atmchem EPA top-day and box screening,
    batterypass OpenAPI routing and reference closure).

It does not run live model-backed `tokn agent-run --mode` calls.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Sequence, Tuple


WALKTHROUGH_ROOT = Path(__file__).resolve().parent.parent
MIN_TOKN_VERSION = (0, 3, 158)
REQUIRED_SERVICE_DOMAINS = {"physai", "drugdisc", "atmchem"}
REQUIRED_MODES = {"quantumsci", "physai", "drugdisc", "atmchem", "batterypass"}
GAS_CONSTANT_KCAL = 0.00198720425864083
BOHR_PER_ANGSTROM = 1.0 / 0.52917721067
T_CRITICAL_TOOL = 4.303
T_CRITICAL_EXACT = math.sqrt(722.0 / 39.0)
TOL = 1e-9


class VerificationError(RuntimeError):
    """A runbook assertion failed."""


def ok(tag: str, name: str, detail: str) -> None:
    print("PASS [{}] {}: {}".format(tag, name, detail))


def require(condition: bool, name: str, detail: str) -> None:
    if not condition:
        raise VerificationError("{}: {}".format(name, detail))


def confined(relative: str) -> Path:
    """Resolve a walkthrough-relative path, refusing absolute paths and traversal."""
    candidate = Path(relative)
    if candidate.is_absolute() or ".." in candidate.parts:
        raise VerificationError("refused path outside walkthrough root: {!r}".format(relative))
    resolved = (WALKTHROUGH_ROOT / candidate).resolve()
    root = WALKTHROUGH_ROOT.resolve()
    if resolved != root and root not in resolved.parents:
        raise VerificationError("refused path outside walkthrough root: {!r}".format(relative))
    return resolved


def load_json(relative: str) -> Any:
    with confined(relative).open(encoding="utf-8") as handle:
        return json.load(handle)


def load_csv(relative: str) -> List[Dict[str, Any]]:
    expected = ["site_id", "timestamp", "species", "unit", "value"]
    rows: List[Dict[str, Any]] = []
    with confined(relative).open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        require(reader.fieldnames == expected, relative, "header must be {}".format(",".join(expected)))
        for raw in reader:
            value = float(raw["value"])
            require(math.isfinite(value), relative, "non-finite value {!r}".format(raw["value"]))
            rows.append({
                "site": raw["site_id"],
                "ts": datetime.strptime(raw["timestamp"], "%Y-%m-%dT%H:%M:%SZ"),
                "species": raw["species"],
                "unit": raw["unit"],
                "value": value,
            })
    return rows


# ---------------------------------------------------------------- linear algebra


def jacobi_eig(matrix: Sequence[Sequence[float]]) -> Tuple[List[float], List[List[float]]]:
    n = len(matrix)
    a = [list(row) for row in matrix]
    v = [[1.0 if i == j else 0.0 for j in range(n)] for i in range(n)]
    for _ in range(100):
        off = sum(a[i][j] ** 2 for i in range(n) for j in range(n) if i != j)
        if off < 1e-30:
            break
        for p in range(n - 1):
            for q in range(p + 1, n):
                if abs(a[p][q]) < 1e-300:
                    continue
                theta = (a[q][q] - a[p][p]) / (2 * a[p][q])
                t = (1.0 if theta >= 0 else -1.0) / (abs(theta) + math.sqrt(theta * theta + 1))
                c = 1 / math.sqrt(t * t + 1)
                s = t * c
                for k in range(n):
                    akp, akq = a[k][p], a[k][q]
                    a[k][p] = c * akp - s * akq
                    a[k][q] = s * akp + c * akq
                for k in range(n):
                    apk, aqk = a[p][k], a[q][k]
                    a[p][k] = c * apk - s * aqk
                    a[q][k] = s * apk + c * aqk
                for k in range(n):
                    vkp, vkq = v[k][p], v[k][q]
                    v[k][p] = c * vkp - s * vkq
                    v[k][q] = s * vkp + c * vkq
    return [a[i][i] for i in range(n)], v


def solve_linear(a: List[List[float]], b: List[List[float]]) -> List[List[float]]:
    n, m = len(a), len(b[0])
    mat = [a[i][:] + b[i][:] for i in range(n)]
    for col in range(n):
        pivot = max(range(col, n), key=lambda r: abs(mat[r][col]))
        require(abs(mat[pivot][col]) > 1e-300, "solve", "singular system")
        mat[col], mat[pivot] = mat[pivot], mat[col]
        pv = mat[col][col]
        mat[col] = [val / pv for val in mat[col]]
        for r in range(n):
            if r != col and mat[r][col] != 0.0:
                f = mat[r][col]
                mat[r] = [mat[r][c] - f * mat[col][c] for c in range(n + m)]
    return [row[n:] for row in mat]


def ridge_fit(x: List[List[float]], y: List[List[float]], lam: float) -> Tuple[List[List[float]], List[float]]:
    n, d, m = len(x), len(x[0]), len(y[0])
    xbar = [sum(row[j] for row in x) / n for j in range(d)]
    ybar = [sum(row[k] for row in y) / n for k in range(m)]
    xc = [[row[j] - xbar[j] for j in range(d)] for row in x]
    yc = [[row[k] - ybar[k] for k in range(m)] for row in y]
    gram = [[sum(xc[i][p] * xc[i][q] for i in range(n)) + (lam if p == q else 0.0)
             for q in range(d)] for p in range(d)]
    rhs = [[sum(xc[i][p] * yc[i][k] for i in range(n)) for k in range(m)] for p in range(d)]
    weights = solve_linear(gram, rhs)
    bias = [ybar[k] - sum(xbar[j] * weights[j][k] for j in range(d)) for k in range(m)]
    return weights, bias


def r_squared(x: List[List[float]], y: List[List[float]], w: List[List[float]], b: List[float]) -> Tuple[float, float]:
    n, m, d = len(y), len(y[0]), len(w)
    ybar = [sum(row[k] for row in y) / n for k in range(m)]
    sse = sst = 0.0
    for i in range(n):
        for k in range(m):
            pred = sum(x[i][j] * w[j][k] for j in range(d)) + b[k]
            sse += (y[i][k] - pred) ** 2
            sst += (y[i][k] - ybar[k]) ** 2
    return 1.0 - sse / sst, sse / (n * m)


# ---------------------------------------------------------------- quantumsci: STO-3G integrals and FCI


STO3G_1S = [(2.227660, 0.154329), (0.405771, 0.535328), (0.109818, 0.444635)]


def boys_f0(t: float) -> float:
    if t < 1e-12:
        return 1.0 - t / 3.0
    return 0.5 * math.sqrt(math.pi / t) * math.erf(math.sqrt(t))


def dist2(a: Sequence[float], b: Sequence[float]) -> float:
    return sum((x - y) ** 2 for x, y in zip(a, b))


def sto3g_1s(zeta: float, center: Sequence[float]) -> List[Tuple[float, float, Sequence[float]]]:
    prims = []
    for alpha1, coeff in STO3G_1S:
        alpha = alpha1 * zeta * zeta
        prims.append((alpha, coeff * (2 * alpha / math.pi) ** 0.75, center))
    return prims


def gaussian_product(a: float, A: Sequence[float], b: float, B: Sequence[float]) -> List[float]:
    p = a + b
    return [(a * A[k] + b * B[k]) / p for k in range(3)]


def prim_overlap(a, A, b, B) -> float:
    p = a + b
    return (math.pi / p) ** 1.5 * math.exp(-a * b / p * dist2(A, B))


def prim_kinetic(a, A, b, B) -> float:
    p = a + b
    mu = a * b / p
    r2 = dist2(A, B)
    return mu * (3 - 2 * mu * r2) * (math.pi / p) ** 1.5 * math.exp(-mu * r2)


def prim_nuclear(a, A, b, B, centre: Sequence[float], charge: float) -> float:
    p = a + b
    mu = a * b / p
    P = gaussian_product(a, A, b, B)
    return -charge * (2 * math.pi / p) * math.exp(-mu * dist2(A, B)) * boys_f0(p * dist2(P, centre))


def prim_eri(a, A, b, B, c, C, d, D) -> float:
    p, q = a + b, c + d
    mu, nu = a * b / p, c * d / q
    P = gaussian_product(a, A, b, B)
    Q = gaussian_product(c, C, d, D)
    alpha = p * q / (p + q)
    prefactor = 2 * math.pi ** 2.5 / (p * q * math.sqrt(p + q))
    return (prefactor * math.exp(-mu * dist2(A, B)) * math.exp(-nu * dist2(C, D))
            * boys_f0(alpha * dist2(P, Q)))


def contract2(f, g, op) -> float:
    return sum(da * db * op(a, A, b, B) for a, da, A in f for b, db, B in g)


def contract4(f, g, h, k) -> float:
    total = 0.0
    for a, da, A in f:
        for b, db, B in g:
            for c, dc, C in h:
                for d, dd, D in k:
                    total += da * db * dc * dd * prim_eri(a, A, b, B, c, C, d, D)
    return total


def ao_integrals(zetas: Sequence[float], charges: Sequence[float], positions: Sequence[Sequence[float]]):
    basis = [sto3g_1s(z, pos) for z, pos in zip(zetas, positions)]
    n = len(basis)
    overlap = [[contract2(basis[i], basis[j], prim_overlap) for j in range(n)] for i in range(n)]
    kinetic = [[contract2(basis[i], basis[j], prim_kinetic) for j in range(n)] for i in range(n)]
    nuclear = [[0.0] * n for _ in range(n)]
    for charge, centre in zip(charges, positions):
        for i in range(n):
            for j in range(n):
                nuclear[i][j] += contract2(
                    basis[i], basis[j],
                    lambda a, A, b, B, C=centre, Z=charge: prim_nuclear(a, A, b, B, C, Z))
    eri = [[[[contract4(basis[i], basis[j], basis[k], basis[l]) for l in range(n)]
             for k in range(n)] for j in range(n)] for i in range(n)]
    return overlap, kinetic, nuclear, eri


def mo_integrals(zetas, charges, positions):
    overlap, kinetic, nuclear, eri = ao_integrals(zetas, charges, positions)
    n = len(overlap)
    vals, vecs = jacobi_eig(overlap)
    x = [[sum(vecs[i][k] * vals[k] ** -0.5 * vecs[j][k] for k in range(n)) for j in range(n)] for i in range(n)]
    h_ao = [[kinetic[i][j] + nuclear[i][j] for j in range(n)] for i in range(n)]
    h = [[sum(x[a][i] * h_ao[a][b] * x[b][j] for a in range(n) for b in range(n)) for j in range(n)]
         for i in range(n)]
    g = [[[[sum(x[a][i] * x[b][j] * x[c][k] * x[d][l] * eri[a][b][c][d]
                for a in range(n) for b in range(n) for c in range(n) for d in range(n))
            for l in range(n)] for k in range(n)] for j in range(n)] for i in range(n)]
    enuc = 0.0
    for ia in range(len(charges)):
        for ib in range(ia + 1, len(charges)):
            enuc += charges[ia] * charges[ib] / math.sqrt(dist2(positions[ia], positions[ib]))
    return h, g, enuc, overlap, kinetic, nuclear, eri


def _apply_annihilate(p: int, det: Tuple[int, ...]):
    if p not in det:
        return None
    idx = det.index(p)
    return (-1) ** idx, det[:idx] + det[idx + 1:]


def _apply_create(p: int, det: Tuple[int, ...]):
    if p in det:
        return None
    before = sum(1 for x in det if x < p)
    return (-1) ** before, tuple(sorted(det + (p,)))


def sz0_fci_energy(h: List[List[float]], g, enuc: float) -> float:
    """Exact 2-electron, Sz=0 ground state in two spatial orbitals (4 determinants)."""
    nso = 4
    dets = [(0, 1), (0, 3), (1, 2), (2, 3)]
    index = {d: i for i, d in enumerate(dets)}
    H = [[0.0] * len(dets) for _ in dets]
    for j, det in enumerate(dets):
        for p in range(nso):
            for q in range(nso):
                if p % 2 != q % 2 or h[p // 2][q // 2] == 0.0:
                    continue
                step = _apply_annihilate(q, det)
                if step is None:
                    continue
                s1, d1 = step
                step2 = _apply_create(p, d1)
                if step2 is None:
                    continue
                s2, d2 = step2
                if d2 in index:
                    H[index[d2]][j] += s1 * s2 * h[p // 2][q // 2]
        for p in range(nso):
            for q in range(nso):
                for r in range(nso):
                    for s in range(nso):
                        if p % 2 != r % 2 or q % 2 != s % 2:
                            continue
                        coef = 0.5 * g[p // 2][r // 2][q // 2][s // 2]
                        if coef == 0.0:
                            continue
                        st = _apply_annihilate(r, det)
                        if st is None:
                            continue
                        sign, d = st
                        st = _apply_annihilate(s, d)
                        if st is None:
                            continue
                        sign2, d = st
                        st = _apply_create(q, d)
                        if st is None:
                            continue
                        sign3, d = st
                        st = _apply_create(p, d)
                        if st is None:
                            continue
                        sign4, d = st
                        if d in index:
                            H[index[d]][j] += sign * sign2 * sign3 * sign4 * coef
    evals, _ = jacobi_eig(H)
    return min(evals) + enuc


def molecule_energy(molecule: str, basis_set: str, bond_bohr: float, bases: Dict[str, Any]) -> float:
    zeta_h = bases[basis_set]["zeta_H"]
    if molecule == "H2":
        charges, zetas = [1.0, 1.0], [zeta_h, zeta_h]
    elif molecule == "HeH+":
        charges, zetas = [2.0, 1.0], [bases[basis_set]["zeta_He"], zeta_h]
    else:
        raise VerificationError("unsupported molecule {!r}".format(molecule))
    positions = [[0.0, 0.0, 0.0], [0.0, 0.0, bond_bohr]]
    h, g, enuc, _, _, _, _ = mo_integrals(zetas, charges, positions)
    return sz0_fci_energy(h, g, enuc)


def check_quantum(bases: Dict[str, Any], cases: List[Dict[str, Any]]) -> None:
    ref_r = 1.4
    overlap, kinetic, nuclear, eri = ao_integrals([1.24, 1.24], [1.0, 1.0], [[0, 0, 0], [0, 0, ref_r]])
    anchors = {
        "S12": (overlap[0][1], 0.6593), "T11": (kinetic[0][0], 0.7600),
        "h11": (kinetic[0][0] + nuclear[0][0], -1.1204), "h12": (kinetic[0][1] + nuclear[0][1], -0.9584),
        "(11|22)": (eri[0][0][1][1], 0.5697), "(21|11)": (eri[1][0][0][0], 0.4441),
    }
    for label, (got, want) in anchors.items():
        require(abs(got - want) <= 1e-4, "quantum anchor", "{} = {:.6f}, Szabo & Ostlund {:.4f}".format(label, got, want))
    ok("quantum", "Szabo & Ostlund H2 STO-3G integrals",
       "S12 {:.4f}, h11 {:.4f}, (11|22) {:.4f} match the published R=1.4 bohr values".format(
           overlap[0][1], kinetic[0][0] + nuclear[0][0], eri[0][0][1][1]))

    atom_h = ao_integrals([1.24], [1.0], [[0, 0, 0]])
    e_atom = atom_h[1][0][0] + atom_h[2][0][0]
    limit = 2 * e_atom
    far = molecule_energy("H2", "sto-3g", 20.0, bases)
    require(abs(far - limit) <= 1e-4, "dissociation limit",
            "E(R=20 bohr) = {:.6f} vs 2 E(H) = {:.6f}".format(far, limit))
    ok("quantum", "dissociation limit", "E(R=20 bohr) {:.6f} Ha approaches 2 E(H atom) {:.6f} Ha".format(far, limit))

    energies: Dict[str, float] = {}
    for case in cases:
        bond_bohr = case["bond_length_angstrom"] * BOHR_PER_ANGSTROM
        value = molecule_energy(case["molecule"], case["basis_set"], bond_bohr, bases)
        energies[case["id"]] = value
        want = case["reference_total_energy_ha"]
        require(abs(value - want) <= case["tolerance_ha"], "quantum " + case["id"],
                "computed {:.6f} vs reference {:.6f} (tol {})".format(value, want, case["tolerance_ha"]))
        ok("quantum", case["id"], "FCI total {:.6f} Ha vs reference {:.6f} Ha (|d| {:.1e}, tol {})".format(
            value, want, abs(value - want), case["tolerance_ha"]))

    require(energies["h2-stretched"] > energies["h2-equilibrium"], "H2 ordering",
            "R=2.0 A must lie above R=0.735 A")
    ok("quantum", "H2 dissociation ordering", "E(2.0 A) {:.6f} > E(0.735 A) {:.6f}".format(
        energies["h2-stretched"], energies["h2-equilibrium"]))
    bse_case = next(c for c in cases if c["id"] == "heh-plus-bse")
    bse = energies["heh-plus-bse"]
    szabo = energies["heh-plus-szabo"]
    band = bse_case["accepted_band_ha"]
    require(band[0] < bse < band[1], "HeH+ BSE band", "E {:.6f} outside {}".format(bse, band))
    min_sep = bse_case["minimum_separation_from_szabo_ha"]
    require(abs(bse - szabo) >= min_sep, "HeH+ separation",
            "BSE and Szabo bases differ by only {:.2e} Ha".format(abs(bse - szabo)))
    ok("quantum", "HeH+ basis separation", "standard BSE {:.6f} vs Szabo {:.6f}: |d| {:.4f} Ha, not conflated".format(
        bse, szabo, abs(bse - szabo)))


# ---------------------------------------------------------------- drugdisc: BAR / Zwanzig / Student-t


def _softplus(x: float) -> float:
    return max(x, 0.0) + math.log1p(math.exp(-abs(x)))


def _logsumexp(values: Sequence[float]) -> float:
    top = max(values)
    return top + math.log(sum(math.exp(v - top) for v in values))


def _fermi_minus(x: float) -> float:
    if x >= 0:
        e = math.exp(-x)
        return e / (1 + e)
    return 1 / (1 + math.exp(x))


def bar_estimate(forward: Sequence[float], reverse: Sequence[float], temperature_k: float) -> Dict[str, Any]:
    rt = GAS_CONSTANT_KCAL * temperature_k
    beta = 1 / rt
    m = math.log(len(forward) / len(reverse))
    zwanzig_f = -rt * (_logsumexp([-beta * w for w in forward]) - math.log(len(forward)))
    zwanzig_r = rt * (_logsumexp([-beta * w for w in reverse]) - math.log(len(reverse)))

    def residual(c: float) -> float:
        left = [-_softplus(beta * (w - c) + m) for w in forward]
        right = [-_softplus(beta * (w + c) - m) for w in reverse]
        return _logsumexp(left) - _logsumexp(right)

    lo = min(min(forward), min(-w for w in reverse)) - 10.0
    hi = max(max(forward), max(-w for w in reverse)) + 10.0
    require(residual(lo) <= 0 <= residual(hi), "BAR bracket", "root not bracketed")
    for _ in range(300):
        mid = 0.5 * (lo + hi)
        if residual(mid) < 0:
            lo = mid
        else:
            hi = mid
        if hi - lo < 1e-13:
            break
    ddg = 0.5 * (lo + hi)
    information = 0.0
    for w in forward:
        f = _fermi_minus(beta * (w - ddg) + m)
        information += f * (1 - f)
    for w in reverse:
        f = _fermi_minus(beta * (w + ddg) - m)
        information += f * (1 - f)
    overlap, sem, variance = False, max(1.0, rt), 0.0
    if information > 1e-12:
        variance = rt * rt * (1 / information - (len(forward) + len(reverse)) / (len(forward) * len(reverse)))
        if variance > 1e-12 * rt * rt:
            overlap, sem = True, math.sqrt(variance)
    return {
        "ddg": ddg, "zwanzig_forward": zwanzig_f, "zwanzig_reverse": zwanzig_r,
        "hysteresis": abs(zwanzig_f - zwanzig_r), "sem": sem, "overlap": overlap,
        "uncertainty": "bar_analytical_sem" if overlap else "insufficient_overlap_or_nonpositive_variance",
    }


def check_fep(doc: Dict[str, Any]) -> None:
    temperature = doc["temperature_k"]
    for case in doc["cases"]:
        expected = case["expected"] if "expected" in case else {}
        if "forward_work_kcalmol" in case:
            result = bar_estimate(case["forward_work_kcalmol"], case["reverse_work_kcalmol"], temperature)
            pairs = [("ddg_kcalmol", "ddg"), ("ddg_forward_zwanzig_kcalmol", "zwanzig_forward"),
                     ("ddg_reverse_zwanzig_kcalmol", "zwanzig_reverse"), ("hysteresis_kcalmol", "hysteresis")]
            if "sem_kcalmol" in expected:
                pairs.append(("sem_kcalmol", "sem"))
            for key, got_key in pairs:
                if key in expected:
                    require(abs(result[got_key] - expected[key]) <= TOL, case["id"] + " " + key,
                            "{:.15g} vs expected {:.15g}".format(result[got_key], expected[key]))
            if "overlap_sufficient" in expected:
                require(result["overlap"] == expected["overlap_sufficient"], case["id"] + " overlap",
                        "overlap {} vs expected {}".format(result["overlap"], expected["overlap_sufficient"]))
            if "uncertainty" in expected:
                require(result["uncertainty"] == expected["uncertainty"], case["id"] + " uncertainty",
                        "{} vs {}".format(result["uncertainty"], expected["uncertainty"]))
            if "sem_kcalmol_placeholder" in expected:
                require(abs(result["sem"] - expected["sem_kcalmol_placeholder"]) <= TOL and not result["overlap"],
                        case["id"] + " placeholder", "placeholder SEM must not be an uncertainty")
            ok("drugdisc", case["id"], "BAR ddg {:.12f} kcal/mol, overlap {}, SEM {:.6f}, hysteresis {:.6f}".format(
                result["ddg"], result["overlap"], result["sem"], result["hysteresis"]))
        else:
            replicas = case["replica_ddg_kcalmol"]
            n = len(replicas)
            mean = sum(replicas) / n
            sem = 0.0
            if n > 1:
                sample_var = sum((v - mean) ** 2 for v in replicas) / (n - 1)
                sem = math.sqrt(sample_var) / math.sqrt(n)
                ci = T_CRITICAL_TOOL * sem
                if "ci95_half_width_kcalmol" in expected:
                    require(abs(ci - expected["ci95_half_width_kcalmol"]) <= TOL, case["id"] + " CI",
                            "{:.12f} vs {:.12f}".format(ci, expected["ci95_half_width_kcalmol"]))
                require(abs(T_CRITICAL_TOOL - T_CRITICAL_EXACT) < 1e-3, case["id"] + " t-table",
                        "table value {} vs exact {:.9f}".format(T_CRITICAL_TOOL, T_CRITICAL_EXACT))
            if "reverse_replica_ddg_kcalmol" in case:
                hysteresis = abs(mean + sum(case["reverse_replica_ddg_kcalmol"]) / n)
                require(abs(hysteresis - expected["hysteresis_kcalmol"]) <= TOL, case["id"] + " hysteresis",
                        "{} vs {}".format(hysteresis, expected["hysteresis_kcalmol"]))
            for key, got in [("ddg_kcalmol", mean), ("sem_kcalmol", sem)]:
                if key in expected:
                    require(abs(got - expected[key]) <= TOL, case["id"] + " " + key,
                            "{:.15g} vs {:.15g}".format(got, expected[key]))
            if n == 1:
                require(expected["uncertainty"] == "insufficient_replicates", case["id"],
                        "one replica must be insufficient_replicates")
            ok("drugdisc", case["id"], "replica mean {:.6f}, SEM {:.10f}, n={}".format(mean, sem, n))

    exact_t = T_CRITICAL_EXACT
    ok("drugdisc", "Student-t df=2", "t(0.975,2) = sqrt(722/39) = {:.9f}; tool table {} within {:.1e}".format(
        exact_t, T_CRITICAL_TOOL, abs(exact_t - T_CRITICAL_TOOL)))


# ---------------------------------------------------------------- physai


ISO_15066 = {
    # Values as applied by physai/local_compute.go (ISO/TS 15066 Table A.2/A.3). Re-confirm against the standard before any use.
    "hand": {"mass": 0.6, "stiffness": 75000.0, "force_limit": 280.0, "pressure_limit": 380.0, "prohibited": False},
    "forearm": {"mass": 2.0, "stiffness": 40000.0, "force_limit": 320.0, "pressure_limit": 360.0, "prohibited": False},
    "chest": {"mass": 40.0, "stiffness": 25000.0, "force_limit": 280.0, "pressure_limit": 240.0, "prohibited": False},
    "abdomen": {"mass": 40.0, "stiffness": 10000.0, "force_limit": 220.0, "pressure_limit": 220.0, "prohibited": False},
    "skull": {"mass": 4.4, "stiffness": 150000.0, "force_limit": 130.0, "pressure_limit": 130.0, "prohibited": True},
}


def segment_hits_aabb(p0, p1, centre, half) -> bool:
    t_min, t_max = 0.0, 1.0
    for k in range(3):
        d = p1[k] - p0[k]
        lo, hi = centre[k] - half[k], centre[k] + half[k]
        if abs(d) < 1e-15:
            if p0[k] < lo or p0[k] > hi:
                return False
            continue
        t1, t2 = (lo - p0[k]) / d, (hi - p0[k]) / d
        if t1 > t2:
            t1, t2 = t2, t1
        t_min, t_max = max(t_min, t1), min(t_max, t2)
        if t_min > t_max:
            return False
    return True


def check_physai(spec: Dict[str, Any], demos: Dict[str, Any]) -> None:
    robot = spec["robot"]
    require(robot["model"] == "franka_panda" and robot["dof"] == 7, "physai robot", "expected 7-DOF franka_panda")
    names = [o["name"] for o in spec["scene"]["obstacles"]]
    require(len(names) == len(set(names)) and "floor" not in names, "MJCF names", "obstacle names must be unique and not 'floor'")
    ok("physai", "MJCF scene spec", "franka_panda, 7 DOF, {} unique obstacles".format(len(names)))

    env = spec["sim_env"]
    dt_eff = env["timestep_s"] / env["substeps"]
    omega_dt = 2 * math.pi * env["max_natural_freq_hz"] * dt_eff
    require(omega_dt < 0.2, "sim_env", "omega*dt = {:.4f} is not well resolved".format(omega_dt))
    ok("physai", "sim_env CFL/Nyquist", "omega*dt = {:.4f} < 0.2 (well_resolved)".format(omega_dt))

    plan = spec["planner_query"]
    half = [h + plan["clearance_m"] for h in plan["obstacles"][0]["half_extents"]]
    centre = plan["obstacles"][0]["center"]
    straight = segment_hits_aabb(plan["start_pose"], plan["goal_pose"], centre, half)
    require(straight, "straight path", "straight segment should intersect the inflated pillar")
    waypoints = plan["reference_detour_waypoints"]
    length = 0.0
    for p0, p1 in zip(waypoints, waypoints[1:]):
        require(not segment_hits_aabb(p0, p1, centre, half), "detour clearance",
                "segment {} -> {} intersects inflated pillar".format(p0, p1))
        length += math.sqrt(dist2(p0, p1))
    require(length > plan["reference_detour_min_length_m"], "detour length",
            "{:.4f} m not > {} m".format(length, plan["reference_detour_min_length_m"]))
    ok("physai", "continuous segment-AABB clearance",
       "straight path collides; detour clears pillar at {} m with length {:.4f} m".format(plan["clearance_m"], length))

    corners = spec["grasp"]["corner_points_m"]
    require(len(corners) == 8, "grasp", "expected 8 box corners")
    mean = [sum(p[k] for p in corners) / 8 for k in range(3)]
    cov = [[sum((p[i] - mean[i]) * (p[j] - mean[j]) for p in corners) / 8 for j in range(3)] for i in range(3)]
    vals, vecs = jacobi_eig(cov)
    order = sorted(range(3), key=lambda i: vals[i])
    axis = [vecs[k][order[0]] for k in range(3)]
    projections = [sum(p[k] * axis[k] for k in range(3)) for p in corners]
    width = max(projections) - min(projections)
    require(abs(abs(axis[0]) - 1.0) < 1e-6, "PCA axis", "thinnest axis should be x, got {}".format(axis))
    require(abs(width - 0.04) < 1e-9 and width <= spec["grasp"]["max_gripper_width_m"], "grasp width",
            "antipodal width {:.4f} m".format(width))
    ok("physai", "Jacobi PCA antipodal grasp", "thinnest axis x, width {:.3f} m <= {} m".format(
        width, spec["grasp"]["max_gripper_width_m"]))

    episodes = demos["episodes"]
    steps = [st for ep in episodes for st in ep["steps"]]
    require(len(episodes) == 5 and len(steps) == demos["expected"]["total_steps"], "demos", "episode/step count")
    x = [st["state"] for st in steps]
    y = [st["action"] for st in steps]
    pol = spec["policy"]
    weights, bias = ridge_fit(x, y, pol["ridge_lambda"])
    r2, mse = r_squared(x, y, weights, bias)
    require(r2 >= pol["min_val_r2"] and mse <= pol["max_mse"], "BC fit", "R2 {:.6f}, MSE {:.2e}".format(r2, mse))
    require(all(abs(weights[j][k] - (-2.0 if j == k else 0.0)) < 1e-3 for j in range(2) for k in range(2)),
            "BC weights", "expected W ~ -2I, got {}".format(weights))
    ok("physai", "ridge behaviour cloning", "5 episodes, 75 steps, R2 {:.6f}, MSE {:.2e}, W ~ -2I".format(r2, mse))

    for scen in pol["closed_loop_scenarios"]:
        s = list(scen["start_state"])
        goal = scen["goal_state"]
        success = False
        for _ in range(scen["max_steps"]):
            if math.sqrt(dist2(s, goal)) <= scen["tolerance"]:
                success = True
                break
            a = [sum(s[j] * weights[j][k] for j in range(2)) + bias[k] for k in range(2)]
            s = [s[k] + scen["dt_s"] * a[k] for k in range(2)]
        success = success or math.sqrt(dist2(s, goal)) <= scen["tolerance"]
        require(success, "closed loop", "start {} did not reach goal".format(scen["start_state"]))
    ok("physai", "closed-loop policy (verifier rollout)", "{} of {} scenarios reach tolerance".format(
        len(pol["closed_loop_scenarios"]), len(pol["closed_loop_scenarios"])))

    trans = demos["dynamics_transitions"]
    dx = [t["state"] + t["action"] for t in trans]
    dy = [t["next_state"] for t in trans]
    dyn = spec["dynamics"]
    dw, db = ridge_fit(dx, dy, dyn["ridge_lambda"])
    dr2, _ = r_squared(dx, dy, dw, db)
    require(dr2 >= dyn["min_one_step_r2"] and abs(dw[0][0]) < 1.0, "dynamics",
            "R2 {:.6f}, A {:.4f}".format(dr2, dw[0][0]))
    ok("physai", "dynamics model contractivity", "one-step R2 {:.6f}, |A| = {:.3f} < 1".format(dr2, abs(dw[0][0])))

    audit = spec["safety_audit"]
    mu = 1.0 / (1.0 / spec["robot"]["effective_mass_kg"] + 1.0 / ISO_15066["hand"]["mass"])
    tr, ts = audit["reaction_time_s"], audit["stopping_time_s"]
    v_r, v_h = audit["max_speed_mps"], audit["human_approach_speed_mps"]
    separation = v_h * (tr + ts) + v_r * tr + v_r * ts + audit["intrusion_margin_m"] + audit["position_uncertainty_m"]
    force = v_r * math.sqrt(mu * ISO_15066["hand"]["stiffness"])
    pressure = force / audit["contact_area_cm2"]
    expected = spec["expected_receipts"]
    require(abs(separation - expected["ssm_separation_m"]) < 1e-9, "SSM", "S = {:.6f} m".format(separation))
    require(abs(force - expected["estimated_contact_force_n"]) < 1e-3, "contact force", "{:.4f} N".format(force))
    require(abs(pressure - expected["average_contact_pressure_ncm2"]) < 1e-3, "contact pressure", "{:.4f} N/cm2".format(pressure))
    limits = ISO_15066["hand"]
    require(force <= limits["force_limit"] and pressure <= limits["pressure_limit"], "pressure limits", "exceeds hand limits")
    require(expected["physical_certification"] is False and expected["hardware_ready"] is False, "scope flags",
            "physical_certification and hardware_ready must be false")
    ok("physai", "ISO/TS 15066 SSM & average pressure", "S = {:.3f} m, F = {:.2f} N, p = {:.2f} N/cm2 within hand limits; physical_certification false".format(
        separation, force, pressure))

    neg = spec["negative_safety_audit"]
    neg_region = ISO_15066[neg["body_region"]]
    require(neg_region["prohibited"], "negative audit", "skull contact must be prohibited")
    ok("physai", "prohibited-region refusal", "skull contact prohibited; fails closed")


# ---------------------------------------------------------------- atmchem


def o3_epa_rrf(base_days: Dict[Tuple[str, Any], float], future_days: Dict[Tuple[str, Any], float],
               design_value: float, top_days: int = 10, threshold: float = 60.0, min_days: int = 5):
    selected = []
    for site in sorted({key[0] for key in base_days}):
        rows = [(day, base_days[(s, day)], future_days[(s, day)]) for (s, day) in base_days if s == site]
        qualifying = [r for r in rows if r[1] >= threshold]
        require(len(qualifying) >= min_days, "EPA top-day", "site {} has {} qualifying days".format(site, len(qualifying)))
        qualifying.sort(key=lambda r: (-r[1], r[0]))
        selected.extend((site,) + r for r in qualifying[:top_days])
    sum_base = sum(r[2] for r in selected)
    sum_future = sum(r[3] for r in selected)
    return sum_future / sum_base, design_value * sum_future / sum_base, selected


def daily_max(rows: List[Dict[str, Any]], species: str, to_ppb: bool) -> Dict[Tuple[str, Any], float]:
    out: Dict[Tuple[str, Any], float] = {}
    for row in rows:
        require(row["species"] == species, "species", "expected {} rows".format(species))
        value = row["value"] * 1000.0 if to_ppb else row["value"]
        key = (row["site"], row["ts"].date())
        out[key] = max(out.get(key, -math.inf), value)
    return out


def check_atmchem() -> None:
    base_rows = load_csv("data/atmchem-o3-base.csv")
    future_rows = load_csv("data/atmchem-o3-future.csv")
    require({r["unit"] for r in base_rows} == {"ppm"} and {r["unit"] for r in future_rows} == {"ppm"},
            "O3 units", "fixtures must use ppm and be normalized to ppb")
    base_max = daily_max(base_rows, "O3", to_ppb=True)
    future_max = daily_max(future_rows, "O3", to_ppb=True)
    require(set(base_max) == set(future_max), "O3 alignment", "base and future calendar-day keys differ")

    first_reading: Dict[Tuple[str, Any], float] = {}
    for row in sorted(base_rows, key=lambda r: (r["site"], r["ts"])):
        key = (row["site"], row["ts"].date())
        first_reading.setdefault(key, row["value"] * 1000.0)
    trap_days = [k for k in base_max if base_max[k] >= 60.0 and first_reading[k] < 60.0]
    require(len(trap_days) >= 2, "first-reading trap", "fixture must contain first-reading traps")

    rrf, future_dv, selected = o3_epa_rrf(base_max, future_max, design_value=70.0)
    require(len(selected) == 20 and abs(rrf - 0.5) < TOL and abs(future_dv - 35.0) < 1e-9,
            "O3 EPA RRF", "RRF {}, FutureDV {}, pairs {}".format(rrf, future_dv, len(selected)))
    all_qual = [(base_max[k], future_max[k]) for k in base_max if base_max[k] >= 60.0]
    naive = sum(f for _, f in all_qual) / sum(b for b, _ in all_qual)
    require(abs(naive - 0.5) > 1e-3, "selection matters", "all qualifying days would also give 0.5")
    ok("atmchem", "O3 calendar-day max + ppm->ppb + EPA top-10 RRF",
       "{} pairs, pooled RRF {:.6f}, FutureDV {:.6f} ppb; {} first-reading days would be wrongly dropped".format(
           len(selected), rrf, future_dv, len(trap_days)))

    pm_base = load_csv("data/atmchem-pm25-base.csv")
    pm_future = load_csv("data/atmchem-pm25-future.csv")
    pb = {(r["site"], r["ts"].date()): r["value"] for r in pm_base}
    pf = {(r["site"], r["ts"].date()): r["value"] for r in pm_future}
    require(set(pb) == set(pf), "PM2.5 alignment", "base and future keys differ")
    groups: Dict[Tuple[str, int, int], List[Tuple[Any, float, float]]] = {}
    for key in pb:
        day = key[1]
        groups.setdefault((key[0], day.year, (day.month - 1) // 3 + 1), []).append((day, pb[key], pf[key]))
    pm_selected = []
    for key in sorted(groups):
        rows = sorted(groups[key], key=lambda r: (-r[1], r[0]))
        n = min(len(rows), max(1, math.ceil(0.20 * len(rows))))
        pm_selected.extend(rows[:n])
    pm_rrf = sum(r[2] for r in pm_selected) / sum(r[1] for r in pm_selected)
    pm_dv = 35.0 * pm_rrf
    require(len(pm_selected) == 8 and abs(pm_rrf - 0.9) < TOL and abs(pm_dv - 31.5) < 1e-9,
            "PM2.5 quarterly RRF", "RRF {}, FutureDV {}, pairs {}".format(pm_rrf, pm_dv, len(pm_selected)))
    all_pm = sum(r[2] for r in groups_all(groups)) / sum(r[1] for r in groups_all(groups))
    require(abs(all_pm - 0.9) > 1e-3, "PM2.5 selection", "all-day ratio would also give 0.9")
    ok("atmchem", "PM2.5 quarterly top-20% RRF", "{} pairs, pooled RRF {:.6f}, FutureDV {:.4f} ug/m3".format(
        len(pm_selected), pm_rrf, pm_dv))

    wind, length_km, duration_h, dt_h = 2.0, 10.0, 24.0, 1.0
    c0, emissions, loss = 40.0, 5.0, 0.05
    k = wind / (length_km * 1000.0) * 3600.0 + loss
    css = emissions / k
    closed = css + (c0 - css) * math.exp(-k * duration_h)
    c = c0
    for _ in range(int(round(duration_h / dt_h))):
        x = k * dt_h
        phi = -math.expm1(-x) / x
        c = c * math.exp(-x) + emissions * dt_h * phi
    require(abs(closed - c) < 1e-9 and abs(closed - 6.493507) < 1e-6, "box screen",
            "closed {:.9f} vs stepwise {:.9f}".format(closed, c))
    ok("atmchem", "box screening (expm1 exact step)", "k = {:.2f}/h, C_ss = {:.6f} ppb, C(24 h) = {:.6f} ppb".format(
        k, css, closed))


def groups_all(groups):
    for rows in groups.values():
        for r in rows:
            yield r


# ---------------------------------------------------------------- batterypass OpenAPI


def collect_refs(node: Any, out: List[str]) -> None:
    if isinstance(node, dict):
        for key, value in node.items():
            if key == "$ref" and isinstance(value, str):
                out.append(value)
            else:
                collect_refs(value, out)
    elif isinstance(node, list):
        for item in node:
            collect_refs(item, out)


def route_rank(template: str) -> Tuple[int, ...]:
    ranks = []
    for segment in template.split("/")[1:]:
        ranks.append(1 if segment.startswith("{") else 0)
    return tuple(ranks)


def route_matches(template: str, path: str) -> bool:
    t_parts, p_parts = template.split("/")[1:], path.split("/")[1:]
    if len(t_parts) != len(p_parts):
        return False
    return all(t.startswith("{") or t == p for t, p in zip(t_parts, p_parts))


def check_openapi(doc: Dict[str, Any]) -> None:
    require(doc["openapi"] == "3.0.3", "openapi", "version must be 3.0.3")
    op_ids = []
    for path, item in doc["paths"].items():
        for method in ("get", "put", "post", "delete", "patch"):
            if method in item:
                op_ids.append(item[method]["operationId"])
    require(len(op_ids) == len(set(op_ids)), "operationId", "duplicate operationIds")
    schemas = doc["components"]["schemas"]
    refs: List[str] = []
    collect_refs(doc["paths"], refs)
    graph: Dict[str, List[str]] = {}
    for name, schema in schemas.items():
        local: List[str] = []
        collect_refs(schema, local)
        graph[name] = local
        refs.extend(local)
    for ref in refs:
        require(ref.startswith("#/components/schemas/"), "$ref", "external or non-local ref {}".format(ref))
        require(ref.split("/")[-1] in schemas, "$ref closure", "dangling {}".format(ref))

    def reaches(start: str, target: str, seen: set) -> bool:
        for nxt in graph.get(start, []):
            name = nxt.split("/")[-1]
            if name == target:
                return True
            if name not in seen:
                seen.add(name)
                if reaches(name, target, seen):
                    return True
        return False

    require(reaches("MaterialComposition", "MaterialComposition", set()), "recursion",
            "MaterialComposition must be recursive via constituents")
    ok("batterypass", "OpenAPI 3.0.3 closure", "{} operations, {} schemas, {} local refs resolve; recursive MaterialComposition".format(
        len(op_ids), len(schemas), len(refs)))

    templates = [p for p in doc["paths"] if "{" in p or p.count("/") >= 2]
    candidates = [t for t in templates if route_matches(t, "/passports/summary")]
    winner = min(candidates, key=route_rank)
    require(winner == "/passports/summary", "route precedence", "winner {} for /passports/summary".format(winner))
    require("get" in doc["paths"][winner], "route method", "GET /passports/summary must exist")
    param_winner = min([t for t in templates if route_matches(t, "/passports/abc123")], key=route_rank)
    require(param_winner == "/passports/{id}", "param route", "expected /passports/{id} for abc123")
    ok("batterypass", "static-before-parameter routing", "/passports/summary beats /passports/{id}; /passports/abc123 -> /passports/{id}")


# ---------------------------------------------------------------- TOKN receipts


def resolve_tokn(requested: str) -> str:
    candidate = Path(requested)
    resolved = str(candidate.resolve()) if candidate.is_file() else shutil.which(requested)
    if not resolved:
        raise VerificationError(
            "TOKN executable not found: {!r}. This verifier needs the TOKN v0.3.158 CLI.\n"
            "  Install (Windows PowerShell, from the example folder):\n"
            "    New-Item -ItemType Directory -Force work | Out-Null\n"
            "    gh release download -R bhakthan/tokn-dist -D work -p tokn_windows_amd64.exe\n"
            "  Then rerun with: --tokn work\\tokn_windows_amd64.exe\n"
            "  Retry after the path resolves. Offline math checks need no model or licence.".format(requested))
    return resolved


def tokn_env() -> Dict[str, str]:
    env = os.environ.copy()
    env["TOKN_NO_REGISTER"] = "1"
    env["TOKN_NO_UPDATE_CHECK"] = "1"
    env["TOKN_LOG_FILE"] = os.devnull
    return env


def run_tokn(tokn: str, args: List[str]) -> Tuple[int, str]:
    result = subprocess.run([tokn] + args, cwd=str(WALKTHROUGH_ROOT), env=tokn_env(),
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                            errors="replace", timeout=60, check=False)
    return result.returncode, result.stdout or ""


def first_json(text: str, expected_type: type) -> Any:
    decoder = json.JSONDecoder()
    for match in re.finditer(r"[\[{]", text):
        try:
            value, _ = decoder.raw_decode(text[match.start():])
        except json.JSONDecodeError:
            continue
        if isinstance(value, expected_type):
            return value
    raise VerificationError("no {} JSON receipt found in stdout".format(expected_type.__name__))


def check_tokn(tokn: str) -> None:
    code, out = run_tokn(tokn, ["version"])
    match = re.search(r"tokn (\d+)\.(\d+)\.(\d+)", out)
    require(code == 0 and match is not None, "tokn version", "could not parse version output")
    version = tuple(int(part) for part in match.groups())
    require(version >= MIN_TOKN_VERSION, "tokn version", "{} is older than v0.3.158".format(".".join(map(str, version))))
    ok("receipt", "tokn version", "{} (>= 0.3.158)".format(".".join(map(str, version))))

    code, out = run_tokn(tokn, ["toolsvc", "list", "--json"])
    require(code == 0, "toolsvc list", "exit {}".format(code))
    services = first_json(out, list)
    domains = {str(item.get("domain", "")) for item in services if isinstance(item, dict)}
    require(REQUIRED_SERVICE_DOMAINS <= domains, "toolsvc list",
            "missing {}".format(sorted(REQUIRED_SERVICE_DOMAINS - domains)))
    ok("receipt", "toolsvc list --json", "exposes {} (all {} domains: {})".format(
        ", ".join(sorted(REQUIRED_SERVICE_DOMAINS)), len(domains), " ".join(sorted(domains))))

    code, out = run_tokn(tokn, ["introspect", "--section", "modes"])
    require(code == 0, "introspect modes", "exit {}".format(code))
    contract = first_json(out, dict)
    agent_run = [c for c in contract.get("commands", []) if c.get("name") == "agent-run"]
    require(agent_run, "introspect modes", "agent-run command missing")
    modes = {m.get("name") for m in agent_run[0].get("modes", [])}
    require(REQUIRED_MODES <= modes, "introspect modes", "missing {}".format(sorted(REQUIRED_MODES - modes)))
    ok("receipt", "tokn introspect modes", "agent-run exposes {}".format(", ".join(sorted(REQUIRED_MODES))))


# ---------------------------------------------------------------- main


def main(argv: Sequence[str]) -> int:
    if sys.version_info < (3, 9):
        print("FAIL: Python 3.9+ is required; found {}.".format(sys.version.split()[0]))
        return 2
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--tokn", default="tokn", help="path to the TOKN v0.3.158 CLI (default: tokn on PATH)")
    args = parser.parse_args(argv)
    try:
        tokn = resolve_tokn(args.tokn)
        confined_ok = False
        try:
            confined("../README.md")
        except VerificationError:
            confined_ok = True
        require(confined_ok, "confinement", "traversal path was not refused")
        ok("guard", "confined path resolution", "../ traversal refused; in-root reads allowed")

        check_tokn(tokn)
        quantum = load_json("data/quantum-benchmark-cases.json")
        check_quantum(quantum["basis_sets"], quantum["cases"])
        check_fep(load_json("data/kinase-fep-work.json"))
        check_physai(load_json("data/physai-workcell-spec.json"), load_json("data/physai-demos.json"))
        check_atmchem()
        check_openapi(load_json("data/battery-passport-openapi.json"))
    except VerificationError as exc:
        print("FAIL: {}".format(exc))
        return 1
    print("ALL CHECKS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
