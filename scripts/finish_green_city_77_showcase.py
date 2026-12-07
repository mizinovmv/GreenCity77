"""Master the GreenCity77 trailer from the verified native-speed RTX reel."""

import argparse
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import wave

import numpy as np
from PIL import Image, ImageDraw

from green_city.green_city_77_cinematography import FPS, RESOLUTION
from green_city.green_city_77_recording import RecordedTake, file_sha256
from green_city.showcase import plan_showcase
from scripts.finish_green_city_77_trailer import (
    INK, IVORY, MONO, SAMPLE_RATE, SANS, SEAFOAM, bottom_shade, font, run_ffmpeg,
    synthesize_score, type_track,
)


def read_showcase_reel(take, reel):
    picture = reel / 'green_city_77_.mp4'
    receipt = json.loads((reel / 'cinematic.json').read_text())
    if (receipt['cut'], receipt['fps'], tuple(receipt['resolution'])) != (
            'greencity77-showcase', FPS, RESOLUTION):
        raise ValueError('Expected the complete native-speed GreenCity77 showcase reel')
    expected = {'fleet_result_sha256': take.report_sha256,
                'observations_sha256': take.observations_sha256,
                'shared_motor_sha256': take.report['shared_motor_sha256'],
                'video_sha256': file_sha256(picture)}
    if any(receipt.get(key) != value for key, value in expected.items()):
        raise ValueError('The reel does not match the verified physics take')

    rows = receipt['shots']
    frames = 0
    for row, shot in zip(rows, plan_showcase(take), strict=True):
        route = take.report['missions'][shot.actor]['route'] if shot.actor is not None else None
        expected_shot = dict(shot=shot.name, light=shot.light, route=route, frames=shot.frames,
                             source_start_s=shot.start_s, source_end_s=shot.time(shot.frames),
                             reel_start_s=frames / FPS)
        if any(row.get(key) != value for key, value in expected_shot.items()):
            raise ValueError(f'Invalid native time mapping for {shot.name}')
        frames += shot.frames
    return picture, rows, frames, verify_showcase_scene(
        take, reel / 'GreenCity77.usdz', receipt.get('scene_sha256'))


def verify_showcase_scene(take, scene, expected_sha256):
    from pxr import Sdf

    digest = file_sha256(scene)
    if expected_sha256 is not None and digest != expected_sha256:
        raise ValueError('The scene package has changed since the reel was rendered')
    layer = Sdf.Layer.FindOrOpen(str(scene))
    if (layer is None or layer.defaultPrim != 'World'
            or layer.customLayerData.get('fleet_result_sha256') != take.report_sha256
            or layer.customLayerData.get('observations_sha256') != take.observations_sha256):
        raise ValueError('The scene package belongs to a different physics recording')
    return digest


def contact_events(take, rows):
    """Map native foot contacts and ball impact onto the picture timeline."""
    missions = {mission['route']: (i, mission) for i, mission in enumerate(take.report['missions'])}
    with np.load(take.directory / 'physics-observations.npz', allow_pickle=False) as recording:
        normal = recording['foot_normal_force_n']
    events = []
    for shot in rows:
        if shot['shot'] not in ('crossing-release', 'quay-courier', 'court-strike'):
            continue
        actor, mission = missions[shot['route']]
        start, reel_time = shot['source_start_s'], shot['reel_start_s']
        end = start + shot['frames'] / FPS
        for side in range(2):
            force = normal[:, actor, side]
            contact = force > 20.
            last = -1.
            for i in np.flatnonzero(contact[1:] & ~contact[:-1]) + 1:
                time = float(take.times[i])
                peak = float(force[i:i+5].max())
                if start <= time < end and time - last >= .15 and peak >= 50.:
                    events.append(dict(kind='step', time_s=reel_time + time - start, side=side, force_n=peak))
                    last = time
        if shot['shot'] == 'court-strike':
            hit = mission['ball']
            time = hit['first_contact_s']
            if not start <= time < end:
                raise ValueError('The ball strike falls outside the edit')
            events.append(dict(kind='strike', time_s=reel_time + time - start,
                               force_n=hit['peak_ankle_force_n']))
    return sorted(events, key=lambda event: event['time_s'])


def make_soundtrack(directory, rows, events, duration):
    score = directory / 'score.wav'
    synthesize_score(score, tuple((row['shot'], 0., row['frames'] / FPS) for row in rows))
    samples = round(duration * SAMPLE_RATE)
    with wave.open(str(score), 'rb') as source:
        mix = np.frombuffer(source.readframes(samples), dtype='<i2').reshape(-1, 2) / 46500.
    if len(mix) != samples:
        raise ValueError('The score is shorter than the picture')

    rng = np.random.default_rng(77)

    def place(signal, when, gain, pan=0.):
        begin = round(when * SAMPLE_RATE)
        length = min(len(signal), len(mix) - begin)
        mix[begin:begin + length] += signal[:length, None] * gain * np.sqrt((1. - pan, 1. + pan))

    time = np.arange(samples) / SAMPLE_RATE
    breeze = np.interp(time * SAMPLE_RATE / 103.,
                       np.arange(samples // 103 + 2), rng.normal(size=samples // 103 + 2))
    place(breeze * (.55 + .28 * np.sin(time * .83) + .13 * np.sin(time * 2.3)), 0., .023, -.25)
    t = np.arange(3 * SAMPLE_RATE) / SAMPLE_RATE
    horn = np.sin(2 * np.pi * 98 * t) + .20 * np.sin(2 * np.pi * 146.8 * t)
    horn *= (1 - np.exp(-4.4 * t)) * np.exp(-1.38 * t) * np.minimum(1., (3. - t) * 8.)
    place(horn, rows[1]['reel_start_s'] + .31, .075, -.55)
    place(horn, rows[-1]['reel_start_s'] + .30, .045, .45)

    t = np.arange(round(.25 * SAMPLE_RATE)) / SAMPLE_RATE
    for event in events:
        strike = event['kind'] == 'strike'
        envelope = np.minimum(t * 800., 1.)
        noise = rng.normal(size=len(t)) * np.exp(-t * (68. if strike else 105.))
        body = np.sin(2 * np.pi * (62. * t + 1.2 * (1. - np.exp(-34. * t))))
        body *= np.exp(-t * (19. if strike else 48.))
        gain = .30 if strike else .052 * min(1.4, np.sqrt(event['force_n'] / 230.))
        pan = .16 if strike else (-.23, .19)[event['side']]
        place((body + .26 * noise) * envelope, event['time_s'], gain, pan)
    mix *= (np.minimum(time / .34, 1.) * np.minimum((duration - time) / 1.65, 1.))[:, None]
    mix *= min(1., .92 / np.max(np.abs(mix)))
    path = directory / 'mix.wav'
    with wave.open(str(path), 'wb') as output:
        output.setparams((2, 2, SAMPLE_RATE, samples, 'NONE', 'not compressed'))
        output.writeframes((mix * 32767).astype('<i2').tobytes())
    return path


def graphics(directory):
    opening = bottom_shade(RESOLUTION, 345, 170)
    draw = ImageDraw.Draw(opening)
    draw.line((126, 1214, 190, 1214), fill=SEAFOAM, width=4)
    type_track(draw, (126, 1286), 'PORT LAZURNY', font(MONO, 48), IVORY, 8)
    opening.save(directory / 'port.png')

    width, height = RESOLUTION
    close = Image.new('RGBA', RESOLUTION, (*INK, 155))
    draw = ImageDraw.Draw(close)
    face = font(SANS, 215)
    city = 'GreenCity'
    title = city + '77'
    x = (width - draw.textlength(title, font=face)) / 2
    draw.text((x, 754), city, font=face, fill=IVORY, anchor='ls')
    draw.text((x + draw.textlength(city, font=face), 754), '77', font=face, fill=SEAFOAM, anchor='ls')
    label = 'PORT LAZURNY'
    face = font(MONO, 37)
    tracking = 9
    label_width = draw.textlength(label, font=face) + (len(label) - 1) * tracking
    type_track(draw, ((width - label_width) / 2, 837), label, face, IVORY, tracking)
    draw.text((width / 2, height - 81), 'Green robot model © Sber Robotics Center',
              font=font(MONO, 26), fill=(211, 231, 226, 255), anchor='ms')
    close.save(directory / 'title.png')


def master(take, reel, output):
    picture, rows, frames, scene_sha256 = read_showcase_reel(take, reel)
    events = contact_events(take, rows)
    duration = frames / FPS
    port, crossing = (rows[i]['reel_start_s'] for i in (1, 2))
    afterglow = rows[-1]['reel_start_s']
    filtergraph = (
        '[0:v]setsar=1,fade=in:d=0.32[p];'
        f'[1:v]format=rgba,fade=in:st={port+.48:.6f}:d=0.54:alpha=1,'
        f'fade=out:st={crossing-.55:.6f}:d=0.54:alpha=1[a];'
        f'[2:v]format=rgba,fade=in:st={afterglow+1.18:.6f}:d=0.94:alpha=1[b];'
        f"[p][a]overlay=enable='between(t,{port},{crossing})'[pa];"
        f"[pa][b]overlay=enable='gte(t,{afterglow})',fade=out:st={duration-.72:.6f}:d=0.72[out]"
    )

    if output.exists():
        raise FileExistsError(f'Choose a fresh trailer directory: {output}')
    with TemporaryDirectory(prefix='.greencity77-master-', dir=output.parent) as temp:
        directory = Path(temp)
        graphics(directory)
        audio = make_soundtrack(directory, rows, events, duration)
        delivery = directory / 'delivery'
        delivery.mkdir()
        movie = delivery / 'GreenCity77-Trailer.mp4'
        run_ffmpeg('-threads', 3, '-i', picture, '-loop', 1, '-framerate', FPS, '-i', directory / 'port.png',
                   '-loop', 1, '-framerate', FPS, '-i', directory / 'title.png', '-i', audio,
                   '-filter_complex', filtergraph, '-map', '[out]', '-map', '3:a',
                   '-frames:v', frames, '-t', duration, '-c:v', 'libx264', '-preset', 'medium',
                   '-threads', '6', '-crf', '16', '-pix_fmt', 'yuv420p', '-color_primaries', 'bt709',
                   '-color_trc', 'bt709', '-colorspace', 'bt709', '-c:a', 'aac', '-b:a', '256k',
                   '-af', 'loudnorm=I=-16:TP=-1.5:LRA=8', '-ar', SAMPLE_RATE,
                   '-metadata', 'title=GreenCity77 | Port Lazurny', '-movflags', '+faststart', movie)
        probe = json.loads(subprocess.check_output([
            'ffprobe', '-v', 'error', '-show_streams', '-show_format', '-of', 'json', str(movie)]))
        video, sound = probe['streams']
        if (video['codec_name'] != 'h264' or video['pix_fmt'] != 'yuv420p'
                or (video['width'], video['height']) != RESOLUTION or video['avg_frame_rate'] != f'{FPS}/1'
                or int(video['nb_frames']) != frames or sound['codec_name'] != 'aac' or sound['channels'] != 2
                or int(sound['sample_rate']) != SAMPLE_RATE or abs(float(sound['start_time'])) > 1 / FPS
                or abs(float(sound['duration']) - duration) > 1 / FPS
                or abs(float(probe['format']['duration']) - duration) > 1 / FPS):
            raise ValueError('The trailer failed its picture, timeline, or sound verification')
        run_ffmpeg('-xerror', '-threads', 3, '-i', movie, '-f', 'null', '-')
        manifest = dict(seconds=duration, frames=frames, fps=FPS, resolution=RESOLUTION,
                        trailer_sha256=file_sha256(movie), scene_sha256=scene_sha256,
                        render_sha256=file_sha256(picture), observations_sha256=take.observations_sha256,
                        fleet_result_sha256=take.report_sha256, seed=take.report['seed'], robots=take.report['robots'],
                        successful=take.report['successful'], physics_steps=take.report['physics_steps'],
                        human_motion_gain=take.report.get('human_motion_gain'),
                        human_gait_gains=take.report.get('human_gait_gains'),
                        shots=rows, contact_events=events)
        (delivery / 'Showcase-verification.json').write_text(json.dumps(manifest, indent=2) + '\n')
        delivery.rename(output)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('take', type=Path)
    parser.add_argument('reel', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    master(RecordedTake(args.take.resolve()), args.reel.resolve(), args.output.resolve())
