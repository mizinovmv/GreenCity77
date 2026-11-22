"""Show live cinematic views on mlrig; run from a graphical Isaac Sim session."""
import argparse
from pathlib import Path
import time


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('assets',type=Path)
    parser.add_argument('robot',type=Path)
    parser.add_argument('--portable-root',required=True)
    args = parser.parse_args()
    from isaacsim import SimulationApp
    app = SimulationApp(dict(headless=False,active_gpu=1,multi_gpu=False,hide_ui=True,width=2560,height=1440,
        window_width=2560,window_height=1440,renderer='RayTracedLighting',
        extra_args=['--portable-root',args.portable_root,'--/renderer/multiGpu/enabled=false','--/app/window/fullscreen=true']))
    import carb
    import omni.usd
    from omni.kit.viewport.utility import get_active_viewport
    from pxr import UsdGeom, Sdf
    from .lighting import lights, cameras, sky_maps
    from .assets.pack import placements
    from .street_slice import load_layout
    context=omni.usd.get_context()
    context.new_stage()
    stage=context.get_stage()
    UsdGeom.SetStageUpAxis(stage,UsdGeom.Tokens.z)
    UsdGeom.SetStageMetersPerUnit(stage,1.)
    for name,model,pos in placements(load_layout()):
        prim=UsdGeom.Xform.Define(stage,'/World/Street/'+name)
        prim.GetPrim().GetReferences().AddReference(str(args.assets/(model+'.usda')))
        prim.AddTranslateOp().Set(pos)
    stage.DefinePrim('/World/Coast','Xform').GetReferences().AddReference(str(args.assets/'surroundings.usda'))
    robot=UsdGeom.Xform.Define(stage,'/World/Green')
    robot.GetPrim().GetReferences().AddReference(str(args.robot))
    robot.AddTranslateOp().Set((5.5,-2.65,.905))
    sky_maps(args.assets)
    cameras(stage)
    viewport=get_active_viewport()
    settings=carb.settings.get_settings()
    settings.set('/rtx/domeLight/upperLowerStrategy',0)
    settings.set('/rtx/directLighting/sampledLighting/enabled',True)
    settings.set('/rtx/raytracing/globalVolumetricEffects/enabled',True)
    settings.set('/rtx/raytracing/inscattering/atmosphereHeight',4500.)
    settings.set('/rtx/raytracing/inscattering/transmittanceMeasurementDistance',16000.)
    settings.set('/rtx/raytracing/inscattering/densityMult',.22)
    settings.set('/rtx/post/tvNoise/enabled',True)
    settings.set('/rtx/post/tvNoise/enableVignetting',True)
    settings.set('/rtx/post/tvNoise/vignettingStrength',.14)
    settings.set('/rtx/post/tvNoise/vignettingSize',120.)
    settings.set('/rtx/rtpt/maxBounces',2)
    initial_iso = settings.get('/rtx/post/tonemap/filmIso') or 100.
    shots = [('sunset', 'arcade'), ('twilight', 'quayside'), ('rain_night', 'arcade'),
             ('twilight', 'portrait'), ('sunset', 'harbour')]
    settings.set('/app/viewport/grid/enabled',False)
    viewport.resolution = (2560,1440)
    settings.set('/rtx/post/dlss/execMode', 0)
    frame=shot=0
    start=time.monotonic()
    while app.is_running():
        if frame==0:
            preset,camera=shots[shot%len(shots)]
            exposure = {'sunset':1.,'twilight':1.10,'rain_night':1.35}
            settings.set('/rtx/post/tonemap/filmIso',initial_iso*exposure[preset])
            lights(stage,args.assets,preset)
            viewport.camera_path=Sdf.Path('/World/Cameras/'+camera)
            print('VIEW',preset,camera,flush=True)
        app.update()
        frame+=1
        elapsed=time.monotonic()-start
        if elapsed>=8:
            print('FPS',round(frame/elapsed,1),flush=True)
            frame=0
            shot+=1
            start=time.monotonic()
    app.close()


if __name__=='__main__':
    main()
