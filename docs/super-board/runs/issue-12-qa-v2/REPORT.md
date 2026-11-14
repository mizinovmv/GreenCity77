# Independent QA recheck #12 / PR #13 — source PASS

Reviewed product head: `f751fe09aa33aa193f2feec77100b3ac6f8dffc2` (2026-11-13).
This QA commit adds tests/evidence only. No product code, scene config or merge policy changes.
Read literal issue ACs, task-spec, AGENTS, Reviewer R1 and parent fix report.
Codex QA skills-readiness: ready; all required helpers resolved and read.
Public seam: constructor / reset / update; stdlib unittest, no mocks of evaluator logic.

| Literal AC | Fresh evidence |
| --- | --- |
| AC1: per-env observation contract | Inspected episode-observations.md against dataclasses and validation: origin/current E XY, full C extents, release, speed vectors, explicit fall/forbidden flags, fixed positive dt and per-env reset documented. PASS. |
| AC2: 10 m then simultaneous continuous dwell | Existing independent phase/net-distance, zero transition credit, round-up/saturation and withheld-tool tests rerun. New literal count checks cover int/int, int/float, float/int, ordinary nonintegral and adjacent representable near-integral inputs. PASS. |
| AC3: negatives/reset/isolation | Each tool and all six crate faces, release, vector norms/equality, transient placement/fallout, missing/NaN/inf observations, fall/forbidden flags, changed dt, sticky failure, reset origin/dt/dwell and two-env independence rerun. Extreme-ratio checks independently exercise every tool held/outside and reset one env while another advances. PASS. |
| AC4: source-only scope | All 14 tests run without Isaac Sim; full diff contains only source/tests/docs. No assets, weights, credentials or simulation outputs. Adapter, physical walking/pickup/release and 100 environments remain UNPROVEN in #4. PASS for source scope. |

R1 reproduced on actual previous source `540b716dfa88236d60572dc410aedc6499b8bb81`:
- `dwell=5e-324, dt=2.0`, all tools held and outside: second update falsely succeeds with count 0.
- `dwell=1 (int), dt=5e-324`: second update raises OverflowError.
- Identical observations on reviewed head: success False, count 0, no exception in both cases.

Fresh retained tests: 14/14 PASS (7 builder, 7 independent QA). Timing cases include
`.5/.2 → 3`, `5/2 → 3`, `1/.25 → 4`, `.3/.1 → 3`, `.9/.3 → 4`.
The last case uses exact represented float values: three represented .3 steps are
slightly shorter than represented .9. This is the conservative mathematical ceiling,
not a claim of decimal tolerance. Adjacent floats around dwell .5 and dt .25 verify
both sides of the threshold. Tiny subnormal, max finite float, mixed integer dt/dwell,
`2**1023`, equal extremes and opposing extremes exercise no early/zero-step success.
Huge required counts are checked for early rejection, not iterated to completion.

Sensitivity: independent QA suite alone kills 14/14 disposable source mutants,
including restoring old float ceil and replacing ceiling with floor. Other mutants
cover walk threshold, fall/forbidden flags, release, bounds, speed equality, streak,
dt changes, finite validation and global reset. Each kill is a test assertion/error,
not a text-pattern assertion; AST identifies the changed ceiling assignment. The
actual product file is never changed. Fresh baseline passes before mutations.

Commands / evidence:
- `python3 -m unittest discover -s tests -v` — tests.log, 14 tests PASS.
- `python3 docs/super-board/runs/issue-12-qa-v2/sensitivity.py` — sensitivity.log, 14 mutants killed and old/current repro.
- Python compile of all PR Python files, configured shell/robot/JSON checks and `git diff --check` PASS.

Security: complete PR diff reviewed directly with pr-security-review; 0 retained
findings after false-positive filtering. No subprocess/network/deserialization/auth
or sensitive-data sink in product changes. Subprocesses in sensitivity.py execute
fixed local test/git commands in disposable dirs; test-only code and trusted local
inputs do not establish an attacker exploit path. Numeric resource consumption is
excluded by skill; timing correctness is addressed as product QA above. No children.

Test gaps (not written): no remaining High source gap found; no app-specific verifier
map exists (generic starter is not proof). Runtime equivalence, step freshness,
world-to-crate transforms, actual release/contact and telemetry trust remain #4.
Screenshots intentionally omitted: repository/CLI evaluator ACs, no UI.
Prior v1 evidence did not cover R1 and cannot approve this head. Independent Review
is still required. Existing 400-line merge policy is unchanged; QA authorizes no merge.
