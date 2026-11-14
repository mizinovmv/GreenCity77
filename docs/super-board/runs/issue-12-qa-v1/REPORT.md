# QA #12 — source PASS, 2026-11-13

Product revision: `2a5f39e50b9f12cb5acb38f09fccea4c8ce2ea89`; QA adds tests/evidence only.
Local tests: `python3 -m unittest discover -s tests -v` — 11/11 PASS (6 Builder + 5 independent QA).

| Literal AC | Independent evidence / result |
|---|---|
| 1: per-env observation contract | `docs/episode-observations.md` defines reset origin/current XY, E/C frames, full extents, release/contact trust, velocities, flags and fixed positive simulation dt. PASS by inspection and malformed-input tests. |
| 2: 10 m then simultaneous continuous dwell | `test_phase_gate_net_displacement_and_round_up`: early placement, repeated short trips, 9.994 m vs 6-8-10 triangle, latched milestone, zero transition credit, ceil(.5/.2)=3 and saturation. `test_no_individual_tool_completion_history`: alternating withheld tools never succeeds. PASS. |
| 3: behavioral rejection/reset/isolation | `test_every_tool_and_face_release_norm_and_streak_restart`: each of four tools, six full-bound faces, inclusive boundary control, held tool, diagonal speed norms/equality, fallout revokes success, three fresh samples required. `test_invalid_flags_data_and_dt_fail_closed_until_reset`: fall/forbidden true, missing/non-boolean flags, NaN/±inf in each tool vector, missing tools, invalid/changed dt, sticky failure and recovery. `test_reset_isolates_origin_dt_failure_and_dwell`: independently advancing/resetting two envs. PASS. |
| 4: no Sim / runtime claims / heavy artifacts | Tests import stdlib and local evaluator only; full diff inspected, text files only. Adapter, physics, walking/pickup/release and 100-env rollout remain UNPROVEN in #4. No SSH or runtime mutations. PASS for source scope. |

Sensitivity: 13/13 in-memory source mutants killed by the independent suite alone; original product file unchanged. Mutants: walk `>=10` to `>=9` / `>10`; drop fall / forbidden / release / lower-bound / upper-bound checks; speed `>=` to `>`; ceil to int; retain interrupted streak; ignore dt changes; remove finite validation; clear all envs on reset. First 12 produced assertion failures; all-env reset produced KeyError in the isolation witness. Original suite rerun green after mutation checks.

Upstream inspected locally: Arena AGENTS, author-environment, temporal.py, object_settling.py, progress_tracking/progress_tracker.py and predicates/progress design at supplied pinned checkout. Count saturation/reset, strict norms, next-step phase activation and current final conditions match reference intent; actual runner equivalence was not executed. Future #4 must reuse Arena counters and step-index guards rather than run two counters.

Trust limits: input is adapter-authored telemetry, not evidence of physical motion. No step-index/freshness checks here: stale callbacks, fabricated extents, false violation flags or incorrect release flags can yield success. Contract explicitly assigns these guarantees to #4; source ACs do not establish them. Crate rotation/world transforms must be tested in the adapter. Tiny/huge numeric stress ranges were not exhaustively fuzzed.

Security diff pass: no high-confidence exploitable findings; no subprocess/network/deserialization/auth or secret flows introduced. Reviewed directly, no children per task. Test-gap ledger: unit checks above; component/e2e n/a for this engine-independent public reset/update boundary. No app-specific verifier map exists; generic verify-app is a starter template. No remaining High source gap found.

Verification: unittest 11/11; py_compile evaluator and both test modules; configured checks (bash -n setup launcher, py_compile robot preparation, json.tool factory config); git diff --check all PASS. Screenshots omitted intentionally: repository/CLI ACs, no UI. PR remains draft; independent Review/merge gate still required. QA evidence increases PR beyond the configured 400-line auto limit; policy is unchanged and QA does not authorize a merge.
