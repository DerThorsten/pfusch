"""How pfusch looks. Everything is drawn with raylib's shapes: no image files.

The world is drawn with y flipped (raylib's y points down), one unit is one meter.
Bodies are drawn by their name, in their own coordinates (see `at`).
"""

import math
from contextlib import contextmanager

import praylib as pr
import pyb2d3 as b2d
from praylib import rlgl

INK = (45, 35, 30, 255)  # outlines
LINE = 0.035  # and their width
WOOD, WOOD_DARK = (214, 170, 105, 255), (120, 82, 45, 255)
STEEL = (62, 64, 72, 255)
FOAM, FOAM_EDGE = (250, 240, 200, 255), (196, 180, 122, 255)
SKIN = (238, 190, 150, 255)
RED = (225, 50, 45, 255)


# helpers
@contextmanager
def at(body, dx=0.0, dy=0.0):
    """Draw in the coordinates of body: x to its right, y DOWN, (0, 0) its center."""
    position = body.position
    rlgl.push_matrix()
    rlgl.translatef(position.x + dx, -position.y + dy, 0)
    rlgl.rotatef(-math.degrees(body.angle), 0, 0, 1)
    try:
        yield
    finally:
        rlgl.pop_matrix()


def half_size(body):
    hx, hy = body.shapes[0].polygon.vertices[2]
    return float(hx), float(hy)


def rect(x, y, w, h, color):
    pr.draw_rectangle_rec((x, y, w, h), color)


def box(hx, hy, color, outline=INK):
    rect(-hx, -hy, 2 * hx, 2 * hy, color)
    if outline:
        pr.draw_rectangle_lines_ex((-hx, -hy, 2 * hx, 2 * hy), LINE, outline)


def line(a, b, width, color):
    pr.draw_line_ex(a, b, width, color)


def disc(center, radius, color, outline=None):
    pr.draw_circle_sector(center, radius, 0, 360, 40, color)
    if outline:
        pr.draw_ring(center, radius - LINE, radius, 0, 360, 40, outline)


def triangle(a, b, c, color):
    """A triangle, whatever the order of its corners."""
    if (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]) > 0:
        b, c = c, b
    pr.draw_triangle(a, b, c, color)


def text(string, x, y, size, color):
    """Text with its center at x (any size: also in meters)."""
    font = pr.get_font_default()
    width = pr.measure_text_ex(font, string, size, size / 10).x
    pr.draw_text_ex(font, string, (x - width / 2, y), size, size / 10, color)


# the scene
def sky(width, height):
    pr.draw_rectangle_gradient_v(0, 0, width, height, (104, 180, 235, 255), (226, 240, 246, 255))
    pr.draw_circle(width - 110, 96, 74, (255, 244, 190, 60))
    pr.draw_circle(width - 110, 96, 48, (255, 236, 150, 255))


def backdrop():
    for x, y, radius, color in [(-15, 7, 11, (168, 208, 196, 255)), (27, 9, 14, (176, 214, 202, 255)), (13, 5, 9, (150, 198, 176, 255))]:
        pr.draw_circle_sector((x, y), radius, 180, 360, 64, color)
    for x, y, size in [(6.5, -11.3, 1.0), (14, -9.4, 0.8), (-9, -12, 1.2), (22, -12.5, 1.1)]:
        for dx, dy, rx, ry in [(0, 0, 1.3, 0.5), (-0.9, 0.12, 0.8, 0.36), (0.8, 0.15, 0.9, 0.4), (0.1, -0.3, 0.7, 0.45)]:
            pr.draw_ellipse_v((x + dx * size, y + dy * size), rx * size, ry * size, (255, 255, 255, 225))


def ground(body):
    rect(-200, 0, 400, 40, (126, 92, 64, 255))
    rect(-200, 0.28, 400, 0.1, (104, 74, 52, 255))
    rect(-200, 0, 400, 0.28, (112, 170, 64, 255))
    for i in range(-30, 62):  # tufts of grass
        x = i * 0.55 + 0.2 * math.sin(i * 12.9)
        top = (x + 0.04 * (i % 3 - 1), -0.14 - 0.06 * (i % 2))
        triangle((x - 0.07, 0.01), (x + 0.07, 0.01), top, (112, 170, 64, 255))
    line((-200, 0.02), (200, 0.02), 0.04, (150, 200, 92, 255))


def window(x, y, w, h):
    """A window with its lower left corner at the world position x, y."""
    rect(x - 0.08, -y - h - 0.08, w + 0.16, h + 0.16, (244, 238, 226, 255))
    rect(x, -y - h, w, h, (126, 178, 210, 255))
    triangle((x, -y - h), (x + w * 0.55, -y - h), (x, -y - h * 0.45), (176, 214, 234, 255))  # a reflection
    pr.draw_rectangle_lines_ex((x - 0.08, -y - h - 0.08, w + 0.16, h + 0.16), LINE, INK)


def wall(body):
    rect(-4, -10, 4, 10, (190, 96, 72, 255))
    mortar = (222, 176, 154, 255)
    for row in range(1, 25):
        y = -0.4 * row
        line((-4, y), (0, y), 0.025, mortar)
        for column in range(6):
            x = -4 + 0.8 * column + 0.4 * (row % 2)
            if -4 < x < 0:
                line((x, y), (x, y + 0.4), 0.025, mortar)
    rect(-0.14, -10, 0.14, 10, (0, 0, 0, 38))  # the shade of the corner
    window(-3.2, 1.5, 1.4, 1.5)
    rect(-3.36, -1.5, 1.72, 0.12, (150, 150, 155, 255))  # its sill
    window(-3.2, 5.9, 1.2, 1.4)
    line((-2.6, -5.9), (-2.6, -7.3), 0.06, (244, 238, 226, 255))
    window(-1.5, 5.15, 1.1, 2.3)  # the door to the balcony
    disc((-0.55, -6.2), 0.05, STEEL)
    rect(-4.4, -10.4, 4.8, 0.4, (78, 66, 70, 255))  # the roof
    pr.draw_rectangle_lines_ex((-4.4, -10.4, 4.8, 0.4), LINE, INK)
    line((0, -10), (0, 0), LINE, INK)
    for crack in ([(0, 5.02), (-0.25, 5.2), (-0.42, 4.98), (-0.75, 5.12)], [(-0.02, 4.86), (-0.3, 4.62), (-0.24, 4.38)]):
        for (ax, ay), (bx, by) in zip(crack, crack[1:]):
            line((ax, -ay), (bx, -by), 0.03, INK)


def deck(body):
    hx, hy = half_size(body)
    box(hx, hy, (190, 188, 182, 255), None)
    rect(-hx, hy - 0.07, 2 * hx, 0.07, (152, 150, 146, 255))
    rect(-hx, -hy, 0.5, 2 * hy, (150, 84, 44, 110))  # rust, where it hangs on the wall
    for a, b in [((-hx + 0.2, -hy), (-hx + 0.34, 0)), ((-hx + 0.34, 0), (-hx + 0.26, hy)), ((0.6, hy), (0.7, 0.02))]:
        line(a, b, 0.025, INK)
    pr.draw_rectangle_lines_ex((-hx, -hy, 2 * hx, 2 * hy), LINE, INK)


def railing(body):
    """In front of what stands on the balcony."""
    hx, hy = half_size(body)
    left, right, top = -hx + 0.3, hx - 0.06, -hy - 1.0
    for i in range(8):
        x = left + (right - left) * i / 7
        line((x, -hy), (x, top), 0.045, STEEL)
    line((left, -hy - 0.5), (right, -hy - 0.5), 0.03, STEEL)
    line((left - 0.05, top), (right + 0.05, top), 0.08, STEEL)


def plank(body):
    hx, hy = half_size(body)
    box(hx, hy, WOOD, WOOD_DARK)
    grain = (180, 136, 80, 255)
    line((-hx + 0.1, -0.35 * hy), (hx - 0.18, -0.35 * hy), 0.016, grain)
    line((-hx + 0.25, 0.4 * hy), (hx - 0.08, 0.4 * hy), 0.016, grain)


# the grill (loads.py): its radius is 0.4
def grill_bowl(body):
    pr.draw_circle_sector((0, 0), 0.4, 0, 180, 24, (44, 44, 50, 255))
    line((-0.42, 0), (0.42, 0), 0.05, (170, 172, 180, 255))


def grill_lid(body):
    pr.draw_circle_sector((0, 0), 0.4, 180, 360, 24, (206, 48, 42, 255))
    pr.draw_ring((0, 0), 0.28, 0.32, 205, 250, 8, (255, 255, 255, 80))
    rect(-0.08, -0.47, 0.16, 0.05, INK)
    rect(-0.02, -0.43, 0.04, 0.04, INK)


def grill_leg(body):
    hx, _ = half_size(body)
    line((-hx, 0), (hx, 0), 0.05, STEEL)


def crate(body):
    """Its front: the bottles stand behind it."""
    rect(-0.4, -0.1, 0.8, 0.4, (246, 192, 52, 255))
    rect(-0.34, -0.04, 0.68, 0.28, (255, 226, 130, 255))
    text("BIER", 0, -0.02, 0.24, (170, 44, 34, 255))
    pr.draw_rectangle_lines_ex((-0.4, -0.1, 0.8, 0.4), LINE, INK)


def bottle(body):
    rect(-0.06, -0.08, 0.12, 0.3, (112, 72, 34, 255))
    rect(-0.03, -0.2, 0.06, 0.13, (112, 72, 34, 255))
    rect(-0.06, 0.0, 0.12, 0.12, (244, 236, 214, 255))  # the label
    rect(-0.035, -0.22, 0.07, 0.035, (232, 200, 80, 255))


# the neighbour: a ragdoll (loads.py), every bone is a capsule
JEANS, SHIRT, CAP = (64, 96, 156, 255), (248, 246, 238, 255), (40, 120, 90, 255)


def bone(body, outline):
    """outline: only its dark edge. Those are drawn first for all bones, so he is one figure."""
    shapes = sorted(body.shapes, key=lambda shape: isinstance(shape, b2d.PolygonShape))  # the capsule first
    capsule = shapes[0].capsule
    (ax, ay), (bx, by), radius = capsule.center1, capsule.center2, capsule.radius
    a, b = (ax, -ay), (bx, -by)
    name = body.name
    color = SHIRT if name == "torso" else JEANS if "leg" in name or name == "hip" else SKIN
    if name == "torso":
        radius *= 1.25  # his belly
    if outline:
        color, radius = INK, radius + 0.025
    line(a, b, 2 * radius, color)
    pr.draw_circle_v(a, radius, color)
    pr.draw_circle_v(b, radius, color)
    if outline:
        return
    if len(shapes) > 1:  # a shoe
        polygon = shapes[1].polygon
        pr.draw_triangle_fan([(x, -y) for x, y in polygon.vertices[: polygon.count]], INK)
    if name == "head":
        disc((0, -0.02), 0.12, SKIN, INK)
        pr.draw_circle_sector((0, -0.05), 0.125, 180, 360, 16, CAP)
        rect(0.0, -0.065, 0.19, 0.03, CAP)
        disc((0.06, -0.01), 0.016, INK)
        line((0.02, 0.045), (0.12, 0.045), 0.028, (110, 70, 40, 255))  # moustache


# the carport (levels.py) and what comes to it
def post(body):
    hx, hy = half_size(body)
    box(hx, hy, (150, 112, 78, 255))
    line((-0.03, -hy + 0.1), (0.02, hy - 0.15), 0.02, (104, 74, 52, 255))  # a crack


def roof(body):
    hx, hy = half_size(body)
    box(hx, hy, (120, 130, 138, 255), None)
    for i in range(int(hx / 0.2) * 2):  # corrugated
        line((-hx + 0.1 + 0.2 * i, -hy), (-hx + 0.1 + 0.2 * i, hy), 0.02, (96, 104, 112, 255))
    rect(hx - 0.9, -hy, 0.5, 2 * hy, (150, 84, 44, 130))  # rust
    pr.draw_rectangle_lines_ex((-hx, -hy, 2 * hx, 2 * hy), LINE, INK)


def zone(body):
    """Where the car will park: nothing can be put here."""
    hx, hy = half_size(body)
    rect(-hx, -hy, 2 * hx, 2 * hy, (225, 50, 45, 26))
    for i in range(int(hx * 4)):  # dashes along its top
        line((-hx + 0.5 * i, -hy), (-hx + 0.5 * i + 0.28, -hy), 0.03, (225, 50, 45, 150))
    size = 0.3
    width = pr.measure_text("P", 10) * size / 10
    text("P", -width / 2, -size / 2, size, (225, 50, 45, 150))


def car(body):
    paint = (60, 120, 190, 255)
    pr.draw_rectangle_rounded((-0.95, -1.37, 1.6, 0.6), 0.5, 8, paint)  # the cabin
    pr.draw_rectangle_rounded_lines_ex((-0.95, -1.37, 1.6, 0.6), 0.5, 8, LINE, INK)
    rect(-0.8, -1.27, 0.62, 0.4, (176, 214, 234, 255))
    rect(-0.08, -1.27, 0.6, 0.4, (176, 214, 234, 255))
    pr.draw_rectangle_rounded((-1.6, -0.85, 3.2, 0.6), 0.4, 8, paint)
    pr.draw_rectangle_rounded_lines_ex((-1.6, -0.85, 3.2, 0.6), 0.4, 8, LINE, INK)
    rect(1.45, -0.72, 0.15, 0.14, (255, 236, 150, 255))  # a light
    rect(-1.6, -0.72, 0.1, 0.14, RED)
    for x in (-1.0, 1.0):
        disc((x, -0.3), 0.3, INK)
        disc((x, -0.3), 0.14, (196, 200, 210, 255))


# back to front
ORDER = ["post", "car", "plank", "bottle", "crate", "grill_leg", "grill_bowl", "grill_lid"]
BONES = ["arm_l_up", "arm_l_low", "leg_l_up", "leg_l_low", "hip", "leg_r_up", "leg_r_low", "torso", "head"]
BONES += ["arm_r_up", "arm_r_low"]
LOOKS = dict(plank=plank, crate=crate, bottle=bottle, grill_bowl=grill_bowl, grill_lid=grill_lid, grill_leg=grill_leg)
LOOKS.update(post=post, car=car, deck=deck, roof=roof, zone=zone)


def flame(x, y, size, time, seed):
    flicker = 0.75 + 0.25 * math.sin(time * 18 + seed * 1.7)
    lean = 0.1 * size * math.sin(time * 11 + seed)
    for scale, color in ((1.0, (240, 90, 30, 230)), (0.62, (255, 170, 40, 240)), (0.3, (255, 240, 150, 255))):
        width, height = size * 0.36 * scale, size * 1.5 * scale * flicker
        pr.draw_circle_v((x, y - width * 0.5), width, color)
        triangle((x - width, y - width * 0.5), (x + width, y - width * 0.5), (x + lean, y - height), color)


def fire(game, time):
    """Flames on all that burns."""
    for body in game.burning:
        size = 0.7 if body.name == "grill_bowl" else 0.35
        for i, (x, y) in enumerate(game.hot_spots(body)):
            flame(x, -y, size, time, body.id % 17 + i)


BUILT = ("plank", "deck", "wall", "roof", "post", "ground")  # between these, fasteners are drawn


def fasteners(game, time):
    """Nails, glue and what holds the balcony. They flash when they are about to break."""
    seen = set()
    for body in game.bodies:
        for joint in body.joints:
            a, b = joint.body_a, joint.body_b
            # not the foam, and not the joints of the grill and the neighbour
            if joint.id in seen or a.name not in BUILT or b.name not in BUILT:
                continue
            seen.add(joint.id)
            point = a.world_point(joint.local_frame_a.p)
            x, y = point.x, -point.y
            if joint.type == b2d.JointType.REVOLUTE:  # a nail
                disc((x, y), 0.08, STEEL)
                disc((x, y), 0.055, (196, 200, 210, 255))
                disc((x - 0.018, y - 0.018), 0.018, (255, 255, 255, 255))
            elif "plank" not in (a.name, b.name):  # the rusty bracket that was there before
                rect(x - 0.1, y - 0.3, 0.2, 0.6, (134, 72, 40, 255))
                pr.draw_rectangle_lines_ex((x - 0.1, y - 0.3, 0.2, 0.6), LINE, INK)
                for dy in (-0.2, 0.2):
                    disc((x, y + dy), 0.045, (70, 40, 26, 255))
            else:  # glue
                disc((x, y), 0.1, (250, 206, 60, 255), (190, 140, 30, 255))
                disc((x + 0.08, y + 0.07), 0.05, (250, 206, 60, 255))
                disc((x - 0.03, y - 0.03), 0.025, (255, 244, 190, 255))
            if joint.id in game.strain:
                radius = 0.2 + 0.05 * math.sin(time * 40)
                pr.draw_ring((x, y), radius, radius + 0.06, 0, 360, 24, RED)


def world(game, time):
    backdrop()
    kinds = {}
    for body in game.bodies:
        kinds.setdefault(body.name, []).append(body)
    ground(None)
    if "wall" in kinds:
        wall(None)
    loose = [body for name in ORDER for body in kinds.get(name, [])]
    for name in ("plank", "deck", "roof", "post"):  # shadows
        for body in kinds.get(name, []):
            with at(body, 0.07, 0.09):
                hx, hy = half_size(body)
                rect(-hx, -hy, 2 * hx, 2 * hy, (0, 0, 0, 36))
    for body in kinds.get("deck", []) + kinds.get("zone", []):
        with at(body):
            LOOKS[body.name](body)
    for body in loose:
        with at(body):
            LOOKS[body.name](body)
            if body.name == "plank" and body in game.burning:  # it chars
                hx, hy = half_size(body)
                rect(-hx, -hy, 2 * hx, 2 * hy, (30, 20, 15, int(40 * game.burning[body])))
    bones = [body for name in BONES for body in kinds.get(name, [])]
    for outline in (True, False):
        for body in bones:
            with at(body):
                bone(body, outline)
    blobs = [(body.position.x, -body.position.y) for body in kinds.get("foam", [])]
    for center in blobs:  # the edges first: the blobs melt into one lump
        pr.draw_circle_v(center, 0.175, FOAM_EDGE)
    for center in blobs:
        pr.draw_circle_v(center, 0.14, FOAM)
    for x, y in blobs:
        pr.draw_circle_v((x - 0.04, y - 0.05), 0.04, (255, 252, 236, 255))
    for body in kinds.get("deck", []):
        with at(body):
            railing(body)
    for body in kinds.get("roof", []):
        with at(body):
            roof(body)
    for body in kinds.get("snow", []):
        disc((body.position.x, -body.position.y), 0.125, (250, 252, 255, 255), (170, 190, 210, 255))
    fasteners(game, time)
    fire(game, time)
    left, right = game.lose_line  # below this line it is over
    for i in range(int((right - left) * 2)):
        x = left + i * 0.5
        line((x, -game.lose_y), (x + 0.28, -game.lose_y), 0.03, (225, 50, 45, 150))


def plank_preview(start, end, fits, width):
    color = (214, 170, 105, 170) if fits else (225, 50, 45, 170)
    line((start[0], -start[1]), (end[0], -end[1]), width, color)
    for x, y in (start, end):
        pr.draw_circle_v((x, -y), 0.05, INK)


# the screen: banner and toolbar, in pixels
def fit(string, width, sizes=(30, 20, 10)):
    """The biggest of sizes (the font is crisp at multiples of 10) at which string fits."""
    for size in sizes:
        if pr.measure_text(string, size) <= width:
            return size
    return sizes[-1]


def banner(lines, width, color=(34, 31, 40, 220), progress=None):
    """lines: the first one is the headline. progress: 0..1, a bar below the text."""
    sizes = [fit(lines[0], width - 60)] + [fit(extra, width - 60, (20, 10)) for extra in lines[1:]]
    w = max(pr.measure_text(string, size) for string, size in zip(lines, sizes)) + 44
    h = sum(sizes) + 8 * len(lines) + 14 + (12 if progress is not None else 0)
    x, y = (width - w) / 2, 10
    pr.draw_rectangle_rounded((x, y + 3, w, h), 0.4, 8, (0, 0, 0, 50))
    pr.draw_rectangle_rounded((x, y, w, h), 0.4, 8, color)
    y += 11
    for i, (string, size) in enumerate(zip(lines, sizes)):
        string_width = pr.measure_text(string, size)
        pr.draw_text(string, int((width - string_width) / 2), int(y), size, (255, 255, 255, 255 if i == 0 else 190))
        y += size + 8
    if progress is not None:
        pr.draw_rectangle_rounded((x + 22, y, w - 44, 8), 1, 4, (255, 255, 255, 60))
        pr.draw_rectangle_rounded((x + 22, y, max(8, (w - 44) * progress), 8), 1, 4, (120, 210, 110, 255))


def level_selector(buttons, active):
    """buttons: (rectangle, level). For now: to get to a level quickly."""
    for (x, y, w, h), level in buttons:
        color = (236, 170, 60, 255) if level == active else (34, 31, 40, 220)
        pr.draw_rectangle_rounded((x, y, w, h), 0.3, 6, color)
        string = str(level + 1)
        pr.draw_text(string, int(x + (w - pr.measure_text(string, 20)) / 2), int(y + (h - 20) / 2), 20, (255, 255, 255, 255))


def icon(tool, x, y, ink):
    """The picture of a button, about 30 pixels, around x, y."""
    if tool == "grab":  # arrows in all directions
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            line((x, y), (x + 9 * dx, y + 9 * dy), 3, ink)
            tip, side = (x + 15 * dx, y + 15 * dy), (5 * dy, 5 * dx)
            base = (x + 8 * dx, y + 8 * dy)
            triangle(tip, (base[0] + side[0], base[1] + side[1]), (base[0] - side[0], base[1] - side[1]), ink)
    elif tool == "plank":
        pr.draw_rectangle_pro((x, y, 34, 10), (17, 5), -20, WOOD_DARK)
        pr.draw_rectangle_pro((x, y, 30, 6), (15, 3), -20, WOOD)
    elif tool == "nail":
        line((x - 9, y + 11), (x + 6, y - 6), 3, (200, 204, 214, 255))
        line((x + 1, y - 11), (x + 11, y - 1), 5, (200, 204, 214, 255))
    elif tool == "glue":
        triangle((x - 8, y + 2), (x + 8, y + 2), (x, y - 14), (250, 206, 60, 255))
        pr.draw_circle_v((x, y + 4), 9, (250, 206, 60, 255))
        pr.draw_circle_v((x - 3, y + 2), 2.5, (255, 244, 190, 255))
    elif tool == "foam":  # the can and what comes out
        rect(x - 14, y - 6, 11, 20, (226, 86, 60, 255))
        rect(x - 12, y - 11, 7, 5, ink)
        for dx, dy, radius in ((3, 4, 6), (10, -2, 5), (9, 8, 5)):
            pr.draw_circle_v((x + dx, y + dy), radius, FOAM)
    elif tool == "test":
        triangle((x - 8, y - 11), (x - 8, y + 11), (x + 12, y), ink)
    elif tool == "retry":
        pr.draw_ring((x, y), 7, 11, 30, 300, 20, ink)
        triangle((x + 3, y - 7), (x + 15, y - 9), (x + 11, y + 2), ink)
    else:  # new
        line((x - 10, y), (x + 10, y), 4, ink)
        line((x, y - 10), (x, y + 10), 4, ink)


def toolbar(buttons, active, height):
    """buttons: (rectangle, label, tool, stock) each. height: of the bar."""
    width, top = pr.get_screen_width(), pr.get_screen_height() - height
    rect(0, top, width, height, (36, 32, 40, 255))
    rect(0, top, width, 2, (255, 255, 255, 40))
    colors = dict(test=(86, 176, 84, 255), retry=(236, 142, 52, 255))
    for (x, y, w, h), label, tool, stock in buttons:
        color = (255, 188, 64, 255) if tool == active else colors.get(tool, (64, 60, 72, 255))
        bright = tool == active or tool in colors
        ink = (40, 32, 28, 255) if bright else (232, 232, 238, 255)
        button = (x + 4, y + 7, w - 8, h - 12)
        pr.draw_rectangle_rounded((x + 4, y + 10, w - 8, h - 12), 0.3, 8, (0, 0, 0, 90))
        pr.draw_rectangle_rounded(button, 0.3, 8, color)
        size = fit(label, w - 14, (20, 10))
        icon(tool, x + w / 2, y + (h - size) / 2 - 2, ink)
        pr.draw_text(label, int(x + (w - pr.measure_text(label, size)) / 2), int(y + h - size - 9), size, ink)
        if stock is not None:  # how many are left
            pr.draw_circle_v((x + w - 16, y + 18), 11, RED if stock == 0 else (30, 27, 34, 255))
            number = str(stock)
            pr.draw_text(number, int(x + w - 16 - pr.measure_text(number, 10) / 2), int(y + 13), 10, pr.RAYWHITE)
