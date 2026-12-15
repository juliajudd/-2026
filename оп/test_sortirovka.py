import pytest
from sortirovka import piramid_sort


def test_sort_ob():
    rez, shagi = piramid_sort([4, 1, 3])
    assert rez == [1, 3, 4]


def test_sort_otr():
    rez, shagi = piramid_sort([3, -2, 0, -1])
    assert rez == [-2, -1, 0, 3]


def test_sort_povt():
    rez, shagi = piramid_sort([3, 1, 3, 1])
    assert rez == [1, 1, 3, 3]


def test_sort_vozr():
    rez, shagi = piramid_sort([1, 2, 3])
    assert rez == [1, 2, 3]


def test_sort_ubyv():
    rez, shagi = piramid_sort([3, 2, 1])
    assert rez == [1, 2, 3]


def test_sort_odin():
    rez, shagi = piramid_sort([7])
    assert rez == [7]


def test_sort_pust():
    rez, shagi = piramid_sort([])
    assert rez == []


def test_shagi():
    rez, shagi = piramid_sort([4, 1, 3])

    assert shagi == [
        [4, 1, 3],
        [4, 1, 3],
        [3, 1, 4],
        [1, 3, 4]
    ]


def test_ish_mas():
    ish_mas = [4, 1, 3]
    rez, shagi = piramid_sort(ish_mas)

    assert ish_mas == [4, 1, 3]