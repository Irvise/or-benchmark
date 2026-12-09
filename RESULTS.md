# Benchmark results

Medians over 3 repetitions (`python3 run_benchmark.py --reps 3`), default tier.
The slow tier (`--slow`) is reported separately at the end.

Machine: AMD Ryzen 7 7840HS (8C/16T), 30 GB RAM, openSUSE Tumbleweed.
Manta: GCC 16.2.1, `RelWithDebInfo` (`-O3 -march=native`), OpenMPI 4.1.8.
OpenCourant: the `../OpenCourant` tree, run through `../or_test`
(`OMP_NUM_THREADS=6`).

See `docs/METHODOLOGY.md` for how equivalence is established, `docs/FINDINGS.md`
for the findings, and `docs/PERFORMANCE.md` for the performance analysis.

## Timings and agreement

| case | model | Manta (s) | OC engine (s) | perf M/OC | von Mises OC / Manta | diff |
|---|---|---|---|---|---|---|
| kin | hex8, elastic | 0.014 | 0.04 | 0.34x | 4.271 / 4.274 | **0.07 %** |
| law44-shear | hex8, Cowper-Symonds | 0.193 | 1.42 | 0.14x | 231.21 / 231.33 | **0.05 %** |
| csrk | hex8, Cowper-Symonds (rk) | 0.201 | 1.35 | 0.15x | 286.51 / 286.63 | **0.04 %** |
| law2-jc | hex8, Johnson-Cook (rk) | 13.59 | 2.31 | 5.88x | 308.13 / 308.12 | **0.00 %** |
| cyclic | hex8, load-unload-reload | 0.232 | 0.08 | 2.89x | 565.58 / 567.62 | **0.36 %** |
| rate-fast | hex8, 5 % in 1 ms | 0.189 | 0.10 | 1.89x | 438.56 / 440.77 | **0.50 %** |
| damage | hex8, isotropic damage | 0.148 | 0.14 | 1.06x | 274.670 / 274.670 | **0.00 %** |
| ogden-fs | hex8, 5 % hyperelastic | 0.194 | 0.16 | 1.21x | 0.0510 / 0.0510 | **0.01 %** |
| ogden-comp-20 | hex8, 20 % compression | 0.207 | 0.17 | 1.22x | 0.2953 / 0.2953 | **0.00 %** |
| ogden-comp-50 | hex8, 50 % compression | 0.197 | 0.26 | 0.76x | 43.114 / 43.114 | **0.00 %** |
| ogden-tens-50 | hex8, λ = 1.5 | 0.191 | 0.16 | 1.19x | 44.5204 / 44.5203 | **0.00 %** |
| ortho-elastic | hex8, orthotropic elasticity | 0.026 | 1.90 | 0.01x | 173.68 / 173.21 | **0.27 %** |
| ortho-plastic | hex8, Hill48 plasticity | 0.086 | 1.48 | 0.06x | 1146.858 / 1146.875 | **0.00 %** |
| extreme-s200 | hex8, γ = 0.6 shear | 0.097 | 0.10 | 0.97x | 863.18 / 872.70 | 1.09 % |
| extreme-x300 | hex8, λ = 4 + shear | 0.553 | 0.11 | 5.03x | 1662.88 / 1685.14 | 1.32 % |
| dogbone-tet4 | 10 224 tet4, Cowper-Symonds | 5.29 | 2.15 | 2.46x | 407.97 / 408.54 | **0.26 %** (corr. 0.9999) |
| dogbone-tet10 | 10 224 tet10 | not solvable | 8.34 | – | – | – |
| crystal-bar-ax001 | 1080 hex8, crystal | not solvable | – | – | – | – |

`perf M/OC` is the Manta simulation time divided by the OpenCourant engine
time; positive differences mean Manta is slower. It compares the cost of the
same case, not the efficiency of the two algorithms (see
`docs/PERFORMANCE.md`). The `OC wall` column (behaviour build + starter +
bookkeeping, roughly 4-6 s per case) is in `results/summary.json`.

**Aggregate (default tier, 16 measured cases):** Manta is faster in **7** and
slower in **9**; the geometric-mean `perf M/OC` is **0.70×**.

## Slow tier (`--slow`)

| case | model | Manta (s) | OC engine (s) | perf | diff |
|---|---|---|---|---|---|
| rate-slow | hex8, 5 % in 0.2 s | 87.4 | 17.6 | 4.95x | **0.00 %** |
| dogbone-tet4-csrk | 10 224 tet4, Cowper-Symonds (rk) | 234.0 | 0.98 | 239x | **0.30 %** |

These take minutes in Manta because the RungeKutta law integrates over a long
physical time (or over 10 224 elements). They are the strongest law-cost
measurements. Slow-tier numbers are **single runs** (`--slow`, `--reps 1`)
because three repetitions would take tens of minutes.

## Interpretation

* The **deviatoric response agrees to ≤ 0.5 %** for every default case except
  the extreme finite-strain pair (1.09 %, 1.32 %). This holds for elasticity,
  rate-dependent and rate-independent plasticity, cyclic loading, damage
  softening, orthotropic elasticity and Hill48 plasticity, hyperelasticity up
  to 50 % compression, and a 10 224-element structure.
* The **hydrostatic part differs at finite strain** by a factor `1/J`: the
  OpenRadioss interface replaces the law's pressure with the native
  density-ratio pressure. This is exact and invisible at small strain, and
  explains the 100 % trace differences in the shear cases. See
  `docs/FINDINGS.md` section A.
* Two earlier divergences turned out to be **harness bugs** (a 5 % hold at the
  end of the ramp, and the Kelvin shear convention): both are fixed and
  documented in `docs/FINDINGS.md` sections B and F.
* Two cases cannot run in Manta and are kept (skipped) to document the
  limitations: tet10 implicit mechanics (section D) and finite-strain
  single-crystal laws (section E).
* Performance (details in `docs/PERFORMANCE.md`): Manta is faster where an
  implicit solve is cheap (kin 0.34×, single-element plasticity 0.14–0.15×,
  orthotropic cases 0.01–0.06×, 50 % compression 0.76×). It is slower for two
  distinct reasons: **RungeKutta laws** (`law2-jc` 5.9×, `cyclic` 2.9×,
  `rate-fast` 1.9×, `rate-slow` 5.0×, `dogbone-tet4-csrk` 239×) are dominated
  by the law's own rate-form integration (independent of `nIncr`), and the
  **structural dogbone** (2.46×) is dominated by ~13 Newton iterations per
  increment, each with an assembly and a MUMPS factorization. No setup option
  changed this materially; the exception was reducing the dogbone from 20 to
  10 increments (converged: 0.04 % difference), which took it from 4.7× to
  2.46×.
