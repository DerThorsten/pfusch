"""What lands on the balcony in the test. All of it is made of parts, so it comes down nicely.

Each function builds its bodies with their feet at x, y and returns the one body
that has to stay up (or None). draw.py draws the bodies by their names.
"""

import math

import pyb2d3 as b2d

GRILL_RADIUS = 0.4
LEG_HOLD = dict(force_threshold=120.0, torque_threshold=25.0)  # the legs of the grill snap off


def half_disc(radius, sign):
    """The corners of the upper (sign 1) or lower (sign -1) half of a disc."""
    return [(radius * math.cos(i * math.pi / 6), sign * radius * math.sin(i * math.pi / 6)) for i in range(7)]


def grill(game, x, y):
    """A kettle grill: a bowl on three legs, the lid just lies on it."""
    r = GRILL_RADIUS
    rim = y + 0.8  # the height of the bowl's edge
    bowl = game.body("grill_bowl", (x, rim), b2d.polygon(half_disc(r, -1)), density=9)
    game.body("grill_lid", (x, rim + 0.01), b2d.polygon(half_disc(r, 1)), density=5)
    for foot, top in ((-0.38, -0.22), (0.38, 0.22), (0.0, 0.0)):
        (ax, ay), (bx, by) = (x + foot, y), (x + top, rim - 0.3)
        angle = math.atan2(by - ay, bx - ax)
        leg = game.body(
            "grill_leg", ((ax + bx) / 2, (ay + by) / 2), b2d.box(math.dist((ax, ay), (bx, by)) / 2, 0.025), angle=angle, density=2
        )
        game.weld(bowl, leg, (bx, by), LEG_HOLD)
    return bowl


def crate(game, x, y):
    """A crate of beer: open on top, the bottles just stand in it."""
    shapes = [b2d.box(0.4, 0.04, center=(0, -0.26)), b2d.box(0.03, 0.2, center=(-0.37, -0.1)), b2d.box(0.03, 0.2, center=(0.37, -0.1))]
    body = game.body("crate", (x, y + 0.3), shapes, density=7)
    for i in range(4):
        game.body("bottle", (x - 0.24 + 0.16 * i, y + 0.08 + 0.22 + 0.005), b2d.box(0.06, 0.22), density=4)
    return body


# The neighbour is box2d's ragdoll ("human"), a port of
# https://github.com/erincatto/box2d/blob/main/shared/human.c
#
# MIT License, Copyright (c) 2022 Erin Catto
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.
#
# (name, parent, height of the body, capsule (y1, y2, radius), height of the joint to the parent,
#  joint limits in units of pi, angle of the joint's frame in units of pi, friction of the joint)
# heights are above the feet's ground - 0.29
BONES = (
    ("hip", None, 0.95, (-0.02, 0.02, 0.095), None, None, 0.0, 1.0),
    ("torso", "hip", 1.2, (-0.135, 0.135, 0.09), 1.0, (-0.25, 0.0), 0.0, 0.5),
    ("head", "torso", 1.475, (-0.038, 0.039, 0.075), 1.4, (-0.3, 0.1), 0.0, 0.25),
    ("leg_l_up", "hip", 0.775, (-0.125, 0.125, 0.06), 0.9, (-0.05, 0.4), 0.0, 1.0),
    ("leg_l_low", "leg_l_up", 0.475, (-0.155, 0.125, 0.045), 0.625, (-0.5, -0.02), 0.0, 0.5),
    ("leg_r_up", "hip", 0.775, (-0.125, 0.125, 0.06), 0.9, (-0.05, 0.4), 0.0, 1.0),
    ("leg_r_low", "leg_r_up", 0.475, (-0.155, 0.125, 0.045), 0.625, (-0.5, -0.02), 0.0, 0.5),
    ("arm_l_up", "torso", 1.225, (-0.125, 0.125, 0.035), 1.35, (-0.1, 0.8), 0.0, 0.5),
    ("arm_l_low", "arm_l_up", 0.975, (-0.125, 0.125, 0.03), 1.1, (-0.2, 0.3), 0.25, 0.1),
    ("arm_r_up", "torso", 1.225, (-0.125, 0.125, 0.035), 1.35, (-0.1, 0.8), 0.0, 0.5),
    ("arm_r_low", "arm_r_up", 0.975, (-0.125, 0.125, 0.03), 1.1, (-0.2, 0.3), 0.25, 0.1),
)  # the names are short: box2d keeps 10 letters of the name of a body
FOOT = ((-0.03, -0.185), (0.11, -0.185), (0.11, -0.16), (-0.03, -0.14))
FEET = 0.275  # the feet are this much above the ragdoll's origin


def neighbour(game, x, y):
    """The neighbour: a ragdoll. He does not stand for long."""
    y -= FEET
    bodies = {}
    for name, parent, height, (y1, y2, radius), pivot, limits, frame_angle, friction in BONES:
        shapes = [b2d.capsule((0, y1), (0, y2), radius)]
        if name in ("leg_l_low", "leg_r_low"):
            shapes.append(b2d.polygon(FOOT, radius=0.015))
        # group: the bones do not collide with each other
        body = bodies[name] = game.body(name, (x, y + height), shapes, density=11, friction=0.3, group=-2)
        if parent:
            point = (x, y + pivot)
            game.world.create_revolute_joint(
                body_a=bodies[parent],
                body_b=body,
                local_frame_a=b2d.transform(bodies[parent].local_point(point), b2d.make_rot(frame_angle * math.pi)),
                local_anchor_b=body.local_point(point),
                enable_limit=True,
                lower_angle=limits[0] * math.pi,
                upper_angle=limits[1] * math.pi,
                enable_motor=True,  # as friction: he is a bit stiff
                max_motor_torque=friction * 1.5,
                enable_spring=True,
                hertz=4.0,
                damping_ratio=0.5,
            )
    return bodies["hip"]


def car(game, x, y):
    """The neighbour's car: one body. It does not have to stay up, it just must not get hit."""
    shapes = [b2d.box(1.6, 0.3, center=(0, 0.55)), b2d.box(0.8, 0.27, center=(-0.15, 1.1))]
    shapes += [b2d.circle((wheel, 0.3), 0.3) for wheel in (-1.0, 1.0)]
    game.body("car", (x, y), shapes, density=3)


def snow(game, x, y):
    """A lump of wet snow: it falls slowly, is heavy, and stays where it lands."""
    game.body("snow", (x, y), b2d.circle(radius=0.11), density=6, friction=0.9, rolling=0.6, damping=3)


BUILDERS = dict(grill=grill, crate=crate, neighbour=neighbour, car=car, snow=snow)
