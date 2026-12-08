"""Capture immutable inference-input rows from frozen unmodified CPU source."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import sys
import numpy as np


def capture(directory, output):
    from green_locomotion.old_wbc import load_frozen
    import torch
    config, infer, manifest = load_frozen(directory)
    sys.path.insert(0, str(Path(directory).resolve()))
    from rl_controller import RLControllerZestAP3Open
    rows = []
    class Model:
        def get_inputs(self):
            return [type('Port', (), {'name': 'obs'})()]
        def run(self, _, values):
            self.obs = values['obs'].copy()
            return [infer(self.obs)]
    for closed in (False, True):
        model = Model()
        controller = RLControllerZestAP3Open(copy.deepcopy(config), model, torch.device('cpu'), closed_kinematics=closed)
        q = np.array([config['init_state']['obs_default_joint_angles'][n] for n in config['joint_order']], np.float32)
        for tick, vx in enumerate([0., .2, .5, 0.]):
            controller.set_cmds({'lin_vel_x': vx})
            inputs = {'dof_pos': q.copy(), 'dof_vel': np.linspace(-.03, .03, 25, dtype=np.float32),
                      'projected_gravity': np.array([0., 0., -1.], np.float32),
                      'base_ang_vel': np.array([.01, -.02, .03], np.float32)}
            saved = {k: v.tolist() for k, v in inputs.items()}
            target = controller(copy.deepcopy(inputs))
            rows.append({'closed': closed, 'tick': tick, 'command_x': vx, 'input': saved,
                         'packed_obs': model.obs[0].tolist(), 'target': target.tolist(),
                         'previous_raw_action_after': controller.actions.numpy().tolist()})
    payload = {'kind': 'unmodified source; input cloned before __call__, packed_obs copied inside model.run',
               'source_sha256': manifest['sha256'], 'rows': rows, 'cuda_initialized': torch.cuda.is_initialized()}
    Path(output).write_text(json.dumps(payload, indent=2) + '\n')
    print(hashlib.sha256(Path(output).read_bytes()).hexdigest())


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--freeze', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    capture(args.freeze, args.output)
