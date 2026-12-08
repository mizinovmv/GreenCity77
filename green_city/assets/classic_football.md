# Classic football

Innerscene's original soccer ball is dedicated to the public domain under CC0 1.0. The Blender adaptation centers the pivot, fits the cover to the court's 12 cm ball radius and softens the gloss. [Source model](https://www.innerscene.com/tools/library/3d-parts/soccer-ball-f39dfd50) · [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/)

To rebuild on mlrig, download `soccer-ball.glb` from the source page and run this command from the repository root.

```bash
blender --background --factory-startup --python-exit-code 1 \
  --python scripts/build_green_city_77_football.py -- soccer-ball.glb /path/to/output
```

The build writes a self-contained `classic_football.usdz`, an editable `.blend` with packed textures and a studio render. Use the USDZ as the live and replay cover.
