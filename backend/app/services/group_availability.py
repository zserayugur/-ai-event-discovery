"""Common availability calculation for event discovery."""

from datetime import datetime, timedelta, timezone


TURKEY_TZ = timezone(timedelta(hours=3))

TimeInterval = tuple[datetime, datetime]


def normalize_datetime(value: datetime) -> datetime:
    """Normalize a datetime to Turkey time."""
    if value.tzinfo is None:
        value = value.replace(tzinfo=TURKEY_TZ)

    return value.astimezone(TURKEY_TZ)


def merge_intervals(
    intervals: list[TimeInterval],
) -> list[TimeInterval]:
    """Validate, sort and merge overlapping or adjacent intervals."""
    normalized = []

    for start, end in intervals:
        start = normalize_datetime(start)
        end = normalize_datetime(end)

        if end <= start:
            raise ValueError(
                "Availability end must be after start."
            )

        normalized.append((start, end))

    normalized.sort(key=lambda interval: interval[0])

    merged = []

    for start, end in normalized:
        if not merged or start > merged[-1][1]:
            merged.append((start, end))
        else:
            previous_start, previous_end = merged[-1]

            merged[-1] = (
                previous_start,
                max(previous_end, end),
            )

    return merged


def intersect_intervals(
    first: list[TimeInterval],
    second: list[TimeInterval],
) -> list[TimeInterval]:
    """Intersect two sorted, merged interval lists."""
    result = []

    i = 0
    j = 0

    while i < len(first) and j < len(second):
        first_start, first_end = first[i]
        second_start, second_end = second[j]

        start = max(first_start, second_start)
        end = min(first_end, second_end)

        if start < end:
            result.append((start, end))

        if first_end < second_end:
            i += 1
        elif second_end < first_end:
            j += 1
        else:
            i += 1
            j += 1

    return result


def find_common_availability(
    participants: list[list[TimeInterval]],
) -> list[TimeInterval]:
    """Return intervals during which every participant is available."""
    if len(participants) < 2:
        raise ValueError(
            "At least two participants are required."
        )

    normalized = [
        merge_intervals(intervals)
        for intervals in participants
    ]

    common = normalized[0]

    for intervals in normalized[1:]:
        common = intersect_intervals(common, intervals)

        if not common:
            break

    return common
