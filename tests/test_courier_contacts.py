import numpy as np
import pytest

from green_locomotion.courier_contacts import CourierContacts


def replay(forces, chunks=None):
    detector = CourierContacts(np, len(forces), physics_dt=.002)
    if chunks is None:
        chunks = range(10, forces.shape[1] + 10, 10)
    valid = np.ones(len(forces), dtype=bool)
    events = []
    first = 0
    for end in chunks:
        timestamps, peaks, impulses = detector.step(forces[:, first:end], valid)
        for row, foot in zip(*np.nonzero(timestamps)):
            events.append((end, row, foot, timestamps[row, foot], peaks[row, foot], impulses[row, foot]))
        first = end
    return events


def test_bridge_looks_across_controls_and_keeps_original_onset_and_force_samples():
    forces = np.zeros((1, 50, 2), dtype=np.float32)
    forces[:, 9:44, 0] = 1200.
    forces[:, 19, 0] = 0.  # Lookahead for this gap starts the next control.
    forces[:, 28, 0] = 1900.  # Last sample within the first 40 ms.
    forces[:, 29, 0] = 3500.

    events = replay(forces, chunks=(10, 20, 30, 40, 44, 45, 50))

    assert len(events) == 1
    assert events[0][:5] == (45, 0, 0, 10, 1900.)
    assert events[0][5] == pytest.approx(forces[0, 9:29, 0].sum() * .002)


def test_replant_updates_prior_sustained_support_and_short_fragments_do_not():
    forces = np.zeros((1, 190, 2), dtype=np.float32)
    forces[:, 5:45, 0] = 1500.
    forces[:, 70:108, 0] = 2200.  # 50 ms gap is a replant.
    forces[:, 130:135, 0] = 2400.  # Rejected even though this fragment reloads the foot.
    forces[:, 141:178, 0] = 800.  # 66 ms from the end of the sustained replant.
    forces[:, 12:49, 1] = 600.

    events = replay(forces)

    assert [(row, foot, tick, peak) for _, row, foot, tick, peak, _ in events] == [
        (0, 0, 6, 1500.), (0, 1, 13, 600.), (0, 0, 142, 800.),
    ]
    assert [event[-1] for event in events] == pytest.approx([60., 24., 32.])


def test_two_substep_unloads_do_not_manufacture_sustained_support():
    forces = np.zeros((1, 60, 2), dtype=np.float32)
    forces[:, 6:41, 0] = 1000.
    forces[:, 20:22, 0] = 0.

    assert replay(forces) == []


@pytest.mark.parametrize('explicit', [False, True])
def test_reset_discards_a_partial_landing_only_for_the_selected_row(explicit):
    detector = CourierContacts(np, 2, physics_dt=.002)
    force = np.full((2, 20, 2), 880., dtype=np.float32)
    valid = np.ones(2, dtype=bool)
    np.testing.assert_array_equal(detector.step(force, valid)[0], 0)

    if explicit:
        detector.reset([0])
    else:
        valid[0] = False
    ticks, peaks, impulses = detector.step(force, valid)
    np.testing.assert_array_equal(ticks, [[0, 0], [1, 1]])
    np.testing.assert_array_equal(peaks, [[0., 0.], [880., 880.]])
    np.testing.assert_allclose(impulses, [[0., 0.], [35.2, 35.2]], atol=.00001)

    ticks, _, _ = detector.step(force, np.ones(2, dtype=bool))
    np.testing.assert_array_equal(ticks, [[1, 1], [0, 0]] if explicit else [[0, 0], [0, 0]])
    if not explicit:
        np.testing.assert_array_equal(detector.step(force, np.ones(2, dtype=bool))[0], [[1, 1], [0, 0]])


def test_torch_tracks_the_same_contacts_as_numpy():
    torch = pytest.importorskip('torch')
    numpy_detector = CourierContacts(np, 2, physics_dt=.002)
    torch_detector = CourierContacts(torch, 2, physics_dt=.002, device='cpu')
    forces = np.zeros((2, 80, 2), dtype=np.float32)
    forces[:, 5:45, 0] = 1700.
    forces[:, 19, 0] = 0.
    forces[:, 46:80, 1] = 1200.

    for first in range(0, 80, 10):
        valid = np.array([first != 10, True])
        block = forces[:, first:first + 10]
        reference = numpy_detector.step(block, valid)
        actual = torch_detector.step(torch.from_numpy(block), torch.from_numpy(valid))
        for a, b in zip(actual, reference):
            np.testing.assert_allclose(a.numpy(), b)
