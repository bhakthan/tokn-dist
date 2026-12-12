---
title: Thermal Margin Escalation
owner: powergrid-operations
domain: powergrid
intent: winter-peak-thermal-governance
tags:
  - thermal-margin
  - substation
  - escalation
---

# Thermal Margin Escalation

## When to use

Use this runbook when winter-peak telemetry shows a transmission or distribution
asset approaching its configured thermal alert threshold.

## Preconditions

- Confirm the chart timestamp and substation identifier.
- Compare the reading with the current approved thermal limit for that asset class.
- Mark estimated or modeled readings separately from calibrated sensor telemetry.
- Record the operator and review time in the incident record.

## Procedure

1. Confirm that the displayed utilization is for the same measurement window as
   the approved operating limit.
2. Isolate any substation at or above the 95% alert threshold.
3. Notify the duty power-system engineer; do not infer that alerting alone is an
   operating authorization.
4. Evaluate load transfer, demand response, and equipment outage constraints using
   the applicable operating plan.
5. Record the engineering decision, approving authority, and subsequent readings.

## Escalation

Escalate immediately when the chart is stale, the sensor is disputed, or a
critical substation crosses the 95% threshold without a documented operating
response. Preserve the original chart and calculation inputs.

## Troubleshooting a missed thermal alert

The thermal review fails to isolate the at-risk asset when modeled and calibrated
readings are combined in one chart. This happens because the asset identity,
measurement window, and approved limit were not checked before triage. Always
verify those three fields against the source record before assigning escalation
status.

## Completion evidence

The closure note must identify the asset, review window, limit source, alert
state, mitigation decision, and accountable operator.
