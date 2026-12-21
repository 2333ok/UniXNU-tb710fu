"""Check avconvert Preset640x480 outputs against the lapis 720p clip and idle encode."""
import argparse
from fractions import Fraction
import json
from pathlib import Path
import subprocess
import sys


def timeline(path):
    probe = subprocess.run([
        "ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
        "stream=time_base,width,height:frame=pts", "-of", "json", path,
    ], check=True, stdout=subprocess.PIPE)
    data = json.loads(probe.stdout)
    stream, = data["streams"]
    base = Fraction(stream["time_base"])
    return (stream["width"], stream["height"]), [frame["pts"] * base for frame in data["frames"]]


def pixels(path):
    return subprocess.check_output([
        "ffmpeg", "-v", "error", "-xerror", "-threads", "2", "-i", path,
        "-map", "0:v:0", "-fps_mode", "passthrough", "-pix_fmt", "yuv420p", "-f", "rawvideo", "-",
    ])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("idle", type=Path)
    parser.add_argument("outputs", type=Path, nargs="+")
    args = parser.parse_args()
    _, expected = timeline(args.source)
    geometry, idle = timeline(args.idle)
    if len(expected) != 90 or idle != expected or geometry != (640, 360):
        parser.error("expected a matching 90-frame reference at 640x360")
    reference = pixels(args.idle)
    if len(reference) != 640 * 360 * 3 // 2 * len(expected):
        parser.error("incomplete reference decode")

    passed = 0
    for path in args.outputs:
        if not path.is_file():
            print(f"FAIL {path.name} missing output")
            continue
        try:
            size, actual = timeline(path)
            if actual != expected:
                missing = [i for i, pts in enumerate(expected, 1) if pts not in actual]
                print(f"FAIL {path.name} frames={len(actual)} PTS mismatch, missing={missing}")
            elif size != geometry or pixels(path) != reference:
                print(f"FAIL {path.name} decoded picture mismatch")
            else:
                passed += 1
                print(f"PASS {path.name} frames={len(actual)}")
        except (subprocess.CalledProcessError, KeyError, ValueError) as error:
            print(f"FAIL {path.name} {error}")
    print(f"{passed}/{len(args.outputs)} complete")
    return int(passed != len(args.outputs))


if __name__ == "__main__":
    sys.exit(main())
