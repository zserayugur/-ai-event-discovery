from datetime import datetime, timedelta, timezone

import pytest

from app.services.group_availability import (
    TURKEY_TZ,
    normalize_datetime,
    merge_intervals,
    find_common_availability,
)


def dt(hour, minute=0, day=25):
    return datetime(2027, 1, day, hour, minute)


def interval(start, end):
    return (
        dt(start).replace(tzinfo=TURKEY_TZ),
        dt(end).replace(tzinfo=TURKEY_TZ),
    )


def test_two_participants():
    result = find_common_availability([
        [(dt(18), dt(22))],
        [(dt(19), dt(23))],
    ])

    assert result == [interval(19, 22)]


def test_three_participants():
    result = find_common_availability([
        [(dt(18), dt(22))],
        [(dt(17), dt(21))],
        [(dt(19), dt(23))],
    ])

    assert result == [interval(19, 21)]


def test_multiple_intervals():
    result = find_common_availability([
        [(dt(10), dt(14)), (dt(17), dt(22))],
        [(dt(11), dt(15)), (dt(18), dt(21))],
        [(dt(12), dt(14)), (dt(19), dt(22))],
    ])

    assert result == [
        interval(12, 14),
        interval(19, 21),
    ]


def test_overlapping_intervals_merged():
    result = merge_intervals([
        (dt(10), dt(14)),
        (dt(12), dt(16)),
    ])

    assert result == [interval(10, 16)]


def test_adjacent_intervals_merged():
    result = merge_intervals([
        (dt(10), dt(12)),
        (dt(12), dt(15)),
    ])

    assert result == [interval(10, 15)]


def test_unsorted_intervals():
    result = merge_intervals([
        (dt(18), dt(20)),
        (dt(10), dt(12)),
        (dt(14), dt(16)),
    ])

    assert result == [
        interval(10, 12),
        interval(14, 16),
        interval(18, 20),
    ]


def test_duplicate_intervals():
    result = merge_intervals([
        (dt(10), dt(14)),
        (dt(10), dt(14)),
    ])

    assert result == [interval(10, 14)]


def test_nested_intervals():
    result = merge_intervals([
        (dt(10), dt(18)),
        (dt(12), dt(14)),
    ])

    assert result == [interval(10, 18)]


def test_no_common_availability():
    result = find_common_availability([
        [(dt(10), dt(12))],
        [(dt(14), dt(16))],
    ])

    assert result == []


def test_touching_boundaries_not_overlap():
    result = find_common_availability([
        [(dt(10), dt(12))],
        [(dt(12), dt(14))],
    ])

    assert result == []


def test_identical_intervals():
    result = find_common_availability([
        [(dt(18), dt(22))],
        [(dt(18), dt(22))],
    ])

    assert result == [interval(18, 22)]


def test_empty_participant_availability():
    result = find_common_availability([
        [(dt(18), dt(22))],
        [],
    ])

    assert result == []


def test_all_participants_empty():
    assert find_common_availability([[], []]) == []


def test_different_days():
    result = find_common_availability([
        [(dt(18, day=25), dt(22, day=25))],
        [(dt(18, day=26), dt(22, day=26))],
    ])

    assert result == []


def test_cross_midnight():
    result = find_common_availability([
        [(dt(22), dt(2, day=26))],
        [(dt(23), dt(1, day=26))],
    ])

    assert result == [(
        dt(23).replace(tzinfo=TURKEY_TZ),
        dt(1, day=26).replace(tzinfo=TURKEY_TZ),
    )]


def test_naive_datetime_uses_turkey_time():
    assert normalize_datetime(dt(18)) == (
        dt(18).replace(tzinfo=TURKEY_TZ)
    )


def test_utc_conversion():
    value = dt(15).replace(tzinfo=timezone.utc)

    assert normalize_datetime(value) == (
        dt(18).replace(tzinfo=TURKEY_TZ)
    )


def test_mixed_timezones():
    utc = timezone.utc
    other = timezone(timedelta(hours=-5))

    result = find_common_availability([
        [(dt(18), dt(22))],
        [
            (
                dt(16).replace(tzinfo=utc),
                dt(18).replace(tzinfo=utc),
            )
        ],
        [
            (
                dt(11).replace(tzinfo=other),
                dt(14).replace(tzinfo=other),
            )
        ],
    ])

    assert result == [interval(19, 21)]


def test_minute_precision():
    result = find_common_availability([
        [(dt(18, 15), dt(21, 45))],
        [(dt(19, 30), dt(22, 15))],
    ])

    assert result == [(
        dt(19, 30).replace(tzinfo=TURKEY_TZ),
        dt(21, 45).replace(tzinfo=TURKEY_TZ),
    )]


@pytest.mark.parametrize("participants", [
    [],
    [[(dt(18), dt(22))]],
])
def test_minimum_participants(participants):
    with pytest.raises(ValueError, match="two participants"):
        find_common_availability(participants)


@pytest.mark.parametrize("start,end", [
    (dt(18), dt(18)),
    (dt(22), dt(18)),
])
def test_invalid_intervals(start, end):
    with pytest.raises(ValueError, match="after start"):
        merge_intervals([(start, end)])


def test_invalid_later_participant_not_ignored():
    with pytest.raises(ValueError):
        find_common_availability([
            [(dt(10), dt(12))],
            [(dt(14), dt(16))],
            [(dt(22), dt(18))],
        ])


def test_participant_order_independence():
    participants = [
        [(dt(18), dt(22))],
        [(dt(17), dt(21))],
        [(dt(19), dt(23))],
    ]

    assert find_common_availability(participants) == (
        find_common_availability(list(reversed(participants)))
    )


def test_large_group():
    participants = [
        [(dt(18), dt(22))]
        for _ in range(50)
    ]

    participants.append([(dt(19), dt(21))])

    assert find_common_availability(participants) == [
        interval(19, 21)
    ]
