"""Import after AppLauncher. GreenChallenge registered Arena joint embodiment."""
import re
import isaaclab.sim as sim
import isaaclab.envs.mdp as mdp
from isaaclab.assets import ArticulationCfg
from isaaclab.actuators import ImplicitActuatorCfg
from isaaclab.managers import EventTermCfg, ObservationGroupCfg, ObservationTermCfg
from isaaclab.envs.mdp.actions import JointPositionActionCfg
from isaaclab.utils import configclass
from isaaclab_arena.assets.register import register_asset
from isaaclab_arena.embodiments.embodiment_base import EmbodimentBase
from isaaclab_arena.utils.physics_backend import PhysicsBackend
from green_arena.inputs import USD, load_inputs, initial_positions, physx_mimic_coefficients


def spawn_green(prim_path, cfg, translation=None, orientation=None):
    from isaaclab.sim.utils import get_current_stage
    prim = sim.spawn_from_usd(prim_path, cfg, translation, orientation)
    count = 0
    for joint in get_current_stage().Traverse():
        if not re.fullmatch(prim_path + '/Physics/[^/]+', str(joint.GetPath())):
            continue
        relation = joint.GetRelationship('newton:mimicJoint')
        if not relation or not relation.GetTargets():
            continue
        a = joint.GetAttribute('newton:mimicCoef1').Get()
        b = joint.GetAttribute('newton:mimicCoef0').Get() or 0.
        # Sim 6.2 / PhysX 110.4 consumes NewtonMimicAPI natively; no duplicate legacy API.
        gearing, offset = physx_mimic_coefficients(a, b)
        print('NATIVE_MIMIC_BINDING', str(joint.GetPath()), joint.GetAppliedSchemas(),
              'axis', joint.GetAttribute('physics:axis').Get(), 'leader', str(relation.GetTargets()[0]),
              'physx-equivalent', gearing, offset, 'frames',
              [str(joint.GetAttribute('physics:' + key).Get()) for key in
               ('localPos0', 'localRot0', 'localPos1', 'localRot1')], flush=True)
        count += 1
    assert count >= 12 and count % 12 == 0, 'Missing native mimic bindings'
    print('NATIVE_MIMICS_CHECKED', count, flush=True)
    return prim


@configclass
class Actions:
    joints = JointPositionActionCfg(asset_name='robot', joint_names=['.*'], scale=0.05, use_default_offset=True, preserve_order=True)


@configclass
class Observations:
    @configclass
    class Policy(ObservationGroupCfg):
        joints = ObservationTermCfg(func=mdp.joint_pos)
        velocity = ObservationTermCfg(func=mdp.joint_vel)
        concatenate_terms = True
        enable_corruption = False
    policy = Policy()


@configclass
class Events:
    reset = EventTermCfg(func=mdp.reset_scene_to_default, mode='reset')


@configclass
class RobotScene:
    robot: ArticulationCfg = None



@register_asset
class GreenChallengeEmbodiment(EmbodimentBase):
    registry_name = 'green_challenge_joint'

    def __init__(self):
        super().__init__()
        self.source = load_inputs()
        joints = [j for j in self.source.findall('joint') if j.attrib['type'] != 'fixed']
        actuators = {}
        for j in joints:
            name = j.attrib['name']
            limit = j.find('limit')
            mimic = j.find('mimic') is not None
            actuators[name] = ImplicitActuatorCfg(
                joint_names_expr=[name], effort_limit_sim=float(limit.get('effort')),
                velocity_limit_sim=float(limit.get('velocity')),
                stiffness=0. if mimic else 20., damping=0. if mimic else 1.)
        self.scene_config = RobotScene(robot=ArticulationCfg(
            prim_path='{ENV_REGEX_NS}/Robot',
            spawn=sim.UsdFileCfg(usd_path=str(USD), func=spawn_green, activate_contact_sensors=True,
                                 articulation_props=sim.ArticulationRootPropertiesCfg(
                                     solver_position_iteration_count=32, solver_velocity_iteration_count=4)),
            init_state=ArticulationCfg.InitialStateCfg(pos=(0., 0., 2.), joint_pos=initial_positions(self.source)),
            actuators=actuators, soft_joint_pos_limit_factor=1.))
        self.action_config = Actions()
        # Passive dependent joints are constrained physically; actions drive leaders only.
        self.action_config.joints.joint_names = [j.attrib['name'] for j in joints if j.find('mimic') is None]
        self.observation_config = Observations()
        self.event_config = Events()

    def _configure_physics_backend(self, backend):
        if backend != PhysicsBackend.PHYSX:
            raise ValueError('GreenChallenge currently validates PhysX only')
