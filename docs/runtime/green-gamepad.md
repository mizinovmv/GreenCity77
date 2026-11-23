# Last Parcel on mlrig

Use the pinned Isaac Lab runtime and the active graphical session on mlrig. Connect a Sony controller, then start the episode from the repository root.

```bash
export DISPLAY=:1 XAUTHORITY=/run/user/1000/gdm/Xauthority
export GREEN_CITY_MODULE=green_game.play GREEN_CITY_VISUALIZER=kit GREEN_CITY_GPU=1
GREEN_RUN_ROOT=/path/to/new-game-run \
  bash scripts/run_green_city.sh detailed --seed 17 \
  --terrain-residual /home/mmv/isaac_lab_arena/issue57/train-t6/model/residual.pt
```

Push the left stick forward to walk, use the right stick to steer, hold L2 for slower movement and press Circle to stop. Walk through the center of the curb approach and continue toward the entrance at the far end of the plaza. The panel displays the current phase and the simulation timer. The episode checks native foot loads on the plaza before it can score arrival at the entrance.

The episode caps forward walking at 0.5 m/s, the command used in the verified city curb trial. The watchdog ramps movement toward zero if recognized input events and the companion motion stream are silent for 0.5 s. A readable motion node lets the controller keep a held stick active even when its value stays constant. Run `python3 -m green_game.gamepad --seconds 5` to check which nodes the account can read and see the live commands.

Use `GREEN_CITY_VISUALIZER=none` for a headless input test. The run directory retains `result.json`, `run.log` and `exit.status`. The result records measured phase transitions, elapsed simulation time, and the final position.
