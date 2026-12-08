# GreenCity77 · Port Lazurny

The 38.8-second showcase uses a single 36-second Isaac Lab recording. Six Green robots with black armour and a green visor wave share the district. Eight cameras follow the crossing signal, the market exchange, a contact-driven football strike, a run along the quay, and the ferry signal. The action plays at the recorded speed.

- **GreenCity77-Trailer.mp4** is the 2560 × 1440, 30 fps trailer with stereo score and sound timed to measured contacts.
- **GreenCity77.usdz** is the portable OpenUSD scene. Open it in Isaac Sim 6.2 and press Play to start from the sunset harbour overview. Select a camera under **World → ShowcaseCameras** and use its source range in seconds to find the action on the 50 Hz timeline. Set the **lighting** variant on **World** to the camera's recommended **Sunset** or **Twilight** look. The stage plays the recorded fleet, ball and crossing signal.
- **GreenCity77-Poster.jpg** comes from the opening full-body tracking shot. The verification files connect the video, the stage and the observed motion to their source recording.

## Render again on mlrig

Use the runtime documented in [mlrig-runtime.md](../scripts/mlrig-runtime.md). Set the three paths to the qualified take and fresh output folders. Keep the take's coast, city layers and textures available to the renderer.

~~~bash
bash scripts/render_green_city_77_.sh "$TAKE" "$REEL" \
  --showcase --gpu 0 --dlss quality --package-scene

runtime=/home/mmv/isaac_lab_arena/runtime/IsaacLab-Arena-main
"$runtime/.venv/bin/python" -m scripts.finish_green_city_77_showcase \
  "$TAKE" "$REEL" "$MASTER"
~~~

The renderer writes the portable USDZ in the reel folder. The mastering command writes the 1440p trailer, the poster, and the verification report. The report identifies the source recording and packaged scene by SHA-256 and maps the cut, poster and contact audio to the original simulation clock.

For a fresh live physics run, pass the qualified shared controller and the complete coastline to the city launcher. Seed 1739 supplies the film. Seed 2213 also completed all six missions with this calibration.

~~~bash
bash scripts/run_green_city_77_.sh "$TAKE" --seed 1739 --profile balanced \
  --neighborhood --record-poses --coast "$COAST" --shared-motor "$CHECKPOINT" \
  --human-motion-gain 0.75 --human-gait-gains 0.75 1.10
~~~

The gait gains apply to the active walking and running reference modes. The shared controller drives Green's joints against the physical terrain and ball. The neighborhood uses a causal position target response of 55 ms for the shoulders, 65 ms for the elbows and neck, 20 ms for the torso, and 12 ms for the hips, knees and ankles. These times are simulation tuning assumptions. The crossing legs and the striker retain their immediate targets for contact and balance. At the crossing, Green eases into the first stride over 0.55 seconds. The market pair has 0.44 seconds to settle after both reach their marks. During the ferry signal, the wrist drive turns the palm with the two elbow pulses and returns it to its resting angle. Compare the recorded poses against the CMU verification captures with the existing motion evaluator. [Motion reproduction and scoring](../green_locomotion/HUMAN_MOTION.md)

The market walk lifts the toes during swing and the opening uses a sustained walking interval. The courier applies landing phase corrections over several control steps and uses a smaller knee compression reference under load. At the ferry, the passive arm eases toward its resting pitch while the right arm signals. The motion report records the simulated settings and comparisons with the earlier physical take.

For the refined motion take, add `--refined-motion` to the physics command. Use the exported courier actor from the delivery bundle to reproduce its run.

~~~bash
bash scripts/run_green_city_77_.sh "$TAKE" --seed 1739 --profile balanced \
  --neighborhood --record-poses --record-support-trace --coast "$COAST" \
  --shared-motor "$CHECKPOINT" --human-motion-gain 0.75 --human-gait-gains 0.75 1.10 \
  --refined-motion --courier-residual "$COURIER" --courier-residual-scale .88
~~~

The refined take uses measured swing clearance and approach speed for the walkers, a supported transition into the market hold, and contact-triggered recovery after the football strike. The ferry arm eases back into its resting stance while preserving both palm turns. The response times and correction bounds are simulation settings.

## Asset credits

- Green robot geometry by Sber Robotics Center. This version adapts the shell finish and visor for the showcase. [Green model source](https://github.com/greenvla/GreenSim/tree/8daa5cb5f8632a8a4e7a07553028cc580542c465/assets/green_open_source) · [MIT license](https://github.com/greenvla/GreenSim/blob/8daa5cb5f8632a8a4e7a07553028cc580542c465/LICENSE)
- The Xiaomi SU7 model by s1657270997 was adapted for the district. [Source model](https://sketchfab.com/3d-models/su7-7296a91633d74c6eb113010e2ed75eda) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)
- Four traffic models from Tencent TAD Sim, copyright 2024 THL A29 Limited, were adapted for the district. [Vehicle source details](assets/green_city_77_traffic.md) · [Apache 2.0 notice](assets/licenses/TAD_Sim.txt)
- The Innerscene football was adapted for the court. [Source model](https://www.innerscene.com/tools/library/3d-parts/soccer-ball-f39dfd50) · [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/)
- The concrete, asphalt, palm bark and rocky terrain maps are from Poly Haven. [Poly Haven asset license](https://polyhaven.com/license)
