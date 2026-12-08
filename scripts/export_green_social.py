#!/usr/bin/env python3
"""Brand continuous native portrait footage; preserve physical timing through a continuous walking excerpt."""
import argparse
import hashlib
import json
import subprocess
from pathlib import Path


def probe(path):
    return json.loads(subprocess.check_output([
        'ffprobe', '-v', 'error', '-select_streams', 'v:0',
        '-show_entries', 'stream=width,height,r_frame_rate,nb_frames:format=duration',
        '-of', 'json', str(path)], text=True))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('native', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    if args.output.exists() or args.output.resolve() == args.native.resolve():
        raise ValueError('Output must be new; preserve the native master')
    before = probe(args.native)
    stream = before['streams'][0]
    if (stream['width'], stream['height']) != (720, 1280) or stream['r_frame_rate'] != '25/1' or stream['nb_frames'] != '175':
        raise ValueError('Expected 175 native720x1280 frames at25fps; do not fake capture timing')
    filters = (
        'trim=start_frame=50,setpts=PTS-STARTPTS,scale=1080:1920:flags=lanczos,'
        'drawbox=x=62:y=94:w=5:h=104:color=0x72e8d1:t=fill,'
        "drawtext=fontfile=/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf:"
        "text='GREEN / CHALLENGE':x=88:y=96:fontsize=42:fontcolor=white,"
        "drawtext=fontfile=/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf:"
        "text='НАТИВНАЯ ХОДЬБА':x=88:y=154:fontsize=24:fontcolor=0x9bdbd3,"
        "drawtext=fontfile=/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf:"
        "text='Isaac Lab 3.0  /  PhysX':x=64:y=1770:fontsize=24:fontcolor=0x243b44,"
        "drawtext=fontfile=/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf:"
        "text='Предварительный тест • реальная физика':x=64:y=1810:fontsize=22:fontcolor=0x243b44"
    )
    subprocess.run(['ffmpeg', '-v', 'error', '-n', '-i', str(args.native), '-vf', filters,
                    '-an', '-c:v', 'libx264', '-preset', 'slow', '-crf', '17',
                    '-pix_fmt', 'yuv420p', '-movflags', '+faststart', str(args.output)], check=True)
    after = probe(args.output)
    exported = after['streams'][0]
    if exported['nb_frames'] != '125' or exported['r_frame_rate'] != stream['r_frame_rate']:
        raise RuntimeError('Export changed the native walking frame timeline')
    manifest = {
        'native': str(args.native.resolve()), 'social': str(args.output.resolve()),
        'native_sha256': hashlib.sha256(args.native.read_bytes()).hexdigest(),
        'social_sha256': hashlib.sha256(args.output.read_bytes()).hexdigest(),
        'native_probe': before, 'social_probe': after, 'filter': filters,
        'mapping': 'social frame i = native frame i+50; physics time=(i+51)*0.04s',
        'edits': 'Omit verified2s zero-navigation lead; retain every remaining frame, upscale and factual labels. No internal cuts, crop, speed change or grade',
    }
    args.output.with_suffix('.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n')


if __name__ == '__main__':
    main()
