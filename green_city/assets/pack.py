"""Build and place the versioned city USD pack from the shared layout."""
import argparse
import json
from pathlib import Path

from ..street_slice import box_pose, load_layout, scene_inventory, world_center


def placements(layout, *, distant=False):
    """Yield scene name, USD stem, origin in world metres."""
    boxes = layout['boxes']
    for name, box in boxes.items():
        if not distant and not name.startswith('stair_'):
            yield name, name, box_pose(layout, box)[1]
    if not distant:
        yield 'stairs', 'stairs', world_center(layout, boxes['stair_1'][:3])
    for name, (model, center) in layout['dressing']['placements'].items():
        if (model in ("water", "guardrail") or name == "lamp_harbor") != distant:
            continue
        yield name, model, world_center(layout, center)
    if distant:
        return
    for name in ('bin', 'cart'):
        yield name, name, world_center(layout, layout[name]['center'])
    door = layout['door']
    yield 'door', 'door', world_center(layout, [*door['hinge_xy'], door['base_z']+door['height']/2])


def write_city_assets(root, layout):
    from .architecture import SURFACES, stair, surface, wall
    from .furnishings import furniture
    from .vehicles import cart, door, litter_bin

    root = Path(root)
    saved = {}
    steps = []
    for name, box in layout['boxes'].items():
        size, _ = box_pose(layout, box)
        path = root / f'{name}.usda'
        if name in SURFACES:
            saved[name] = surface(path, name, size)
        elif name.startswith('stair_'):
            steps.append(box)
        elif name.startswith('wall_'):
            saved[name] = wall(path, name, size)
        else:
            raise ValueError(f'Missing USD generator for {name}')
    saved['stairs'] = stair(root / 'stairs.usda', sorted(steps))
    for model, spec in layout['dressing']['models'].items():
        saved[model] = furniture(root / f'{model}.usda', {'asset': model, **spec})
    for name, writer in (('door', door), ('cart', cart), ('bin', litter_bin)):
        saved[name] = writer(root / f'{name}.usda', layout[name])
    (root / 'scene_inventory.json').write_text(json.dumps(scene_inventory(layout), indent=2) + '\n')
    return saved


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination', type=Path)
    parser.add_argument('--visuals', action='store_true')
    args = parser.parse_args()
    layout = load_layout()
    write_city_assets(args.destination, layout)
    if args.visuals:
        from .coast import write_surroundings
        write_surroundings(args.destination, layout)
