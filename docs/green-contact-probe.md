# Issue 19: candidate physical contact diagnostic

This is a new bounded joint schedule, not a walking or collection policy.
The initial freebase placement beside the bench is diagnostic setup only.
The frozen linear network has only phase tensors, fixed weights and joint bounds;
`OwnedJointDriver` retains simulator handles. No old policies or controllers are loaded.

Run only in the pinned runtime with immutable PR16/PR8/PR18 dependency snapshots:
`python scripts/probe_green_contact.py --candidate --cache CACHE --output NEW_DIR --visualizer none --device cuda:0`.
Use a scoped remote tmux launcher with a 180-second timeout, log and exit artifact.
No packages, shared cache or dependency PR files are modified.

Parameters are simulation assumptions, not hardware ratings. Hip/knee PD 1000/60,
ankle 1000/50, waist 300/20, shoulder/elbow 80/6, wrist 20/1, fingers 20/1;
effort/speed caps are respectively 120/6, 60/6, 80/4, 35/6, 8/6, 3/4.
Native mimic follower gains stay zero and speed caps follow leader multipliers.
Original geometry, masses, joint graph, gravity and freebase remain unchanged.

The manifest is EXPLICIT_CANDIDATE_SELF_AUDIT_ONLY. PR18's legacy mandatory
`contact_reporting_reviewed=True` marker records the builder's source self-audit;
`independent_review=False` is explicit. This marker must not be interpreted as
independent QA approval. Vendor solver and immutable sources are trust assumptions;
arbitrary plugins and new handles outside owned hooks are unsupported.

Native events and all substeps, per-step joint/root poses, geometry bounds,
release decisions and known holds are retained outside Git. All literal issue19
AC remain open until physical transitions, continuous .5-second release, reset
isolation, repeated queries, injections and actual video/frames pass independent QA.
No claim of walking 10 m, collecting four tools, or running 100 complete episodes.

Docs: pinned upstream `author-environment` skill, Arena builder configuration and
[Lab differential IK source](https://github.com/isaac-sim/IsaacLab/blob/e3f7d9ff1f5d7f8280de3ece9000b7117f66bcf4/source/isaaclab/isaaclab/controllers/differential_ik.py).
A joint schedule fits the existing sealed numerical port; no extra IK package is needed.
