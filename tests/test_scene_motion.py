import sys
from types import SimpleNamespace

import pytest

from green_city import run_green_city_77_ as city


def test_refined_motion_requires_the_shared_city_motor(monkeypatch, capsys):
    launcher = SimpleNamespace(add_launcher_args=lambda parser: None, launch_simulation=None)
    monkeypatch.setitem(sys.modules, 'isaaclab.app', launcher)
    monkeypatch.setattr(sys, 'argv', ['city', '--refined-motion'])

    with pytest.raises(SystemExit, match='2'):
        city.main()

    assert '--refined-motion requires --shared-motor' in capsys.readouterr().err
