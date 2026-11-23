"""Assemble the Green City 77 trailer from its verified, real-time RTX reel."""
import argparse
import json
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFont

FPS = 30
RESOLUTION = (2560, 1440)
LENGTH = 40.
SAMPLE_RATE = 48_000
BEAT = .625

# Source offsets and durations are in seconds. Maintain a 1:1 source clock.
CUT = (
    ('01-district', .70, 5.),
    ('08-head', .33, 3.),
    ('02-crosswalk', .80, 7.),
    ('03-market', 3.25, 4.),
    ('04-football', 2.10, 5.),
    ('05-quay', 2.00, 4.5),
    ('06-marina', 1.20, 4.),
    ('07-combined', 1.10, 7.5),
)
DIALOGUE_CUT = (
    ('01-district', .7, 4.),
    ('08-head', .33, 3.),
    ('02-crosswalk', .8, 5.),
    ('03-market', 3.25, 2.5),
    ('09-dialogue', .10, 6.),
    ('04-football', 2.10, 4.5),
    ('05-quay', 2., 4.),
    ('06-marina', 1.20, 3.5),
    ('07-combined', 1.10, 7.5),
)
TRAFFIC_CUT = (
    ('01-district', .70, 3.5),
    ('10-traffic-sedan', .40, 2.5),
    ('11-traffic-suv', .40, 2.5),
    ('08-head', .33, 2.5),
    ('02-crosswalk', .80, 4.5),
    ('03-market', 3.25, 2.),
    ('09-dialogue', .10, 6.),
    ('04-football', 2.10, 4.5),
    ('05-quay', 2., 3.5),
    ('06-marina', 1.20, 2.5),
    ('07-combined', 1.10, 6.),
)
SANS = '/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf'
MONO = '/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf'
IVORY = (255, 244, 222, 255)
SEAFOAM = (150, 235, 216, 255)
INK = (10, 22, 30)


def run_ffmpeg(*args):
    subprocess.run(['ffmpeg', '-nostdin', '-hide_banner', '-loglevel', 'error',
                    '-filter_threads', '2', '-filter_complex_threads', '2',
                    *[str(arg) for arg in args]], check=True)


def font(path, size):
    return ImageFont.truetype(path, size)


def type_track(draw, xy, label, face, color, tracking):
    x, y = xy
    for char in label:
        draw.text((x, y), char, font=face, fill=color, anchor='ls')
        x += draw.textlength(char, font=face) + tracking


def bottom_shade(size, height, opacity):
    width, total = size
    alpha = Image.new('L', (1, total))
    alpha.putdata([round(opacity * np.clip((y - total + height) / height, 0, 1) ** 1.35)
                   for y in range(total)])
    layer = Image.new('RGBA', size, INK)
    layer.putalpha(alpha.resize((width, total)))
    return layer


def title_layers(directory):
    opening = bottom_shade(RESOLUTION, 310, 170)
    draw = ImageDraw.Draw(opening)
    draw.rectangle((140, 1228, 218, 1234), fill=SEAFOAM)
    type_track(draw, (140, 1308), 'PORT LAZURNY', font(MONO, 49), IVORY, 9)
    opening.save(directory / 'open.png')

    close = bottom_shade(RESOLUTION, 510, 218)
    draw = ImageDraw.Draw(close)
    draw.rectangle((140, 1070, 232, 1077), fill=SEAFOAM)
    draw.text((132, 1224), 'green_city_77', font=font(SANS, 140), fill=IVORY, anchor='ls')
    type_track(draw, (140, 1308), 'ISAAC LAB-ARENA', font(MONO, 39), SEAFOAM, 7)
    close.save(directory / 'close.png')


def synthesize_score(path, cuts, speech):
    rng = np.random.default_rng(77)
    rate = SAMPLE_RATE
    n = round(rate * LENGTH)
    score = np.zeros((n, 2), dtype=np.float32)

    def t_of(seconds):
        return np.arange(round(rate * seconds), dtype=np.float32) / rate

    def place(signal, at, gain, pan=0.):
        start = round(at * rate)
        length = min(len(signal), len(score) - start)
        angle = (pan + 1.) * np.pi / 4.
        score[start:start + length, 0] += signal[:length] * (gain * np.cos(angle))
        score[start:start + length, 1] += signal[:length] * (gain * np.sin(angle))

    def hz(note):
        return 440. * 2. ** ((note - 69) / 12.)

    def rise_fall(t, attack, release):
        return np.minimum(t / attack, 1.) * np.minimum((t[-1] - t) / release, 1.)

    # A slow-moving stereo wash under a four-bar harmonic progression.
    time = t_of(LENGTH)
    for pan in (-.72, .72):
        coarse = rng.normal(0, 1, 10_001).astype(np.float32)
        wash = np.interp(time, np.linspace(0, LENGTH, len(coarse)), coarse).astype(np.float32)
        swell = (.42 + .32 * np.sin(2 * np.pi * .14 * time + pan)) * rise_fall(time, 1.2, 3.4)
        place(wash * swell, 0., .018, pan)

    chords = (
        (38, 50, 57, 60, 64, 65),  # D minor add 9
        (34, 46, 53, 57, 60, 62),  # B-flat major 9
        (41, 48, 53, 57, 60, 67),  # F add 9
        (36, 48, 55, 58, 62, 64),  # C 9
    )
    motif = (
        ((.5, 69), (1.5, 72), (3., 65)),
        ((.5, 69), (2., 65), (3.25, 62)),
        ((0., 67), (1.5, 69), (2.75, 72)),
        ((.5, 67), (1.75, 64), (3., 62)),
    )
    for bar in range(16):
        at = bar * 4 * BEAT
        root, *notes = chords[(bar // 2) % len(chords)]
        phrase = motif[(bar // 2) % len(motif)]
        chord_t = t_of(3.28)
        for i, note in enumerate(notes):
            f = hz(note)
            pan = (-.58, .46, -.37, .66, .12)[i]
            carrier = 2. * np.pi * f * chord_t
            tone = (.68 * np.sin(carrier + .20 * np.sin(5 * chord_t + i))
                    + .14 * np.sin(2. * carrier * 1.001 + i)
                    + .15 * np.sin(.994 * carrier + i))
            envelope = rise_fall(chord_t, .72, .88) * (.89 + .11 * np.sin(2 * np.pi * .48 * chord_t + i))
            place(tone * envelope, at, .028 if bar < 13 else .021, pan)

        if 2 <= bar <= 13:
            for offset in (0., .75, 1.75, 2.5, 3.5):
                t = t_of(.39)
                f = hz(root + (12 if offset == 3.5 else 0))
                bass = np.sin(2 * np.pi * f * t) + .18 * np.sin(4 * np.pi * f * t)
                place(bass * rise_fall(t, .018, .16), at + offset * BEAT, .123 if bar < 11 else .081)
        if 2 <= bar <= 13:
            for offset in (0., 2., 3.5) if 5 <= bar <= 9 else (0., 2.):
                t = t_of(.27)
                kick = np.sin(2 * np.pi * (47 * t + 1.25 * (1 - np.exp(-38 * t))))
                place(kick * np.exp(-17. * t) * np.minimum(t * 650, 1), at + offset * BEAT, .205)
            for beat in range(8):
                t = t_of(.055)
                noise = rng.normal(size=len(t)).astype(np.float32)
                hat = np.diff(noise, prepend=0.) * np.exp(-61 * t) * np.minimum(t * 500, 1)
                place(hat, at + beat * BEAT / 2, .016 if beat % 2 else .010, (-1) ** beat * .34)
            for offset in (1., 3.):
                t = t_of(.16)
                noise = rng.normal(size=len(t)).astype(np.float32)
                rim = (.28 * np.sin(2 * np.pi * 176 * t) + .26 * np.diff(noise, prepend=0.))
                place(rim * np.exp(-35 * t), at + offset * BEAT, .087, .11)

        if 3 <= bar <= 14:
            for offset, note in phrase:
                t = t_of(.93)
                f = hz(note)
                modulator = np.sin(2 * np.pi * f * 2. * t) * np.exp(-4 * t)
                melody = np.sin(2 * np.pi * f * t + .65 * modulator) * np.exp(-3.6 * t)
                melody *= rise_fall(t, .021, .22)
                place(melody, at + offset * BEAT, .050 if bar < 11 else .042, -.18)
                place(melody, at + (offset + .75) * BEAT, .019, .57)

    for when in np.cumsum([duration for _, _, duration in cuts[:-1]]):
        t = t_of(1.25)
        impact = (np.sin(2 * np.pi * (42 * t + 1.9 * (1 - np.exp(-9 * t))))
                  * np.exp(-6. * t) * np.minimum(80. * t, 1.))
        place(impact, when, .052)
    for line, start, duration, voice in speech:
        speech_end = min(LENGTH, start + duration)
        duck = np.clip(np.minimum((time - start + .25) / .25, (speech_end + .25 - time) / .25), 0., 1.)
        score *= (1. - .59 * duck)[:, None]
        samples = subprocess.check_output([
            'ffmpeg', '-nostdin', '-v', 'error', '-f', 'lavfi', '-i', f"flite=text='{line}':voice={voice}",
            '-t', str(duration), '-af', 'highpass=f=100,lowpass=f=5200', '-ar', str(rate), '-ac', '1', '-f', 'f32le', '-',
        ])
        spoken = np.frombuffer(samples, dtype='<f4')
        if not len(spoken) or np.max(np.abs(spoken)) <= 0:
            raise ValueError('Dialogue synthesis returned empty audio')
        place(spoken / np.max(np.abs(spoken)), start, .22, -.14 if voice == 'slt' else .14)
    score *= rise_fall(time, .65, 2.3)[:, None]
    peak = np.max(np.abs(score))
    score *= .82 / peak
    with wave.open(str(path), 'wb') as file:
        file.setparams((2, 2, rate, n, 'NONE', 'not compressed'))
        file.writeframes((score * 32767).astype('<i2').tobytes())


def create_cover(video, offset, target, directory):
    still = directory / 'cover-frame.png'
    run_ffmpeg('-ss', offset, '-threads', 2, '-i', video, '-frames:v', '1',
               '-vf', 'scale=1600:900:flags=lanczos', '-threads', 1, still)
    photo = Image.open(still).convert('RGBA')
    cover = Image.alpha_composite(photo, bottom_shade(photo.size, 365, 236))
    draw = ImageDraw.Draw(cover)
    draw.rectangle((76, 661, 130, 666), fill=SEAFOAM)
    draw.text((71, 776), 'green_city_77', font=font(SANS, 111), fill=IVORY, anchor='ls')
    type_track(draw, (77, 835), 'PORT LAZURNY', font(MONO, 30), SEAFOAM, 5)
    draw.rounded_rectangle((1440, 731, 1544, 835), radius=52, fill=(17, 34, 41, 250),
                           outline=IVORY, width=2)
    draw.polygon(((1484, 763), (1484, 803), (1515, 783)), fill=IVORY)
    cover.convert('RGB').save(target, quality=93, subsampling=0, optimize=True)


def finish(reel, output):
    metadata = json.loads((reel / 'cinematic.json').read_text())
    video = reel / 'green_city_77_.mp4'
    by_name = {shot['shot']: shot for shot in metadata['shots']}
    assert metadata['fps'] == FPS and tuple(metadata['resolution']) == RESOLUTION
    assert metadata['successful'] == metadata['robots']
    dialogue = '09-dialogue' in by_name
    if '10-traffic-sedan' in by_name and '11-traffic-suv' in by_name:
        cuts = TRAFFIC_CUT
        if not dialogue:
            extended = {'01-district': 4.5, '02-crosswalk': 6.5, '03-market': 4.,
                        '05-quay': 4., '06-marina': 3.}
            cuts = tuple((name, offset, extended.get(name, duration)) for name, offset, duration in cuts
                         if name != '09-dialogue')
    else:
        cuts = DIALOGUE_CUT if dialogue else CUT
    assert sum(duration for _, _, duration in cuts) == LENGTH
    subtitles = []
    speech = []
    if dialogue:
        from hashlib import sha256

        source = (Path(metadata['run']) / 'fleet-result.json').read_bytes()
        if sha256(source).hexdigest() != metadata['fleet_result_sha256']:
            raise ValueError('Dialogue must use the fleet report bound to this reel')
        conversation = json.loads(source)['conversation']
        if not conversation['success']:
            raise ValueError('Dialogue requires physically verified gestures')
        talk_index = next(i for i, (name, _, _) in enumerate(cuts) if name == '09-dialogue')
        _, offset, talk_duration = cuts[talk_index]
        reel_offset = sum(duration for _, _, duration in cuts[:talk_index])
        source_start = by_name['09-dialogue']['source_start_s'] + offset
        for turn, voice in zip(conversation['turns'], ('slt', 'awb'), strict=True):
            start = turn['start_s'] - source_start + .12
            duration = min(turn['duration_s'] - .18, talk_duration - start)
            if start < 0. or duration < 2.3:
                raise ValueError('The edit must contain both full conversation turns')
            subtitles.append((turn['line'], start, start + duration))
            speech.append((turn['line'], reel_offset + start, duration, voice))

    output.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix='green-edit-', dir=output) as work:
        directory = Path(work)
        title_layers(directory)
        synthesize_score(directory / 'score.wav', cuts, speech)
        clips = []
        for number, (name, offset, duration) in enumerate(cuts):
            row = by_name[name]
            offset = round(offset * FPS) / FPS
            assert round((offset + duration) * FPS) <= row['frames']
            start = row['reel_start_s'] + offset
            clip = directory / f'shot-{number}.mp4'
            args = ['-ss', f'{start:.6f}', '-threads', 2, '-i', video]
            if number == 0:
                args += ['-loop', '1', '-framerate', FPS, '-i', directory / 'open.png',
                         '-filter_complex', '[1:v]format=rgba,fade=in:st=0.4:d=0.6:alpha=1,'
                         f'fade=out:st={min(2.95, duration - .8):.2f}:d=0.75:alpha=1[title];'
                         '[0:v][title]overlay,setsar=1[out]',
                         '-map', '[out]']
            elif number == len(cuts) - 1:
                args += ['-loop', '1', '-framerate', FPS, '-i', directory / 'close.png',
                         '-filter_complex', '[1:v]format=rgba,fade=in:st=1.5:d=0.85:alpha=1[title];'
                         f'[0:v][title]overlay,setsar=1,fade=out:st={duration - .8:.2f}:d=0.8[out]', '-map', '[out]']
            elif name == '09-dialogue':
                filters = ['setsar=1']
                for index, (line, begin, end) in enumerate(subtitles):
                    subtitle = directory / f'turn-{index}.txt'
                    subtitle.write_text(line)
                    filters.append(f"drawtext=fontfile={SANS}:textfile={subtitle.resolve()}:fontcolor=white:fontsize=47:"
                                   f"box=1:boxcolor=black@0.52:boxborderw=18:x=(w-tw)/2:y=h-158:enable='between(t,{begin},{end})'")
                args += ['-map', '0:v', '-vf', ','.join(filters)]
            else:
                args += ['-map', '0:v', '-vf', 'setsar=1']
            args += ['-t', duration, '-an', '-c:v', 'libx264', '-threads', 5, '-preset', 'veryfast',
                     '-crf', '18', '-pix_fmt', 'yuv420p', '-r', FPS, '-g', 60, '-color_range', 'tv',
                     '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709', clip]
            run_ffmpeg(*args)
            clips.append(clip)
        manifest = directory / 'cut.txt'
        manifest.write_text(''.join(f"file '{clip.name}'\n" for clip in clips))
        run_ffmpeg('-f', 'concat', '-safe', 1, '-i', manifest, '-i', directory / 'score.wav',
                   '-map', '0:v', '-map', '1:a', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k',
                   '-af', 'loudnorm=I=-16:TP=-1.1:LRA=8', '-ar', SAMPLE_RATE, '-t', LENGTH,
                   '-metadata', 'title=green_city_77 | Port Lazurny',
                   '-movflags', '+faststart', output / 'green_city_77.mp4')
        create_cover(video, by_name['08-head']['still_reel_s'],
                     output / 'green_city_77-cover.jpg', directory)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('reel', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    finish(args.reel, args.output)
