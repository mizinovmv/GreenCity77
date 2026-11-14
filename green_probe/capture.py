"""Pinned native Kit video; rendering observes actual physics, never pose playback."""
import hashlib
from pathlib import Path
from green_task.scope import callable_id

RENDER_SETTINGS = ('/physics/fabricEnabled','/physics/fabricUseGPUInterop',
    '/physics/fabricUpdateTransformations','/physics/fabricUpdatePoints','/physics/updateToUsd')


def configure_capture(cfg, output, steps):
    from isaaclab_visualizers.kit import KitVisualizerCfg
    from isaaclab.envs.utils.video_recorder_cfg import VideoRecorderCfg
    cfg.sim.visualizer_cfgs = [KitVisualizerCfg(headless=True,window_width=640,window_height=480,
        origin_type='env',origin_env_index=0,eye=(.25,1.5,1.3),lookat=(.25,.15,.9))]
    cfg.video_recorders = [VideoRecorderCfg(source='visualizer:kit',output_dir=str(output/'video'),
        fps=30,step_offset=40,video_length=steps,frame_stride=1,output_filename_prefix='green_native')]


def prepare_capture(env, stage, output):
    import numpy as np
    from PIL import Image
    kits = [v for v in env.sim.visualizers if v.cfg.visualizer_type=='kit']
    assert len(kits)==1 and len(env.video_recorders)==1
    assert kits[0].cfg.window_width==640 and kits[0].cfg.window_height==480 and kits[0]._runtime_headless
    env.sim.pause()
    try:
        for _ in range(8):
            # Warm the identical vendor path used by scheduled recording, including
            # sim.forward()/marker dispatch and any lazy renderer extensions.
            frame = env.video_recorders[0]._get_frame()
            assert frame is not None and not env.video_recorders[0]._frame_error_logged
            if frame.shape==(480,640,3) and frame.reshape(-1,3).std(axis=0).max()>1.:
                break
        assert frame.shape==(480,640,3) and frame.dtype==np.uint8
        assert frame.reshape(-1,3).std(axis=0).max()>1., 'Blank native setup frame'
        Image.fromarray(frame).save(output/'setup-only.png')
    finally:
        env.sim.play()
        env.reset()
    # Timeline pause enables RTX eco mode; play disables it on the next Kit
    # update. Flush that documented vendor transition before freezing the scope.
    import carb.settings
    carb.settings.get_settings().set('/rtx/ecoMode/enabled',False)
    frame = env.video_recorders[0]._get_frame()
    assert frame is not None and not env.video_recorders[0]._frame_error_logged
    Image.fromarray(frame).save(output/'setup-only.png')
    env.reset()
    # Pinned Lab's documented post-resume workaround (PhysxManager lines615–630):
    # reattach Fabric and publish current native articulation kinematics. This
    # touches the rendering destination, never robot/object physical state.
    from isaaclab_physx.physics.physx_manager import PhysxManager
    # Exact Fabric CPU output switches from pinned omni.physx.ui
    # SimulationInfoWindow.set_simulation_output; no USD physical pose writes.
    settings = carb.settings.get_settings()
    for key,value in zip(RENDER_SETTINGS,(True,False,True,True,False)):
        settings.set_bool(key,value)
    PhysxManager._sync_fabric_after_resume()
    frame = env.video_recorders[0]._get_frame()
    assert frame is not None
    Image.fromarray(frame).save(output/'setup-only.png')
    env._green_capture_enabled = True
    env._green_capture_paths = tuple(str(p.GetPath()) for p in stage.Traverse() if p.GetTypeName() in ('Camera','RenderProduct'))
    import json
    (output/'render-pose-audit.json').write_text(json.dumps(render_pose_audit(env,stage),indent=2))
    return capture_inventory(env,stage)


def capture_inventory(env, stage):
    if not getattr(env,'_green_capture_enabled',False):
        return dict(enabled=False)
    import carb.settings
    visualizers,recorders = [],[]
    for visualizer in env.sim.visualizers:
        visualizers.append(dict(type=type(visualizer).__module__+'.'+type(visualizer).__qualname__,
            methods={n:callable_id(getattr(type(visualizer),n)) for n in ('step','render_rgb_array')},
            cfg=repr(visualizer.cfg.to_dict()),annotator_id=id(visualizer._rgb_annotator),
            product_id=id(visualizer._rgb_render_product),product_path=str(visualizer._rgb_render_product.path)))
    for recorder in env.video_recorders:
        assert not recorder._frame_error_logged, 'Native recorder reported capture failure'
        recorders.append(dict(type=type(recorder).__module__+'.'+type(recorder).__qualname__,
            methods={n:callable_id(getattr(type(recorder),n)) for n in ('step','_get_frame','_frame_from_visualizer','close')},
            cfg=repr(recorder.cfg.to_dict())))
    cameras = {}
    for path in env._green_capture_paths:
        prim = stage.GetPrimAtPath(path)
        assert prim, 'Owned camera/render product removed'
        cameras[path] = dict(type=prim.GetTypeName(),attributes={a.GetName():repr(a.Get()) for a in prim.GetAttributes()},
            relationships={r.GetName():[str(p) for p in r.GetTargets()] for r in prim.GetRelationships()})
    return dict(enabled=True,visualizers=visualizers,recorders=recorders,cameras=cameras,
        physics_render_settings={key:carb.settings.get_settings().get(key) for key in RENDER_SETTINGS},
        eco_mode=carb.settings.get_settings().get('/rtx/ecoMode/enabled'),
        trust='pinned vendor renderer/Fabric copies actual physical state; no controller renderer handles')


def capture_sources(env):
    import inspect
    from isaaclab_physx.physics.physx_manager import PhysxManager
    classes = [type(obj) for obj in [*env.sim.visualizers,*env.video_recorders]]
    classes.append(PhysxManager)
    return {str(Path(inspect.getfile(cls)).resolve()):hashlib.sha256(Path(inspect.getfile(cls)).read_bytes()).hexdigest() for cls in classes}


def render_pose_audit(env,stage):
    """Read-only diagnostic of native and render destinations, no new SDK gate."""
    from pxr import Usd,UsdPhysics
    from green_task.observations import tensor
    robot,report = env.scene['robot'],{}
    from green_task.observations import TOOL_PACKAGES
    fabric = next(v for v in env.sim.visualizers if v.cfg.visualizer_type=='kit')._fabric.stage
    for prim in Usd.PrimRange(stage.GetPrimAtPath('/World/envs/env_0')):
        if not prim.HasAPI(UsdPhysics.RigidBodyAPI):
            continue
        path = str(prim.GetPath())
        asset = robot if '/Robot/' in path else next((env.scene[n] for n in TOOL_PACKAGES if path==f'/World/envs/env_0/{n}' or '/'+n+'/' in path),None)
        if asset is None or (asset is robot and prim.GetName() not in ('left_hand_base_link','right_hand_base_link','left_thumb_distal')):
            continue
        pose = tensor(asset.data.body_link_pose_w)[0,asset.body_names.index(prim.GetName())].tolist()
        rendered = fabric.GetPrimAtPath(str(prim.GetPath()))
        attribute = rendered.GetAttribute('omni:fabric:worldMatrix')
        matrix = attribute.Get() if attribute else None
        position = list(matrix.ExtractTranslation()) if matrix is not None else None
        report[str(prim.GetPath())] = dict(physics_link_pose_W=pose,render_world_matrix=repr(matrix),
            render_position_W=position,position_error_m=None if position is None else sum((a-b)**2 for a,b in zip(position,pose[:3]))**.5)
    return report


def finish_capture(env, output, rows, package):
    from PIL import Image
    frames = []
    for recorder in env.video_recorders:
        assert not recorder._frame_error_logged and recorder._step_count==len(rows)
        offset = recorder.cfg.step_offset
        assert recorder._frames, 'No actual native frames recorded'
        contact = next((r for r in rows if r['step']>=offset and r['transmitted_contact'][0][package]),None)
        assert contact is not None
        release = next((r for r in rows if r['step']>contact['step'] and r['evidence'][0]['released'][package] is True),None)
        assert release is not None
        for label,row in [('contact',contact),('separated',release),('dwell',rows[-1])]:
            audit = row['render_pose_audit']
            assert audit and all(v['position_error_m'] is not None and v['position_error_m']<1e-4 for v in audit.values()), 'Native/render pose mismatch at required frame'
            index = row['step']-offset
            assert 0<=index<len(recorder._frames), 'Required physical event outside native capture interval'
            name = f"{label}-step-{row['step']:04d}-env0.png"
            Image.fromarray(recorder._frames[index]).save(output/name)
            frames.append(dict(path=name,step=row['step'],physics_time=row['time'],env_view=0,
                sha256=hashlib.sha256((output/name).read_bytes()).hexdigest()))
        recorder.close()
    clips = list((output/'video').glob('*.mp4'))
    assert clips and all(p.stat().st_size>0 for p in clips)
    return dict(kind='actual native physics capture',frames=frames,
        clips={str(p.relative_to(output)):hashlib.sha256(p.read_bytes()).hexdigest() for p in clips},
        setup_image_is_not_task_success=True,independent_review=False)
