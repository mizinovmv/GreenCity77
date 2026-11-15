# Green factory — SimReady tool kitting

The user changed the task to use ready-made assets from
https://huggingface.co/datasets/nvidia/simready-assets . This replaces the earlier
banana/apple/drill/YCB asset set. It does not replace the GreenChallenge robot,
Isaac Lab 3.0, factory setting, 10-metre walk or 100 parallel environments.

Green walks 10 metres to a factory workbench and collects four tools into an
open collection box: rubber mallet, combination pliers, Phillips screwdriver, adjustable
wrench. Collection order is unrestricted. All four must be released and remain
settled inside the crate at the end. Operating the tools or wrench jaw is not
part of the task.

Dataset revision: `7879e0e50423290300ac20ecd6e727325f680b60`.
All six selected packages have a declared CC-BY-4.0 license; preserve the actual
package license/attribution and validate the BOM/dependency hashes when caching.
Download only selected packages with their supporting files, not the 490GB dataset.

| Role | Package | Root USD within package |
| --- | --- | --- |
| Rubber mallet | `handTool_hammer_rubberMallet_a01` | `simready_usd/sm_handTool_hammer_rubberMallet_a01_01.usd` |
| Combination pliers | `handTool_pliers_combination_a01` | `simready_usd/sm_handTool_pliers_combination_a01_01.usd` |
| Phillips screwdriver | `handTool_screwdriver_phillips_ph2_a01` | `simready_usd/sm_handTool_screwdriver_phillips_ph2_a01_01.usd` |
| Adjustable wrench | `handTool_wrench_adjustable_a01` | `simready_usd/sm_handTool_wrench_adjustable_a01_01.usd` |
| Open collection box | `box_cardboard_open_a01` | `simready_usd/sm_box_cardboard_open_a01_01.usd` |
| Factory workbench | `furniture_workbench_standard_e01` | `simready_usd/sm_furniture_workbench_standard_e01_01.usd` |

The empty collection box stands on the factory floor beside the workbench.
Origins are spaced25m. Source triangle coverage proves a continuous bottom; the conservative cooked 0.552 x 0.436 m
usable rectangle accounts for native contact skin and edge folds. This does not prove PhysX
retention. Thin tools must
not fall through the bottom or a collision simplification, and a single convex
hull must not seal the opening. Use the physics variants required by the packages
and the actual backend (`PhysX=Enabled` for the selected packages).
Measure actual dimensions/masses and coordinate units; keep package geometry and
physically meaningful collision settings. Do not substitute procedural tool proxies.

Acceptance still requires real joints/contacts/grasp/release, no root/object
teleportation or scripted attachment, independent resets, and evidence of 100
active environments with per-env outcomes. SimReady profile metadata and static
source tests do not establish successful simulation or control.

The old project may supply Green robot geometry, joints and inertial properties.
The user's 2026-11-14 authorization also permits the existing Green WBC controller,
weights, configuration and joint/observation mappings. Old scenes and runtimes
must not be reused. Source assets, heavy caches, weights and runtime outputs
remain outside Git. Scene Build #3
updates the executable task config and PR #8 to match this document; it must
remove old YCB/Arena-object references from the final implementation. Robot
preparation #10 is independent of this object-set change.

The simplified implementation path uses ready Arena Unitree/GR1 examples as
reference diagnostics in [#25](https://github.com/mizinovmv/isaac-lab-arena/issues/25),
including a minimal stage with 100 Green environments driven by WBC. Physical pickup of one rubber mallet
by Green is tracked in [#26](https://github.com/mizinovmv/isaac-lab-arena/issues/26).
These stages provide diagnostics and integration milestones; final acceptance
still requires actual Green, the 10-metre walk, all four physically collected,
released and settled tools, and 100 complete parallel factory episodes.
