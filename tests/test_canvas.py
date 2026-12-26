import pytest

from gesture_control.canvas import COLOURS, Canvas
from gesture_control.smoothing import OneEuro


def line(canvas, *points):
    for point in points:
        canvas.draw_to(point)
    canvas.lift()


def test_lifting_starts_a_new_stroke():
    canvas = Canvas()
    line(canvas, (0.1, 0.1), (0.2, 0.2))
    line(canvas, (0.5, 0.5))
    assert [len(s.points) for s in canvas.strokes] == [2, 1]


def test_colour_change_keeps_old_strokes():
    canvas = Canvas()
    line(canvas, (0.1, 0.1))
    canvas.next_colour()
    line(canvas, (0.2, 0.2))
    assert [s.colour for s in canvas.strokes] == list(COLOURS[:2])


def test_colours_wrap_round():
    canvas = Canvas()
    for _ in COLOURS:
        canvas.next_colour()
    assert canvas.colour == COLOURS[0]


def test_undo_and_clear():
    canvas = Canvas()
    canvas.undo()  # nothing to undo is fine
    line(canvas, (0.1, 0.1))
    line(canvas, (0.2, 0.2))
    canvas.undo()
    assert len(canvas.strokes) == 1
    canvas.clear()
    assert canvas.strokes == []


def test_erasing_the_middle_splits_even_a_sparse_stroke():
    canvas = Canvas()
    line(canvas, (0.1, 0.5), (0.9, 0.5))
    canvas.erase_at((0.5, 0.5), 0.1)
    assert len(canvas.strokes) == 2
    left, right = canvas.strokes
    assert max(x for x, _ in left.points) == pytest.approx(0.4, abs=0.05)
    assert min(x for x, _ in right.points) == pytest.approx(0.6, abs=0.05)


def test_erasing_elsewhere_changes_nothing():
    canvas = Canvas()
    line(canvas, (0.1, 0.1), (0.2, 0.1))
    before = canvas.strokes[0]
    canvas.erase_at((0.8, 0.8))
    assert canvas.strokes == [before]


def test_eraser_is_round_on_a_wide_screen():
    canvas = Canvas(aspect=2)
    line(canvas, (0.5, 0.65))  # 0.15 of the height is 0.075 of the width
    canvas.erase_at((0.5, 0.5), 0.1)
    assert canvas.strokes == []


def test_filter_steadies_jitter_and_follows_movement():
    smooth = OneEuro()
    still = [smooth(0.5 + (0.01 if i % 2 else -0.01), i / 30) for i in range(60)]
    assert max(still[30:]) - min(still[30:]) < 0.01
    for i in range(60, 90):
        moved = smooth(0.9, i / 30)
    assert moved == pytest.approx(0.9, abs=0.01)
