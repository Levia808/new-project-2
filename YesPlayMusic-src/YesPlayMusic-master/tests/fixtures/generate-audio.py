"""Generate and verify original audio fixtures, not an Aria output/loopback test."""

import argparse
from array import array
import hashlib
import json
import math
from pathlib import Path
import subprocess
import sys

# Real format/clock variation makes each track distinguishable in a later capture.
TRACKS = (
    ("mp3", "libmp3lame", "mp3", 44100, 3, 440),
    ("flac", "flac", "flac", 48000, 4, 554),
    ("m4a", "aac", "aac", 32000, 5, 659),
)


def run(tool, *args):
    return subprocess.run([tool, *map(str, args)], check=True, capture_output=True, timeout=30).stdout


def verify(ffmpeg, ffprobe, path, expected_codec, rate, duration, frequency):
    info = json.loads(run(ffprobe, "-v", "error", "-select_streams", "a:0", "-show_streams", "-of", "json", path))
    stream, = info["streams"]
    if (stream["codec_name"], int(stream["sample_rate"]), stream["channels"]) != (expected_codec, rate, 1):
        raise ValueError(f"{path.name}: unexpected audio stream")
    samples = array("h", run(ffmpeg, "-nostdin", "-v", "error", "-i", path, "-f", "s16le", "-"))
    if sys.byteorder != "little":
        samples.byteswap()
    if abs(len(samples) / rate - duration) > 0.08:
        raise ValueError(f"{path.name}: unexpected duration")
    steady = samples[rate:2 * rate]
    rms = math.sqrt(sum(sample * sample for sample in steady) / len(steady))
    crossings = sum(previous <= 0 < current for previous, current in zip(steady, steady[1:]))
    if not 500 < rms < 12000 or abs(crossings - frequency) > 2:
        raise ValueError(f"{path.name}: missing expected test signal")
    return {"codec": expected_codec, "sample_rate": rate, "duration_seconds": len(samples) / rate,
            "observed_hz": crossings, "rms_pcm16": round(rms, 2),
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="new output directory; existing directories are refused")
    parser.add_argument("--ffmpeg", default="ffmpeg")
    parser.add_argument("--ffprobe", default="ffprobe")
    args = parser.parse_args()
    args.output.mkdir()
    results = {}
    for ext, encoder, codec, rate, duration, frequency in TRACKS:
        audio = args.output / f"tone-{frequency}.{ext}"
        run(args.ffmpeg, "-nostdin", "-v", "error", "-n", "-f", "lavfi", "-i",
            f"sine=frequency={frequency}:duration={duration}:sample_rate={rate}",
            "-map_metadata", "-1", "-c:a", encoder, audio)
        results[audio.name] = verify(args.ffmpeg, args.ffprobe, audio, codec, rate, duration, frequency)
        audio.with_suffix(".lrc").write_text("[00:00.50]Test tone\n[00:01.50]Keep playing\n", encoding="utf-8")
        audio.with_suffix(".yrc").write_text("[500,1000](500,450,0)Test (950,550,0)tone\n[1500,1000](1500,450,0)Keep (1950,550,0)playing\n", encoding="utf-8")
    report = {"scope": "generated fixture decoding only; no application or system audio capture", "tracks": results}
    (args.output / "fixture-report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
