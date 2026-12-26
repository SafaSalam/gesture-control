from gesture_control.gestures import Gesture
from gesture_control.hold import Hold, HoldDetector

HOLDS = {Gesture.PALM: Hold(0.5), Gesture.THUMB_UP: Hold(0.5, repeat=0.25)}


def run(script, holds=HOLDS, fps=30):
    """script is [(gesture, seconds)]. Returns [(time, gesture)] of everything that fired."""
    detector, now, fired = HoldDetector(), 0.0, []
    for gesture, seconds in script:
        for _ in range(round(seconds * fps)):
            result = detector.update(gesture, now, holds)
            if result:
                fired.append((round(now, 2), result))
            now += 1 / fps
    return fired


def test_short_gesture_does_nothing():
    assert run([(Gesture.PALM, 0.4), (Gesture.NONE, 1)]) == []


def test_hold_fires_exactly_once():
    fired = run([(Gesture.PALM, 5)])
    assert [g for _, g in fired] == [Gesture.PALM]
    assert 0.5 <= fired[0][0] <= 0.55


def test_repeat_while_held():
    assert len(run([(Gesture.THUMB_UP, 1.6)])) in (4, 5)


def test_flicker_does_not_restart_or_refire():
    script = [(Gesture.PALM, 0.3), (Gesture.FIST, 0.07), (Gesture.PALM, 2)]
    fired = run(script)
    assert len(fired) == 1
    assert fired[0][0] <= 0.55


def test_release_arms_it_again():
    assert len(run([(Gesture.PALM, 1), (Gesture.NONE, 0.3), (Gesture.PALM, 1)])) == 2


def test_does_not_fire_once_the_hand_has_gone():
    # Seen until just before the hold is complete, then lost.
    assert run([(Gesture.PALM, 0.47), (Gesture.NONE, 1)]) == []


def test_progress_grows_then_resets_after_firing():
    detector = HoldDetector()
    detector.update(Gesture.PALM, 0.0, HOLDS)
    detector.update(Gesture.PALM, 0.25, HOLDS)
    assert detector.progress(0.25, HOLDS) == 0.5
    detector.update(Gesture.PALM, 0.6, HOLDS)
    assert detector.progress(0.6, HOLDS) == 0
