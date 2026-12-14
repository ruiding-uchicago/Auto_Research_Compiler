# D1. v2's first converged band, on v1's own reference case

The engine's exclusions said it plainly: "NO CONVERGED BAND HAS BEEN RUN FOR THIS VERSION."
This study ran the first one, and it ran it on the case the exclusions nominate --
"a single potential at cell_mode 0 on LiF (2,2,2), which is v1's reference case, so that v2
can be diffed against v1's own number before anything anisotropic is trusted."

    record: results/single_potential_control/Li_in_LiF_run_check_0.json
    request: material_code 0, (2,2,2), 5 images, cell_mode 0, potential_code 0,
             run_check_potential 0, split_double_hump 0
    wall clock: 727.7 s (12.1 min) on one core of a 16-core machine, 52 % CPU
    verdict: supported, contract.verify() True
    E_mig = 0.674622 eV
    a0 = 4.065098327587531 A, +0.961 %, B0 = 68.038 GPa
    hop = 2.874459 A, shortest lattice translation 8.130197 A
    band residual 0.0289 eV/A after 55 FIRE steps, endpoints 0.0257 and 0.0257 eV/A
    34 gates passed, 1 warning, 1 not_applicable (physlite), 0 failed

Three things follow.

1. THE EQUATION OF STATE IS NOT NEW BUT THE BAND IS, AND THE BAND IS CHEAP. "A serial CPU
   job of order an hour" is what both the engine's docstring and its registry fragment say
   a band costs, and that number is what made every subsequent cost claim -- "run_check
   doubles it", "the lane cannot run two of these at once" -- read as a reason not to
   measure anything. Measured: 12 minutes at 52 % of ONE core. The process is effectively
   single threaded, so this machine runs six of them side by side without contention, which
   is exactly what this study then did. The cost argument that justified shipping v2 with
   no converged band was wrong by a factor of five per run and by a factor of thirty in
   aggregate.

2. IT AGREES WITH v1 AND WITH THE LITERATURE WINDOW. 0.6746 eV sits inside the 0.63-0.73 eV
   range the engine's own MATERIALS table carries for LiF. No gate says so -- see D3 -- so
   this is a human reading a number, not a check that ran.

3. THE ONE THING THIS RECORD CANNOT DO is be ranked. Its uncertainty is
   `not_established`, because run_check_potential was 0. That is the engine behaving
   exactly as documented ("a barrier with no interval cannot be compared to another barrier
   with no interval") and it is why this record is registered in the decision as a
   NEGATIVE CONTROL rather than as decision-path evidence: it is the counterfactual that
   shows the tier cannot be built from single-potential runs, on the same pair, the same
   cell and the same band as the tier's own LiF record.
