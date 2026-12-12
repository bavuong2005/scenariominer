"""Opt-in, conservative roadside dressing. No CARLA import at module scope."""

import hashlib
import json
import math
import random
import re
import time
from pathlib import Path


def daylight_weather(weather):
    """Apply a consistent warm clear-sky lighting throughout source-road review."""
    weather.sun_altitude_angle = 15.0
    weather.sun_azimuth_angle = 140.0
    weather.cloudiness = 22.0
    weather.scattering_intensity = 1.0
    weather.mie_scattering_scale = 0.003
    weather.rayleigh_scattering_scale = 0.0331
    return weather


def apron_config(carla, world, road, trajectory, *, catalog=None):
    """Decorate only ground-probed generated apron; never invent off-map terrain.

    Protect the full measured actor corridor and its visibility margin. esmini
    and CARLA world coordinates differ in handedness (y sign).
    """
    data = json.loads(Path(trajectory).read_text(encoding="utf-8"))
    entities = data["entities"]
    if not {"Ego", "Actor"} <= entities.keys():
        raise ValueError("Missing complete actor trajectories")
    exclusions = []
    for entity in entities.values():
        xs, ys = entity["x"], entity["y"]
        if len(xs) != len(ys) or len(xs) < 2:
            raise ValueError("Incomplete actor trajectory")
        exclusions.extend(dict(x=_number(x), y=-_number(y), radius=10) for x, y in zip(xs, ys))
    assets = catalog if catalog is not None else [
        dict(blueprint="static.prop.mesh", radius=2.0, support_radius=0.35, base_z=0.0,
             mesh_path="/Game/Carla/Static/Pole/StreetLights/Group1/SM_Streetlight2_group1.SM_Streetlight2_group1"),
        dict(blueprint="static.prop.mesh", radius=1.35, base_z=-0.23,
             mesh_path="/Game/Carla/Static/Vegetation/Bushes/SM_Hedge_01.SM_Hedge_01"),
        dict(blueprint="static.prop.mesh", radius=1.4, base_z=-0.04,
             mesh_path="/Game/Carla/Static/Vegetation/Bushes/SM_Bush_M_v1.SM_Bush_M_v1"),
        dict(blueprint="static.prop.cypresstree", radius=3.5, support_radius=0.3),
        dict(blueprint="static.prop.mesh", radius=3.15, support_radius=0.35, base_z=0.0,
             mesh_path="/Game/Carla/Static/Pole/StreetLights/Group3/SM_Streetlight2_group3.SM_Streetlight2_group3"),
        dict(blueprint="static.prop.mesh", radius=1.25, base_z=0.0,
             mesh_path="/Game/Carla/Static/Static/SM_StreetBench.SM_StreetBench"),
        dict(blueprint="static.prop.mesh", radius=1.9, base_z=-0.10,
             mesh_path="/Game/Carla/Static/Vegetation/Bushes/SM_Willow_Bush.SM_Willow_Bush"),
        dict(blueprint="static.prop.mesh", radius=1.0, support_radius=0.25, base_z=0.0,
             mesh_path="/Game/Carla/Static/Pole/SM_Lights/SM_parkLightV2.SM_parkLightV2"),
        dict(blueprint="static.prop.mesh", radius=1.5, base_z=-0.03,
             mesh_path="/Game/Carla/Static/Vegetation/Bushes/SM_Bush_M_v3.SM_Bush_M_v3"),
        dict(blueprint="static.prop.mesh", radius=0.8, base_z=0.0,
             mesh_path="/Game/Carla/Static/Vegetation/Grass/SM_Grass.SM_Grass"),
        dict(blueprint="static.prop.mesh", radius=3.65, support_radius=0.5, base_z=-0.72,
             mesh_path="/Game/Carla/Static/Vegetation/Bushes/SM_Bush_L_v1.SM_Bush_L_v1")]
    if not assets:
        raise ValueError("Empty visual catalog")
    road_map = world.get_map()
    strips = []
    # Bound placement to the actual camera/scenario region, not a 1500 m template.
    points = [(e["x"], e["y"]) for e in exclusions]
    ego = entities["Ego"]
    spectator = world.get_spectator()
    spectator.set_transform(carla.Transform(carla.Location(
        x=float(ego["x"][0]), y=-float(ego["y"][0]), z=15)))
    # Procedural road chunks must be streamed before ground projection. This
    # happens before ScenarioRunner, never while actors are being evaluated.
    if not world.get_settings().synchronous_mode:
        world.wait_for_tick(10)
    for candidate_index, wp in enumerate(sorted(
            road_map.generate_waypoints(12), key=lambda w: (w.road_id, w.lane_id, w.s))):
        if wp.is_junction or wp.get_right_lane() is not None:
            continue
        loc = wp.transform.location
        if min(math.hypot(loc.x - x, loc.y - y) for x, y in points) > 100:
            continue
        index = candidate_index % len(assets)
        radius = assets[index]["radius"]
        minimum_offset = wp.lane_width / 2 + max(8.1, radius + 6.15)
        right = wp.transform.get_right_vector()
        support = assets[index].get("support_radius", radius)
        # Search several supported roadside bands rather than rejecting an
        # entire cross-section when one offset conflicts with a nearby road.
        for extra in (0, 2, 4, 6, 8):
            offset = minimum_offset + extra
            x, y = loc.x + right.x * offset, loc.y + right.y * offset
            heights = []
            for dx, dy in ((0, 0), (support, support), (-support, support),
                           (support, -support), (-support, -support)):
                hit = world.ground_projection(carla.Location(x=x + dx, y=y + dy, z=loc.z + 5), 10)
                if hit is None or abs(hit.location.z - loc.z) > 0.3:
                    break
                heights.append(hit.location.z)
            if len(heights) != 5 or max(heights) - min(heights) > 0.1:
                continue
            strips.append(dict(asset=index, road_id=wp.road_id, lane_id=wp.lane_id,
                               s_start=wp.s, s_end=wp.s, offset=offset,
                               ground_z=heights[0], yaw_offset=-90))
    return dict(version=1, source_sha256=hashlib.sha256(Path(road).read_bytes()).hexdigest(),
                context_reviewed=True, max_assets=90, spacing=12, clearance=5,
                assets=assets, exclusions=exclusions, strips=strips)


def _number(value, minimum=-1e7, maximum=1e7):
    value = float(value)
    if not math.isfinite(value) or not minimum <= value <= maximum:
        raise ValueError("Invalid visual placement number")
    return value


def surroundings_plan(road_map, trajectory, existing=()):
    """Illustrative, bounded flat backdrop; never inferred real-world terrain.

    All footprints use enclosing discs, including intersections and corners.
    A separate substrate lies below the source road, not over its markings.
    """
    result = dict(version=1, mode="illustrative_flat", placements=[], skipped_reason=None)
    entities = trajectory.get("entities", {})
    points = []
    for name, entity in entities.items():
        xs, ys = entity.get("x", []), entity.get("y", [])
        if len(xs) < 2 or len(xs) != len(ys):
            result["skipped_reason"] = "incomplete_actor_paths"
            return result
        points.extend((_number(x), -_number(y)) for x, y in zip(xs, ys))
    if not {"Ego", "Actor"} <= entities.keys() or not points:
        result["skipped_reason"] = "missing_actor_paths"
        return result
    lanes = sorted(road_map.generate_waypoints(1), key=lambda w: (w.road_id, w.lane_id, w.s))
    if not lanes:
        result["skipped_reason"] = "missing_lane_samples"
        return result
    zs = [_number(w.transform.location.z) for w in lanes]
    if max(zs) - min(zs) > 0.1:
        result["skipped_reason"] = "nonflat_scene"
        return result
    low_x, high_x = min(x for x, y in points), max(x for x, y in points)
    low_y, high_y = min(y for x, y in points), max(y for x, y in points)
    scale = max(high_x - low_x, high_y - low_y) + 240
    if scale > 512:
        result["skipped_reason"] = "region_too_large"
        return result
    top = min(zs) - 0.2
    sub_x, sub_y = (low_x + high_x) / 2, (low_y + high_y) / 2
    half_scale = scale / 2
    result["substrate"] = dict(mesh_path="/Game/Carla/Static/Ground/GroundCube.GroundCube",
        x=sub_x, y=sub_y, z=top - half_scale, scale=scale)
    # Flat green lawn plane 2 cm above substrate (still 0.18 m below every road).
    # SM_roof_cover spans [-5*s, 0] in X/Y at scale s, so offset +2.5*s centers it.
    lawn_scale = scale / 5.0
    result["lawn"] = dict(mesh_path="/Game/Carla/Static/Building/Parking/SM_roof_cover.SM_roof_cover",
        x=sub_x + 2.5 * lawn_scale, y=sub_y + 2.5 * lawn_scale, z=top + 0.02, scale=lawn_scale)
    front_buildings = (
        ("Building/00_Opt/SM_House01_Opt.SM_House01_Opt", 8.1, 0.0),
        ("Building/00_Opt/SM_Block04_fixed_Opt.SM_Block04_fixed_Opt", 6.4, 0.09),
        ("Building/00_Opt/SM_House02_Opt.SM_House02_Opt", 6.4, -0.01),
        ("Building/00_Opt/SM_Apartment01_1_Opt.SM_Apartment01_1_Opt", 8.2, 0.50),
        ("Building/00_Opt/SM_House10_Opt.SM_House10_Opt", 6.2, -0.02),
        ("Building/00_Opt/SM_Block05_Opt.SM_Block05_Opt", 6.6, 0.01),
        ("Building/00_Opt/SM_House11_Opt.SM_House11_Opt", 6.9, 0.0),
    )
    back_buildings = (
        ("Building/00_Opt/SM_Block05_Opt.SM_Block05_Opt", 6.6, 0.01),
        ("Building/00_Opt/SM_Block01_fixed_Opt.SM_Block01_fixed_Opt", 12.7, 0.40),
        ("Building/00_Opt/SM_Block04_fixed_Opt.SM_Block04_fixed_Opt", 6.4, 0.09),
        ("Building/00_Opt/SM_Church01_Opt.SM_Church01_Opt", 10.8, -0.04),
        ("Building/00_Opt/SM_Mansion01_Opt.SM_Mansion01_Opt", 12.6, 0.06),
        ("Building/00_Opt/SM_Apartment01_1_Opt.SM_Apartment01_1_Opt", 8.2, 0.50),
    )
    foliage = (
        ("Vegetation/Trees/SM_Japanese_Maple_01.SM_Japanese_Maple_01", 11.0, 0.0),
        ("Vegetation/Bushes/SM_Bush_L_v1.SM_Bush_L_v1", 3.7, -0.72),
        ("Vegetation/Bushes/SM_Cypress_Bush.SM_Cypress_Bush", 3.4, -0.79),
        ("Vegetation/Bushes/SM_Bush_L_v3.SM_Bush_L_v3", 3.6, -0.72),
        ("Vegetation/Bushes/SM_Willow_Bush.SM_Willow_Bush", 1.9, -0.10),
    )
    lane_pts = [(w.transform.location.x, w.transform.location.y, w.lane_width / 2 + 16, w.transform.rotation.yaw)
                for w in lanes]
    step = 14
    candidates = []
    for gx in range(math.floor((low_x - 108) / step), math.ceil((high_x + 108) / step) + 1):
        x = gx * step
        for gy in range(math.floor((low_y - 108) / step), math.ceil((high_y + 108) / step) + 1):
            y = gy * step
            dist = min(math.hypot(x - px, y - py) for px, py in points)
            if dist <= 108:
                candidates.append((dist, gx, gy, x, y))
    # Fill radially outward from the scenario corridor so both sides of the
    # road and the forward sightline populate evenly before the budget is hit.
    candidates.sort()
    occupied = list(existing)
    for considered, (dist, _gx, _gy, x, y) in enumerate(candidates):
        if considered % 10 in (2, 6, 9):
            path, radius, base_z = foliage[considered % len(foliage)]
        elif dist >= 58:
            path, radius, base_z = back_buildings[considered % len(back_buildings)]
        else:
            path, radius, base_z = front_buildings[considered % len(front_buildings)]
        if abs(x - sub_x) + radius >= half_scale - 0.5 or abs(y - sub_y) + radius >= half_scale - 0.5:
            continue
        if any(math.hypot(x - px, y - py) <= max(26, radius + 10) for px, py in points):
            continue
        if any(math.hypot(x - lx, y - ly) <= radius + clear for lx, ly, clear, _ in lane_pts):
            continue
        if any(math.hypot(x - p["x"], y - p["y"]) <= radius + p["radius"] + 2 for p in occupied):
            continue
        nearest_yaw = min(lane_pts, key=lambda pt: math.hypot(x - pt[0], y - pt[1]))[3]
        yaw = nearest_yaw + (90.0 if considered % 4 == 1 else 0.0)
        placement = dict(mesh_path="/Game/Carla/Static/" + path, radius=radius,
            x=x, y=y, z=top + 0.01 - base_z, yaw=yaw)
        occupied.append(placement)
        result["placements"].append(placement)
        if len(result["placements"]) >= 110:
            return result
    return result


def plan(config, road_bytes, road_map):
    """Require reviewed terrain/visibility metadata; never infer land outside roads."""
    digest = hashlib.sha256(road_bytes).hexdigest()
    if config.get("version") != 1 or config.get("source_sha256") != digest:
        raise ValueError("Visual config version/source mismatch")
    if config.get("context_reviewed") is not True or not config.get("exclusions"):
        raise ValueError("Complete reviewed actor and visibility exclusions required")
    spacing = _number(config.get("spacing", 20), 5, 1000)
    clearance = _number(config.get("clearance", 5), 5, 100)
    budget = int(_number(config.get("max_assets", 80), 0, 200))
    assets = config["assets"]
    for asset in assets:
        if not asset["blueprint"].startswith("static.prop."):
            raise ValueError("Only reviewed static.prop blueprints allowed")
        _number(asset["radius"], 0.1, 100)
        if asset["blueprint"] == "static.prop.mesh":
            path = asset.get("mesh_path", "")
            if not re.fullmatch(
                    r"/Game/Carla/Static/(?:Building|Vegetation|StreetLight|Static|Fence|Wall|Pole)/"
                    r"(?:[A-Za-z0-9_]+/)*(?P<mesh>[A-Za-z0-9_]+)\.(?P=mesh)", path):
                raise ValueError("A reviewed CARLA static mesh object path is required")
        elif "mesh_path" in asset:
            raise ValueError("mesh_path requires static.prop.mesh")
        _number(asset.get("base_z", 0), -100, 100)
    exclusions = [(_number(e["x"]), _number(e["y"]), _number(e["radius"], 1, 10000))
                  for e in config["exclusions"]]
    # CARLA generate_waypoints covers driving lanes. Reviewed strips must also
    # exclude sidewalks/shoulders not exposed by this API.
    lanes = sorted(road_map.generate_waypoints(1.0), key=lambda w: (w.road_id, w.lane_id, w.s))
    placed = []
    rejected = 0
    attempts = 0
    for strip in config.get("strips", []):
        asset = assets[int(strip["asset"])]
        radius = float(asset["radius"])
        start = _number(strip["s_start"], 0)
        end = _number(strip["s_end"], start)
        offset = _number(strip["offset"])
        z = _number(strip["ground_z"])
        yaw_offset = _number(strip["yaw_offset"], -360, 360)
        for i in range(min(10000, int((end - start) / spacing) + 1)):
            attempts += 1
            if attempts > 10000 or len(placed) >= budget:
                break
            wp = road_map.get_waypoint_xodr(int(strip["road_id"]), int(strip["lane_id"]), start + i * spacing)
            if wp is None or wp.is_junction:
                rejected += 1
                continue
            tf = wp.transform
            right = tf.get_right_vector()
            x, y = tf.location.x + right.x * offset, tf.location.y + right.y * offset
            unsafe = any(math.hypot(x - w.transform.location.x, y - w.transform.location.y)
                         <= radius + w.lane_width / 2 + clearance + 1
                         for w in lanes)
            unsafe |= any(math.hypot(x - ex, y - ey) <= radius + er for ex, ey, er in exclusions)
            unsafe |= any(math.hypot(x - p["x"], y - p["y"]) <= radius + p["radius"] + 2 for p in placed)
            if unsafe or not lanes:
                rejected += 1
                continue
            placement = dict(blueprint=asset["blueprint"], radius=radius, x=x, y=y,
                             z=z - float(asset.get("base_z", 0)), yaw=tf.rotation.yaw + yaw_offset)
            if "mesh_path" in asset:
                placement["mesh_path"] = asset["mesh_path"]
            placed.append(placement)
    return dict(version=1, source_sha256=digest, config_sha256=hashlib.sha256(
        json.dumps(config, sort_keys=True).encode()).hexdigest(), placements=placed, rejected=rejected)


class VisualLayer:
    def __init__(self, directory):
        self.directory = Path(directory)
        self.actors = []

    def close(self):
        failed = False
        for actor in self.actors:
            try:
                if actor.destroy() is False:
                    failed = True
            except Exception:
                failed = True
        self.actors.clear()
        if failed:
            (self.directory / "recovery_required").touch()
            raise RuntimeError("Visual asset cleanup unconfirmed")

    def apply_surroundings(self, carla, world, road, trajectory):
        """Own and clean background meshes together with the apron decorations."""
        started = time.monotonic()
        before = world.get_map().to_opendrive()
        existing = []
        for actor in self.actors:
            loc, box = actor.get_location(), actor.bounding_box
            existing.append(dict(x=loc.x, y=loc.y, radius=math.hypot(box.location.x, box.location.y)
                                 + math.hypot(box.extent.x, box.extent.y)))
        result = surroundings_plan(world.get_map(), json.loads(Path(trajectory).read_text(encoding="utf-8")), existing)
        result["source_sha256"] = hashlib.sha256(Path(road).read_bytes()).hexdigest()
        try:
            placements = ([result["substrate"]] if "substrate" in result else []) + result["placements"]
            for p in placements:
                blueprint = world.get_blueprint_library().find("static.prop.mesh")
                blueprint.set_attribute("mesh_path", p["mesh_path"])
                blueprint.set_attribute("scale", str(p.get("scale", 1)))
                actor = world.spawn_actor(blueprint, carla.Transform(
                    carla.Location(x=p["x"], y=p["y"], z=p["z"]), carla.Rotation(yaw=p.get("yaw", 0))))
                self.actors.append(actor)
                actor.set_simulate_physics(False)
                actor.set_collisions(False)
                box = actor.bounding_box
                radius = math.hypot(box.location.x, box.location.y) + math.hypot(box.extent.x, box.extent.y)
                if radius <= 0.01 or box.extent.z <= 0.01:
                    raise ValueError("Missing surroundings mesh: " + p["mesh_path"])
                if "radius" in p and radius > p["radius"]:
                    raise ValueError("Surroundings mesh exceeds reviewed footprint")
                if "scale" in p:
                    # Confirm the installed unit cube really scales to the
                    # planned full support area and stays below every road.
                    half = p["scale"] / 2
                    if any(abs(v - half) > 0.05 for v in (box.extent.x, box.extent.y, box.extent.z)):
                        raise ValueError("Unexpected visual substrate bounds")
                    if abs(box.location.z) > 0.01:
                        raise ValueError("Unexpected visual substrate pivot")
            spawned = len(placements)
            if "lawn" in result:
                lawn = result["lawn"]
                has_names = hasattr(world, "get_names_of_all_objects")
                before_names = set(world.get_names_of_all_objects()) if has_names else set()
                blueprint = world.get_blueprint_library().find("static.prop.mesh")
                blueprint.set_attribute("mesh_path", lawn["mesh_path"])
                blueprint.set_attribute("scale", str(lawn["scale"]))
                lawn_actor = world.spawn_actor(blueprint, carla.Transform(
                    carla.Location(x=lawn["x"], y=lawn["y"], z=lawn["z"]), carla.Rotation(yaw=0)))
                self.actors.append(lawn_actor)
                lawn_actor.set_simulate_physics(False)
                lawn_actor.set_collisions(False)
                spawned += 1
                if hasattr(world, "apply_color_texture_to_object") and hasattr(carla, "TextureColor"):
                    if not world.get_settings().synchronous_mode:
                        world.wait_for_tick(5)
                    new_names = sorted(set(world.get_names_of_all_objects()) - before_names)
                    rng = random.Random(42)
                    tex = carla.TextureColor(64, 64)
                    for tx in range(64):
                        for ty in range(64):
                            patch = math.sin(tx * 0.35) * math.cos(ty * 0.35) * 10.0 + rng.randint(-10, 10)
                            r = max(0, min(255, int(44 + patch * 0.6)))
                            g = max(0, min(255, int(94 + patch)))
                            b = max(0, min(255, int(36 + patch * 0.5)))
                            tex.set(tx, ty, carla.Color(r, g, b, 255))
                    for name in new_names:
                        world.apply_color_texture_to_object(name, carla.MaterialParameter.Diffuse, tex)
            if world.get_map().to_opendrive() != before:
                raise RuntimeError("OpenDRIVE changed during surroundings placement")
            result.update(runtime_opendrive_unchanged=True,
                          runtime_opendrive_sha256=hashlib.sha256(before.encode()).hexdigest(),
                          spawned_count=spawned, setup_seconds=round(time.monotonic() - started, 3))
            (self.directory / "visual_surroundings.json").write_text(
                json.dumps(result, indent=2, sort_keys=True), encoding="utf-8")
        except Exception:
            self.close()
            raise

    def apply(self, carla, world, road, config_path):
        config = json.loads(Path(config_path).read_text(encoding="utf-8"))
        before = world.get_map().to_opendrive()
        result = plan(config, Path(road).read_bytes(), world.get_map())
        library = world.get_blueprint_library()
        result["skipped_bounds"] = []
        try:
            # No ticks are issued here. Place far outside protected regions, and
            # disable both physics and collision before starting ScenarioRunner.
            for p in result["placements"]:
                blueprint = library.find(p["blueprint"])
                if "mesh_path" in p:
                    blueprint.set_attribute("mesh_path", p["mesh_path"])
                    blueprint.set_attribute("scale", "1.0")
                actor = world.spawn_actor(blueprint, carla.Transform(
                    carla.Location(x=p["x"], y=p["y"], z=p["z"]), carla.Rotation(yaw=p["yaw"])))
                self.actors.append(actor)
                actor.set_simulate_physics(False)
                actor.set_collisions(False)
                box = actor.bounding_box
                measured = math.hypot(box.location.x, box.location.y) + math.hypot(box.extent.x, box.extent.y)
                if "mesh_path" in p and (measured <= 0.01 or box.extent.z <= 0.01):
                    raise ValueError(f"Cooked visual mesh is missing or empty: {p['mesh_path']}")
                if measured > p["radius"]:
                    if actor.destroy() is False:
                        raise RuntimeError("Oversize asset cleanup failed")
                    self.actors.remove(actor)
                    result["skipped_bounds"].append(p)
            result["spawned_count"] = len(self.actors)
            if world.get_map().to_opendrive() != before:
                raise RuntimeError("OpenDRIVE changed during visual placement")
            result["runtime_opendrive_sha256"] = hashlib.sha256(before.encode()).hexdigest()
            result["runtime_opendrive_unchanged"] = True
            (self.directory / "visual_placement.json").write_text(
                json.dumps(result, indent=2, sort_keys=True), encoding="utf-8")
        except Exception:
            self.close()
            raise
