# Green City 77 parked vehicles

The blue Xiaomi SU7 adapts **SU7** by **s1657270997** from the SU7 Anatomy Studio archive. The Blender conversion centers and scales the car, reduces polygon counts, and uses tinted glazing in place of the interior geometry. [Original model](https://sketchfab.com/3d-models/su7-7296a91633d74c6eb113010e2ed75eda) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) · [Archived GLB and credits](https://github.com/rucsocial/su7-anatomy-studio/tree/e67eac84a8f84db4458d900ce225ff77092c2914)

The other four meshes were modeled in Blender using manufacturer photos and dimensions. [BYD Seagull](https://www.byd.com/content/dam/byd-site/mx/product/dolphin-mini/flyer/BYD-DOLPHIN-MINI-flyer-ES-MX-160224_2.pdf) · [BYD Song Plus](https://www.byd.com/eu/hybrid-cars/seal-u-dm-i) · [Zeekr 001](https://www.zeekr.eu/models/001) · [Wuling Rongguang](https://www.sgmwauto.com/rongguang-pickup.html)

To rebuild the package, download the pinned GLB and run Blender 4.5 in background mode from the checkout.

```sh
curl -fL -o /tmp/xiaomi-su7.glb \
  https://raw.githubusercontent.com/rucsocial/su7-anatomy-studio/e67eac84a8f84db4458d900ce225ff77092c2914/public/models/939243423__su7.glb
blender -b --factory-startup --python-exit-code 1 --python scripts/build_green_city_77_cars.py \
  -- green_city/assets/green_city_77_traffic.usdz /tmp/xiaomi-su7.glb
```

The district generator copies the finished package alongside the scene USD. Keep this file with the district USD and textures when moving a recording for replay.
