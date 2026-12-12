# ScenarioMiner — Product context

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

- **Kỹ sư kịch bản** creates a run, inspects detected events, adjusts suggested parameter ranges, validates with esmini, and submits scenarios.
- **Người duyệt** compares stored 2D replay with a graphical esmini viewer or a new CARLA Town05 run, then approves, requests changes, or rejects with a comment when required.

## Product Purpose

ScenarioMiner reads driving logs, detects events, turns them into draft OpenSCENARIO scenarios, and keeps the review decision and simulator evidence together.

## Positioning

It connects log-derived ADAS scenarios to an engineering review workflow with traceable parameters, simulator evidence, and role-enforced decisions.

## Operating Context

The workspace is used in Vietnamese by engineers and reviewers working with trajectory logs, OpenSCENARIO files, esmini, and CARLA Town05.

## Capabilities and Constraints

1. See which dataset and run status produced an event.
2. Inspect event timing, actors, parameter values, ranges, and replay evidence.
3. Choose a review simulator and camera, then make a decision with the evidence in view.
4. Distinguish mock data and pre-recorded CARLA examples from real pipeline and review results.

- Workspace language is Vietnamese. Preserve API field names and event IDs as technical identifiers.
- Roles are enforced by the backend. The role selector is a demo account switch, not a security boundary.
- Min/Max are editable ranges; observed values are read-only.
- A scenario XML can be valid without a successful simulator run. Only approved scenarios with a passed validation enter the official library.
- CARLA camera views share one review job and timeline. Legacy CARLA video is the chase view.
- The app is an engineering workspace, not a marketing landing page.

## Evidence on Hand

The repository includes AV2 test fixtures and prerecorded CARLA clips used as labeled examples in the Events screen. These clips are demonstrations, not new output from the currently selected run.

## Product Principles

- Keep event evidence, parameters, simulator output, and review decisions traceable to the same scenario.
- Make mock data and prerecorded media explicit.
- Preserve simulator-native interaction where the reviewer needs a full viewer.
- Keep review roles and approval rules enforced by the backend.
