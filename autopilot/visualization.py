import cv2
import numpy as np

from autopilot.config import (
    DRAW_BANNER_BACKGROUND_BGR,
    DRAW_BANNER_BORDER_THICKNESS,
    DRAW_BANNER_ORIGIN,
    DRAW_BANNER_PADDING_PX,
    DRAW_DETECTED_COLOR_BGR,
    DRAW_ESTIMATED_COLOR_BGR,
    DRAW_LINE_THICKNESS,
    DRAW_LINE_TYPE,
    DRAW_LOST_COLOR_BGR,
    DRAW_POINT_RADIUS,
    DRAW_REFERENCE_ROW_COLOR_BGR,
    DRAW_REFERENCE_ROW_THICKNESS,
    DRAW_STATUS_DETECTED_TEXT,
    DRAW_STATUS_ESTIMATED_TEXT,
    DRAW_STATUS_LOST_TEXT,
    DRAW_TEXT_FONT,
    DRAW_TEXT_SCALE,
    DRAW_TEXT_THICKNESS,
    TRACKING_REFERENCE_BOTTOM_ROW,
    TRACKING_REFERENCE_TOP_ROW,
)
from autopilot.tracking import TrackedLine, TrackingStatus, compute_reference_row

ColorBgr = tuple[int, int, int]


def resolve_status_style(tracked_line: TrackedLine | None) -> tuple[str, ColorBgr]:
    if tracked_line is None:
        return DRAW_STATUS_LOST_TEXT, DRAW_LOST_COLOR_BGR
    if tracked_line.status is TrackingStatus.ESTIMATED:
        return DRAW_STATUS_ESTIMATED_TEXT, DRAW_ESTIMATED_COLOR_BGR
    return DRAW_STATUS_DETECTED_TEXT, DRAW_DETECTED_COLOR_BGR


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


def draw_tracked_line(overlay: np.ndarray, tracked_line: TrackedLine, color_bgr: ColorBgr) -> None:
    bottom_point = (round(tracked_line.bottom_x), tracked_line.bottom_y)
    top_point = (round(tracked_line.top_x), tracked_line.top_y)
    cv2.line(
        img=overlay,
        pt1=bottom_point,
        pt2=top_point,
        color=color_bgr,
        thickness=DRAW_LINE_THICKNESS,
        lineType=DRAW_LINE_TYPE,
    )
    for point in (bottom_point, top_point):
        cv2.circle(
            img=overlay,
            center=point,
            radius=DRAW_POINT_RADIUS,
            color=color_bgr,
            thickness=cv2.FILLED,
            lineType=DRAW_LINE_TYPE,
        )


Point = tuple[int, int]


def compute_banner_layout(label: str) -> tuple[Point, Point, Point]:
    box_left, box_top = DRAW_BANNER_ORIGIN
    (text_width, text_height), baseline = cv2.getTextSize(
        text=label,
        fontFace=DRAW_TEXT_FONT,
        fontScale=DRAW_TEXT_SCALE,
        thickness=DRAW_TEXT_THICKNESS,
    )
    box_right = box_left + DRAW_BANNER_PADDING_PX + text_width + DRAW_BANNER_PADDING_PX
    box_bottom = box_top + DRAW_BANNER_PADDING_PX + text_height + baseline + DRAW_BANNER_PADDING_PX
    text_origin = (
        box_left + DRAW_BANNER_PADDING_PX,
        box_top + DRAW_BANNER_PADDING_PX + text_height,
    )
    return (box_left, box_top), (box_right, box_bottom), text_origin


def draw_status_banner(overlay: np.ndarray, label: str, color_bgr: ColorBgr) -> None:
    box_top_left, box_bottom_right, text_origin = compute_banner_layout(label)
    cv2.rectangle(
        img=overlay,
        pt1=box_top_left,
        pt2=box_bottom_right,
        color=DRAW_BANNER_BACKGROUND_BGR,
        thickness=cv2.FILLED,
    )
    cv2.rectangle(
        img=overlay,
        pt1=box_top_left,
        pt2=box_bottom_right,
        color=color_bgr,
        thickness=DRAW_BANNER_BORDER_THICKNESS,
        lineType=DRAW_LINE_TYPE,
    )
    cv2.putText(
        img=overlay,
        text=label,
        org=text_origin,
        fontFace=DRAW_TEXT_FONT,
        fontScale=DRAW_TEXT_SCALE,
        color=color_bgr,
        thickness=DRAW_TEXT_THICKNESS,
        lineType=DRAW_LINE_TYPE,
    )


def draw_tracking_overlay(frame: np.ndarray, tracked_line: TrackedLine | None) -> np.ndarray:
    overlay = frame.copy()
    top_row, bottom_row = resolve_reference_rows(overlay.shape[0], tracked_line)
    label, color_bgr = resolve_status_style(tracked_line)
    draw_reference_rows(overlay, top_row, bottom_row)
    if tracked_line is not None:
        draw_tracked_line(overlay, tracked_line, color_bgr)
    draw_status_banner(overlay, label, color_bgr)
    return overlay
