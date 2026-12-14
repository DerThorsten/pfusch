"""pfusch: you are a construction worker who never fixes anything properly.

    pixi run game      # desktop
    pixi run serve     # browser

`Game` is the physics (no window), `App` the window, input and drawing. The levels are in
levels.py, what arrives in the test in loads.py, how it all looks in draw.py.
World units are meters, y up.
"""

import math
import random

import levels
import loads
import pyb2d3 as b2d

STEP = 1 / 60
PLANK_LENGTH = 3.0  # the longest plank
PLANK_HALF = 0.12  # half of a plank's width
REACH = 0.25  # how close a nail / glue / foam has to be to a body
BREAK_STEPS = 6  # steps in a row a joint has to be overloaded to break

BURN_TIME = dict(plank=5.0, foam=1.5, crate=4.0)  # what burns away, and after how many seconds
FIRE_REACH = 0.3  # how far a fire jumps: everything can catch fire

# fasteners: what they are and when they break (force in N, torque in Nm)
NAIL = dict(force_threshold=400.0)  # holds a lot, but is a hinge
GLUE = dict(force_threshold=250.0, torque_threshold=120.0)  # stiff, but brittle
STICKY = dict(  # bauschaum: soft and weak
    force_threshold=60.0,
    torque_threshold=30.0,
    linear_hertz=8.0,
    angular_hertz=8.0,
    linear_damping_ratio=1.0,
    angular_damping_ratio=1.0,
)


class Game:
    def __init__(self, level=0):
        self.world = b2d.World(gravity=(0, -10))
        self.bodies = []
        self.held = None  # (bodies, where the pointer was) while they are moved
        self.phase = "build"  # build -> test -> won / lost
        self.time_left = 0.0
        self.saved = None  # (snapshot, bodies, stock) from before the test
        self.cooldown = 0.0
        self.strain = {}  # joint id -> steps in a row over its limit
        self.loads = []  # of what has arrived in the test: the bodies that have to stay up
        self.queue = []  # what is still to come
        self.grill = None  # the bowl of the grill: it sets things on fire when it tips over
        self.burning = {}  # body -> seconds it has been burning
        self.zone = None
        self.level = level
        levels.LEVELS[level](self)  # the scene, and what the level sets (see levels.py)

    # building blocks
    def body(
        self, name, position, geometry, density=1.0, angle=0.0, static=False, group=0, friction=0.7, rolling=0.0, damping=0.0
    ):
        """name: what it is (draw.py draws it by that; box2d keeps 10 letters of it).
        geometry: a shape or a list of them.
        group: bodies with the same negative group do not collide with each other."""
        body = self.world.create_body(
            position=position,
            rotation=angle,
            name=name,
            linear_damping=damping,
            type=b2d.BodyType.STATIC if static else b2d.BodyType.DYNAMIC,
        )
        material = b2d.surface_material(friction=friction, rolling_resistance=rolling)
        shape_def = b2d.shape_def(density=density, material=material, filter=b2d.make_filter(group_index=group))
        body.create_shapes(shape_def, geometry if isinstance(geometry, list) else [geometry])
        self.bodies.append(body)
        return body

    def weld(self, a, b, point, settings):
        """Glue a and b together at point, as they are."""
        frame_b = b2d.transform(b.local_point(point), b2d.make_rot(a.angle - b.angle))
        return self.world.create_weld_joint(
            a, b, local_frame_a=b2d.transform(a.local_point(point)), local_frame_b=frame_b, **settings
        )

    def near(self, point, reach=REACH):
        """The bodies not further than reach from point, the closest first."""
        found = []

        def visit(shape):
            distance = math.dist(shape.closest_point(point), point)
            if distance <= reach:
                found.append((distance, shape.body))
            return True

        box = b2d.aabb((point[0] - reach, point[1] - reach), (point[0] + reach, point[1] + reach))
        self.world.overlap_aabb(box, visit)
        found.sort(key=lambda item: item[0])
        return [body for _, body in found]

    def connected(self, body):
        """body and all that is fastened to it, or None if that is stuck to the wall or the ground."""
        group, todo = [body], [body]
        while todo:
            for joint in todo.pop().joints:
                for other in (joint.body_a, joint.body_b):
                    if other.type != b2d.BodyType.DYNAMIC:
                        return None
                    if other not in group:
                        group.append(other)
                        todo.append(other)
        return group

    def solid(self, points, radius=0.0):
        """Is there ground or wall at the shape with these corners? Nothing can be put into them."""
        kinds = []
        self.world.overlap_shape(b2d.make_proxy(points, radius), lambda shape: kinds.append(shape.body.type) or True)
        return b2d.BodyType.STATIC in kinds

    def in_solid(self, body):
        """Is body in the ground or the wall? Just touching them is fine."""
        shape = body.shapes[0]
        if isinstance(shape, b2d.CircleShape):
            return self.solid([body.world_point(shape.circle.center)], shape.circle.radius - 0.03)
        polygon = shape.polygon
        inner = [(x - math.copysign(0.03, x), y - math.copysign(0.03, y)) for x, y in polygon.vertices[: polygon.count]]
        return self.solid([body.world_point(v) for v in inner])

    # tools
    def grab(self, point, reach=REACH):
        """Pick up what is at point, with all that is fastened to it. Returns False if there is nothing.

        What hangs on the wall or the ground stays where it is."""
        bodies = [b for b in self.near(point, reach) if b.type == b2d.BodyType.DYNAMIC]
        for body in bodies:
            group = self.connected(body)
            if group:
                self.held = (group, point)
                break
        return bool(bodies)

    def shift(self, bodies, dx, dy):
        for body in bodies:
            position = body.position
            body.set_transform((position.x + dx, position.y + dy), body.rotation)

    def move(self, point):
        if self.held:
            group, (x, y) = self.held
            dx, dy = point[0] - x, point[1] - y
            self.shift(group, dx, dy)
            if any(self.in_solid(body) for body in group):
                self.shift(group, -dx, -dy)
            else:
                self.held = (group, point)

    def cut(self, origin, tip):
        """tip, or where the plank from origin to tip has to end: what is in the ground or the wall
        is cut off, so that the plank just touches them."""
        length = max(math.dist(origin, tip), 1e-6)
        ux, uy = (tip[0] - origin[0]) / length, (tip[1] - origin[1]) / length
        for shape in self.solids:
            hit = shape.cast_ray(origin, (tip[0] - origin[0], tip[1] - origin[1]))
            if hit.hit and 0 < hit.fraction < 1:
                # a plank that comes in at an angle hits with its corner first
                straight = abs(ux * hit.normal.x + uy * hit.normal.y)
                corner = PLANK_HALF * math.sqrt(max(0.0, 1 - straight * straight)) / max(straight, 0.2)
                length = hit.fraction * length - corner
                tip = (origin[0] + ux * length, origin[1] + uy * length)
        return tip

    def plank_ends(self, start, end):
        """Where the plank drawn from start to end is: not longer than PLANK_LENGTH, cut at ground and wall."""
        scale = min(1.0, PLANK_LENGTH / max(math.dist(start, end), 1e-6))
        end = (start[0] + (end[0] - start[0]) * scale, start[1] + (end[1] - start[1]) * scale)
        end = self.cut(start, end)
        return self.cut(end, start), end

    def plank(self, start, end):
        """A plank from start to end. Roughly."""
        start, end = self.plank_ends(start, end)
        length = math.dist(start, end)
        if length < 0.4 or not self.stock["plank"]:
            return
        angle = math.atan2(end[1] - start[1], end[0] - start[0])
        center = ((start[0] + end[0]) / 2, (start[1] + end[1]) / 2)
        # crooked if there is room for it, else as drawn, else not at all
        for length, angle in [(length * random.uniform(0.93, 1.05), angle + random.uniform(-0.05, 0.05)), (length, angle)]:
            # planks cross each other (group), so they can be nailed into a framework
            body = self.body("plank", center, b2d.box(length / 2, PLANK_HALF), density=0.4, angle=angle, group=-1)
            if not self.in_solid(body):
                self.stock["plank"] -= 1
                return
            self.bodies.remove(body)
            body.destroy()

    def plank_fits(self, start, end):
        """Can the plank from start to end be placed, as it is drawn?"""
        start, end = self.plank_ends(start, end)
        (ax, ay), (bx, by) = start, end
        length = max(math.dist(start, end), 1e-6)
        ux, uy = (bx - ax) / length, (by - ay) / length  # along the plank
        ax, ay, bx, by = ax + ux * 0.05, ay + uy * 0.05, bx - ux * 0.05, by - uy * 0.05  # touching is fine
        nx, ny = -uy * (PLANK_HALF - 0.03), ux * (PLANK_HALF - 0.03)  # across the plank
        return not self.solid([(ax + nx, ay + ny), (ax - nx, ay - ny), (bx - nx, by - ny), (bx + nx, by + ny)])

    def fasten(self, point, tool):
        """Nail or glue the bodies at point to each other. Nothing holds in the wall or the ground."""
        bodies = [b for b in self.near(point) if b.type == b2d.BodyType.DYNAMIC]
        if len(bodies) < 2 or not self.stock[tool]:
            return
        self.stock[tool] -= 1
        for other in bodies[1:]:
            if tool == "glue":
                self.weld(bodies[0], other, point, GLUE)
            else:
                self.world.create_revolute_joint(
                    bodies[0],
                    other,
                    local_anchor_a=bodies[0].local_point(point),
                    local_anchor_b=other.local_point(point),
                    **NAIL,
                )

    def spray(self, point, dt):
        """Bauschaum: blobs that stick to whatever is there."""
        self.cooldown -= dt
        if self.cooldown > 0 or not self.stock["foam"]:
            return
        point = (point[0] + random.uniform(-0.05, 0.05), point[1] + random.uniform(-0.05, 0.05))
        if self.solid([point], 0.1):
            return
        self.cooldown = 0.05
        self.stock["foam"] -= 1
        touching = self.near(point, 0.2)[:3]
        blob = self.body("foam", point, b2d.circle(radius=0.14), density=0.2)
        for other in touching:
            self.weld(blob, other, point, STICKY)

    # the test
    def test(self):
        self.held = None
        self.saved = (self.world.get_snapshot(), list(self.bodies), dict(self.stock))
        if self.zone:  # it was only there to keep the place free (retry brings it back)
            self.bodies.remove(self.zone)
            self.zone.destroy()
        self.queue = list(self.schedule)
        self.phase = "test"
        self.time_left = self.hold_time
        self.elapsed = 0.0  # since the test started

    def retry(self):
        """Back to how it was before the test."""
        snapshot, self.bodies, self.stock = self.saved
        self.world.restore_from_snapshot(snapshot)
        self.loads, self.queue, self.grill, self.burning = [], [], None, {}
        self.phase = "build"

    def hot_spots(self, body):
        """Where body burns: along it if it is long, else at its center."""
        if body.name in ("plank", "deck", "roof"):
            hx = float(body.shapes[0].polygon.vertices[2][0])
            count = max(2, round(hx / 0.3))
            points = [body.world_point((hx * (2 * i / count - 1), 0)) for i in range(count + 1)]
        else:
            points = [body.position]
        return [(point.x, point.y) for point in points]

    def burn(self, dt):
        """The grill tipped over: all that is close to a fire catches fire. Wood and foam are gone after a while."""
        if self.grill and self.grill not in self.burning and abs(self.grill.angle) > 0.9:
            self.burning[self.grill] = 0.0
        for body, seconds in list(self.burning.items()):
            self.burning[body] = seconds + dt
            if seconds + dt > BURN_TIME.get(body.name, math.inf):
                del self.burning[body]
                if body in self.loads:  # burnt is not fallen
                    self.loads.remove(body)
                self.bodies.remove(body)
                body.destroy()
                continue
            if int(seconds * 4) != int((seconds + dt) * 4):  # it jumps over 4 times a second
                reach = FIRE_REACH + (0.4 if body is self.grill else 0)
                for point in self.hot_spots(body):
                    for other in self.near(point, reach):
                        if other.type == b2d.BodyType.DYNAMIC:
                            self.burning.setdefault(other, 0.0)

    def step(self, dt=STEP):
        if self.phase == "build":  # nothing moves until the test
            return
        self.world.step(dt, 4)
        strain = {}  # a joint breaks when it is overloaded for a while, not at every bump
        for event in self.world.get_joint_events().events():
            joint = event.joint
            strain[joint.id] = self.strain.get(joint.id, 0) + 1
            if strain[joint.id] >= BREAK_STEPS:
                joint.destroy()
        self.strain = strain
        self.elapsed += dt
        # it goes on when all has come down: the rest still arrives
        while self.queue and self.queue[0][0] <= self.elapsed:
            _, name, x, y = self.queue.pop(0)
            body = loads.BUILDERS[name](self, x, y)
            if body:  # it has to stay up
                self.loads.append(body)
            if name == "grill":
                self.grill = body
        self.burn(dt)
        if self.phase == "test":
            self.time_left = max(0.0, self.time_left - dt)
            velocity = self.main.linear_velocity
            calm = math.hypot(velocity.x, velocity.y) < 0.05 and abs(self.main.angular_velocity) < 0.05
            if min(body.position.y for body in [self.main] + self.loads) < self.lose_y:
                self.phase = "lost"
            elif self.time_left <= 0 and calm:  # not while it is still coming down
                self.phase = "won"


TOOLS = [("Move", "grab"), ("Plank", "plank"), ("Nailgun", "nail"), ("Glue", "glue"), ("Bauschaum", "foam")]
MESSAGES = {  # the lines of the banner and its color
    "won": (["Passt scho!", "It holds. Somehow."], (52, 140, 66, 235)),
    "lost": (["Pfusch!", "That was it."], (196, 56, 50, 235)),
}
BAR = 72  # height of the toolbar in pixels


class App:
    def __init__(self):
        import draw
        import praylib as pr

        self.pr, self.draw = pr, draw
        if not pr.is_web():
            pr.set_config_flags(pr.FLAG_WINDOW_RESIZABLE | pr.FLAG_MSAA_4X_HINT)  # smooth edges
        pr.init_window(1000, 640, "pfusch")
        pr.set_target_fps(60)
        self.camera = pr.Camera2D(rotation=0)
        self.tool = "grab"
        self.acting = None  # the tool of the press that is going on
        self.start = None  # where a plank starts
        self.position = (0, 0)  # of the mouse / the finger, in pixels
        self.pressed_at = (0, 0)  # where it went down
        self.was_down = False
        self.locked = False  # after a two finger gesture, until all fingers are up
        self.pinch = None  # (center, distance) of the two fingers in the last frame
        self.lag = 0.0
        self.time = 0.0
        self.new_game(0)

    def new_game(self, level=None):
        """Start the level again, or another one."""
        pr = self.pr
        self.game = Game(self.game.level if level is None else level)
        self.acting = None
        x, y, view_width, view_height = self.game.view
        width, height = pr.get_screen_width(), pr.get_screen_height()
        self.camera.zoom = min(width / view_width, (height - BAR) / view_height)
        self.camera.target = (x, -y)

    def level_buttons(self):
        """(rectangle, level) of the level selector, top left."""
        return [((8 + 46 * i, 100, 40, 36), i) for i in range(len(levels.LEVELS))]

    # camera: the world is drawn with y flipped, one unit is one meter
    def to_world(self, position):
        world = self.pr.get_screen_to_world_2d(position, self.camera)
        return world.x, -world.y

    def pan(self, dx, dy):
        camera = self.camera
        camera.target = (camera.target.x - dx / camera.zoom, camera.target.y - dy / camera.zoom)

    def zoom(self, position, factor):
        """Zoom, the world stays where it is at position."""
        camera, pr = self.camera, self.pr
        before = pr.get_screen_to_world_2d(position, camera)
        camera.zoom = min(max(camera.zoom * factor, 12), 250)
        after = pr.get_screen_to_world_2d(position, camera)
        camera.target = (camera.target.x + before.x - after.x, camera.target.y + before.y - after.y)

    def move_camera(self):
        """Two fingers, the wheel, the right or middle button. Returns True in a two finger gesture."""
        pr = self.pr
        wheel = pr.get_mouse_wheel_move()
        if wheel:
            self.zoom(pr.get_mouse_position(), 1.1**wheel)
        if pr.is_mouse_button_down(pr.MOUSE_BUTTON_RIGHT) or pr.is_mouse_button_down(pr.MOUSE_BUTTON_MIDDLE):
            delta = pr.get_mouse_delta()
            self.pan(delta.x, delta.y)
        if pr.get_touch_point_count() < 2:
            self.pinch = None
            return False
        a, b = pr.get_touch_position(0), pr.get_touch_position(1)
        center, distance = ((a.x + b.x) / 2, (a.y + b.y) / 2), math.dist((a.x, a.y), (b.x, b.y))
        if self.pinch:
            old_center, old_distance = self.pinch
            self.pan(center[0] - old_center[0], center[1] - old_center[1])
            if old_distance > 1:
                self.zoom(center, distance / old_distance)
        self.pinch = (center, distance)
        return True

    # input: one finger or the left mouse button
    def cancel(self):
        self.game.held = None
        self.acting = None

    def buttons(self):
        """(rectangle, label, tool, stock) of the toolbar: the tools and Test / Retry / New."""
        pr = self.pr
        width, top = pr.get_screen_width(), pr.get_screen_height() - BAR
        size = width / (len(TOOLS) + 2.5)
        result = []
        for i, (label, tool) in enumerate(TOOLS):
            result.append(((i * size, top, size, BAR), label, tool, self.game.stock.get(tool)))
        action = ("Test", "test") if self.game.phase == "build" else ("Retry", "retry")
        if self.game.phase == "won" and self.game.level + 1 < len(levels.LEVELS):
            action = ("Next level", "next")
        result.append(((len(TOOLS) * size, top, size * 1.5, BAR), *action, None))
        result.append(((width - size, top, size, BAR), "New", "new", None))
        return result

    def click_toolbar(self, position):
        for (x, y, w, h), _, tool, _ in self.buttons():
            if x <= position[0] < x + w:
                if tool in ("test", "retry"):
                    self.action()
                elif tool == "next":
                    self.new_game(self.game.level + 1)
                elif tool == "new":
                    self.new_game()
                else:
                    self.tool = tool

    def action(self):
        self.cancel()
        if self.game.phase == "build":
            self.game.test()
        else:
            self.game.retry()

    def handle_input(self, dt):
        pr, game = self.pr, self.game
        for i, (_, tool) in enumerate(TOOLS):
            if pr.is_key_pressed(pr.KEY_ONE + i):
                self.tool = tool
        if pr.is_key_pressed(pr.KEY_SPACE):
            self.action()

        touches = pr.get_touch_point_count()
        down = touches == 1 or pr.is_mouse_button_down(pr.MOUSE_BUTTON_LEFT)
        if self.move_camera():
            self.cancel()
            self.locked = True
        if self.locked:
            self.locked = down or touches > 0
            self.was_down = False
            return
        before = self.position
        if down:
            position = pr.get_touch_position(0) if touches else pr.get_mouse_position()
            self.position = (position.x, position.y)
        point = self.to_world(self.position)
        pressed, released = down and not self.was_down, self.was_down and not down
        self.was_down = down

        if pressed:
            level = [level for (x, y, w, h), level in self.level_buttons() if x <= self.position[0] < x + w and y <= self.position[1] < y + h]
            if level:
                self.new_game(level[0])
            elif self.position[1] >= pr.get_screen_height() - BAR:
                self.click_toolbar(self.position)
            else:
                self.acting = self.tool if game.phase == "build" else "pan"
                self.start = point
                if self.acting == "grab":
                    # easy to hit, also zoomed out and with a finger
                    if not game.grab(point, max(REACH, 24 / self.camera.zoom)):
                        self.acting = "pan"  # nothing there: the drag moves the camera
                self.pressed_at = self.position
        elif down and self.acting in ("nail", "glue") and math.dist(self.position, self.pressed_at) > 8:
            self.acting = "pan"  # a tap fastens, a drag moves the camera
        elif down and self.acting == "pan":
            self.pan(self.position[0] - before[0], self.position[1] - before[1])
        if down and self.acting == "grab":
            game.move(point)
        if down and self.acting == "foam":
            game.spray(point, dt)
        if released:
            if self.acting == "plank":
                game.plank(self.start, point)
            elif self.acting in ("nail", "glue"):
                game.fasten(point, self.acting)
            self.cancel()

    def frame(self, dt):
        pr, draw = self.pr, self.draw
        width, height = pr.get_screen_width(), pr.get_screen_height()
        self.camera.offset = (width / 2, (height - BAR) / 2)
        self.handle_input(dt)
        game = self.game
        self.time += dt
        self.lag = min(self.lag + dt, 0.1)
        while self.lag >= STEP:
            self.lag -= STEP
            game.step()

        with pr.drawing_ctx():
            draw.sky(width, height)
            with pr.mode_2d_ctx(self.camera):
                draw.world(game, self.time)
                if self.acting == "plank":
                    start, end = game.plank_ends(self.start, self.to_world(self.position))
                    draw.plank_preview(start, end, game.plank_fits(start, end), 2 * PLANK_HALF)
            if game.phase == "test":
                draw.banner([f"Hold on ... {game.time_left:.1f}"], width, progress=1 - game.time_left / game.hold_time)
            elif game.phase == "build":
                draw.banner(game.text, width)
            else:
                lines, color = MESSAGES[game.phase]
                draw.banner(lines, width, color)
            draw.level_selector(self.level_buttons(), game.level)
            draw.toolbar(self.buttons(), self.tool, BAR)


if __name__ == "__main__":
    import praylib

    praylib.set_main_loop_callback(App().frame)
