#!/usr/bin/env python3
"""Verify the deployed ReTedAI ECS auto-scaling configuration.

This script is read-only. Run it from an AWS-authenticated shell after the
CloudFormation update:

    python -m pip install boto3
    python scripts/verify_ecs_autoscaling.py

After a controlled load test, require evidence that Application Auto Scaling
has acted recently:

    python scripts/verify_ecs_autoscaling.py \
      --require-recent-activity-minutes 30
"""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

try:
    import boto3
    from botocore.exceptions import BotoCoreError, ClientError, NoCredentialsError
except ImportError:
    print(
        "boto3 is required. Install it with: python -m pip install boto3",
        file=sys.stderr,
    )
    raise SystemExit(2)


@dataclass(frozen=True)
class ExpectedPolicy:
    label: str
    output_key: str
    minimum: int
    maximum: int
    cpu_target: float
    scale_out: int
    scale_in: int


EXPECTED_POLICIES = (
    ExpectedPolicy("kong", "KongServiceName", 1, 3, 55.0, 30, 180),
    ExpectedPolicy("web", "WebServiceName", 1, 4, 65.0, 30, 120),
    ExpectedPolicy("auth", "AuthServiceName", 1, 3, 60.0, 30, 180),
    ExpectedPolicy("case", "CaseServiceName", 1, 3, 65.0, 60, 180),
    ExpectedPolicy("ai", "AiServiceName", 1, 2, 45.0, 120, 300),
    ExpectedPolicy("knowledge", "KnowledgeServiceName", 1, 3, 50.0, 60, 240),
)

DESIRED_COUNT_KEY = re.compile(
    r"(?m)^\s*DesiredCount\s*:|\"DesiredCount\"\s*:"
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--region", default="us-east-2")
    parser.add_argument("--stack", default="retedai-ecs")
    parser.add_argument(
        "--require-recent-activity-minutes",
        type=int,
        default=0,
        metavar="MINUTES",
        help="fail unless at least one successful scaling activity is this recent",
    )
    return parser.parse_args()


def all_pages(
    client: Any, operation: str, result_key: str, **parameters: Any
) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    token: str | None = None
    while True:
        request = dict(parameters)
        if token:
            request["NextToken"] = token
        response = getattr(client, operation)(**request)
        results.extend(response.get(result_key, []))
        token = response.get("NextToken")
        if not token:
            return results


def contains_desired_count_key(value: Any) -> bool:
    if isinstance(value, dict):
        return "DesiredCount" in value or any(
            contains_desired_count_key(item) for item in value.values()
        )
    if isinstance(value, list):
        return any(contains_desired_count_key(item) for item in value)
    if isinstance(value, str):
        return DESIRED_COUNT_KEY.search(value) is not None
    return False


def verify() -> int:
    args = parse_args()
    if args.require_recent_activity_minutes < 0:
        print("--require-recent-activity-minutes cannot be negative", file=sys.stderr)
        return 2

    session = boto3.Session(region_name=args.region)
    sts = session.client("sts")
    cloudformation = session.client("cloudformation")
    ecs = session.client("ecs")
    autoscaling = session.client("application-autoscaling")

    identity = sts.get_caller_identity()
    print(f"AWS account: {identity['Account']}")
    print(f"Caller: {identity['Arn']}")

    stack = cloudformation.describe_stacks(StackName=args.stack)["Stacks"][0]
    print(f"Stack: {stack['StackName']} ({stack['StackStatus']})")
    failures: list[str] = []
    if stack["StackStatus"].endswith("_IN_PROGRESS"):
        failures.append(f"stack is not stable: {stack['StackStatus']}")

    outputs = {
        item["OutputKey"]: item["OutputValue"] for item in stack.get("Outputs", [])
    }
    cluster = outputs.get("ClusterName")
    if not cluster:
        failures.append("stack output ClusterName is missing")
        print("\nFAIL")
        for failure in failures:
            print(f"- {failure}")
        return 1

    missing_outputs = [
        expected.output_key
        for expected in EXPECTED_POLICIES
        if expected.output_key not in outputs
    ]
    if missing_outputs:
        failures.append(f"missing service outputs: {', '.join(missing_outputs)}")

    service_names = [
        outputs[expected.output_key]
        for expected in EXPECTED_POLICIES
        if expected.output_key in outputs
    ]
    described_services = ecs.describe_services(
        cluster=cluster, services=service_names
    )
    if described_services.get("failures"):
        failures.append(f"ECS describe failures: {described_services['failures']}")
    services = {
        service["serviceName"]: service for service in described_services["services"]
    }

    targets = all_pages(
        autoscaling,
        "describe_scalable_targets",
        "ScalableTargets",
        ServiceNamespace="ecs",
    )
    targets_by_resource = {target["ResourceId"]: target for target in targets}

    policies = all_pages(
        autoscaling,
        "describe_scaling_policies",
        "ScalingPolicies",
        ServiceNamespace="ecs",
    )

    print("\nService verification:")
    for expected in EXPECTED_POLICIES:
        service_name = outputs.get(expected.output_key)
        if not service_name:
            continue
        resource_id = f"service/{cluster}/{service_name}"
        service = services.get(service_name)
        target = targets_by_resource.get(resource_id)
        matching_policies = [
            policy
            for policy in policies
            if policy["ResourceId"] == resource_id
            and policy["PolicyName"] == f"{expected.label}-cpu-target-tracking"
        ]

        if not service:
            failures.append(f"{expected.label}: ECS service is missing")
            continue
        if service["status"] != "ACTIVE":
            failures.append(f"{expected.label}: service status is {service['status']}")
        if service["pendingCount"] != 0:
            failures.append(
                f"{expected.label}: {service['pendingCount']} tasks are pending"
            )
        if service["runningCount"] != service["desiredCount"]:
            failures.append(
                f"{expected.label}: desired={service['desiredCount']} "
                f"but running={service['runningCount']}"
            )

        if not target:
            failures.append(f"{expected.label}: scalable target is missing")
            print(
                f"  {expected.label:<10} desired={service['desiredCount']} "
                "TARGET MISSING"
            )
            continue
        if target["MinCapacity"] != expected.minimum:
            failures.append(
                f"{expected.label}: minimum is {target['MinCapacity']}, "
                f"expected {expected.minimum}"
            )
        if target["MaxCapacity"] != expected.maximum:
            failures.append(
                f"{expected.label}: maximum is {target['MaxCapacity']}, "
                f"expected {expected.maximum}"
            )
        if not expected.minimum <= service["desiredCount"] <= expected.maximum:
            failures.append(
                f"{expected.label}: desired count {service['desiredCount']} is "
                f"outside {expected.minimum}-{expected.maximum}"
            )

        if len(matching_policies) != 1:
            failures.append(
                f"{expected.label}: expected one CPU policy, found "
                f"{len(matching_policies)}"
            )
            continue

        policy = matching_policies[0]
        configuration = policy.get("TargetTrackingScalingPolicyConfiguration", {})
        metric = configuration.get("PredefinedMetricSpecification", {}).get(
            "PredefinedMetricType"
        )
        checks = {
            "policy type": (policy.get("PolicyType"), "TargetTrackingScaling"),
            "metric": (metric, "ECSServiceAverageCPUUtilization"),
            "CPU target": (configuration.get("TargetValue"), expected.cpu_target),
            "scale-out cooldown": (
                configuration.get("ScaleOutCooldown"),
                expected.scale_out,
            ),
            "scale-in cooldown": (
                configuration.get("ScaleInCooldown"),
                expected.scale_in,
            ),
        }
        for label, (actual, wanted) in checks.items():
            if actual != wanted:
                failures.append(
                    f"{expected.label}: {label} is {actual!r}, expected {wanted!r}"
                )
        alarm_count = len(policy.get("Alarms", []))
        if alarm_count < 2:
            failures.append(
                f"{expected.label}: target tracking created only {alarm_count} alarms"
            )

        print(
            f"  {expected.label:<10} desired/running={service['desiredCount']}/"
            f"{service['runningCount']} bounds={target['MinCapacity']}-"
            f"{target['MaxCapacity']} CPU={configuration.get('TargetValue')}% "
            f"cooldowns={configuration.get('ScaleOutCooldown')}/"
            f"{configuration.get('ScaleInCooldown')} alarms={alarm_count}"
        )

    stack_resources = all_pages(
        cloudformation,
        "list_stack_resources",
        "StackResourceSummaries",
        StackName=args.stack,
    )
    template_stacks = [("parent", args.stack)] + [
        (resource["LogicalResourceId"], resource["PhysicalResourceId"])
        for resource in stack_resources
        if resource["ResourceType"] == "AWS::CloudFormation::Stack"
    ]
    print("\nDeployed template audit:")
    for label, stack_name in template_stacks:
        template = cloudformation.get_template(StackName=stack_name)["TemplateBody"]
        if contains_desired_count_key(template):
            failures.append(f"{label}: deployed template hardcodes DesiredCount")
            print(f"  {label}: FAIL (DesiredCount key found)")
        else:
            print(f"  {label}: no DesiredCount key")

    recent_successes: list[dict[str, Any]] = []
    cutoff = datetime.now(UTC) - timedelta(
        minutes=args.require_recent_activity_minutes
    )
    print("\nRecent scaling activity:")
    for expected in EXPECTED_POLICIES:
        service_name = outputs.get(expected.output_key)
        if not service_name:
            continue
        resource_id = f"service/{cluster}/{service_name}"
        activities = autoscaling.describe_scaling_activities(
            ServiceNamespace="ecs",
            ResourceId=resource_id,
            ScalableDimension="ecs:service:DesiredCount",
            MaxResults=5,
        ).get("ScalingActivities", [])
        successful = [
            activity
            for activity in activities
            if activity.get("StatusCode") == "Successful"
        ]
        if successful:
            latest = max(successful, key=lambda item: item["StartTime"])
            print(
                f"  {expected.label:<10} latest successful activity: "
                f"{latest['StartTime'].astimezone(UTC).isoformat()}"
            )
            if latest["StartTime"] >= cutoff:
                recent_successes.append(latest)
        else:
            print(f"  {expected.label:<10} no successful scaling activity recorded")

    if args.require_recent_activity_minutes and not recent_successes:
        failures.append(
            "no successful scaling activity occurred within the last "
            f"{args.require_recent_activity_minutes} minutes"
        )

    if failures:
        print("\nFAIL")
        for failure in failures:
            print(f"- {failure}")
        return 1

    print("\nPASS: live ECS auto-scaling configuration matches the repository")
    if not args.require_recent_activity_minutes:
        print(
            "Run again with --require-recent-activity-minutes after the controlled "
            "load test to prove that a count moved."
        )
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(verify())
    except NoCredentialsError:
        print(
            "AWS credentials were not found. Run this from an authenticated shell ",
            "or AWS CloudShell.",
            file=sys.stderr,
        )
        raise SystemExit(2)
    except (BotoCoreError, ClientError) as error:
        print(f"AWS verification failed: {error}", file=sys.stderr)
        raise SystemExit(2)
