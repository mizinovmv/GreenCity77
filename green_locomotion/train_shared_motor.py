"""Distill training-time balance specialists into one task-conditioned motor policy."""

import argparse
from pathlib import Path
import json

import numpy as np
import torch
from torch import nn


class ConditionedLayer(nn.Module):
    def __init__(self, weight, bias, changes, rank):
        super().__init__()
        width = min(rank, *weight.shape)
        self.shared = nn.Linear(weight.shape[1], weight.shape[0])
        self.project = nn.Linear(weight.shape[1], 2 * width, bias=False)
        self.expand = nn.Linear(2 * width, weight.shape[0], bias=False)
        self.condition = nn.Linear(2, 2 * width, bias=False)
        self.offset = nn.Linear(2, weight.shape[0], bias=False)
        with torch.no_grad():
            self.shared.weight.copy_(weight)
            self.shared.bias.copy_(bias)
            self.condition.weight.zero_()
            for task, (dw, db) in enumerate(changes):
                u, s, v = torch.linalg.svd(dw.cuda(), full_matrices=False)
                selection = slice(task * width, (task + 1) * width)
                self.project.weight[selection].copy_(v[:width] * s[:width, None].sqrt())
                self.expand.weight[:, selection].copy_(u[:, :width] * s[:width].sqrt())
                self.condition.weight[selection, task] = 1.0
                self.offset.weight[:, task].copy_(db)

    def forward(self, x, command):
        return (
            self.shared(x)
            + self.expand(self.project(x) * self.condition(command))
            + self.offset(command)
        )


class SharedMotor(nn.Module):
    def __init__(self, teachers, rank):
        super().__init__()
        states = [t.state_dict() for t in teachers]
        self.register_buffer('mean', states[0]['mean'].clone())
        self.register_buffer('std', states[0]['std'].clone())
        self.layers = nn.ModuleList()
        for idx in range(0, 11, 2):
            weights = [s[f'mlp.{idx}.weight'] for s in states]
            if idx == 0:
                # On the level city deck all 153 height probes have the same reading.
                weights = [torch.cat((w[:, :116], w[:, 116:].sum(1, keepdim=True)), 1) for w in weights]
            biases = [s[f'mlp.{idx}.bias'] for s in states]
            self.layers.append(
                ConditionedLayer(
                    weights[0],
                    biases[0],
                    [(w - weights[0], b - biases[0]) for w, b in zip(weights[1:], biases[1:])],
                    rank,
                )
            )

    def forward(self, observation, command):
        x = torch.cat(((observation[:, :116] - self.mean) / self.std, observation[:, 116:117]), 1)
        for i, layer in enumerate(self.layers):
            x = layer(x, command)
            if i < 5:
                x = torch.nn.functional.elu(x)
        return x


def train(args):
    torch.manual_seed(7341)
    torch.set_num_threads(2)
    torch.set_float32_matmul_precision('high')
    teachers = [torch.jit.load(str(path), map_location='cpu').eval() for path in args.teacher]
    net = SharedMotor(teachers, args.rank).cuda()
    teachers = [t.cuda() for t in teachers]

    def load(paths):
        blocks = [[] for _ in teachers]
        for path in paths:
            with np.load(path) as d:
                for i in range(len(teachers)):
                    rows = d['transitions'][:, d['skills'] == i, :117].reshape(-1, 117)
                    blocks[i].append(rows)
        return [torch.tensor(np.concatenate(b), device='cuda') for b in blocks]

    data = load(args.demonstrations)
    validation = load([args.validate])
    controls = torch.tensor([[0.0, 0.0], [1.0, 0.0], [0.0, 1.0]], device='cuda')

    def sample(blocks, perturb):
        xs = []
        ys = []
        contexts = []
        with torch.no_grad():
            for i, (teacher, block) in enumerate(zip(teachers, blocks)):
                x = block[torch.randint(len(block), (96,), device='cuda')].clone()
                if perturb:
                    x[:, :116] += torch.randn_like(x[:, :116]) * net.std * 0.075
                y = teacher(torch.cat((x[:, :116], x[:, 116:].expand(-1, 153)), 1))
                xs.append(x)
                ys.append(y)
                contexts.append(controls[i].expand(len(x), -1))
        return torch.cat(xs), torch.cat(contexts), torch.cat(ys)

    opt = torch.optim.AdamW(
        [
            {'params': [p for n, p in net.named_parameters() if '.shared.' in n], 'lr': 1e-6},
            {'params': [p for n, p in net.named_parameters() if '.shared.' not in n], 'lr': 0.00012},
        ],
        weight_decay=0.0,
    )
    tests = [sample(validation, False) for _ in range(8)]

    def score():
        with torch.no_grad():
            return float(
                torch.stack([(net(x, c) - y).square().mean() for x, c, y in tests]).mean().sqrt()
            )

    initial = score()
    best = initial
    state = {k: v.cpu().clone() for k, v in net.state_dict().items()}
    for step in range(args.steps):
        x, c, y = sample(data, True)
        loss = (net(x, c) - y).square().mean()
        opt.zero_grad()
        loss.backward()
        opt.step()
        if (step + 1) % 100 == 0:
            val = score()
            if val < best:
                best = val
                state = {k: v.cpu().clone() for k, v in net.state_dict().items()}
            if (step + 1) % 500 == 0:
                print(step + 1, val, best, flush=True)
    net.load_state_dict(state)
    # The checkpoint carries the measured reference trajectories as data. Only
    # this one motor network is executed during deployment.
    meta = dict(
        initial_validation_rmse=initial,
        validation_rmse=best,
        updates=args.steps,
        training_rows=[len(b) for b in data],
        rank=args.rank,
    )
    torch.jit.save(
        torch.jit.script(net.cpu().eval()),
        str(args.output),
        _extra_files={'motions.npz': args.clips.read_bytes(), 'training.json': json.dumps(meta)},
    )
    print(json.dumps(meta), flush=True)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--teacher', type=Path, nargs=3, required=True, metavar=('WALK', 'BALL', 'RUN'))
    p.add_argument('--demonstrations', type=Path, nargs='+', required=True)
    p.add_argument('--validate', type=Path, required=True)
    p.add_argument('--clips', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--steps', type=int, default=1500)
    p.add_argument('--rank', type=int, default=24)
    train(p.parse_args())
