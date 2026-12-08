# Human motion for the Port Lazurny fleet

The six residents share a reference policy trained from human optical motion capture. At each 20 ms control step, it observes the separation and relative velocity of the ankles, speed normalized by leg length, and the active task. Two networks predict twelve anatomical angles and their angular velocities. The controller compares those predictions with the simulated robot and sends bounded joint references to the native Green balance actors. The simulation still owns foot contacts, stopping, and contact with the ball.

## Reproduce the weights

Use the repository's pinned Python environment on mlrig, plus `ezc3d==1.7.2` for offline C3D decoding. Download the named C3D takes from the CMU subject pages into a directory called `data`. The training module lists the exact `TRAIN`, `HOLDOUT`, `VERIFICATION`, and `RESERVED` take identifiers. The data used in this project was obtained from the CMU Graphics Lab Motion Capture Database, created with funding from NSF EIA-0196217. [CMU motion capture database](https://mocap.cs.cmu.edu/)

```sh
python -m green_locomotion.train_human_motion data results/pose
python -m green_locomotion.train_human_motion data results/policy \
    --velocity-for results/pose/human-motion.npz
python -m green_locomotion.train_human_motion data results/policy --verification-only
python -m green_locomotion.train_human_motion data results/policy --reserved-only
```

The trainer uses seed 2701. Each network receives 2,400 optimization updates. It balances the sampling of task types and recordings. The 17 training takes cover walking, jogging, soccer kicks, waving, and conversation. Quiet intervals supply the standing references. The generated reference manifest records the raw-file hashes and the selected performer for paired conversations.

## Run and measure

Add `--human-motion-checkpoint /absolute/path/to/results/policy/human-motion.npz` to the recorded `--neighborhood` run with the street, walking, and running actors. The original reference run used the balanced actuator profile and a gain of 0.75. A recording stores the model digest and the number of decisions in each motion mode for each robot. [Showcase calibration](../green_city/SHOWCASE.md)

```sh
python -m green_locomotion.evaluate_human_motion /path/to/original-take results/policy --split verification
python -m green_locomotion.evaluate_human_motion /path/to/trained-take results/policy --split verification
```

The evaluator uses observed world-link positions and the same pelvis-relative measurements for both skeletons. It samples locomotion at 16 stride phases and gestures at 16 points in the action. It reports pose error, signed angular-velocity error, and error in mean angular speed for each robot and action. The verification set also measures the final 2.5 seconds of standing. Capture 19_08 uses the other performer from the training interaction. These comparisons describe motion on a small set of recorded actions.

## Run the neighborhood with one shared motor policy

On mlrig, pass the shared TorchScript checkpoint and the built coast to the city launcher. The checkpoint includes the motion reference library. The launcher uses deterministic CPU physics and records the shared checkpoint digest and the decision count for each Green.

```bash
bash scripts/run_green_city_77_.sh /path/to/fresh-run \
  --neighborhood --seed 2213 --profile balanced --record-poses \
  --coast /path/to/coast --shared-motor /path/to/shared-policy.pt
```

Use the trained neighborhood checkpoint for this option. Set `GREEN_FIT_TRACE=1` when the run needs the complete control trace for scoring and replay verification.

## Measure the complete action windows

The verification references use CMU take `10_05` for the kick. Regenerate the verification files to use that take. The evaluator accepts `--split pooled` for the held-out and verification recordings, or `--split reserved` for the separate walk, run, and signal recordings. Reports identify missing action windows, the striking foot, and the 90th percentile of human reference variation.

```sh
python -m green_locomotion.soccer_contact data results/ball-reference
python -m green_locomotion.evaluate_standing_windows "$TAKE" \
    results/policy/verification-rest-77_02.npz results/policy/verification-rest-113_21.npz
```

## Build a shared motor from specialist demonstrations

Build the motion library from the generated training references. For this training workflow pass compatible specialist checkpoints to the city launcher. `GREEN_MOTOR_DEMONSTRATIONS=1` writes the specialist inputs and applied actions to `motor-demonstrations.npz`. Capture a separate run for validation.

```sh
python -m green_locomotion.motion_clips results/policy results/clips.npz
GREEN_MOTOR_DEMONSTRATIONS=1 bash scripts/run_green_city_77_.sh "$TEACHER_TAKE" \
    --neighborhood --record-poses --seed 1739 --coast "$COAST" \
    --checkpoint "$STREET" --phase-checkpoint "$WALK" --run-checkpoint "$RUN"
python -m green_locomotion.train_shared_motor --teacher "$WALK" "$STREET" "$RUN" \
    --demonstrations "$TEACHER_TAKE/motor-demonstrations.npz" \
    --validate "$VALIDATION_TAKE/motor-demonstrations.npz" --clips results/clips.npz \
    --output results/shared-motor.pt
```

The trainer uses a 117-value observation with the level-deck height probe, plus the requested motion class. `green_locomotion.refine_shared_motor` fits a contact-conditioned correction offline from pose recordings, the base shared motor, the Green URDF, and its controller YAML. Its output uses the 50-value feedback layout. Verify any new actor in native physics before selecting it for the showcase.
