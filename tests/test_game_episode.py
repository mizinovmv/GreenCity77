from green_city.curb import curb_start
from green_city.street_slice import load_layout
from green_game.play import GameEpisode


def sample(episode, elapsed, x, y=0., loads=(200., 200.), fallen=False):
    episode.update(elapsed, (x, y, .94), (x, y + .1, .145, x, y - .1, .145), loads, fallen)


def test_entrance_follows_loaded_curb_contact():
    episode = GameEpisode(curb_start(load_layout()), 60.)
    sample(episode, 3., episode.curb_x - .25, y=2.)
    assert episode.phase == 'approach'
    sample(episode, 9., episode.curb_x - .25)
    assert episode.phase == 'climb'
    sample(episode, 11., episode.curb_x + .5, loads=(200., 0.))
    assert episode.phase == 'climb'
    sample(episode, 12., episode.curb_x + .5)
    assert episode.phase == 'entrance'
    sample(episode, 25., episode.entrance[0] - .5)
    assert episode.phase == 'entrance'
    sample(episode, 26., episode.entrance[0], y=1.5)
    assert episode.phase == 'entrance'
    sample(episode, 27., episode.entrance[0])
    assert episode.finished
    assert [step['phase'] for step in episode.transitions] == ['climb', 'entrance', 'arrived']


def test_fall_timeout_and_nonfinite_samples_end_the_episode():
    for elapsed, x, fallen, expected in ((3., 1., True, 'fall'), (4., 1., False, 'timeout'),
                                          (3., float('nan'), False, 'invalid_state')):
        episode = GameEpisode(curb_start(load_layout()), 4.)
        sample(episode, elapsed, x, fallen=fallen)
        assert episode.finished and episode.phase == expected
        sample(episode, 2., 5.)
        assert episode.phase == expected
