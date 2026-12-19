"""Replay synthetic hand landmarks without camera, model or mouse access."""
import unittest
from gestures import Gestures, classify
from pointer import Controller


def landmarks(kind="open", bend=False, x=.5, y=.5, flip=False):
    """Palm facing camera, tip tilted toward the viewer as the index folds."""
    pts = [(0., 0., 0.)] * 21
    pts[0] = (0, 1, 0)
    pts[1:5] = [(-.26, .75, 0), (-.45, .60, 0), (-.65, .4, 0),
                (-.8, .27, 0) if kind in ("open", "three") else (.04, .20, -.18)]
    for i, (xx, yy, length) in zip((5, 9, 13, 17), ((-.32, .05, .91), (0, 0, 1.1),
                                                      (.28, .08, .91), (.53, .20, .68))):
        pts[i] = xx, yy, 0
        extended = kind in ("open", "four", "grip", "near") or (i==5 and kind not in ("fist", "thumb")) or (
            i==9 and kind in ("victory", "three"))
        if i == 5 and bend:
            pts[6:9] = [(xx, yy-.36, -.16), (xx, yy-.38, -.42), (xx, yy-.29, -.65)]
        elif extended:
            for j, fraction in enumerate((.43, .73, 1.), start=1):
                pts[i+j] = xx, yy-length*fraction, -.05*fraction
        else:
            pts[i+1:i+4] = [(xx, yy-.17, -.2), (xx, yy+.08, -.3), (xx, yy+.23, -.20)]
    if kind in ("grip", "near"):
        pts[6:9] = [(-.42, -.31, -.10), (-.51, -.34, -.27), (-.57, -.21, -.40)]
        pts[4] = (-.58, -.18 if kind=="grip" else .10, -.34)
    elif kind == "thumb":
        pts[3:5] = [(-.68, -.08, -.07), (-.78, -.44, -.09)]
    return [(x+dx*(-.15 if flip else .15), y+dy*.2, z*.15) for dx, dy, z in pts]


def hand(*args, **kwargs):
    return classify(landmarks(*args, **kwargs))


class Replay(unittest.TestCase):
    def setUp(self):
        self.g = Gestures()
        self.t = 10.
        self.results = []

    def frames(self, p, count=1, fps=30):
        for _ in range(count):
            self.results.append(self.g.step(p, self.t))
            self.t += 1/fps
        return self.results[-1]

    @property
    def clicks(self):
        return sum(a.click for a in self.results)

    def test_both_hands(self):
        for flip in (True, False):
            self.assertTrue(hand(flip=flip).move)
            self.assertTrue(hand("grip", flip=flip).grip)
            self.assertFalse(hand("three", flip=flip).grip)
            self.assertFalse(hand("victory", flip=flip).grip)
            self.assertTrue(hand("thumb", flip=flip).thumb_up)
            self.assertTrue(hand("four", flip=flip).scroll)
            self.assertTrue(hand("fist", flip=flip).fist)
            self.assertFalse(hand("four", flip=flip).move)
            self.assertFalse(hand("fist", flip=flip).move)
            self.assertTrue(hand("single", flip=flip).straight)
            self.assertTrue(hand(bend=True, flip=flip).bent)

    def test_old_v_sign_is_neutral(self):
        self.frames(hand("victory"), 25)
        self.assertTrue(all(a.name=="rest" for a in self.results))

    def test_pinch_hysteresis(self):
        self.frames(hand("near"), 10)
        self.assertFalse(any(a.held for a in self.results))
        self.assertTrue(self.frames(hand("grip"), 7).held)
        self.assertTrue(self.frames(hand("near"), 8).held)
        self.assertFalse(self.frames(hand("open"), 5).held)
        self.assertEqual(self.clicks, 0)

    def test_pinch_cancels_partial_click_and_does_not_click_on_release(self):
        self.frames(hand(), 8)
        self.frames(hand(bend=True), 3)
        self.frames(hand(), 4)
        self.frames(hand("grip"), 10)
        self.frames(hand(), 7)
        self.frames(hand(bend=True), 3)
        self.frames(hand(), 4)
        self.assertEqual(self.clicks, 0)

    def test_short_contacts_and_fist_ignore(self):
        for _ in range(2):
            self.frames(hand("grip"), 2)
            self.frames(hand(), 5)
        self.frames(hand("fist"), 18)
        self.assertFalse(any(a.held or a.click or a.right or a.pause for a in self.results))

    def test_right_click_once_per_hold(self):
        self.frames(hand("thumb"), 9)
        self.assertFalse(any(a.right for a in self.results))
        self.frames(hand("thumb"), 40)
        self.frames(None, 3)
        self.frames(hand("thumb"), 25)
        self.assertEqual(sum(a.right for a in self.results), 1)
        self.frames(hand(), 10)
        self.frames(hand("thumb"), 20)
        self.assertEqual(sum(a.right for a in self.results), 2)
        self.assertFalse(any(a.click or a.held or a.pause for a in self.results))

    def test_no_moving_thumb_right_click(self):
        for i in range(30):
            self.frames(hand("thumb", y=.26+i*.015))
        self.assertFalse(any(a.right for a in self.results))

    def test_scroll_vertical_only_and_still_pointer(self):
        self.frames(hand("four"), 6)
        self.frames(hand("four", x=.59, y=.49), 4)
        self.assertFalse(any(a.wheel for a in self.results))
        self.assertEqual(self.frames(hand("four", y=.44)).wheel, -1)
        self.assertEqual(self.frames(hand("four", y=.44), 5).wheel, 0)
        self.assertEqual(self.frames(hand("four", y=.52)).wheel, 1)
        self.assertFalse(any(any(a.delta) or a.held or a.click for a in self.results))
        self.frames(hand(), 6)
        self.assertFalse(any(self.results[-1].delta))

    def test_grip_to_scroll_releases_before_scrolling(self):
        self.frames(hand("grip"), 8)
        self.frames(hand("four"), 8)
        a = self.frames(hand("four", y=.56))
        self.assertTrue(a.wheel and not a.held)
        self.assertFalse(any(a.held and a.wheel for a in self.results))

    def test_missing_and_invalid(self):
        self.assertIsNone(classify(()))
        self.assertIsNone(classify([(0., 0., 0.)]*21))
        self.assertIsNone(classify([(float("nan"), 0., 0.)]*21))

    def test_relative_move_and_recenter(self):
        self.assertEqual(self.frames(hand(), 5).delta, (0., 0.))
        a = self.frames(hand(x=.54, y=.48))
        self.assertGreater(a.delta[0], 0.)
        self.assertLess(a.delta[1], 0.)
        self.assertFalse(a.held)
        self.frames(hand("fist"), 4)
        self.assertEqual(self.frames(hand(x=.32), 5).delta, (0., 0.))

    def test_hold_debounce_drag_release(self):
        self.frames(hand(), 4)
        self.assertFalse(self.frames(hand("grip"), 4).held)
        self.assertTrue(self.frames(hand("grip"), 4).held)
        a = self.frames(hand("grip", x=.54))
        self.assertTrue(a.held and a.delta[0] > 0.)
        self.assertTrue(self.frames(None).held)
        self.assertTrue(self.frames(hand("grip")).held)
        self.assertFalse(self.frames(hand(), 4).held)
        self.assertEqual(self.clicks, 0)

    def test_loss_and_frame_gap_release(self):
        self.frames(hand("grip"), 10)
        self.assertFalse(self.frames(None, 5).held)
        self.assertTrue(self.frames(hand("grip"), 10).held)
        self.t += .3
        self.assertFalse(self.frames(hand("grip")).held)

    def test_two_bends_one_click_in_either_pose(self):
        for kind in ("open", "single"):
            with self.subTest(kind=kind):
                self.setUp()
                self.frames(hand(kind), 6)
                for i in range(2):
                    self.frames(hand(kind, True, x=.508), 3)
                    self.assertEqual(self.clicks, 0)
                    a = self.frames(hand(kind))
                    self.assertEqual(a.click, i==1)
                    self.frames(hand(kind), 3)
                self.assertEqual(self.clicks, 1)
                self.assertFalse(any(a.held or any(a.delta) for a in self.results))

    def test_low_fps(self):
        self.frames(hand(), 3, 10)
        for _ in range(2):
            self.frames(hand(bend=True), 1, 10)
            self.frames(hand(), 2, 10)
        self.assertEqual(self.clicks, 1)

    def test_single_or_slow_bends_ignored(self):
        self.frames(hand(), 5)
        self.frames(hand(bend=True), 4)
        self.frames(hand(), 25)
        self.frames(hand(bend=True), 4)
        self.frames(hand(), 10)
        self.assertEqual(self.clicks, 0)

    def test_no_noise_or_double_trigger(self):
        self.frames(hand(), 5)
        for _ in range(3):
            self.frames(hand(bend=True))
            self.frames(hand(), 5)
        self.assertEqual(self.clicks, 0)
        for _ in range(3):
            self.frames(hand(bend=True), 3)
            self.frames(hand(), 3)
        self.assertEqual(self.clicks, 1)

    def test_switch_or_loss_cancels_pending_click(self):
        for interruption in (None, hand("grip"), hand("fist"), hand(x=.7)):
            self.setUp()
            self.frames(hand(), 5)
            self.frames(hand(bend=True), 4)
            self.frames(hand(), 4)
            self.frames(interruption, 2)
            self.frames(hand(), 4)
            self.frames(hand(bend=True), 3)
            self.frames(hand(), 3)
            self.assertEqual(self.clicks, 0)


class FakeMouse:
    def __init__(self):
        self.held = self.panic = False
        self.sent = []

    def send(self, action):
        self.sent.append(action)
        self.held = action.held

    def button(self, state):
        self.held = state

    def escape(self):
        return self.panic


class Safety(unittest.TestCase):
    def test_preview_never_emits_input(self):
        pointer = FakeMouse()
        c = Controller(pointer)
        for i in range(10):
            c.feed(hand("grip", x=.45+i*.01), i/30)
        self.assertTrue(c.action.held)
        self.assertGreater(c.preview[0], .5)
        self.assertFalse(pointer.sent)

    def test_pause_is_latched_and_blocks_every_output(self):
        mouse = FakeMouse()
        c = Controller(mouse)
        c.switch(True)
        for i in range(80):
            c.feed(hand("fist"), i/30)
        self.assertTrue(c.paused and c.live)
        count = len(mouse.sent)
        for i in range(80, 140):
            c.feed(hand("thumb" if i<110 else "grip"), i/30)
        self.assertEqual(len(mouse.sent), count)
        for i in range(140, 180):
            c.feed(hand("fist"), i/30)
        self.assertFalse(c.paused)
        self.assertTrue(c.live)
        for i in range(180, 195):
            c.feed(hand("grip"), i/30)
        self.assertTrue(mouse.held)
        for i in range(195, 235):
            c.feed(hand("fist"), i/30)
        self.assertTrue(c.paused and not mouse.held)
        mouse.panic = True
        self.assertEqual(c.check(235/30), "paused")
        self.assertFalse(c.live or c.paused)

    def test_preview_fist_never_arms_desktop(self):
        mouse = FakeMouse()
        c = Controller(mouse)
        for i in range(110):
            c.feed(hand("open" if 40<=i<60 else "fist"), i/30)
        self.assertFalse(c.live or c.paused or mouse.sent)

    def test_timeout_escape_and_pause(self):
        for reason in ("paused", "timeout", "manual"):
            pointer = FakeMouse()
            c = Controller(pointer)
            c.switch(True)
            for i in range(10):
                c.feed(hand("grip"), i/30)
            self.assertTrue(pointer.held)
            if reason == "manual":
                c.switch()
            else:
                pointer.panic = reason == "paused"
                self.assertEqual(c.check(.33 if pointer.panic else .65), reason)
            self.assertFalse(c.live or pointer.held)
            self.assertFalse(c.feed(hand("grip"), .8).held)


if __name__ == "__main__":
    unittest.main()
