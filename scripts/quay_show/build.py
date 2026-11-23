"""Build a labeled full-screen reel from the monitor captures."""
import argparse
import json
import re
import subprocess
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("artifacts", type=Path)
root = parser.parse_args().artifacts.resolve()
court = root / "court-fixed"
parts = root / "clips"
parts.mkdir(exist_ok=True)

def run(*args):
    subprocess.run(args, check=True)

def length(source):
    value = subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "csv=p=0", str(source),
    ], text=True)
    return float(value)

result = json.loads((court / "result.json").read_text())
if result["execution_error"] or not result["probes"]["isolated"] or not all(result["probes"]["received"]):
    raise SystemExit("Court probes failed")
for row in result["probes"]["first"] + result["probes"]["replay"]:
    if (row["goals"], row["baskets"], row["held"], row["delivery"]) != (1, 1, [True, False], "pickup"):
        raise SystemExit("Court scores differ from the chapter labels")
curb_results = root.parent / "issue98/show-eDBQSr"
for source, verdict in (("down", "pass"), ("up", "fall")):
    data = json.loads((curb_results / source / "result.json").read_text())
    if data["execution_error"] or data["curb"]["verdict"] != verdict:
        raise SystemExit(f"Unexpected curb verdict for {source}")

capture_start = float((court / "capture-start.txt").read_text())
marks = []
for line in (court / "run.log").read_text().splitlines():
    signal = re.fullmatch(r"DEMO (\d+\.\d+) (.+)", line)
    if signal:
        marks.append((max(0, float(signal[1]) - capture_start), signal[2]))

clips = []

def add(name, source, start, end, rate, title, detail):
    title_file = parts / f"{name}.title"
    detail_file = parts / f"{name}.detail"
    title_file.write_text(title)
    detail_file.write_text(detail)
    target = parts / f"{name}.mp4"
    caption = "fontfile=/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf"
    filters = ",".join((
        "crop=1696:892:70:90", "scale=2304:-2", "pad=2560:1440:128:104:color=0x132323",
        f"setpts=PTS/{rate}", "fps=30",
        "drawbox=x=0:y=0:w=iw:h=104:color=0x132323:t=fill",
        f"drawtext={caption}:textfile={title_file}:fontsize=44:fontcolor=white:x=60:y=24",
        "drawbox=x=0:y=1314:w=iw:h=126:color=0x132323:t=fill",
        f"drawtext={caption}:textfile={detail_file}:fontsize=34:fontcolor=0xc3ead8:x=60:y=1348",
    ))
    run("ffmpeg", "-nostdin", "-v", "warning", "-y", "-ss", str(start), "-i", str(source),
        "-t", f"{(end-start)/rate:.3f}", "-an", "-filter_threads", "2", "-vf", filters,
        "-c:v", "libx264", "-threads", "4", "-preset", "ultrafast", "-crf", "22",
        "-pix_fmt", "yuv420p", str(target))
    run("ffmpeg", "-nostdin", "-v", "error", "-y", "-ss", "2", "-i", str(target),
        "-frames:v", "1", "-update", "1", str(parts / f"{name}.jpg"))
    clips.append(target)

source = court / "recorded.mkv"
pan = next(t for t, label in marks if label == "SIROCCO / TRAINING COURT")
add("01-yard", source, pan + .8, pan + 6.8, 1, "SIROCCO  /  Учебный двор Green",
    "Площадки физической симуляции: ворота, кольцо, турники и доставка")
for name, file, title, detail in (
    ("02-down", "down", "Рельеф  /  Спуск с бордюра 10 см", "Контроллер Green   •   Результат: спуск пройден   •   seed 17"),
    ("03-up", "up", "Рельеф  /  Подъём на бордюр 5 см", "Контроллер Green   •   Результат: падение   •   seed 17"),
):
    video = root / f"{file}.mkv"
    add(name, video, 0, length(video) - 1.5, 1.7, title, detail)

court_chapters = (
    ("04-football", "FOOTBALL", "Футбол  /  Пересечение линии ворот", "Проверка физики: мяч получил начальную скорость   •   Гол засчитан"),
    ("05-basketball", "BASKETBALL", "Баскетбол  /  Мяч проходит кольцо", "Проверка физики: мяч падает сверху   •   Попадание засчитано"),
    ("06-bar", "PULL-UP BAR", "Турник  /  Устойчивый контакт", "Проверка датчика: перекладину нагружает испытательный груз"),
    ("07-delivery", "DELIVERY", "Доставка  /  Посылка в приёмнике", "Проверка приёмника   •   Полная миссия остаётся незавершённой"),
)
for name, cue, title, detail in court_chapters:
    index = next(index for index, (_, label) in enumerate(marks) if label.startswith(cue + " /"))
    start = marks[index][0]
    end = marks[index+1][0]
    start += .35 if cue != "FOOTBALL" else 0
    add(name, source, start, min(start + 11, end - .25), 1, title, detail)

manifest = parts / "playlist.ffconcat"
manifest.write_text("ffconcat version 1.0\n" + "".join(f"file {clip.name}\n" for clip in clips))
run("ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "concat", "-i", str(manifest), "-c", "copy",
    "-movflags", "+faststart", str(root / "green-quay-show.mp4"))
