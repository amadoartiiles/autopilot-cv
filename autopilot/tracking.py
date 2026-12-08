import math
from collections import deque
from dataclasses import dataclass
from enum import Enum, auto

from autopilot.config import (
    TRACKING_ASSOCIATION_MAX_BOTTOM_X_RATIO,
    TRACKING_ASSOCIATION_MAX_TOP_X_RATIO,
    TRACKING_ASSOCIATION_MIN_LENGTH_RATIO,
    TRACKING_DOUBLE_EDGE_MAX_ANGLE_DIFF_DEGREES,
    TRACKING_DOUBLE_EDGE_MAX_BOTTOM_X_RATIO,
    TRACKING_DOUBLE_EDGE_MAX_TOP_X_RATIO,
    TRACKING_DOUBLE_EDGE_MIN_LENGTH_RATIO,
    TRACKING_GROUP_MAX_ANGLE_DIFF_DEGREES,
    TRACKING_GROUP_MAX_BOTTOM_X_RATIO,
    TRACKING_GROUP_MAX_TOP_X_RATIO,
    TRACKING_MAX_ESTIMATED_FRAMES,
    TRACKING_REFERENCE_BOTTOM_ROW,
    TRACKING_REFERENCE_TOP_ROW,
    TRACKING_SMOOTHING_WINDOW_SIZE,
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


@dataclass(frozen=True)
class AssociationTolerance:
    max_bottom_x_diff: float
    max_top_x_diff: float
    min_length_ratio: float


@dataclass(frozen=True)
class DoubleEdgeTolerance:
    min_bottom_x_diff: float
    max_bottom_x_diff: float
    max_top_x_diff: float
    max_angle_diff: float
    min_length_ratio: float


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


def is_parallel_double_edge(
    left_candidate: LineCandidate,
    right_candidate: LineCandidate,
    tolerance: DoubleEdgeTolerance,
) -> bool:
    bottom_x_separation = right_candidate.bottom_x - left_candidate.bottom_x
    return (
        tolerance.min_bottom_x_diff <= bottom_x_separation <= tolerance.max_bottom_x_diff
        and abs(right_candidate.top_x - left_candidate.top_x) <= tolerance.max_top_x_diff
        and abs(right_candidate.angle_degrees - left_candidate.angle_degrees)
        <= tolerance.max_angle_diff
    )


def has_parallel_right_edge(
    candidate: LineCandidate,
    candidates: list[LineCandidate],
    tolerance: DoubleEdgeTolerance,
) -> bool:
    min_partner_length = candidate.total_length * tolerance.min_length_ratio
    return any(
        is_parallel_double_edge(candidate, other, tolerance)
        and other.total_length >= min_partner_length
        for other in candidates
    )


def select_left_edge_candidate(
    candidate: LineCandidate,
    candidates: list[LineCandidate],
    tolerance: DoubleEdgeTolerance,
) -> LineCandidate:
    if has_parallel_right_edge(candidate, candidates, tolerance):
        return candidate
    min_partner_length = candidate.total_length * tolerance.min_length_ratio
    left_edges = [
        other
        for other in candidates
        if is_parallel_double_edge(other, candidate, tolerance)
        and other.total_length >= min_partner_length
    ]
    if not left_edges:
        return candidate
    return max(left_edges, key=get_candidate_total_length)


def select_initial_candidate(
    candidates: list[LineCandidate], double_edge_tolerance: DoubleEdgeTolerance
) -> LineCandidate:
    strongest_candidate = max(candidates, key=get_candidate_total_length)
    return select_left_edge_candidate(strongest_candidate, candidates, double_edge_tolerance)


def is_within_association_window(
    candidate: LineCandidate,
    previous_line: LineCandidate,
    tolerance: AssociationTolerance,
) -> bool:
    return (
        abs(candidate.bottom_x - previous_line.bottom_x) <= tolerance.max_bottom_x_diff
        and abs(candidate.top_x - previous_line.top_x) <= tolerance.max_top_x_diff
    )


def filter_substantial_candidates(
    candidates: list[LineCandidate], min_length_ratio: float
) -> list[LineCandidate]:
    longest_length = max(candidates, key=get_candidate_total_length).total_length
    min_required_length = longest_length * min_length_ratio
    return [candidate for candidate in candidates if candidate.total_length >= min_required_length]


def select_closest_candidate(
    candidates: list[LineCandidate], reference: LineCandidate
) -> LineCandidate:
    closest_candidate = candidates[0]
    closest_distance = compute_candidate_distance(closest_candidate, reference)
    for candidate in candidates[1:]:
        distance = compute_candidate_distance(candidate, reference)
        if distance < closest_distance:
            closest_distance = distance
            closest_candidate = candidate
    return closest_candidate


def select_associated_candidate(
    candidates: list[LineCandidate],
    previous_line: LineCandidate,
    association_tolerance: AssociationTolerance,
    double_edge_tolerance: DoubleEdgeTolerance,
) -> LineCandidate | None:
    matching_candidates = [
        candidate
        for candidate in candidates
        if is_within_association_window(candidate, previous_line, association_tolerance)
    ]
    if not matching_candidates:
        return None
    substantial_candidates = filter_substantial_candidates(
        matching_candidates, association_tolerance.min_length_ratio
    )
    closest_candidate = select_closest_candidate(substantial_candidates, previous_line)
    return select_left_edge_candidate(closest_candidate, candidates, double_edge_tolerance)


def compute_smoothed_coordinates(line_history: deque[LineCandidate]) -> tuple[float, float]:
    total_weight = 0
    weighted_bottom_x = 0.0
    weighted_top_x = 0.0
    for weight, candidate in enumerate(line_history, start=1):
        weighted_bottom_x += weight * candidate.bottom_x
        weighted_top_x += weight * candidate.top_x
        total_weight += weight
    return weighted_bottom_x / total_weight, weighted_top_x / total_weight


class RightLineTracker:
    def __init__(self, frame_width: int, frame_height: int) -> None:
        self.frame_width = frame_width
        self.top_row = compute_reference_row(TRACKING_REFERENCE_TOP_ROW, frame_height)
        self.bottom_row = compute_reference_row(TRACKING_REFERENCE_BOTTOM_ROW, frame_height)
        self.reference_height = self.bottom_row - self.top_row
        self.max_bottom_x_diff = TRACKING_GROUP_MAX_BOTTOM_X_RATIO * frame_width
        self.max_top_x_diff = TRACKING_GROUP_MAX_TOP_X_RATIO * frame_width
        self.max_angle_diff = TRACKING_GROUP_MAX_ANGLE_DIFF_DEGREES
        self.association_tolerance = AssociationTolerance(
            max_bottom_x_diff=TRACKING_ASSOCIATION_MAX_BOTTOM_X_RATIO * frame_width,
            max_top_x_diff=TRACKING_ASSOCIATION_MAX_TOP_X_RATIO * frame_width,
            min_length_ratio=TRACKING_ASSOCIATION_MIN_LENGTH_RATIO,
        )
        self.double_edge_tolerance = DoubleEdgeTolerance(
            min_bottom_x_diff=self.max_bottom_x_diff,
            max_bottom_x_diff=TRACKING_DOUBLE_EDGE_MAX_BOTTOM_X_RATIO * frame_width,
            max_top_x_diff=TRACKING_DOUBLE_EDGE_MAX_TOP_X_RATIO * frame_width,
            max_angle_diff=TRACKING_DOUBLE_EDGE_MAX_ANGLE_DIFF_DEGREES,
            min_length_ratio=TRACKING_DOUBLE_EDGE_MIN_LENGTH_RATIO,
        )
        self.line_history: deque[LineCandidate] = deque(maxlen=TRACKING_SMOOTHING_WINDOW_SIZE)
        self.max_estimated_frames = TRACKING_MAX_ESTIMATED_FRAMES
        self.missed_frames = 0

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

    def select_candidate(self, grouped_candidates: list[LineCandidate]) -> LineCandidate | None:
        if not self.line_history:
            return select_initial_candidate(grouped_candidates, self.double_edge_tolerance)
        return select_associated_candidate(
            grouped_candidates,
            self.line_history[-1],
            self.association_tolerance,
            self.double_edge_tolerance,
        )

    def build_tracked_line(self, status: TrackingStatus) -> TrackedLine:
        smoothed_bottom_x, smoothed_top_x = compute_smoothed_coordinates(self.line_history)
        return TrackedLine(
            bottom_x=smoothed_bottom_x,
            bottom_y=self.bottom_row,
            top_x=smoothed_top_x,
            top_y=self.top_row,
            status=status,
        )

    def handle_missed_frame(self) -> TrackedLine | None:
        if not self.line_history:
            self.missed_frames = 0
            return None
        self.missed_frames += 1
        if self.missed_frames <= self.max_estimated_frames:
            return self.build_tracked_line(TrackingStatus.ESTIMATED)
        self.line_history.clear()
        self.missed_frames = 0
        return None

    def update(self, candidates: list[Segment]) -> TrackedLine | None:
        grouped_candidates = self.build_line_candidates(candidates)
        selected_candidate = (
            self.select_candidate(grouped_candidates) if grouped_candidates else None
        )
        if selected_candidate is None:
            return self.handle_missed_frame()
        self.missed_frames = 0
        self.line_history.append(selected_candidate)
        return self.build_tracked_line(TrackingStatus.DETECTED)
