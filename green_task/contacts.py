"""Native contact/gripper observations; these are NOT a coverage certificate."""
from collections import defaultdict
from green_task.observations import TOOL_PACKAGES


class ContactWindow:
    """Conservative pair evidence over an entire control window, independent of forces."""
    def __init__(self):
        self.active, self.touched, self.substeps = set(), set(), 0

    def event(self, actor0, actor1, *, lost=False):
        pair = frozenset((actor0, actor1))
        if lost:
            self.active.discard(pair)
        else:
            self.active.add(pair)
            self.touched.add(pair)

    def substep(self):
        self.substeps += 1
        self.touched.update(self.active)

    def reset(self, actors):
        self.active = {pair for pair in self.active if not pair & actors}
        self.touched = {pair for pair in self.touched if not pair & actors}

    def consume(self):
        result = self.substeps, self.touched.copy()
        self.substeps, self.touched = 0, set()
        return result


class NativeContactEvidence:
    """Sample native contact headers at every substep/event, never summed forces.

    Actor maps must come from audited hand descendants and actual native body paths.
    Gripper inventory is stage-backed and queried natively, never an arbitrary path.
    Hook/report ordering, full contact-report coverage, native constraint creation
    boundary and callback/controller hashes still require independent verification.
    An explicit ClosedScopeCertificate and full-geometry separator are required
    to promote these measurements to release evidence; neither is inferred.
    """
    def __init__(self, env, stage, hand_actors, tool_actors):
        import omni.physx
        import omni.usd
        from pxr import PhysicsSchemaTools
        from omni.physx.bindings._physx import ContactEventType
        self.env, self.stage = env, stage
        self.scene_names = tuple(TOOL_PACKAGES)
        self.certificate, self.separator = None, None
        self.stage_id = omni.usd.get_context().get_stage_id()
        self.hands, self.tools = hand_actors, tool_actors
        assert set(hand_actors) == set(range(env.num_envs))
        assert all(hand_actors[i] and set(tool_actors[i]) == set(TOOL_PACKAGES.values()) for i in hand_actors)
        self.window, self.errors = ContactWindow(), []
        self.decode, self.lost = PhysicsSchemaTools.intToSdfPath, ContactEventType.CONTACT_LOST
        self.grippers = []
        for prim in stage.Traverse():
            if any('SurfaceGripper' in schema for schema in prim.GetAppliedSchemas()) or 'SurfaceGripper' in prim.GetTypeName():
                self.grippers.append(str(prim.GetPath()))
        self.gripper_interface = None
        if self.grippers:
            from isaacsim.robot.surface_gripper.bindings._surface_gripper import acquire_surface_gripper_interface
            self.gripper_interface = acquire_surface_gripper_interface()
        self.report_subscription = omni.physx.get_physx_simulation_interface().subscribe_full_contact_report_events(self._contacts)
        self.step_subscription = omni.physx.get_physx_interface().subscribe_physics_step_events(self._substep)
        self.last_diagnostics = []

    def _contacts(self, headers, data, anchors):
        try:
            for header in headers:
                if header.stage_id != self.stage_id:
                    self.errors.append('unexpected_contact_stage')
                    continue
                # FOUND/PERSIST count as contact even with zero impulse or no points.
                self.window.event(str(self.decode(header.actor0)), str(self.decode(header.actor1)),
                                  lost=header.type == self.lost)
        except Exception as error:
            self.errors.append(type(error).__name__)

    def _substep(self, dt):
        if abs(float(dt) - float(self.env.cfg.sim.dt)) > 1e-8:
            self.errors.append('physics_dt_changed')
        self.window.substep()

    def __call__(self, env):
        steps, pairs = self.window.consume()
        held = defaultdict(list)
        if self.gripper_interface:
            queried = self.gripper_interface.get_gripped_objects_batch(self.grippers)
            assert len(queried) == len(self.grippers), 'Incomplete native gripper query'
            for path, objects in zip(self.grippers, queried):
                held[path] = list(objects)
        certified = self.certificate is not None and self.certificate.valid(env)
        sampled = steps == env.cfg.decimation and not self.errors
        separation = self.separator(env) if self.separator is not None else {}
        records, diagnostics = [], []
        for i in range(env.num_envs):
            contacts = {p: any(pair & self.hands[i] and pair & actors for pair in pairs)
                        for p, actors in self.tools[i].items()}
            diagnostics.append(dict(env_id=i, substeps=steps, expected_substeps=env.cfg.decimation,
                hand_tool_contact=contacts, known_grippers=dict(held), errors=list(self.errors)))
            released = {}
            for p, actors in self.tools[i].items():
                separated = separation.get(i, {}).get(p)
                held_tool = any(any(a == obj or a.startswith(obj + '/') or obj.startswith(a + '/') for a in actors)
                                for objects in held.values() for obj in objects)
                released[p] = (not contacts[p] and not held_tool and separated) if certified and sampled and type(separated) is bool else None
            records.append(dict(coverage_complete=certified and sampled, released=released))
        self.last_diagnostics = diagnostics
        return records

    def reset(self, env_ids):
        for i in env_ids:
            i = int(i)
            actors = self.hands[i] | set().union(*self.tools[i].values())
            self.window.reset(actors)

    def close(self):
        self.report_subscription = self.step_subscription = None


class GeometricHandSeparation:
    """Require every full hand-link bound to be separated from each full tool bound.

    geometry is LiveGeometry with packages including robot='hands', all tools,
    and robot selected_bodies from the audited URDF hand descendants. Empty hand
    bodies have no geometry; they remain in the native contact actor inventory.
    Bounds share the live crate frame. Conservative boxes can reject near misses.
    """
    def __init__(self, geometry, margin_m=.005):
        from math import isfinite
        assert isfinite(margin_m) and margin_m > 0
        self.geometry, self.margin = geometry, margin_m

    def __call__(self, env):
        from math import isfinite
        observations, result = self.geometry.sample(), {}
        for i in range(env.num_envs):
            hands = observations['hands'][i]['link_bounds_C']
            result[i] = {}
            for package in TOOL_PACKAGES.values():
                tool = observations[package][i]
                low, high = tool['min_C'], tool['max_C']
                valid = hands and all(isfinite(v) for bound in (*hands, (low, high)) for corner in bound for v in corner)
                result[i][package] = (all(any(a > d + self.margin or c > b + self.margin
                    for a, b, c, d in zip(low, high, hand_low, hand_high))
                    for hand_low, hand_high in hands) if valid else None)
        return result
