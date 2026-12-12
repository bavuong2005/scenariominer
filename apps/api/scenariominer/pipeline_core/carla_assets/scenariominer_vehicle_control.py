"""Vehicle controller that ScenarioMiner assigns to every car in its CARLA scenarios (R40).

ScenarioRunner 0.9.16 loads this file through `ControllerAction` in the scenario Init. It looks for
the module next to the `.xosc`, and the class name must be the module name in CamelCase.

The behaviour matches ScenarioRunner's default `NpcVehicleControl` (PID `LocalPlanner`, throttle
limit 0.75), with two changes:

1. Brake limit 1.0 instead of `LocalPlanner`'s 0.3. With 0.3 the lead car of a hard-braking
   scenario brakes far less than the scenario asks.
2. Optional `speed_profile` property ("t:v t:v ..." in s and m/s, simulation time). ScenarioRunner's
   ChangeActorTargetSpeed hands the controller a step target and ignores the action's linear
   dynamics. With full brake available, the PID would then stop the car far harder than the
   scenario asks. With a profile, the target follows the same ramps esmini plays.

3. Single-gear drivetrain (Tesla Model 3 values). ScenarioMiner spawns every car as an Audi A2,
   whose body does not lock up when braking below ~5 m/s as the Model 3 does. The A2's 5-speed
   gearbox, however, drops into first gear right after ScenarioRunner sets the initial velocity
   and the car falls from ~11 to 5-6 m/s. The single gear removes that drop.

This file needs ScenarioRunner, the CARLA Python API and the `agents` package. The ScenarioMiner
API does not import it.
"""

import carla
from agents.navigation.local_planner import LocalPlanner
from srunner.scenariomanager.actorcontrols.basic_control import BasicControl
from srunner.scenariomanager.actorcontrols.npc_vehicle_control import NpcVehicleControl
from srunner.scenariomanager.timer import GameTime

DEFAULT_MAX_BRAKE = 1.0
# Tesla Model 3 drivetrain in CARLA 0.9.16: one gear, final ratio 9, torque in Nm over engine rpm.
SINGLE_GEAR = {"final_ratio": 9.0, "max_rpm": 15000.0, "gear_switch_time": 0.0}
SINGLE_GEAR_TORQUE = ((0.0, 743.0), (9000.0, 743.0), (9500.0, 660.0), (10400.0, 605.0),
                      (12500.0, 528.0), (15000.0, 502.0))


def use_single_gear(actor):
    """Replace the vehicle's gearbox and engine curve with a single-gear drivetrain."""
    physics = actor.get_physics_control()
    physics.forward_gears = [carla.GearPhysicsControl(ratio=1.0, down_ratio=0.0, up_ratio=0.0)]
    for name, value in SINGLE_GEAR.items():
        setattr(physics, name, value)
    physics.torque_curve = [carla.Vector2D(rpm, torque) for rpm, torque in SINGLE_GEAR_TORQUE]
    actor.apply_physics_control(physics)


def parse_profile(text):
    """"0.000:10.6 0.050:10.6 2.050:6.6" -> [(0.0, 10.6), ...], sorted by time. Bad input -> []."""
    knots = []
    try:
        for item in (text or "").split():
            t, v = item.split(":")
            knots.append((float(t), max(float(v), 0.0)))
    except ValueError:
        return []
    return sorted(knots, key=lambda knot: knot[0])


def speed_at(knots, t):
    """Piecewise-linear target speed at simulation time `t`; holds the first and last values."""
    if t <= knots[0][0]:
        return knots[0][1]
    for (ta, va), (tb, vb) in zip(knots, knots[1:]):
        if t <= tb:
            return va if tb <= ta else va + (vb - va) * (t - ta) / (tb - ta)
    return knots[-1][1]


class ScenariominerVehicleControl(NpcVehicleControl):
    """`NpcVehicleControl` with property `max_brake` and an optional `speed_profile`."""

    def __init__(self, actor, args=None):
        BasicControl.__init__(self, actor)
        use_single_gear(self._actor)
        args = args or {}
        try:
            max_brake = float(args.get("max_brake", DEFAULT_MAX_BRAKE))
        except (TypeError, ValueError):
            max_brake = DEFAULT_MAX_BRAKE
        self._max_brake = min(max(max_brake, 0.0), 1.0)
        self._speed_profile = parse_profile(args.get("speed_profile"))
        self._local_planner = LocalPlanner(self._actor, opt_dict={
            "target_speed": self._target_speed * 3.6,
            "lateral_control_dict": self._args,
            "max_brake": self._max_brake,
        })
        if self._waypoints:
            self._update_plan()
        self._brake_lights_active = False

    def run_step(self):
        if self._speed_profile:
            # Storyboard speed actions still arrive through update_target_speed; the profile replaces
            # their step target with the ramp they describe.
            self._target_speed = speed_at(self._speed_profile, GameTime.get_time())
        super().run_step()
