"""Extract deterministic 1 FPS research frames from one or more videos."""

from __future__ import annotations

import argparse
import hashlib
from pathlib import Path

import cv2


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def extract(video: Path, output_dir: Path, remaining: int) -> int:
    capture = cv2.VideoCapture(str(video))
    if not capture.isOpened():
        raise RuntimeError(f"Cannot open video: {video}")

    fps = capture.get(cv2.CAP_PROP_FPS)
    frame_count = int(capture.get(cv2.CAP_PROP_FRAME_COUNT))
    if fps <= 0 or frame_count <= 0:
        capture.release()
        raise RuntimeError(f"Invalid video metadata: {video}")

    duration = frame_count / fps
    stem = "".join(char if char.isalnum() else "_" for char in video.stem).strip("_")
    written = 0
    second = 0
    while second < duration and written < remaining:
        capture.set(cv2.CAP_PROP_POS_MSEC, second * 1000)
        ok, frame = capture.read()
        if not ok:
            break
        destination = output_dir / f"{stem}_{second:04d}s.jpg"
        if not cv2.imwrite(str(destination), frame, [cv2.IMWRITE_JPEG_QUALITY, 92]):
            capture.release()
            raise RuntimeError(f"Cannot write frame: {destination}")
        written += 1
        second += 1

    capture.release()
    print(
        f"{video} | fps={fps:.3f} | source_frames={frame_count} "
        f"| duration={duration:.3f}s | extracted={written}"
    )
    return written


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("videos", nargs="+", type=Path)
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("datasets/overflow/raw/local_frames"),
    )
    parser.add_argument("--max-frames", type=int, default=100)
    args = parser.parse_args()

    if args.max_frames < 1:
        parser.error("--max-frames must be positive")

    args.output.mkdir(parents=True, exist_ok=True)
    seen_hashes: set[str] = set()
    total = 0
    unique_sources = 0
    for video in args.videos:
        video = video.resolve()
        if not video.is_file():
            raise FileNotFoundError(video)
        digest = file_sha256(video)
        if digest in seen_hashes:
            print(f"{video} | skipped duplicate sha256={digest}")
            continue
        seen_hashes.add(digest)
        unique_sources += 1
        total += extract(video, args.output, args.max_frames - total)
        if total >= args.max_frames:
            break

    print(f"unique_sources={unique_sources} total_extracted={total} output={args.output}")


if __name__ == "__main__":
    main()
