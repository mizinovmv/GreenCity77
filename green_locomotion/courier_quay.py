"""Independent replicas of the courier's physical GreenCity77 deck."""

from dataclasses import replace
from pathlib import Path

from green_city.green_city_77_neighborhood import assign_residents
from green_city.green_city_77_routes import X_MAX, X_MIN, Y_MAX, Y_MIN


# Match the collision box and USD friction material authored by write_district.
DECK_SIZE = (X_MAX - X_MIN, Y_MAX - Y_MIN, .24)
DECK_CENTER = ((X_MAX + X_MIN) / 2., (Y_MAX + Y_MIN) / 2., -DECK_SIZE[2] / 2.)
DECK_FRICTION = .88


def quay_assignments(seed, origins):
    """Translate each seeded city route by its replica origin."""
    orders = []
    for row, (x, y, _) in enumerate(origins):
        city = next(order for order in assign_residents((seed + row) % 2**32) if order.running)
        start_x, start_y = city.route.start
        route = replace(city.route, start=(start_x + float(x), start_y + float(y)))
        orders.append(replace(city, route=route))
    return orders


def write_quay_deck(path):
    """Author the same scaled collision cube and material as the city deck."""
    from green_city.assets.geometry import Asset

    asset = Asset(path, DECK_SIZE, 'coastal street', 0.)
    asset.box('/Asset/Collision/Deck', DECK_CENTER, DECK_SIZE, friction=DECK_FRICTION)
    return asset.save()


def reset_quay(env, env_ids, seed):
    """Restore city pose, velocity and joint defaults in the selected replicas."""
    from green_city.run_green_city_77_ import reset_fleet

    assignments = quay_assignments(seed, env.scene.env_origins.cpu().numpy())
    starts = [(*order.start_xy, order.route.heading) for order in assignments]
    reset_fleet(env, env_ids, starts)


def configure_quay(cfg, path='courier-quay-deck.usda'):
    """Install the finite decks and city reset after Kit starts, before env creation."""
    from isaaclab.assets import AssetBaseCfg
    from isaaclab.sim import UsdFileCfg

    deck = write_quay_deck(Path(path).resolve())
    cfg.scene.env_spacing = max(cfg.scene.env_spacing, max(DECK_SIZE) + 2.)
    cfg.scene.filter_collisions = True
    cfg.scene.ground = AssetBaseCfg(prim_path='{ENV_REGEX_NS}/QuayDeck', collision_group=0,
                                   spawn=UsdFileCfg(usd_path=str(deck)))
    cfg.events.reset.func = reset_quay
    cfg.events.reset.params = {'seed': cfg.seed}
