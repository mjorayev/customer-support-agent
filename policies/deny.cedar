forbid(principal, action == AgentCore::Action::"Support___refund_customer", resource == AgentCore::Gateway::"__GATEWAY_ARN__") when { context.input.amount_cents > 100000 };
