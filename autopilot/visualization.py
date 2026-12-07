import cv2
import numpy as np

from autopilot.config import (
    DRAW_DETECTED_COLOR_BGR,
    DRAW_ESTIMATED_COLOR_BGR,
    DRAW_LINE_THICKNESS,
    DRAW_LINE_TYPE,
    DRAW_REFERENCE_ROW_COLOR_BGR,
    DRAW_REFERENCE_ROW_THICKNESS,
    DRAW_STATUS_DETECTED_TEXT,
    DRAW_STATUS_ESTIMATED_TEXT,
    DRAW_STATUS_LOST_TEXT,
    DRAW_TEXT_COLOR_BGR,
    DRAW_TEXT_FONT,
    DRAW_TEXT_ORIGIN,
    DRAW_TEXT_SCALE,
    DRAW_TEXT_THICKNESS,
    TRACKING_REFERENCE_BOTTOM_ROW,
    TRACKING_REFERENCE_TOP_ROW,
)
from autopilot.tracking import TrackedLine, TrackingStatus, compute_reference_row

ColorBgr = tuple[int, int, int]


def resolve_status_text(tracked_line: TrackedLine | None) -> str:
    if tracked_line is None:
        return DRAW_STATUS_LOST_TEXT
    if tracked_line.status is TrackingStatus.ESTIMATED:
        return DRAW_STATUS_ESTIMATED_TEXT
    return DRAW_STATUS_DETECTED_TEXT


def resolve_line_color(status: TrackingStatus) -> ColorBgr:
    if status is TrackingStatus.ESTIMATED:
        return DRAW_ESTIMATED_COLOR_BGR
    return DRAW_DETECTED_COLOR_BGR


def resolve_reference_rows(frame_height: int, tracked_line: TrackedLine | None) -> tuple[int, int]:
    if tracked_line is not None:
        return tracked_line.top_y, tracked_line.bottom_y
    top_row = compute_reference_row(TRACKING_REFERENCE_TOP_ROW, frame_height)
    bottom_row = compute_reference_row(TRACKING_REFERENCE_BOTTOM_ROW, frame_height)
    return top_row, bottom_row


def draw_reference_rows(overlay: np.ndarray, top_row: int, bottom_row: int) -> None:
    last_column = overlay.shape[1] - 1
    for row in (top_row, bottom_row):
        cv2.line(
            img=overlay,
            pt1=(0, row),
            pt2=(last_column, row),
            color=DRAW_REFERENCE_ROW_COLOR_BGR,
            thickness=DRAW_REFERENCE_ROW_THICKNESS,
            lineType=DRAW_LINE_TYPE,
        )


def draw_tracked_line(overlay: np.ndarray, tracked_line: TrackedLine) -> None:
    cv2.line(
        img=overlay,
        pt1=(round(tracked_line.bottom_x), tracked_line.bottom_y),
        pt2=(round(tracked_line.top_x), tracked_line.top_y),
        color=resolve_line_color(tracked_line.status),
        thickness=DRAW_LINE_THICKNESS,
        lineType=DRAW_LINE_TYPE,
    )


def draw_status_text(overlay: np.ndarray, label: str) -> None:
    cv2.putText(
        img=overlay,
        text=label,
        org=DRAW_TEXT_ORIGIN,
        fontFace=DRAW_TEXT_FONT,
        fontScale=DRAW_TEXT_SCALE,
        color=DRAW_TEXT_COLOR_BGR,
        thickness=DRAW_TEXT_THICKNESS,
        lineType=DRAW_LINE_TYPE,
    )


def draw_tracking_overlay(frame: np.ndarray, tracked_line: TrackedLine | None) -> np.ndarray:
    overlay = frame.copy()
    top_row, bottom_row = resolve_reference_rows(overlay.shape[0], tracked_line)
    draw_reference_rows(overlay, top_row, bottom_row)
    if tracked_line is not None:
        draw_tracked_line(overlay, tracked_line)
    draw_status_text(overlay, resolve_status_text(tracked_line))
    return overlay
