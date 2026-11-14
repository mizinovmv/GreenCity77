# Issue #10 QA, first pass

Verdict: **PASS** for the five literal robot-preparation ACs. No retained product or
security findings. Simulator import, gravity/contact, locomotion, collection and
100-environment behavior have **not** been validated by this card.

Builder/product revision: `23cc957ed3733b32a7e4acc645608b922746e38c`.
Product script SHA-256: `fe1f63725c04c6cbf4538c4bbbfe6b7b7e34e61169b2a5f50145092d89ee8092`.
QA changes add tests/evidence only; product code is unchanged. Literal issue #10,
PR #11, all four review-comment threads and current AGENTS.md were read. Threads
contain author explanations, with no human questions or defect findings.
Execution date: 2026-11-13 UTC; mlrig's clock displays 2026-11-14.

## Per-AC test-gap ledger

Unit column is filled for every AC first. This asset CLI's useful seams are the
public `prepare(source, destination)` filesystem operation and actual CLI process;
isolated pure-helper tests alone cannot prove any of the five ACs. Component means
filesystem integration below; e2e means actual remote source/artifact audit.

| Literal AC | Unit | Component / filesystem integration | CLI / real-source e2e | Result |
|---|---|---|---|---|
| 1. Real mlrig preparation, SHA-256 inventory, unchanged source | n/a: requires files and real source | `tests/test_prepare_green_robot_qa.py:60` compares every input byte and independently computed manifest hashes | `audit_remote.py:25`–32,97; builder artifact and fresh run both PASS; `remote-fresh-run.exit` = 0 | PASS |
| 2. All visual/collision references and exact names/types/axes/limits/mimic/masses/inertias; only documented transformations | n/a: requires actual XML/files | `tests/test_prepare_green_robot_qa.py:60` canonical XML oracle with distinct visual/collision geometry, nonzero inertial origin, off-diagonal inertia, limits, mimic and dynamics | `audit_remote.py:35`–61,79–94; full XML comparison, 103 visual + 29 collision refs, all 103 unique mesh hashes | PASS |
| 3. Free base, no world support/model substitution/gravity disable/joint replacement | n/a: structural file contract | `tests/test_prepare_green_robot_qa.py:60,123`; exact XML comparison and physical/nonidentity/fixed world rejection | `audit_remote.py:62`–78; root is the unique unattached `root`, connected acyclic graph; `pelvis_fixed` is root→pelvis_link; complete XML proves no added gravity or fixed-floor nodes | PASS, structural only |
| 4. Missing mesh, unexpected world attachment, existing destination, failed preparation cannot destroy source or publish partial model | n/a: requires filesystem state | Builder `tests/test_prepare_green_robot.py:37`–75; QA `tests/test_prepare_green_robot_qa.py:89,101,112,136,140,144`: late partial copy, silent corrupt copy, post-write validation failure, ambiguity, nested destination and full-operation destination race | n/a: deterministic faults use small isolated fixtures; no fault injection into real source/artifact | PASS |
| 5. Commands/provenance/count/mass audit; no heavy meshes in Git; separate static and physical validation | n/a: evidence contract | CLI manifest assertions `tests/test_prepare_green_robot_qa.py:75`–87 | Full remote manifest and independent audit committed here; 105 joints, 106 links/inertials, 103 unique meshes, 80.82813888 kg; no assets copied into Git | PASS |

## Test quality and red witnesses

Builder's seven tests passed independently. High gaps were exact model/manifest
preservation and cleanup after a populated staging or validation failure. Eight QA
tests close those gaps and additional path/race branches. Expected model parameters
come from a literal fixture and Python's XML canonicalizer, never the preparer's
`semantic()` or manifest booleans. Fault mocks inject external filesystem failures;
assertions inspect real source, staging and destination, not mock call counts.

`check_test_sensitivity.py` makes temporary copies of product/tests, applies one
mutation, executes the targeted test, and requires an assertion failure. Seven
mutants were killed (see `test-sensitivity.log`): omitted copy hash check, omitted
post-write comparison, accepted nonidentity world origin, accepted ambiguous mesh,
publication after a partial copy failure, changing the axis in both the output and
product's internal oracle, and accepting a destination inside source. Unmodified
product then passes all 15 tests. No mutant touched the checkout or remote source.

Test gaps (not written): Medium — a concurrent external edit to source, an OS error
writing provenance or executing renameat2, and missing/invalid inertia fixture
branches are not individually injected. Existing staging scope/exception behavior
was inspected; these are not uncovered ACs. Low — argparse usage/error text is not
pinned. There is no project-specific verifier map; the generic template supplies no
additional proof. Browser, account, auth and route tests are inapplicable.

## pr-security-review

**0 retained findings**, including independent false-positive filtering performed
in this worker as explicitly requested, without children. Complete product diff
against `origin/main` merge-base was reviewed, plus new QA helpers/tests.

Input flow: trusted local CLI source/destination → ElementTree parse → relative mesh
validation → copied/hash-checked files in owned staging → renameat2 NOREPLACE.
There is no subprocess/eval/deserialization/shell interpolation in the preparer.
ElementTree does not resolve external XML entities. Absolute/traversal/package
references and source symlinks are rejected; only URDF/referenced meshes are copied.
No network, authentication or elevated privilege boundary is introduced.

False-positive candidates rejected: CLI flags/path selection are trusted under the
skill's threat model; an attacker concurrently replacing source files would require
prior write access and is not a demonstrated new privilege boundary; XML expansion
resource exhaustion is an excluded DoS class; unavailable Linux renameat2 is a
portability/error-handling concern, not an exploitable vulnerability. None meets
the required concrete Medium/High impact and ≥8/10 confidence threshold.

## Real mlrig evidence and exact commands

Existing sessions/processes were inspected first. #1 installer/compatibility jobs
and unrelated voice process were left running. No package, tunnel, service, original
asset or builder artifact was modified. Read-only audit used the ml-rig alias after
`ssh -G ml-rig` and a successful BatchMode probe; endpoint localhost:2222,
IdentitiesOnly yes, no ProxyJump. No credentials are recorded here.

Source: `/home/mmv/dev/mmv-green-robotics/green_challenge_sim/assets/green_open_source`.
Builder artifact: `/home/mmv/isaac_lab_arena/robot_assets/green`.
Builder `issue10-scripts/prepare.exit` = 0; its executed script hash matches the
current PR code. Builder's pinned manifest hash is
`a61fd824cc386906c4e1fed7128309a6382a83f365df5924707af600ded26335`.
The copied `remote-provenance.json` is semantically complete but compacted for Git;
the hash above belongs to the original, byte-for-byte remote file, independently
measured in both audit results. Source and prepared URDF hashes match Builder docs.

Fresh preparation used owned `/tmp/green-issue10-qa.3gXmkc`, remote tmux
`green-assets-issue10-qa-v1`, with `run.log` and `run.exit`. The exact uploaded
launcher is `fresh-prep-launch.sh`; `cmp` verified identical fresh/builder manifests.
The source inventory matched the original builder manifest before and after the
fresh prep. Both audit results independently compare the entire actual model,
manifest inertials, joint lists and source/mesh hashes. The positive-definite
inertias are a numerical structural check, not proof of simulator stability.

```bash
python3 -m unittest discover -s tests -v
python3 docs/super-board/runs/issue-10-qa-v1/check_test_sensitivity.py
python3 -m py_compile scripts/prepare_green_robot.py tests/test_prepare_green_robot.py tests/test_prepare_green_robot_qa.py docs/super-board/runs/issue-10-qa-v1/audit_remote.py docs/super-board/runs/issue-10-qa-v1/check_test_sensitivity.py
bash -n docs/super-board/runs/issue-10-qa-v1/fresh-prep-launch.sh
git diff --check
ssh -o BatchMode=yes -o ConnectTimeout=10 ml-rig python3 - /home/mmv/dev/mmv-green-robotics/green_challenge_sim/assets/green_open_source /home/mmv/isaac_lab_arena/robot_assets/green /home/mmv/isaac_lab_arena/issue10-scripts/prepare_green_robot.py < docs/super-board/runs/issue-10-qa-v1/audit_remote.py
```

Results: 15/15 tests PASS; 7/7 mutation witnesses fail as intended; Python and shell
syntax PASS; every committed JSON parses; diff whitespace PASS; both real asset
audits PASS; fresh preparation exit 0. Logs are run-owned, not stale Builder tests.
Screenshots intentionally omitted: CLI/filesystem change, no visual AC or app flow.
No overall simulation/task-completion claim is made. Next owner: Reviewer.
