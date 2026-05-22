# Reflections

## Multi-account

To run `costctl` against 100 AWS accounts, the tool needs to shift from a single-account CLI to a multi-account orchestration mode. Run against 100 AWS accounts i will assume that these accounts belong to and controlled by an organisation, in the best casem AWS organisations. To get my point across, I would suppose these accoutns are controlled by an organisation.
-Current workshop CLI (workshop) provide account-layer, in the form of ACCESS_KEY_ID, SECRET_ACCESS_KEY, and SESSION_TOKEN, need to query Orgs first and them loop account-specific variables later (see below).
- Cross-account roles: use a central management account and an IAM role in each target account that the central principal can assume. This avoids distributing long-lived keys and keeps permissions scoped per account.
- Profile loop: support either a list of AWS CLI profiles or a list of account role ARNs. The wrapper should iterate over each account context and call the same command logic with the right credentials and region.
- Aggregated CSV: record results per account into a CSV or JSON file. Each row should include account id/name, command, resource count, and status so you can compare accounts and build a report.
- practical considerations: add retry/error handling, rate-limit cross-account API calls, and keep account metadata separate from the resource query logic.

## idle vs Trusted Advisor

`idle` uses a 24-hour CPU average window, while Trusted Advisor evaluates resource usage over 14 days.

- Trust `idle` more when needed a fast, recent signal about clearly underused EC2 instances. It is a good fit for short-lived test/dev workloads or when you want to find waste from instances that are mostly idle today.
- Trust Trusted Advisor more when one wants a conservative view based on longer-term usage patterns. Its 14-day window reduces false positives from temporary spikes or from newly launched instances that have atypical behavior in a single day. This argument is similar to whether to use AWS configs or CLoudtrail+EventBridge+lambda combo for problems of self-healing, of the likes.
- In practice, use `idle` for quick cleanups and operational triage, and use Trusted Advisor for production account reviews where you want stability and fewer erroneous recommendations. Referenced from this link: https://aws.amazon.com/premiumsupport/technology/trusted-advisor/. 
- If the same instance is idle in both views, the confidence is higher. If they differ, prefer Trusted Advisor for long-term retention decisions and `idle` for short-term cost cleanup.
