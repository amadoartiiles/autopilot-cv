import argparse
import time
from pathlib import Path

import cv2
import numpy as np

from autopilot.config import (
    MILLISECONDS_PER_SECOND,
    OUTPUT_VIDEO_CODEC,
    WINDOW_EXIT_KEY,
    WINDOW_MIN_FRAME_DELAY_MS,
    WINDOW_NAME,
)
from autopilot.detection import Segment, detect_edges, find_right_line_candidates
from autopilot.preprocessing import convert_to_grayscale, smooth_image
from autopilot.roi import apply_region_of_interest, build_roi_mask
from autopilot.tracking import RightLineTracker
from autopilot.visualization import draw_tracking_overlay


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Seguimiento de la marca vial derecha.")
    parser.add_argument("video_path", type=Path, help="Ruta al vídeo de entrada.")
    parser.add_argument("--output", type=Path, help="Ruta del vídeo resultante (opcional).")
    return parser.parse_args()


def open_video(video_path: Path) -> cv2.VideoCapture:
    capture = cv2.VideoCapture(str(video_path))
    if not capture.isOpened():
        raise SystemExit(f"No se puede abrir el vídeo: {video_path}")
    return capture


def open_output_video(
    output_path: Path, frame_rate: float, frame_size: tuple[int, int]
) -> cv2.VideoWriter:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    writer = cv2.VideoWriter(
        filename=str(output_path),
        fourcc=cv2.VideoWriter.fourcc(*OUTPUT_VIDEO_CODEC),
        fps=frame_rate,
        frameSize=frame_size,
    )
    if not writer.isOpened():
        raise SystemExit(f"No se puede crear el vídeo de salida: {output_path}")
    return writer


def read_frame_rate(capture: cv2.VideoCapture) -> float:
    return capture.get(cv2.CAP_PROP_FPS)


def read_frame_size(capture: cv2.VideoCapture) -> tuple[int, int]:
    frame_width = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH))
    frame_height = int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT))
    return frame_width, frame_height


def find_candidates_in_frame(
    frame: np.ndarray, roi_mask: np.ndarray, frame_width: int
) -> list[Segment]:
    gray = convert_to_grayscale(frame)
    smoothed_gray = smooth_image(gray)
    edges = detect_edges(smoothed_gray)
    edges_in_roi = apply_region_of_interest(edges, roi_mask)
    return find_right_line_candidates(edges_in_roi, frame_width)


def calculate_frame_delay_ms(
    elapsed_seconds: float, shown_frame_count: int, frame_rate: float
) -> int:
    remaining_seconds = shown_frame_count / frame_rate - elapsed_seconds
    return max(WINDOW_MIN_FRAME_DELAY_MS, round(remaining_seconds * MILLISECONDS_PER_SECOND))


def is_exit_requested(frame_delay_ms: int) -> bool:
    return cv2.waitKey(delay=frame_delay_ms) == ord(WINDOW_EXIT_KEY)


def run_pipeline(capture: cv2.VideoCapture, writer: cv2.VideoWriter | None) -> None:
    frame_rate = read_frame_rate(capture)
    frame_width, frame_height = read_frame_size(capture)
    roi_mask = build_roi_mask(frame_width, frame_height)
    tracker = RightLineTracker(frame_width, frame_height)
    shown_frame_count = 0
    start_time = time.perf_counter()
    while True:
        is_frame_read, frame = capture.read()
        if not is_frame_read:
            break
        candidates = find_candidates_in_frame(frame, roi_mask, frame_width)
        tracked_line = tracker.update(candidates)
        result_frame = draw_tracking_overlay(frame, tracked_line)
        if writer is not None:
            writer.write(result_frame)
        cv2.imshow(winname=WINDOW_NAME, mat=result_frame)
        shown_frame_count += 1
        elapsed_seconds = time.perf_counter() - start_time
        frame_delay_ms = calculate_frame_delay_ms(elapsed_seconds, shown_frame_count, frame_rate)
        if is_exit_requested(frame_delay_ms):
            break


def main() -> None:
    arguments = parse_arguments()
    if arguments.output and arguments.output.resolve() == arguments.video_path.resolve():
        raise SystemExit("El vídeo de salida no puede ser el de entrada.")
    capture = open_video(arguments.video_path)
    writer = None
    try:
        if arguments.output:
            writer = open_output_video(
                arguments.output, read_frame_rate(capture), read_frame_size(capture)
            )
        run_pipeline(capture, writer)
    finally:
        capture.release()
        if writer is not None:
            writer.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
