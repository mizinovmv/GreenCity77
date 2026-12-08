"""Assemble the Green City 77 trailer from its verified, real-time RTX reel."""
import argparse
from hashlib import sha256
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
    ('01-district', .70, 8.),
    ('02-crosswalk', .80, 7.),
    ('03-market', 3.25, 4.),
    ('04-football', 2.10, 5.),
    ('05-quay', 2.00, 4.5),
    ('06-marina', 1.20, 4.),
    ('07-combined', 1.10, 7.5),
)
DIALOGUE_CUT = (
    ('01-district', .7, 7.),
    ('02-crosswalk', .8, 5.),
    ('03-market', 3.25, 2.5),
    ('09-dialogue', .10, 6.),
    ('04-football', 2.10, 4.5),
    ('05-quay', 2., 4.),
    ('06-marina', 1.20, 3.5),
    ('07-combined', 1.10, 7.5),
)
TRAFFIC_CUT = (
    ('01-district', .70, 6.),
    ('10-traffic-sedan', .40, 2.5),
    ('11-traffic-suv', .40, 2.5),
    ('02-crosswalk', .80, 4.5),
    ('03-market', 3.25, 2.),
    ('09-dialogue', .10, 6.),
    ('04-football', 2.10, 4.5),
    ('05-quay', 2., 3.5),
    ('06-marina', 1.20, 2.5),
    ('07-combined', 1.10, 6.),
)
# Each cut falls on a bar of the 96 BPM score. Both takes play at native speed.
WATERFRONT_CUT = (
    ('01-district', .70, 2.5),
    ('10-traffic-sedan', .40, 2.5),
    ('15-crossing-follow', .35, 7.5),
    ('09-dialogue', .45, 2.5),
    ('17-football-follow', 2.10, 5.),
    ('12-muster', .60, 2.5),
    ('16-pack-follow', .40, 7.5),
    ('14-finish', 1.20, 2.5),
    ('06-marina', 1.20, 2.5),
    ('07-combined', 1.10, 5.),
)
NEIGHBORHOOD_CUT = (
    ('01-district', .70, 2.5),
    ('15-crossing-follow', .35, 7.5),
    ('09-dialogue', .35, 5.),
    ('17-football-follow', 2.10, 5.),
    ('18-harbor-signal', .20, 5.),
    ('19-courier-follow', .30, 7.5),
    ('06-marina', 1.20, 2.5),
    ('07-combined', 1.10, 5.),
)
# Edit the neighborhood and the additional street cameras on one 30 fps clock.
# The two football shots join at the same observation just before the kick.
PORT_CUT = (
    ('20-harbor-reveal', .45, 5.),
    ('10-traffic-sedan', .65, 2.5),
    ('02-crosswalk', 2.6, 2.5),
    ('15-crossing-follow', 3.6, 2.5),
    ('09-dialogue', 1.1, 112 / FPS),
    ('17-football-follow', 28 / FPS, 2.5),
    ('04-football', 103 / FPS, 2.5),
    ('18-harbor-signal', .65, 113 / FPS),
    ('11-traffic-suv', 1.5, 38 / FPS),
    ('05-quay', 3.1, 2.5),
    ('19-courier-follow', 3.1, 112 / FPS),
    ('06-marina', 2.0, 2.5),
    ('07-combined', 2.3, 5.),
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


def title_layers(directory, city_cut=False):
    opening = bottom_shade(RESOLUTION, 310, 170)
    draw = ImageDraw.Draw(opening)
    draw.rectangle((140, 1228, 218, 1234), fill=SEAFOAM)
    type_track(draw, (140, 1308), 'PORT LAZURNY', font(MONO, 49), IVORY, 9)
    opening.save(directory / 'open.png')

    if city_cut:
        # Keep the skyline visible behind a wide, centered wordmark.
        close = Image.new('RGBA', RESOLUTION, (*INK, 144))
        draw = ImageDraw.Draw(close)
        draw.rectangle((0, 0, RESOLUTION[0], 79), fill=(0, 0, 0, 0))
        draw.rectangle((0, RESOLUTION[1] - 80, *RESOLUTION), fill=(0, 0, 0, 0))
        face = font(SANS, 218)
        city = 'GreenCity'
        x = round((RESOLUTION[0] - draw.textlength(city + '77', font=face)) / 2)
        draw.text((x, 775), city, font=face, fill=IVORY, anchor='ls')
        draw.text((x + draw.textlength(city, font=face), 775), '77',
                  font=face, fill=SEAFOAM, anchor='ls')
        draw.line((1184, 852, 1376, 852), fill=SEAFOAM, width=4)
        close.save(directory / 'close.png')
        return

    close = bottom_shade(RESOLUTION, 510, 218)
    draw = ImageDraw.Draw(close)
    draw.rectangle((140, 1070, 232, 1077), fill=SEAFOAM)
    draw.text((132, 1224), 'green_city_77', font=font(SANS, 140), fill=IVORY, anchor='ls')
    type_track(draw, (140, 1308), 'ISAAC LAB-ARENA', font(MONO, 39), SEAFOAM, 7)
    close.save(directory / 'close.png')


def synthesize_score(path, cuts, kick_time=None):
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
    if cuts == PORT_CUT:
        # A distant harbor horn opens the track. The short rubber-and-grit
        # transient lands on the recorded first contact, across the camera cut.
        t = t_of(2.8)
        horn = np.sin(2*np.pi*110*t + .24*np.sin(2*np.pi*220*t))
        horn += .27*np.sin(2*np.pi*164.81*t) + .15*np.sin(2*np.pi*331*t)
        horn *= rise_fall(t, .38, 1.65)
        place(horn, .18, .067, -.46)
        place(horn, .51, .025, .54)
        if kick_time is not None:
            t = t_of(.34)
            grit = rng.normal(0, 1, len(t)) * np.exp(-75*t)
            thud = np.sin(2*np.pi*(52*t + 1.6*(1-np.exp(-35*t)))) * np.exp(-16*t)
            place((.32*grit + thud) * np.minimum(t*800, 1), kick_time, .26, .14)
        # Noise swells lead into the sprint and final skyline. A detuned open
        # fifth rings over the last chord when the title appears.
        for landing in (25., 35.):
            t = t_of(1.8)
            air = np.convolve(rng.normal(size=len(t)), np.ones(10)/10, mode='same')
            place(air * (t/t[-1])**2 * np.minimum((t[-1]-t)*25, 1),
                  landing - 1.8, .15, -.26)
        # Palm-muted eighth notes pick up the rhythm as the courier accelerates.
        for bar in range(10, 13):
            root = chords[(bar // 2) % len(chords)][0]
            for beat, interval in ((0., 12), (.5, 19), (1.5, 24), (2., 12), (3., 19), (3.5, 22)):
                t = t_of(.22)
                phase = 2 * np.pi * hz(root + interval) * t
                string = np.tanh(1.3 * (np.sin(phase) + .38*np.sin(2*phase) + .17*np.sin(3*phase)))
                pluck = string * np.exp(-20*t) * rise_fall(t, .007, .035)
                at = (4*bar + beat) * BEAT
                place(pluck, at, .065, -.40)
                place(pluck, at + .16, .025, .42)
        t = t_of(4.1)
        for f, pan in ((146.83, -.45), (220.0, .50)):
            tone = np.sin(2*np.pi*f*t + .55*np.exp(-t)*np.sin(4*np.pi*f*t))
            place(tone * np.exp(-.88*t) * rise_fall(t, .025, .55), 35.6, .095, pan)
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
    type_track(draw, (77, 835), 'ПОРТ ЛАЗУРНЫЙ', font(MONO, 30), SEAFOAM, 5)
    draw.rounded_rectangle((1440, 731, 1544, 835), radius=52, fill=(17, 34, 41, 250),
                           outline=IVORY, width=2)
    draw.polygon(((1484, 763), (1484, 803), (1515, 783)), fill=IVORY)
    cover.convert('RGB').save(target, quality=93, subsampling=0, optimize=True)


def digest(path):
    value = sha256()
    with path.open('rb') as source:
        for block in iter(lambda: source.read(1024 * 1024), b''):
            value.update(block)
    return value.hexdigest()


def read_reel(reel, *, pickup=False):
    metadata = json.loads((reel / 'cinematic.json').read_text())
    video = reel / 'green_city_77_.mp4'
    if (metadata['fps'] != FPS or tuple(metadata['resolution']) != RESOLUTION
            or not 0 < metadata['robots'] == metadata['successful']
            or digest(video) != metadata['video_sha256']):
        raise ValueError('Expected a verified 1440p30 fleet reel matching its capture hash')
    shots = {row['shot']: (video, row, metadata) for row in metadata['shots']}
    source = Path(metadata['run']) / 'fleet-result.json'
    data = source.read_bytes()
    if sha256(data).hexdigest() != metadata['fleet_result_sha256']:
        raise ValueError('The measured fleet report does not match this reel')
    report = json.loads(data)
    metadata['layout'] = report.get('layout')
    if metadata['layout'] == 'neighborhood':
        if not pickup and any(name not in shots for name, _, _ in NEIGHBORHOOD_CUT):
            raise ValueError('The neighborhood edit requires all eight resident shots')
        signal = next((m.get('harbor_signal', {}) for m in report['missions'] if m['route'] == 'quay_2_0'), {})
        if not signal.get('success') or signal.get('elbow_pulses') != 2 or signal.get('hand_above_shoulder_s', 0.) < .40:
            raise ValueError('The harbor shot requires two measured pulses with the hand raised')
    identity = ('seed', 'robots', 'successful', 'checkpoint_sha256', 'phase_checkpoint_sha256',
                'run_checkpoint_sha256', 'observations_sha256')
    if (any(report.get(key) != metadata.get(key) for key in identity)
            or ('09-dialogue' in shots and not report['conversation']['success'])):
        raise ValueError('The cut requires successful assignments and the captured observations')
    return shots


def finish(reel, output, waterfront=None, city_pickups=None):
    by_name = read_reel(reel)
    dialogue = '09-dialogue' in by_name
    if city_pickups is not None:
        base = by_name['01-district'][2]
        if base['layout'] != 'neighborhood':
            raise ValueError('The port trailer needs a neighborhood take')
        for path in city_pickups:
            for name, shot in read_reel(path, pickup=True).items():
                if any(shot[2][key] != base[key] for key in ('fleet_result_sha256', 'replay_sha256')):
                    raise ValueError('Street cameras must use the same fleet report and replay')
                by_name.setdefault(name, shot)
        cuts = PORT_CUT
    elif waterfront is not None:
        course = read_reel(waterfront)
        if not {'12-muster', '16-pack-follow', '14-finish'} <= course.keys():
            raise ValueError('Expected the walk, third-person run and finish from the waterfront course')
        district_info = by_name['01-district'][2]
        course_info = course['16-pack-follow'][2]
        if any(district_info.get(key) is None or district_info[key] != course_info.get(key) for key in
               ('seed', 'robots', 'phase_checkpoint_sha256', 'run_checkpoint_sha256')):
            raise ValueError('The two takes must use the same fleet seed, size, walking actor and running actor')
        by_name.update(course)
        cuts = WATERFRONT_CUT
    elif '01-district' in by_name and by_name['01-district'][2]['layout'] == 'neighborhood':
        cuts = NEIGHBORHOOD_CUT
    elif '10-traffic-sedan' in by_name and '11-traffic-suv' in by_name:
        cuts = TRAFFIC_CUT
        if not dialogue:
            extended = {'01-district': 7., '02-crosswalk': 6.5, '03-market': 4.,
                        '05-quay': 4., '06-marina': 3.}
            cuts = tuple((name, offset, extended.get(name, duration)) for name, offset, duration in cuts
                         if name != '09-dialogue')
    else:
        cuts = DIALOGUE_CUT if dialogue else CUT
    if sum(round(duration * FPS) for _, _, duration in cuts) != round(LENGTH * FPS):
        raise ValueError('The cut does not fit the score')
    for name, offset, duration in cuts:
        if name not in by_name or round(offset * FPS) + round(duration * FPS) > by_name[name][1]['frames']:
            raise ValueError(f'The verified reel lacks the requested frames for {name}')
    output.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix='green-edit-', dir=output) as work:
        directory = Path(work)
        city_cut = cuts == PORT_CUT
        title_layers(directory, city_cut)
        kick_time = None
        if city_cut:
            _, football, metadata = by_name['04-football']
            report = json.loads((Path(metadata['run']) / 'fleet-result.json').read_text())
            mission = next(m for m in report['missions'] if m['route'] == football['route'])
            elapsed = 0.
            for name, offset, duration in cuts:
                if name == '04-football':
                    into_shot = mission['ball']['first_contact_s'] - football['source_start_s'] - offset
                    if 0 <= into_shot < duration:
                        kick_time = elapsed + into_shot
                    break
                elapsed += duration
        synthesize_score(directory / 'score.wav', cuts, kick_time)
        clips = []
        edit = []
        for number, (name, offset, duration) in enumerate(cuts):
            video, row, metadata = by_name[name]
            offset = round(offset * FPS) / FPS
            start = row['reel_start_s'] + offset
            edit.append(dict(shot=name, source_start_s=row['source_start_s'] + offset,
                             reel_start_s=start, frames=round(duration * FPS),
                             capture_sha256=metadata['video_sha256'],
                             fleet_result_sha256=metadata['fleet_result_sha256']))
            clip = directory / f'shot-{number}.mp4'
            args = ['-ss', f'{start:.6f}', '-threads', 2, '-i', video]
            picture = 'setsar=1'
            if city_cut:
                # Hold shadow detail in the black shells and keep sky highlights
                # warm. Use a 2:1 picture area within the native 1440p frame.
                balance = ('rs=-.012:bs=.022:rh=.026:bh=-.024' if row['light'] == 'sunset'
                           else 'rs=-.008:bs=.026:rh=.014:bh=.006')
                picture = (f'colorbalance={balance}:pl=1,eq=contrast=1.025:saturation=1.06,'
                           'drawbox=y=0:w=iw:h=80:c=black:t=fill,'
                           'drawbox=y=ih-80:w=iw:h=80:c=black:t=fill,setsar=1')
            if number == 0:
                lead = ',fade=in:d=0.4' if city_cut else ''
                args += ['-loop', '1', '-framerate', FPS, '-i', directory / 'open.png',
                         '-filter_complex', '[1:v]format=rgba,fade=in:st=0.4:d=0.6:alpha=1,'
                         f'fade=out:st={min(2.95, duration - .8):.2f}:d=0.75:alpha=1[title];'
                         f'[0:v]{picture}{lead}[base];[base][title]overlay[out]',
                         '-map', '[out]']
            elif number == len(cuts) - 1:
                reveal = .6 if city_cut else 1.5
                args += ['-loop', '1', '-framerate', FPS, '-i', directory / 'close.png',
                         '-filter_complex', f'[1:v]format=rgba,fade=in:st={reveal}:d=0.85:alpha=1[title];'
                         f'[0:v]{picture}[base];[base][title]overlay,fade=out:st={duration - .8:.2f}:d=0.8[out]', '-map', '[out]']
            else:
                args += ['-map', '0:v', '-vf', picture]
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
        cover_name = '16-pack-follow' if waterfront else '02-crosswalk'
        if cuts == NEIGHBORHOOD_CUT:
            cover_name = '19-courier-follow'
        elif city_cut:
            cover_name = '20-harbor-reveal'
        cover_video, cover_shot, _ = by_name[cover_name]
        cover_time = cover_shot['still_reel_s']
        create_cover(cover_video, cover_time, output / 'green_city_77-cover.jpg', directory)
        manifest = dict(title='green_city_77', fps=FPS, resolution=RESOLUTION, seconds=LENGTH,
                        audio='original instrumental score', score_wav_sha256=digest(directory / 'score.wav'),
                        video_sha256=digest(output / 'green_city_77.mp4'), shots=edit,
                        cover=dict(shot=cover_shot['shot'], source_time_s=cover_shot['still_source_s']))
        (output / 'trailer.json').write_text(json.dumps(manifest, indent=2) + '\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('reel', type=Path)
    parser.add_argument('output', type=Path)
    footage = parser.add_mutually_exclusive_group()
    footage.add_argument('--waterfront', type=Path, help='Verified waterfront course reel for the music-only cut')
    footage.add_argument('--city-pickups', nargs='*', type=Path, metavar='REEL',
                         help='Make the Port Lazurny trailer, optionally adding street cameras from the same replay')
    args = parser.parse_args()
    finish(args.reel, args.output, args.waterfront, args.city_pickups)
