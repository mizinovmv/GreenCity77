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
        extra_args=['--portable-root',args.portable_root,'--/renderer/multiGpu/enabled=false','--/app/window/fullscreen=true',
                    '--/persistent/app/viewport/noPadding=true',
                    '--/ext/omni.kit.mainwindow/margin/width=0',
                    '--/ext/omni.kit.mainwindow/margin/height=0']))
    import carb
    import omni.ui as ui
    import omni.usd
    from omni.kit.viewport.utility import get_active_viewport_window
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
    robot.AddRotateZOp().Set(-24.)
    from .robot_finish import dress_shells
    print('Textured Green panels:', dress_shells(robot.GetPrim(),args.assets.resolve()/'maps'),flush=True)
    sky_maps(args.assets)
    cameras(stage)
    window=get_active_viewport_window()
    # Present the viewport outside the editor's dock, whose gutters remain
    # visible even with the editor chrome hidden.
    ui.Workspace.get_window(window.name).undock()
    window.flags |= ui.WINDOW_FLAGS_NO_DOCKING | ui.WINDOW_FLAGS_NO_TITLE_BAR
    window.position_x=window.position_y=0
    window.width=ui.Workspace.get_main_window_width()
    window.height=ui.Workspace.get_main_window_height()
    window.padding_x=window.padding_y=0
    window.set_style({'Window':{'padding':0,'border_width':0,'margin':0}})
    viewport=window.viewport_api
    settings=carb.settings.get_settings()
    settings.set('/rtx/domeLight/upperLowerStrategy',4)
    settings.set('/rtx/directLighting/sampledLighting/enabled',True)
    settings.set('/rtx/raytracing/globalVolumetricEffects/enabled',True)
    settings.set('/rtx/raytracing/inscattering/atmosphereHeight',90.)
    settings.set('/rtx/raytracing/inscattering/transmittanceMeasurementDistance',540.)
    settings.set('/rtx/raytracing/inscattering/densityMult',.32)
    settings.set('/rtx/fog/enabled',True)
    settings.set('/rtx/fog/fogZup/enabled',True)
    settings.set('/rtx/fog/fogHeightDensity',0.)
    settings.set('/rtx/fog/fogStartDist',48.)
    settings.set('/rtx/fog/fogEndDist',850.)
    settings.set('/rtx/fog/fogDistanceDensity',.46)
    settings.set('/rtx/fog/fogColorIntensity',1.)
    settings.set('/rtx/post/tvNoise/enabled',False)
    settings.set('/rtx/directLighting/sampledLighting/irradiance/denoiser/enabled',True)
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
            sea_air = {'sunset':(.24,.18,.14),'twilight':(.055,.083,.14),
                       'rain_night':(.012,.024,.053)}
            settings.set_float_array('/rtx/fog/fogColor',sea_air[preset])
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
