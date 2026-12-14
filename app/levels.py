"""The levels. Each one is a function that builds its scene into a new Game and sets:

    name, text    for the level selector and the banner
    stock         how many planks, nails, ... there are
    schedule      what arrives in the test: (seconds after the start, what (loads.py), x, y)
    hold_time     how many seconds it has to hold
    main          the body that has to stay up (and has to come to rest)
    lose_y        ... above this height; lose_line: (x from, x to) of the line that shows it
    view          (x, y, width, height) of what the camera shows at the start
    solids        the shapes nothing can be put into (planks are cut off at them)
    zone          a body that is only there while building: keep this place free (or None)
"""

import math

import pyb2d3 as b2d


def rotten(force, torque):
    """What holds the old thing together: it breaks above force (N) or torque (Nm), and gives a bit."""
    return dict(force_threshold=force, torque_threshold=torque, angular_hertz=4.0, angular_damping_ratio=0.7)


def balcony(game):
    game.name = "Balcony"
    game.text = ["Grill party on the balcony! Botch it up, then hit Test.", "Nails and glue do not hold in the wall or the ground."]
    game.stock = dict(plank=6, nail=8, glue=4, foam=60)
    floor = 5.15  # the height of the balcony's floor
    game.schedule = [(0.0, "grill", 4.2, floor + 0.03), (3.0, "crate", 2.8, floor + 0.5), (6.0, "neighbour", 1.4, floor + 0.6)]
    game.hold_time = 12.0
    game.lose_y, game.lose_line = 3.5, (0, 11)
    game.view = (4.5, 4.2, 14, 10)

    ground = game.body("ground", (0, -1), b2d.box(40, 1), static=True)
    wall = game.body("wall", (-2, 5), b2d.box(2, 5), static=True)
    game.solids = [ground.shapes[0], wall.shapes[0]]
    game.main = game.body("deck", (2.5, 5), b2d.box(2.5, 0.15), density=2)
    game.weld(wall, game.main, (0, 5), rotten(45, 100))  # carries the deck and not much more


def carport(game):
    game.name = "Carport"
    game.text = ["Snow is coming, and the car is under the old carport.", "Botch it up, but keep the driveway free."]
    game.stock = dict(plank=5, nail=8, glue=3, foam=40)
    # the car parks, then it snows: 70 lumps, all over the roof
    game.schedule = [(0.0, "car", 3.0, 0.03)]
    lean = 0.28  # it is crooked already: the roof is this far off to the right
    game.schedule += [(1.0 + i * 0.14, "snow", 0.5 + lean + 5.0 * (i * 0.618 % 1), 8.0) for i in range(70)]
    game.hold_time = 14.0
    game.lose_y, game.lose_line = 2.4, (-1, 7)  # a roof that hangs on the car does not count
    game.view = (3.0, 2.6, 12, 8)

    ground = game.body("ground", (0, -1), b2d.box(40, 1), static=True)
    game.main = game.body("roof", (3.0 + lean, 2.82), b2d.box(2.8, 0.12), density=2)
    angle = -math.atan(lean / 2.7)
    ROT = rotten(400, 9)  # carries the roof, but not the snow
    for x in (0.7, 5.3):  # two posts, each cracked in the middle: all that holds them is rotten
        lower = game.body("post", (x + lean / 4, 0.675), b2d.box(0.1, 0.68), density=1, angle=angle)
        upper = game.body("post", (x + lean * 3 / 4, 2.025), b2d.box(0.1, 0.68), density=1, angle=angle)
        game.weld(ground, lower, (x, 0.0), ROT)
        game.weld(lower, upper, (x + lean / 2, 1.35), ROT)
        game.weld(upper, game.main, (x + lean, 2.7), ROT)
    game.zone = game.body("zone", (3.0, 0.85), b2d.box(1.75, 0.85), static=True)  # where the car goes
    game.solids = [ground.shapes[0], game.zone.shapes[0]]


LEVELS = [balcony, carport]
