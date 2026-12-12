"""Unit tests for CARLA OpenDRIVE (carla_opendrive) compilation and dispatch helpers."""

import xml.etree.ElementTree as ET
from pathlib import Path
from types import SimpleNamespace

from scenariominer.pipeline_core.carla_review import _SR_OPENDRIVE_WRAPPER, compile_carla_opendrive_c2_xosc

SAMPLE_C2_XOSC = b"""<?xml version="1.0" encoding="utf-8"?>
<OpenSCENARIO>
  <FileHeader revMajor="1" revMinor="3" date="2026-01-01T00:00:00" description="c2" author="test"/>
  <ParameterDeclarations/>
  <CatalogLocations/>
  <RoadNetwork><LogicFile filepath="road.xodr"/></RoadNetwork>
  <Entities>
    <ScenarioObject name="Ego">
      <Vehicle name="ego" vehicleCategory="car">
        <BoundingBox><Center x="1.4" y="0" z="0.75"/><Dimensions width="1.9" length="4.6" height="1.5"/></BoundingBox>
        <Performance maxSpeed="50" maxDeceleration="10" maxAcceleration="10"/>
        <Axles>
          <FrontAxle maxSteering="0.5" wheelDiameter="0.6" trackWidth="1.8" positionX="2.8" positionZ="0.3"/>
          <RearAxle maxSteering="0" wheelDiameter="0.6" trackWidth="1.8" positionX="0" positionZ="0.3"/>
        </Axles>
        <Properties/>
      </Vehicle>
    </ScenarioObject>
  </Entities>
  <Storyboard>
    <Init><Actions>
      <Private entityRef="Ego">
        <PrivateAction><TeleportAction><Position><LanePosition roadId="1" laneId="-1" offset="0.45" s="10.0"/></Position></TeleportAction></PrivateAction>
        <PrivateAction><LongitudinalAction><SpeedAction>
          <SpeedActionDynamics dynamicsShape="step" value="0" dynamicsDimension="time"/>
          <SpeedActionTarget><AbsoluteTargetSpeed value="8.0"/></SpeedActionTarget>
        </SpeedAction></LongitudinalAction></PrivateAction>
      </Private>
    </Actions></Init>
    <Story name="S"><Act name="A">
      <ManeuverGroup name="MG" maximumExecutionCount="1">
        <Actors selectTriggeringEntities="false"><EntityRef entityRef="Ego"/></Actors>
        <Maneuver name="M">
          <Event name="E1" priority="override">
            <Action name="A1"><PrivateAction><LateralAction><LaneOffsetAction continuous="false">
              <LaneOffsetActionDynamics dynamicsShape="linear"/>
              <LaneOffsetTarget><AbsoluteTargetLaneOffset value="-0.3"/></LaneOffsetTarget>
            </LaneOffsetAction></LateralAction></PrivateAction></Action>
            <StartTrigger><ConditionGroup><Condition name="c1" delay="0" conditionEdge="none">
              <ByValueCondition><SimulationTimeCondition value="1.0" rule="greaterThan"/></ByValueCondition>
            </Condition></ConditionGroup></StartTrigger>
          </Event>
          <Event name="E2" priority="override">
            <Action name="A2"><PrivateAction><LateralAction><LaneChangeAction targetLaneOffset="0.1">
              <LaneChangeActionDynamics dynamicsShape="sinusoidal" value="0.1" dynamicsDimension="time"/>
              <LaneChangeTarget><RelativeTargetLane entityRef="Ego" value="1"/></LaneChangeTarget>
            </LaneChangeAction></LateralAction></PrivateAction></Action>
            <StartTrigger><ConditionGroup><Condition name="c2" delay="0" conditionEdge="none">
              <ByValueCondition><SimulationTimeCondition value="2.0" rule="greaterThan"/></ByValueCondition>
            </Condition></ConditionGroup></StartTrigger>
          </Event>
          <Event name="E3" priority="override">
            <Action name="A3"><PrivateAction><RoutingAction><FollowTrajectoryAction>
              <TrajectoryRef><Trajectory name="T" closed="false"><Shape><Polyline>
                <Vertex><Position><WorldPosition x="1" y="2" z="0" h="0"/></Position></Vertex>
                <Vertex><Position><WorldPosition x="5" y="2" z="0" h="0"/></Position></Vertex>
              </Polyline></Shape></Trajectory></TrajectoryRef>
              <TimeReference><None/></TimeReference>
              <TrajectoryFollowingMode followingMode="position"/>
            </FollowTrajectoryAction></RoutingAction></PrivateAction></Action>
            <StartTrigger><ConditionGroup><Condition name="c3" delay="0" conditionEdge="none">
              <ByValueCondition><SimulationTimeCondition value="3.0" rule="greaterThan"/></ByValueCondition>
            </Condition></ConditionGroup></StartTrigger>
          </Event>
        </Maneuver>
      </ManeuverGroup>
      <StartTrigger><ConditionGroup><Condition name="c0" delay="0" conditionEdge="none">
        <ByValueCondition><SimulationTimeCondition value="0" rule="greaterOrEqual"/></ByValueCondition>
      </Condition></ConditionGroup></StartTrigger>
      <StopTrigger/>
    </Act></Story>
    <StopTrigger><ConditionGroup><Condition name="stop" delay="0" conditionEdge="none">
      <ByValueCondition><SimulationTimeCondition value="5.0" rule="greaterThan"/></ByValueCondition>
    </Condition></ConditionGroup></StopTrigger>
  </Storyboard>
</OpenSCENARIO>
"""


def test_compile_carla_opendrive_c2_xosc():
    out = compile_carla_opendrive_c2_xosc(SAMPLE_C2_XOSC)
    root = ET.fromstring(out)

    assert root.find("./FileHeader").get("revMinor") == "0"
    assert root.find("./RoadNetwork/LogicFile").get("filepath") == "OpenDriveMap"
    assert float(root.find(".//LanePosition").get("offset")) == -0.45
    assert float(root.find(".//AbsoluteTargetLaneOffset").get("value")) == 0.3

    lc = root.find(".//LaneChangeAction")
    assert lc is not None
    assert "targetLaneOffset" not in lc.attrib
    dyn = lc.find("LaneChangeActionDynamics")
    assert dyn.get("dynamicsShape") == "linear"
    assert dyn.get("dynamicsDimension") == "distance"

    # Vehicle FollowTrajectoryAction is converted to AssignRouteAction
    assert root.find(".//FollowTrajectoryAction") is None
    assert root.find(".//AssignRouteAction/Route") is not None
    assert len(root.findall(".//AssignRouteAction/Route/Waypoint")) == 2


def test_sr_opendrive_wrapper_compiles():
    compile(_SR_OPENDRIVE_WRAPPER, "_sr_opendrive_wrapper.py", "exec")


def test_distinct_fingerprints_for_town05_and_opendrive(tmp_path, monkeypatch):
    from scenariominer import carla_dispatch
    from scenariominer.carla_dispatch import CARLA_SIMULATORS, fingerprint

    sc_dir = tmp_path / "sc"
    sc_dir.mkdir()
    for name in ("scenario.xosc", "road.xodr", "logical.json", "trajectory.json"):
        (sc_dir / name).write_text("{}", encoding="utf-8")

    monkeypatch.setattr(carla_dispatch, "stored_file", lambda key: sc_dir / Path(key).name)
    scenario = SimpleNamespace(xosc_key="sc/scenario.xosc", xodr_key="sc/road.xodr")

    fp_town = fingerprint(scenario, simulator="carla")
    fp_odr = fingerprint(scenario, simulator="carla_opendrive")
    assert fp_town is not None
    assert fp_odr is not None
    assert fp_town != fp_odr
    assert "carla" in CARLA_SIMULATORS and "carla_opendrive" in CARLA_SIMULATORS
