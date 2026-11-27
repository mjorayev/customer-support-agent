"""Apply project-specific IAM hardening after deployment."""

import json


def harden_runtime(session, runtime):
    iam = session.client("iam")

    role_arn = runtime["roleArn"]
    role = role_arn.rsplit("/", 1)[-1]
    partition = role_arn.split(":")[1]
    account = role_arn.split(":")[4]
    region = session.region_name

    names = iam.list_role_policies(
        RoleName=role
    )["PolicyNames"]

    if len(names) != 1:
        raise RuntimeError("Expected one Runtime inline policy")

    name = names[0]

    document = iam.get_role_policy(
        RoleName=role,
        PolicyName=name
    )["PolicyDocument"]

    remove = {
        "bedrock:CountTokens",
        "bedrock:InvokeModel",
        "bedrock:InvokeModelWithResponseStream"
    }

    statements = []

    for statement in document["Statement"]:
        actions = statement["Action"]

        if isinstance(actions, str):
            actions = [actions]

        remaining = [
            action for action in actions
            if action not in remove
        ]

        if remaining:
            statement["Action"] = remaining
            statements.append(statement)

    document["Statement"] = statements

    trust = {
        "Version": "2012-10-17",
        "Statement": [{
            "Sid": "AgentCoreRuntimeTrust",
            "Effect": "Allow",
            "Principal": {
                "Service": "bedrock-agentcore.amazonaws.com"
            },
            "Action": "sts:AssumeRole",
            "Condition": {
                "StringEquals": {
                    "aws:SourceAccount": account
                },
                "ArnLike": {
                    "aws:SourceArn": (
                        f"arn:{partition}:bedrock-agentcore:"
                        f"{region}:{account}:*"
                    )
                }
            }
        }]
    }

    iam.put_role_policy(
        RoleName=role,
        PolicyName=name,
        PolicyDocument=json.dumps(document)
    )

    iam.update_assume_role_policy(
        RoleName=role,
        PolicyDocument=json.dumps(trust)
    )

    print("IAM HARDENING COMPLETE:", role)

