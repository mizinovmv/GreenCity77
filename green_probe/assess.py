"""Offline diagnostic acceptance over completed native windows, never task scoring."""


def transitions(rows, packages, dt=.033, dwell=.5):
    if not rows:
        return []
    count = len(rows[0]['upright'])
    result = []
    unique = {row['step']: row for row in rows}
    ordered = sorted(unique.values(), key=lambda row: row['step'])
    for env in range(count):
        outcomes = {}
        for package in packages:
            contacted, elapsed, previous = False, 0., None
            for row in ordered:
                diagnostic = row['contacts'][env]
                valid = row['evidence'][env].get('forbidden_motion') is False and row['finite'] and row['upright'][env] and diagnostic['substeps'] == 33 and not diagnostic['errors'] and row.get('no_robot_support',[False]*count)[env] is True
                if not valid:
                    contacted, elapsed = False, 0.
                contact = diagnostic['hand_tool_contact'][package]
                release = row['evidence'][env]['released'][package]
                physical = row.get('transmitted_contact', [{}]*count)[env].get(package) is True
                contacted |= valid and contact and physical and release is False
                continuous = previous is not None and row['step'] == previous + 1
                elapsed = (elapsed + dt if continuous else dt) if contacted and valid and release is True else 0.
                previous = row['step']
            outcomes[package] = elapsed + 1e-12 >= dwell
        result.append(outcomes)
    return result
