import pytest

from green_city.assets.sign_lettering import fit


@pytest.mark.parametrize('serif', [False, True])
def test_fit_respects_ink_bounds_and_has_cyrillic_glyphs(serif):
    title = 'Тихоокеанский ряд'
    font = fit(title, 816, 114, 146, serif=serif)
    x0, y0, x1, y1 = font.getbbox(title)
    assert 700 < x1 - x0 <= 816
    assert 45 < y1 - y0 <= 114
    missing = font.getmask('\u0378')
    for char in 'ЁёЙйФЩъыЯ':
        glyph = font.getmask(char)
        assert (glyph.size, bytes(glyph)) != (missing.size, bytes(missing))
