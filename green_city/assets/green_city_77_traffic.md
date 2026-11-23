# Green City 77 parked vehicles

The district loads five real-time vehicle models from `green_city_77_traffic.usdz`. The package contains their geometry, materials and texture maps. Each car carries its source credit in USD custom properties.

| Vehicle | Scene adaptation | Original asset |
| --- | --- | --- |
| Xiaomi SU7 | Scaled to 4.997 m. Retains the textured cabin, lamp optics and exterior panels. The conversion simplifies the upholstery and adds machined wheel faces. | [SU7 by s1657270997](https://sketchfab.com/3d-models/su7-7296a91633d74c6eb113010e2ed75eda) |
| Roewe Marvel X | Preserves the blue paint, cabin and lamp atlases. Coincident windshield faces were removed for clean reflections. | [Tencent TAD Sim SUV 001](https://github.com/Tencent/TAD_Sim/tree/b3252cdc8de4730b65c3ec6852ac2862c9d5ecc1/simapp/scene-editor/src/models-manager/assets/models/suv001) |
| Haval H7 | Burgundy clearcoat, tinted glazing and separate rubber and alloy finishes on the original wheels. | [Tencent TAD Sim SUV](https://github.com/Tencent/TAD_Sim/tree/b3252cdc8de4730b65c3ec6852ac2862c9d5ecc1/simapp/scene-editor/src/models-manager/assets/models/suv) |
| Hongqi H7 | Graphite clearcoat and transparent window panes. The seats and dashboard are fitted from the Haval cockpit. | [Tencent TAD Sim Sedan 003](https://github.com/Tencent/TAD_Sim/tree/b3252cdc8de4730b65c3ec6852ac2862c9d5ecc1/simapp/scene-editor/src/models-manager/assets/models/sedan003) |
| Wuling Hongguang S | The gold MPV serves the market. Its bodywork, cabin, lamp lenses and reflectors use the source UV maps. | [Tencent TAD Sim MPV 002](https://github.com/Tencent/TAD_Sim/tree/b3252cdc8de4730b65c3ec6852ac2862c9d5ecc1/simapp/scene-editor/src/models-manager/assets/models/wlhg) |

The SU7 is distributed under CC BY 4.0. The Blender build uses the GLB archived by SU7 Anatomy Studio. [License](https://creativecommons.org/licenses/by/4.0/) · [Archived GLB and credits](https://github.com/rucsocial/su7-anatomy-studio/tree/e67eac84a8f84db4458d900ce225ff77092c2914)

The four TAD Sim vehicles are copyright 2024 THL A29 Limited, a Tencent company, and distributed under Apache 2.0. The vehicle package embeds the copyright notice and license. The Green City registration plate artwork is original to this scene. [License text](licenses/TAD_Sim.txt) · [Upstream license](https://github.com/Tencent/TAD_Sim/blob/b3252cdc8de4730b65c3ec6852ac2862c9d5ecc1/LICENSE)

## Rebuild

Run Blender 4.5 from the checkout. The first build downloads the vehicle FBXs and PNGs at the pinned TAD Sim revision. The optional source cache lets subsequent builds run offline.

```sh
curl -fL -o /tmp/xiaomi-su7.glb \
  https://raw.githubusercontent.com/rucsocial/su7-anatomy-studio/e67eac84a8f84db4458d900ce225ff77092c2914/public/models/939243423__su7.glb
blender -b --factory-startup --python-exit-code 1 --python scripts/build_green_city_77_cars.py \
  -- green_city/assets/green_city_77_traffic.usdz /tmp/xiaomi-su7.glb --source-cache /tmp/green-city-traffic-sources
```

The district generator copies the finished USDZ alongside the district USD. Move both files and the district textures together for replay.
