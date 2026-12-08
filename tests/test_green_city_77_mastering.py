import shutil

from PIL import Image
import pytest

from green_city.green_city_77_recording import file_sha256
from scripts import finish_green_city_77_showcase as showcase


@pytest.mark.skipif(shutil.which('ffmpeg') is None, reason='FFmpeg is needed to extract a reel frame')
def test_poster_uses_the_portrait_frame_named_in_its_receipt(tmp_path):
    for index, color in enumerate(('red', 'lime', 'blue')):
        Image.new('RGB', (160, 90), color).save(tmp_path / f'frame-{index}.png')
    reel = tmp_path / 'reel.mkv'
    showcase.run_ffmpeg('-framerate', 30, '-i', tmp_path / 'frame-%d.png',
                        '-c:v', 'ffv1', '-threads', 1, reel)
    shot = dict(shot='green-approach', still_source_s=8.033333333333333, still_reel_s=1 / 30)
    output = tmp_path / 'GreenCity77-Poster.jpg'
    receipt = showcase.create_poster(reel, shot, output, tmp_path)

    with Image.open(output) as poster:
        assert poster.size == (1600, 900)
        red, green, blue = poster.getpixel((1500, 400))
        assert green >= 240 and red <= 10 and blue <= 10
    assert receipt == dict(shot='green-approach', reel_frame=1, source_time_s=8.033333333333333,
                           sha256=file_sha256(output))
