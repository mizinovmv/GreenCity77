# Human motion for the Port Lazurny fleet

The six residents share a reference policy trained from human optical motion capture. At each 20 ms control step, it observes the separation and relative velocity of the ankles, speed normalized by leg length, and the active task. Two networks predict twelve anatomical angles and their angular velocities. The controller compares those predictions with the simulated robot and sends bounded joint references to the native Green balance actors. The simulation still owns foot contacts, stopping, and contact with the ball.

## Reproduce the weights

Use the repository's pinned Python environment on mlrig, plus `ezc3d==1.7.2` for offline C3D decoding. Download the named C3D takes from the CMU subject pages into a directory called `data`. The training module lists the exact `TRAIN`, `HOLDOUT`, and `VERIFICATION` take identifiers. The data used in this project was obtained from the CMU Graphics Lab Motion Capture Database, created with funding from NSF EIA-0196217. [CMU motion capture database](https://mocap.cs.cmu.edu/)

```sh
python -m green_locomotion.train_human_motion data results/pose
python -m green_locomotion.train_human_motion data results/policy \
    --velocity-for results/pose/human-motion.npz
python -m green_locomotion.train_human_motion data results/policy --verification-only
```

The trainer uses seed 2701. Each network receives 2,400 optimization updates. It balances the sampling of task types and recordings. The 17 training takes cover walking, jogging, soccer kicks, waving, and conversation. Quiet intervals supply the standing references. The generated reference manifest records the raw-file hashes and the selected performer for paired conversations.

## Run and measure

Add `--human-motion-checkpoint /absolute/path/to/results/policy/human-motion.npz` to the recorded `--neighborhood` run with the street, walking, and running actors. The trailer uses the balanced actuator profile and a reference gain of 0.75. A recording stores the model digest and the number of decisions in each motion mode for each robot.

```sh
python -m green_locomotion.evaluate_human_motion /path/to/original-take results/policy --split verification
python -m green_locomotion.evaluate_human_motion /path/to/trained-take results/policy --split verification
```

The evaluator uses observed world-link positions and the same pelvis-relative measurements for both skeletons. It samples locomotion at 16 stride phases and gestures at 16 points in the action. It reports pose error, signed angular-velocity error, and error in mean angular speed for each robot and action. The verification set also measures the final 2.5 seconds of standing. Capture 19_08 uses the other performer from the training interaction. These comparisons describe motion on a small set of recorded actions.

## Shared actuator policy

The neighborhood accepts one TorchScript checkpoint through `--shared-motor`. A single network call produces the 25 whole-body motor actions for every robot at 50 Hz. It receives the native joint observations, the task command, and the measured difference from the human pose and angular velocity. The checkpoint includes the motion library. Foot contacts, stopping, ball strikes, and gesture timing come from the simulated episode. The native joint layout and actuator configuration remain runtime dependencies.

For training, capture the walking, football, and running teachers in neighborhood episodes with `--record-poses` and `GREEN_MOTOR_DEMONSTRATIONS=1`. Use separate seeds for the training demonstrations and teacher validation. The following commands use the files produced by the reference trainer above.

```sh
python -m green_locomotion.motion_clips results/pose clips.npz --standing data/111_28.c3d
python -m green_locomotion.train_shared_motor \
  --teacher "$WALK" "$BALL" "$RUN" \
  --demonstrations teach29/motor-demonstrations.npz teach37/motor-demonstrations.npz \
  --validate teach71/motor-demonstrations.npz \
  --rank 24 --steps 1500 --clips clips.npz --output distilled.pt
python -m green_locomotion.refine_shared_motor --actor distilled.pt --clips clips.npz \
  --urdf "$GREEN_URDF" --config "$GREEN_WBC_FREEZE/config.yaml" --recordings teach29 teach37 \
  --strength .82 --output motor.pt
```

The first fit distills the teachers into shared layers with command-conditioned projections. The second fits joint corrections from observed robot kinematics, actuator limits, and retargeted motion. The optional contact search runs complete episodes. Use its own output directory. It writes the trial scores and the fixed-gain deployment checkpoint.

```sh
python -m green_locomotion.optimize_shared_motor --actor "$MOTOR" --district "$DISTRICT_USDA" \
  --references "$TRAIN_REFERENCES" --population 16 --replicates 2 --generations 5 \
  --warm-start --visualizer none --device cpu
python -m green_locomotion.train_motion_balance --actor "$MOTOR" --output "$PPO_OUTPUT" \
  --num-envs 100 --updates 64 --visualizer none --device cuda:0
```

Run the resulting actor with the same neighborhood and camera configuration as the trailer. The fleet report identifies the checkpoint by SHA-256 and records the number of policy decisions per robot. Each scored window uses actual world-link poses. Kicks are aligned to the first physical foot contact and matched to the striking side when the sensor record provides it.

```sh
bash scripts/run_green_city_77_.sh "$TAKE" --seed 17 --profile balanced --record-poses \
  --coast "$COAST" --neighborhood --shared-motor "$MOTOR" --human-motion-gain .75
python -m green_locomotion.evaluate_human_motion "$TAKE" "$REFERENCES" --split pooled
python -m green_locomotion.train_human_motion data "$REFERENCES" --reserved-only
python -m green_locomotion.evaluate_human_motion "$TAKE" "$REFERENCES" --split reserved
```

The pooled comparison reports the mean distance to the same task-specific reference library for each robot. For each human recording, it computes the mean distance to the other recordings and reports the 90th percentile across recordings. The three measures are phase-matched pose, angular velocity, and mean angular speed. Small samples and differences in gesture intent limit interpretation. Take 10_05 supplies the verification soccer kick. Earlier evaluations used 10_04, which the CMU catalog identifies as walking. The reserved comparison adds two walks, two runs, and two signals. [CMU subject 10 catalog](http://mocap.cs.cmu.edu/search.php?subjectnumber=10)

The contact experiments fit foot placement and stance assistance in simulation with `contact_balance` and `optimize_shared_motor`. The optimizer supports independent runner replicas and a soccer configuration with eight physical balls. Each footballer has a filtered contact sensor for its own ball. A fresh soccer scene provides the initial ball poses for each generation. The learned gains are fixed in the exported motor.

`fit_strike_motion` fits a phase-dependent correction from measured robot trajectories, using the recorded contact side, forward kinematics, and training-only human kicks. `fit_standing_motion` fits a double-support posture response from completed physical episodes. It uses quiet human standing windows for the torso and arms, and can take a separate idle recording for weight shifts. Its correction blends in after movement has ended. The fitted components and reference data travel in the same TorchScript checkpoint. The reference clips, event cues and navigation commands supply the desired action. The network and physical drives generate the body motion.

The standing fit below uses two measured city episodes from separate seeds. The last clip supplies movement around the neutral standing pose.

```sh
python -m green_locomotion.fit_standing_motion --actor "$ACTOR" --output city.pt \
  --urdf "$GREEN_URDF" --config "$GREEN_WBC_FREEZE/config.yaml" \
  --recordings train67 train87 --standing data/111_28.c3d data/82_08.c3d \
  --weight-shift data/140_06.c3d --gain 1.15
```

For experiments with the courier, `fit_stride_motion` learns a periodic actuator correction from running windows and the training-only human stride library. The trainer uses bilateral symmetry and applies smaller leg adjustments during stance. Evaluate any change in full city episodes including the approach, the airborne strides, the lane limits and the supported stop. The independent reference recordings in the reserved split provide a separate measurement of transfer.

## Aligning soccer motion to the ball

The CMU soccer captures include markers on the ball. `soccer_contact` locates its first observed movement near the swing, determines which ankle is closest, and extracts the same 0.60 seconds before and 0.56 seconds after the event used in the physics evaluation. When the markers disappear during the strike, the manifest distinguishes the last observed movement before occlusion. The original ankle-speed comparison remains available for comparison with earlier results. [CMU soccer recordings](https://mocap.cs.cmu.edu/search.php?maincat=4&subcat=7)

```sh
python -m green_locomotion.soccer_contact data ball_refs
python -m green_locomotion.fit_strike_motion --actor "$ACTOR" --references ball_refs \
  --urdf "$GREEN_URDF" --config "$GREEN_WBC_FREEZE/config.yaml" \
  --recordings train67 train87 --lead 4 --support-gain .45 --gain .56 --output strike.pt
python -m green_locomotion.identify_strike_response initialize --actor strike.pt --output initial.pt
```

The identification trainer perturbs the arm, torso and leg response independently before and after contact. Run each batch from its own empty directory, with absolute paths to the inputs. Each batch uses eight physical balls and records the striking foot, contact time, recovery trajectory and mission outcome. Change the perturbation seed and the initial distance across batches. The following fit selects the successful physical trial closest to the three training captures.

```sh
python -m green_locomotion.identify_strike_response record --actor "$INITIAL" \
  --district "$DISTRICT_USDA" --seed 411 --start-offset 0 --radius .35 --visualizer none --device cpu
python -m green_locomotion.identify_strike_response fit --actor "$INITIAL" --references "$BALL_REFS" \
  --trials "$TRIAL1" "$TRIAL2" "$TRIAL3" "$TRIAL4" --observed-best --output contact-motor.pt
```

Apply the standing fit to the resulting actor and validate the whole fleet. The city’s footballer begins at the same distance on different city seeds. Additional soccer trials with changed starting distances test whether contact timing transfers. To compare a new policy and an older policy using ball timing, give the pooled evaluator a reference directory containing the same non-soccer references as the original and the kick files produced by `soccer_contact`.

## Learning weight shifts after arrival

Seven matched physics trials measure how pelvic height, roll, pitch, and each hip and knee affect the standing body. Each trial excites a single input at eight frequencies. A baseline from the same seed supplies the unperturbed motion. The fitter uses the observed response across settled residents to track a supported weight shift in the human training capture. The arm fit uses a separate supported standing interval. The running command fades as each robot settles. The complete controller travels in one checkpoint.

Generate one probe per channel, then run the same neighborhood rollout for the original checkpoint and for each probe. Retain the fleet results and 50 Hz poses in directories named here as `baseline` and `probe0` through `probe6`.

```sh
for channel in 0 1 2 3 4 5 6; do
  python -m green_locomotion.identify_standing_response probe --actor "$MOTOR" \
    --channel "$channel" --output "probe$channel.pt"
done
python -m green_locomotion.identify_standing_response fit --actor "$MOTOR" \
  --baseline baseline --probes probe{0,1,2,3,4,5,6} --capture data/140_06.c3d \
  --amplitude 1.6 --output weight-shift.pt
python -m green_locomotion.standing_context --actor weight-shift.pt \
  --arms data/82_08.c3d --arm-gain 1.5 --release 1.0 --output standing.pt
python -m green_locomotion.evaluate_standing_windows "$TAKE" "$REFERENCES"/verification-rest-*.npz
```

The duration-matched comparison scores the last 125 physical samples before the final timestamp against all complete, nonoverlapping 125-sample windows from each comparison recording. Each recording receives equal weight regardless of duration. Human comparison windows are scored against the other recording. The original pooled comparison uses each complete human take. Report both results. With two reference recordings, the empirical limits describe this sample of standing motion.
