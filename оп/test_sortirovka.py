import pytest
from sortirovka import piramid_sort


def test_sort_normal():
    result, steps = piramid_sort([4, 1, 3])
    assert result == [1, 3, 4]


def test_sort_negative():
    result, steps = piramid_sort([3, -2, 0, -1])
    assert result == [-2, -1, 0, 3]


def test_sort_duplicates():
    result, steps = piramid_sort([3, 1, 3, 1])
    assert result == [1, 1, 3, 3]


def test_sort_ascending():
    result, steps = piramid_sort([1, 2, 3])
    assert result == [1, 2, 3]


def test_sort_descending():
    result, steps = piramid_sort([3, 2, 1])
    assert result == [1, 2, 3]


def test_sort_single():
    result, steps = piramid_sort([7])
    assert result == [7]


def test_sort_empty():
    result, steps = piramid_sort([])
    assert result == []


def test_sort_steps():
    result, steps = piramid_sort([4, 1, 3])

    assert steps == [
        [4, 1, 3],
        [4, 1, 3],
        [3, 1, 4],
        [1, 3, 4]
    ]


def test_sort_source_unchanged():
    source = [4, 1, 3]
    result, steps = piramid_sort(source)

    assert source == [4, 1, 3]