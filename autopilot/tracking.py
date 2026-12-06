import math
from dataclasses import dataclass
from enum import Enum, auto

from autopilot.config import (
    TRACKING_GROUP_MAX_ANGLE_DIFF_DEGREES,
    TRACKING_GROUP_MAX_BOTTOM_X_RATIO,
    TRACKING_GROUP_MAX_TOP_X_RATIO,
    TRACKING_REFERENCE_BOTTOM_ROW,
    TRACKING_REFERENCE_TOP_ROW,
)
from autopilot.detection import Segment


class TrackingStatus(Enum):
    DETECTED = auto()
    ESTIMATED = auto()


@dataclass(frozen=True)
class TrackedLine:
    bottom_x: float
    bottom_y: int
    top_x: float
    top_y: int
    status: TrackingStatus


@dataclass(frozen=True)
class LineCandidate:
    bottom_x: float
    top_x: float
    angle_degrees: float
    total_length: float


def compute_reference_row(row_proportion: float, frame_height: int) -> int:
    return round(row_proportion * (frame_height - 1))


def compute_segment_length(segment: Segment) -> float:
    x1, y1, x2, y2 = segment
    return math.hypot(x2 - x1, y2 - y1)


def is_horizontal(segment: Segment) -> bool:
    _, y1, _, y2 = segment
    return y1 == y2


def compute_x_at_row(segment: Segment, row: int) -> float:
    x1, y1, x2, y2 = segment
    return x1 + (row - y1) * (x2 - x1) / (y2 - y1)


def compute_line_angle_degrees(bottom_x: float, top_x: float, reference_height: int) -> float:
    return math.degrees(math.atan2(reference_height, bottom_x - top_x))


def project_segment(segment: Segment, bottom_row: int, top_row: int) -> LineCandidate:
    bottom_x = compute_x_at_row(segment, bottom_row)
    top_x = compute_x_at_row(segment, top_row)
    reference_height = bottom_row - top_row
    return LineCandidate(
        bottom_x=bottom_x,
        top_x=top_x,
        angle_degrees=compute_line_angle_degrees(bottom_x, top_x, reference_height),
        total_length=compute_segment_length(segment),
    )


def get_candidate_total_length(candidate: LineCandidate) -> float:
    return candidate.total_length


def is_same_line_group(
    candidate: LineCandidate,
    group: LineCandidate,
    max_bottom_x_diff: float,
    max_top_x_diff: float,
    max_angle_diff: float,
) -> bool:
    return (
        abs(candidate.bottom_x - group.bottom_x) <= max_bottom_x_diff
        and abs(candidate.top_x - group.top_x) <= max_top_x_diff
        and abs(candidate.angle_degrees - group.angle_degrees) <= max_angle_diff
    )


def compute_candidate_distance(first: LineCandidate, second: LineCandidate) -> float:
    return abs(first.bottom_x - second.bottom_x) + abs(first.top_x - second.top_x)


def merge_line_candidates(
    first: LineCandidate, second: LineCandidate, reference_height: int
) -> LineCandidate:
    combined_length = first.total_length + second.total_length
    merged_bottom_x = (
        first.bottom_x * first.total_length + second.bottom_x * second.total_length
    ) / combined_length
    merged_top_x = (
        first.top_x * first.total_length + second.top_x * second.total_length
    ) / combined_length
    return LineCandidate(
        bottom_x=merged_bottom_x,
        top_x=merged_top_x,
        angle_degrees=compute_line_angle_degrees(merged_bottom_x, merged_top_x, reference_height),
        total_length=combined_length,
    )


def find_closest_group_index(
    candidate: LineCandidate,
    groups: list[LineCandidate],
    max_bottom_x_diff: float,
    max_top_x_diff: float,
    max_angle_diff: float,
) -> int | None:
    closest_index: int | None = None
    closest_distance = math.inf
    for index, group in enumerate(groups):
        if not is_same_line_group(
            candidate, group, max_bottom_x_diff, max_top_x_diff, max_angle_diff
        ):
            continue
        distance = compute_candidate_distance(candidate, group)
        if distance < closest_distance:
            closest_distance = distance
            closest_index = index
    return closest_index


def group_line_candidates(
    projected_segments: list[LineCandidate],
    reference_height: int,
    max_bottom_x_diff: float,
    max_top_x_diff: float,
    max_angle_diff: float,
) -> list[LineCandidate]:
    ordered_segments = sorted(projected_segments, key=get_candidate_total_length, reverse=True)
    groups: list[LineCandidate] = []
    for candidate in ordered_segments:
        group_index = find_closest_group_index(
            candidate, groups, max_bottom_x_diff, max_top_x_diff, max_angle_diff
        )
        if group_index is None:
            groups.append(candidate)
        else:
            groups[group_index] = merge_line_candidates(
                groups[group_index], candidate, reference_height
            )
    return groups


class RightLineTracker:
    def __init__(self, frame_width: int, frame_height: int) -> None:
        self.frame_width = frame_width
        self.top_row = compute_reference_row(TRACKING_REFERENCE_TOP_ROW, frame_height)
        self.bottom_row = compute_reference_row(TRACKING_REFERENCE_BOTTOM_ROW, frame_height)
        self.reference_height = self.bottom_row - self.top_row
        self.max_bottom_x_diff = TRACKING_GROUP_MAX_BOTTOM_X_RATIO * frame_width
        self.max_top_x_diff = TRACKING_GROUP_MAX_TOP_X_RATIO * frame_width
        self.max_angle_diff = TRACKING_GROUP_MAX_ANGLE_DIFF_DEGREES

    def build_line_candidates(self, candidates: list[Segment]) -> list[LineCandidate]:
        projected_segments = [
            project_segment(segment, self.bottom_row, self.top_row)
            for segment in candidates
            if not is_horizontal(segment)
        ]
        return group_line_candidates(
            projected_segments,
            self.reference_height,
            self.max_bottom_x_diff,
            self.max_top_x_diff,
            self.max_angle_diff,
        )

    def update(self, candidates: list[Segment]) -> TrackedLine | None:
        grouped_candidates = self.build_line_candidates(candidates)
        if not grouped_candidates:
            return None
        strongest_candidate = max(grouped_candidates, key=get_candidate_total_length)
        return TrackedLine(
            bottom_x=strongest_candidate.bottom_x,
            bottom_y=self.bottom_row,
            top_x=strongest_candidate.top_x,
            top_y=self.top_row,
            status=TrackingStatus.DETECTED,
        )
