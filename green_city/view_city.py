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
    from pxr import Usd, UsdGeom, UsdShade, Sdf
    from .lighting import PRESETS, CAMERAS, lights, cameras, sky_maps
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
    # Colour the existing shell and joints on this display stage only.
    materials = {}
    for key,color in {'shell':(.58,.62,.59),'cover':(.035,.24,.22),'joint':(.055,.063,.07)}.items():
        path='/World/PreviewFinishes/'+key
        mat=UsdShade.Material.Define(stage,path)
        shader=UsdShade.Shader.Define(stage,path+'/Surface')
        shader.CreateIdAttr('UsdPreviewSurface')
        shader.CreateInput('diffuseColor',Sdf.ValueTypeNames.Color3f).Set(color)
        shader.CreateInput('metallic',Sdf.ValueTypeNames.Float).Set(.36)
        shader.CreateInput('roughness',Sdf.ValueTypeNames.Float).Set(.31)
        mat.CreateSurfaceOutput().ConnectToSource(shader.CreateOutput('surface',Sdf.ValueTypeNames.Token))
        materials[key]=mat
    for prim in Usd.PrimRange(robot.GetPrim()):
        if prim.IsInstance() and '/Geometry/' in str(prim.GetPath()):
            name=prim.GetName()
            key='joint' if name.endswith('_black') else 'cover' if name.endswith('_covers') else 'shell'
            UsdShade.MaterialBindingAPI.Apply(prim).Bind(materials[key],UsdShade.Tokens.strongerThanDescendants)
    sky_maps(args.assets)
    cameras(stage)
    viewport=get_active_viewport()
    settings=carb.settings.get_settings()
    settings.set('/rtx/domeLight/upperLowerStrategy',0)
    settings.set('/rtx/directLighting/sampledLighting/enabled',True)
    settings.set('/rtx/raytracing/globalVolumetricEffects/enabled',True)
    settings.set('/rtx/raytracing/inscattering/densityMult',.07)
    settings.set('/rtx/raytracing/inscattering/atmosphereHeight',900.)
    settings.set('/rtx/raytracing/inscattering/maxDistance',6500.)
    frame=shot=0
    start=time.monotonic()
    while app.is_running():
        if frame==0:
            preset=tuple(PRESETS)[shot%len(PRESETS)]
            camera=tuple(CAMERAS)[(shot+shot//3)%len(CAMERAS)]
            lights(stage,args.assets,preset)
            viewport.camera_path=Sdf.Path('/World/Cameras/'+camera)
            print('VIEW',preset,camera,flush=True)
        app.update()
        frame+=1
        elapsed=time.monotonic()-start
        if elapsed>=15:
            print('FPS',round(frame/elapsed,1),flush=True)
            frame=0
            shot+=1
            start=time.monotonic()
    app.close()


if __name__=='__main__':
    main()
