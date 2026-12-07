# GreenCity77 · Port Lazurny

The 38.8 s showcase uses a single 36 s Isaac Lab neighborhood recording. Six Green robots with black armour and a green visor wave share the district. Eight cameras follow the crossing signal, the market exchange, a contact-driven football strike, a run along the quay, and the ferry signal. The action plays at the recorded speed.

Open **GreenCity77.usdz** in Isaac Sim 6.2. The opening view is the sunset harbour overview. Select a shot under **World → ShowcaseCameras** and use the camera's source range in seconds to find its action on the 50 Hz timeline. The stage plays back the recorded fleet, ball and signal changes. The trailer moves from sunset to twilight.

## Render again on mlrig

Use the runtime documented in [mlrig-runtime.md](../scripts/mlrig-runtime.md). Set the three paths to the qualified take and fresh output folders. Keep the take's coast, city layers and textures available to the renderer.

~~~bash
bash scripts/render_green_city_77_.sh "$TAKE" "$REEL" \
  --showcase --gpu 0 --dlss quality --package-scene

runtime=/home/mmv/isaac_lab_arena/runtime/IsaacLab-Arena-main
"$runtime/.venv/bin/python" -m scripts.finish_green_city_77_showcase \
  "$TAKE" "$REEL" "$MASTER"
~~~

The renderer writes the portable USDZ in the reel folder. The mastering command writes the 1440p trailer, a poster from the RTX portrait shot, and the verification report. The report identifies the source recording and packaged scene by SHA-256 and maps the cut, poster and contact audio to the original simulation clock.

For a fresh live physics run, pass the qualified shared controller and the complete coastline to the city launcher. Seed 1739 supplies the film. Seed 2213 also completed all six missions with this calibration.

~~~bash
bash scripts/run_green_city_77_.sh "$TAKE" --seed 1739 --profile balanced \
  --neighborhood --record-poses --coast "$COAST" --shared-motor "$CHECKPOINT" \
  --human-motion-gain 0.75 --human-gait-gains 0.75 1.10
~~~

The gait gains apply to the active walking and running reference modes. The shared controller still drives Green's joints against the physical terrain and ball. Compare the recorded poses against the CMU verification recordings with the existing motion evaluator. [Motion reproduction and scoring](../green_locomotion/HUMAN_MOTION.md)

## Asset credits

- Green robot geometry by Sber Robotics Center. This version adapts the shell finish and visor for the showcase. [Green model source](https://github.com/greenvla/GreenSim/tree/8daa5cb5f8632a8a4e7a07553028cc580542c465/assets/green_open_source) · [MIT license](https://github.com/greenvla/GreenSim/blob/8daa5cb5f8632a8a4e7a07553028cc580542c465/LICENSE)
- The Xiaomi SU7 model by s1657270997 was adapted for the district. [Source model](https://sketchfab.com/3d-models/su7-7296a91633d74c6eb113010e2ed75eda) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)
- Four traffic models from Tencent TAD Sim, copyright 2024 THL A29 Limited, were adapted for the district. [Vehicle source details](assets/green_city_77_traffic.md) · [Apache 2.0 notice](assets/licenses/TAD_Sim.txt)
- The Innerscene football was adapted for the court. [Source model](https://www.innerscene.com/tools/library/3d-parts/soccer-ball-f39dfd50) · [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/)
- The concrete, asphalt, palm bark and rocky terrain maps are from Poly Haven. [Poly Haven asset license](https://polyhaven.com/license)
