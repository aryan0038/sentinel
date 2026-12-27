export const pct = (x: number, d = 1) => `${(x * 100).toFixed(d)}%`;
export const num = (x: number) => x.toLocaleString("en-US");
export const FEATURE_LABEL: Record<string, string> = {
  failed: "Failed call", read_only_call: "Read-only call", client_cli: "AWS CLI client", client_sdk: "SDK client",
  client_browser: "Browser client", client_aws_service: "AWS service client", client_other: "Other client",
  id_iam_user: "IAM user", id_assumed_role: "Assumed role", id_root: "Root identity", id_service: "Service identity", id_other: "Other identity",
  svc_iam: "IAM service", svc_s3: "S3", svc_ec2: "EC2", svc_kms: "KMS", svc_sts: "STS", svc_signin: "Sign-in", svc_logging: "Logging / security", svc_other: "Other service",
  act_read: "Read action", act_write: "Write action", act_destructive: "Destructive action", act_login: "Login action",
  event_rarity: "Rare call", burst_5m: "Burst in 5 min", same_call_10m: "Repeated call (10 min)", failures_10m: "Failures (10 min)", distinct_calls_10m: "Distinct calls (10 min)",
};
export const label = (f: string) => FEATURE_LABEL[f] ?? f;
