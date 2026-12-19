"""ElFare: deterministic gesture recognition. All durations are in seconds."""
from dataclasses import dataclass
from math import dist, exp, hypot, isfinite, sqrt


@dataclass(frozen=True)
class Pose:
    palm: tuple[float, float]       # relative to mirrored frame
    move: bool                     # open palm
    grip: bool                     # thumb and index touching
    context: str                   # other fingers steady: "open" or "single"
    straight: bool                 # index
    bent: bool
    reach: float                   # projected index length in palm units
    size: float
    near: bool                     # wider threshold to keep an existing pinch
    scroll: bool
    thumb_up: bool
    fist: bool


def _sub(a, b):
    return tuple(x-y for x, y in zip(a, b))


def _dot(a, b):
    return sum(x*y for x, y in zip(a, b))


def _cos(a, b):
    return _dot(a, b) / max(1e-8, sqrt(_dot(a, a)*_dot(b, b)))


def classify(points, aspect=4/3, threshold=0.48):
    """21 normalized (x,y,z) image landmarks. Depth has the same scale as x."""
    if len(points) != 21 or not all(isfinite(c) for xyz in points for c in xyz):
        return None
    p = [(x*aspect, y, z*aspect) for x, y, z in points]
    axis = _sub(p[9], p[0])
    across = _sub(p[5], p[17])
    size = dist(p[0], p[9])
    width = dist(p[5], p[17])
    if size < .055 or width < .035 or dist(p[0][:2], p[9][:2]) < .42*size:
        return None
    # Edge-on palms and cropped wrists produce unreliable flexion estimates.
    if dist(p[5][:2], p[17][:2]) < .38*width:
        return None
    palm = tuple(sum(points[i][j] for i in (0, 5, 9, 13, 17))/5 for j in (0, 1))
    if not all(0 < c < 1 for c in palm):
        return None

    def finger(i):
        reach = _dot(_sub(p[i+3], p[i]), axis) / (size*size)
        cosine = _cos(_sub(p[i+1], p[i]), _sub(p[i+3], p[i+1]))
        return reach, cosine

    index, middle, ring, little = (finger(i) for i in (5, 9, 13, 17))
    def up(f, length=.50):
        return f[0] > length and f[1] > .62
    def down(f):
        return f[0] < .31 or f[1] < .29

    thumb = _dot(_sub(p[4], p[5]), across) / (width*width)
    spread = up(middle) and up(ring, .43) and up(little, .30)
    folded = down(middle) and down(ring) and down(little)
    straight = up(index, .63)
    bent = (index[0] < threshold or
            (index[1] < .38 and index[0] < .66))
    # Estimate contact in palm units, weighting uncertain depth less than x/y.
    # Fists can also put the two tips very close, so require one free finger.
    dx, dy, dz = _sub(p[4], p[8])
    gap = hypot(dx, dy, .55*dz) / size
    free = not folded and any(up(f, .31) for f in (middle, ring, little))
    grip = free and gap <= .235
    near = free and gap < .39
    scroll = spread and straight and thumb < -.12 and not near
    closed = down(index) and folded
    thumb_up = (closed and thumb > .30 and p[2][1]-p[4][1] > .37*size
                and p[5][1]-p[4][1] > .24*size and p[3][1] > p[4][1])
    fist = closed and thumb < .12
    return Pose(palm, spread and straight and thumb > .13 and not near, grip,
                "open" if spread else ("single" if folded else ""),
                straight, bent, index[0], size, near, scroll, thumb_up, fist)


class DoubleBend:
    """Two separate straight → bent → straight cycles with a steady target."""
    def __init__(self):
        self.cooldown = -1.
        self.clear()

    def clear(self):
        self.context = ""
        self.armed = self.started = self.down = self.first_up = None
        self.origin = None
        self.peak = 0.
        self.samples = 0

    @property
    def busy(self):
        return self.started is not None

    def feed(self, pose, t):
        if not pose.context or t < self.cooldown:
            self.clear()
            return False
        if (pose.context != self.context
            or (self.busy and (t-self.started > 1.18 or
                               dist(self.origin, pose.palm) > .42*pose.size))
            or (self.down is not None and t-self.down > .47)
            or (self.first_up is not None and self.down is None and t-self.first_up > .62)):
            self.clear()
            self.context = pose.context
        if pose.straight:
            if self.armed is None:
                self.armed = t
            self.peak = max(self.peak, pose.reach)
            if self.down is not None:
                duration = t-self.down
                self.down = None
                # Reject one-frame glitches at normal webcam frame rates.
                if duration < .045 or (self.samples < 2 and duration < .060):
                    self.clear()
                    return False
                if self.first_up is not None:
                    self.clear()
                    self.cooldown = t+.48
                    return True
                self.first_up = t
        elif pose.bent and self.armed is not None and t-self.armed >= .055:
            if self.peak-pose.reach < .18:
                return False
            if self.down is None:
                if self.first_up is not None and t-self.first_up < .045:
                    return False
                self.down = t
                self.samples = 0
                if self.started is None:
                    self.started = t
                    self.origin = pose.palm
            self.samples += 1
        return False


@dataclass(frozen=True)
class Action:
    name: str
    delta: tuple[float, float] = (0., 0.)  # fraction of screen
    held: bool = False
    click: bool = False
    right: bool = False
    wheel: int = 0                # positive scrolls down
    pause: bool = False
    progress: float = 0.


class Gestures:
    """Relative control permits lifting/repositioning the hand without a jump."""
    def __init__(self):
        self.bends = DoubleBend()
        self.last_seen = self.since = self.last_grip = -10.
        self.previous = None
        self.held = False
        self.candidate = ""
        self.rest_until = -1.
        self.center = self.scroll_y = None
        self.latched = ""
        self.unlatch_at = None

    def _still(self, p, t, kind, duration):
        # One event per hold. A brief wobble or dropped frame cannot re-fire it.
        if self.latched == kind:
            return Action(kind + "_done")
        if dist(p.palm, self.center) > max(.026, p.size*.22):
            self.center, self.since = p.palm, t
        progress = (t-self.since)/duration
        if progress < 1:
            return Action("ready_"+kind, progress=progress)
        self.latched = kind
        self.bends.clear()
        self.rest_until = t+.18
        return Action(kind, right=kind=="right", pause=kind=="pause")

    def _scroll(self, p, t):
        if t-self.since < .12:
            return Action("ready_scroll")
        # Only the vertical displacement matters. Never scroll at rest, even
        # if a previous frame crossed several notches or moved horizontally.
        y = p.palm[1]
        if self.scroll_y is None:
            self.scroll_y = y
        ticks = int((y-self.scroll_y)/.040)
        self.scroll_y += ticks*.040
        return Action("scroll", wheel=max(-2, min(2, ticks)))

    def _motion(self, point, dt, speed):
        if self.previous is None:
            self.previous = point
            return (0., 0.)
        dx, dy = _sub(point, self.previous)
        length = hypot(dx, dy)
        # A soft dead zone stops tremor. Higher speeds reduce smoothing.
        if length <= .0025:
            return (0., 0.)
        k = min(1., (length-.0025) / .033)
        alpha = (1-exp(-dt/(.080-.063*k))) * (1-.0025/length)
        dx, dy = dx*alpha, dy*alpha
        self.previous = self.previous[0]+dx, self.previous[1]+dy
        gain = speed * (.55+.65*k)
        return dx*2.55*gain, dy*2.8*gain

    def step(self, p, t, speed=1., paused=False):
        dt = max(.001, t-self.last_seen)
        if dt > .19 or (p and self.previous and dist(p.palm, self.previous) > .21):
            latch = self.latched
            self.__init__()
            self.latched = latch
        if p is None:
            self.previous = None
            self.candidate = ""
            self.unlatch_at = None
            self.bends.clear()
            if t-self.last_grip >= .10:
                self.held = False
            return Action("missing", held=self.held)
        self.last_seen = t
        if p.fist:
            kind = "pause"
        elif paused:
            kind = "rest"
        elif p.grip or (self.held and p.near):
            kind = "grip"
        elif p.thumb_up:
            kind = "right"
        elif p.scroll:
            kind = "scroll"
        else:
            kind = "move" if p.move else "rest"
        if kind == self.latched:
            self.unlatch_at = None
        elif self.latched:
            if self.unlatch_at is None:
                self.unlatch_at = t
            elif t-self.unlatch_at >= .16:
                self.latched, self.unlatch_at = "", None
        if kind != self.candidate:
            self.previous = self.scroll_y = None
            self.center = p.palm
            self.since, self.candidate = t, kind

        if kind == "grip":
            self.last_grip = t
            self.bends.clear()
            if t-self.since >= .12 and t >= self.rest_until:
                self.held = True
            if self.held:
                return Action("drag", self._motion(p.palm, dt, speed), held=True)
            return Action("ready_drag", progress=min(1., (t-self.since)/.12))
        if self.held:
            if t-self.last_grip < .09:
                return Action("drag", held=True)
            self.held = False
            self.rest_until = t+.10
            return Action("release")

        if paused:
            return self._still(p, t, "pause", 1.) if p.fist else Action("paused")
        if kind in ("right", "scroll"):
            self.bends.clear()
            if kind == "right":
                return self._still(p, t, "right", .40)
            return self._scroll(p, t)
        # A bent index with the other fingers folded is briefly a fist.
        # Always finish a quick double bend before considering a long hold.
        if self.bends.feed(p, t):
            self.rest_until = t+.24
            self.previous = None
            return Action("click", click=True)
        if self.bends.busy:
            self.previous = None
            return Action("second" if self.bends.first_up is not None else "first")
        if kind == "pause":
            return self._still(p, t, "pause", 1.)
        if t < self.rest_until:
            return Action("rest")
        if p.move and t-self.since >= .065:
            return Action("move", self._motion(p.palm, dt, speed))
        if p.context == "single" and p.straight:
            return Action("ready_click")
        return Action("rest")
