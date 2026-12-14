"""Every level is lost when nothing is built, and won with a build that is known to hold.

    pixi run test

No window is needed: only the physics (`Game`) runs.
"""

import pathlib
import random
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent.parent / "app"))
from main import Game


def brace(game, a, b):
    game.plank(a, b)
    game.fasten(a, "nail")
    game.fasten(b, "nail")


def balcony(game):  # two posts, each of two planks, and a cross between them
    for x in (2.6, 4.4):
        game.plank((x, 0.05), (x, 2.8))
        game.plank((x, 2.4), (x, 4.8))
        game.fasten((x, 2.6), "glue")
        game.fasten((x, 4.8), "nail")
    game.plank((2.6, 2.3), (4.4, 4.8))
    game.plank((4.4, 2.3), (2.6, 4.8))
    for point in [(2.6, 2.3), (4.4, 2.3), (4.4, 4.75), (2.6, 4.75)]:
        game.fasten(point, "nail")


def carport(game):  # two knee braces and a prop against the lean
    brace(game, (0.9, 1.75), (2.1, 2.75))
    brace(game, (5.5, 1.75), (4.3, 2.75))
    brace(game, (7.1, 0.05), (5.53, 2.2))


def play(level, build=None, seed=0):
    random.seed(seed)
    game = Game(level)
    if build:
        build(game)
    game.test()
    for _ in range(60 * 40):
        if game.phase != "test":
            break
        game.step()
    return game


failed = False
for level, build in enumerate([balcony, carport]):
    for seed in range(3):
        empty, built = play(level, seed=seed), play(level, build, seed)
        ok = empty.phase == "lost" and built.phase == "won"
        failed = failed or not ok
        print(f"{'ok  ' if ok else 'FAIL'} {built.name} (seed {seed}): nothing built: {empty.phase}, built: {built.phase}")
    built.retry()  # and back to building
    assert built.phase == "build" and not built.loads
sys.exit(failed)
