import asyncio
import random
import time
from datetime import datetime
from typing import ClassVar, Mapping, Optional, Sequence, Tuple
from zoneinfo import ZoneInfo

from typing_extensions import Self
from viam.components.arm import Arm
from viam.components.generic import Generic as GenericComponent
from viam.proto.app.robot import ComponentConfig
from viam.proto.common import ResourceName
from viam.proto.component.arm import JointPositions
from viam.resource.base import ResourceBase
from viam.resource.easy_resource import EasyResource
from viam.resource.types import Model, ModelFamily
from viam.services.generic import Generic
from viam.utils import ValueTypes, struct_to_dict

# Joint 0 angles that lay an arm toward each neighbor, as the camera sees it.
LEFT, DOWN, RIGHT, UP = 0, 90, 180, -90

# Joints 1 to 5 for an arm laid flat along the wall,
# and for an arm pointing straight out at the camera.
LAID = [100, 170, 0, 0, 0]
UPRIGHT = [0, 170, 0, 0, 0]

# Every joint at zero: where the arms start.
HOME = [0, 0, 0, 0, 0, 0]

# How far, in degrees, a joint may be from its target for `run` to pass.
JOINT_TOLERANCE = 1.0

SHAPES = {
    "0": [RIGHT, DOWN, UP, DOWN, UP, LEFT],
    "1": [None, DOWN, None, DOWN, None, None],
    "2": [RIGHT, DOWN, RIGHT, None, UP, LEFT],
    "3": [RIGHT, DOWN, RIGHT, DOWN, None, LEFT],
    "4": [DOWN, DOWN, RIGHT, DOWN, None, None],
    "5": [DOWN, LEFT, RIGHT, DOWN, None, LEFT],
    "6": [DOWN, LEFT, RIGHT, DOWN, UP, LEFT],
    "7": [RIGHT, DOWN, None, DOWN, None, None],
    "8": [RIGHT, DOWN, UP, DOWN, UP, LEFT],  # a 0; the fill bar adds the middle
    "9": [RIGHT, DOWN, UP, LEFT, RIGHT, UP],
    " ": [None, None, None, None, None, None],
}

# The seconds block, and where it starts each drop, in meters.
SECONDS_BLOCK = "seconds-block"
DROP_X = (-2.6, 2.6)
DROP_Y = -1.1
DROP_Z = 3.0

# The world component's default name.
DEFAULT_WORLD = "sim-world"

# Where each digit's fill bar goes for an 8.
FILL_X = {1: -2.125, 2: -0.875, 3: 0.875, 4: 2.125}


def digit(n):
    """Digit n's six arms in order, its fill bar, and where the bar goes for an 8."""
    return {
        "arms": [f"d{n}-arm-{i}" for i in range(1, 7)],
        "fill": f"d{n}-fill",
        "fill_position": [FILL_X[n], -0.03, 1.253],
    }


# The digits on the wall, from left to right.
DIGITS = [digit(1), digit(2), digit(3), digit(4)]
ARM_NAMES = [name for d in DIGITS for name in d["arms"]]
FILLS = [d["fill"] for d in DIGITS]


async def move(arm, joints):
    await arm.move_to_joint_positions(JointPositions(values=joints))


def angle_error(actual, target):
    """The smallest difference between two angles in degrees, so -90 matches 270."""
    return abs((actual - target + 180) % 360 - 180)


def clock_text(zone):
    """The time now as the wall shows it, such as ' 9:05' or '12:30'."""
    now = datetime.now(zone)
    hour = now.hour % 12 or 12
    return f"{hour:>2}:{now.minute:02}"


def segments_for(chars):
    """Map each arm that draws a segment of chars to the direction it points."""
    segments = {}
    for d, char in zip(DIGITS, chars):
        for name, direction in zip(d["arms"], SHAPES[char]):
            if direction is not None:
                segments[name] = direction
    return segments


def characters(text):
    """The characters of text, one per digit, or a ValueError if it can't be shown."""
    chars = text.replace(":", "")
    if len(chars) != len(DIGITS) or any(c not in SHAPES for c in chars):
        raise ValueError(f"Can't show {text!r} on {len(DIGITS)} digits.")
    return chars


class RobotArmClockModel(Generic, EasyResource):
    MODEL: ClassVar[Model] = Model(
        ModelFamily("hackathons", "robot-arm-clock"), "robot-arm-clock-model"
    )

    world: GenericComponent
    arms: dict
    timezone: Optional[str]
    clock_task: Optional[asyncio.Task]
    showing: Optional[str]
    lock: asyncio.Lock

    @classmethod
    def new(
        cls, config: ComponentConfig, dependencies: Mapping[ResourceName, ResourceBase]
    ) -> Self:
        resource = super().new(config, dependencies)
        attrs = struct_to_dict(config.attributes)

        world_name = attrs.get("world") or DEFAULT_WORLD
        resource.world = dependencies[GenericComponent.get_resource_name(world_name)]
        resource.arms = {
            name: dependencies[Arm.get_resource_name(name)] for name in ARM_NAMES
        }
        resource.timezone = attrs.get("timezone") or None
        resource.clock_task = None
        resource.showing = None
        resource.lock = asyncio.Lock()

        if attrs.get("autostart"):
            resource.start_clock()
        return resource

    @classmethod
    def validate_config(
        cls, config: ComponentConfig
    ) -> Tuple[Sequence[str], Sequence[str]]:
        attrs = struct_to_dict(config.attributes)
        tz = attrs.get("timezone")
        if tz:
            ZoneInfo(tz)  # raises if the time zone name is wrong
        world_name = attrs.get("world") or DEFAULT_WORLD
        return [world_name] + ARM_NAMES, []

    # ---- clock logic ----

    def zone(self):
        return ZoneInfo(self.timezone) if self.timezone else None

    async def raise_arms(self):
        """Point every arm at the camera without turning it, so none sweeps the wall."""
        raises = []
        for arm in self.arms.values():
            joints = await arm.get_joint_positions()
            raises.append(move(arm, [joints.values[0]] + UPRIGHT))
        await asyncio.gather(*raises)

    async def show(self, text):
        """Draw text on the wall, one character per digit."""
        chars = characters(text)
        async with self.lock:
            segments = segments_for(chars)
            # Take away every fill bar, so no arm lands on one.
            await self.world.do_command({"command": "park_props", "props": FILLS})
            # 1. Raise every arm to point at the camera, without turning it.
            await self.raise_arms()
            # 2. Turn the arms that draw segments while they're upright.
            await asyncio.gather(
                *[move(self.arms[n], [d] + UPRIGHT) for n, d in segments.items()]
            )
            # 3. Lay them down.
            await asyncio.gather(
                *[move(self.arms[n], [d] + LAID) for n, d in segments.items()]
            )
            # Put a fill bar in the middle of each 8.
            for d, char in zip(DIGITS, chars):
                if char == "8":
                    await self.world.do_command(
                        {
                            "command": "set_prop_pose",
                            "prop": d["fill"],
                            "position": d["fill_position"],
                            "orientation_wxyz": [1, 0, 0, 0],
                        }
                    )
            self.showing = text

    async def check_shown(self, text):
        """Compare every arm with where it should be for text.

        Returns the largest joint error in degrees and the arms that missed.
        """
        segments = segments_for(characters(text))
        names = list(self.arms)
        readings = await asyncio.gather(
            *[self.arms[n].get_joint_positions() for n in names]
        )
        worst = 0.0
        missed = []
        for name, joints in zip(names, readings):
            actual = list(joints.values)
            if name in segments:
                target = [segments[name]] + LAID
                errors = [angle_error(a, t) for a, t in zip(actual, target)]
            else:
                # An arm that draws nothing only has to be upright, any way round.
                errors = [angle_error(a, t) for a, t in zip(actual[1:], UPRIGHT)]
            err = max(errors, default=0.0)
            worst = max(worst, err)
            if err > JOINT_TOLERANCE:
                missed.append(name)
        return worst, missed

    async def clock_loop(self):
        """Show the time, redraw it when the minute changes, and drop the seconds block."""
        seconds = asyncio.create_task(self.drop_seconds())
        shown = None
        try:
            while True:
                text = clock_text(self.zone())
                if text != shown:
                    try:
                        await self.show(text)
                        shown = text
                        self.logger.info(f"Showing {text}")
                    except Exception as err:
                        self.logger.warning(f"Couldn't show {text}: {err}")
                await asyncio.sleep(1)
        finally:
            seconds.cancel()

    async def drop_seconds(self):
        """Drop the seconds block from a random spot at the start of every second."""
        while True:
            await asyncio.sleep(1 - time.time() % 1)
            try:
                await self.drop_block()
            except Exception as err:
                self.logger.warning(f"Couldn't drop {SECONDS_BLOCK}: {err}")

    async def drop_block(self):
        await self.world.do_command(
            {
                "command": "set_prop_pose",
                "prop": SECONDS_BLOCK,
                "position": [random.uniform(*DROP_X), DROP_Y, DROP_Z],
                "orientation_wxyz": [1, 0, 0, 0],
            }
        )

    def start_clock(self):
        if self.clock_task is None or self.clock_task.done():
            self.clock_task = asyncio.create_task(self.clock_loop())

    async def stop_clock(self):
        if self.clock_task and not self.clock_task.done():
            self.clock_task.cancel()
            try:
                await self.clock_task
            except asyncio.CancelledError:
                pass
        self.clock_task = None

    def running(self):
        return self.clock_task is not None and not self.clock_task.done()

    # ---- reset and run ----

    async def reset(self):
        """Stop the clock, put the props away and send every arm home."""
        started = time.monotonic()
        await self.stop_clock()
        async with self.lock:
            await self.world.do_command(
                {"command": "park_props", "props": FILLS + [SECONDS_BLOCK]}
            )
            # Raise first, so no arm drags across the wall on its way home.
            await self.raise_arms()
            await asyncio.gather(*[move(arm, HOME) for arm in self.arms.values()])
            self.showing = None
        return {
            "reset": True,
            "running": False,
            "run_time_s": round(time.monotonic() - started, 3),
        }

    async def run_once(self):
        """Show the current time once, drop the seconds block once, and check it."""
        started = time.monotonic()
        await self.stop_clock()  # so the clock doesn't draw over it
        text = clock_text(self.zone())
        metrics = {"text": text}
        try:
            await self.show(text)
            metrics["show_time_s"] = round(time.monotonic() - started, 3)
            await self.drop_block()
            worst, missed = await self.check_shown(text)
        except Exception as err:
            self.logger.warning(f"run failed showing {text}: {err}")
            metrics["run_time_s"] = round(time.monotonic() - started, 3)
            return {
                "passed": False,
                "summary": f"Couldn't show {text.strip()}: {err}",
                "metrics": metrics,
            }

        chars = characters(text)
        metrics.update(
            {
                "run_time_s": round(time.monotonic() - started, 3),
                "arms_checked": len(self.arms),
                "segments_drawn": len(segments_for(chars)),
                "fill_bars_placed": chars.count("8"),
                "max_joint_error_deg": round(worst, 3),
                "arms_off_target": missed,
            }
        )
        passed = not missed
        if passed:
            summary = f"Showed {text.strip()} in {metrics['run_time_s']}s."
        else:
            summary = (
                f"Showed {text.strip()} but {len(missed)} arm(s) are more than "
                f"{JOINT_TOLERANCE} deg off target."
            )
        return {"passed": passed, "summary": summary, "metrics": metrics}

    # ---- Viam API ----

    async def do_command(
        self,
        command: Mapping[str, ValueTypes],
        *,
        timeout: Optional[float] = None,
        **kwargs,
    ) -> Mapping[str, ValueTypes]:
        cmd = command.get("command")
        if cmd == "start":
            self.start_clock()
            return {"running": True}
        if cmd == "stop":
            await self.stop_clock()
            return {"running": False}
        if cmd == "show":
            text = str(command.get("text", ""))
            await self.stop_clock()  # so the clock doesn't draw over it
            await self.show(text)
            return {"showing": text}
        if cmd == "status":
            return await self.get_status()
        if cmd == "reset":
            return await self.reset()
        if cmd == "run":
            return await self.run_once()
        raise ValueError(
            f"Unknown command {cmd!r}. Use start, stop, show, status, reset or run."
        )

    async def get_status(
        self, *, timeout: Optional[float] = None, **kwargs
    ) -> Mapping[str, ValueTypes]:
        return {"running": self.running(), "showing": self.showing or ""}

    async def close(self):
        await self.stop_clock()
