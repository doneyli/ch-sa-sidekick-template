# Known limitations: what to re-check before a POV leans on it

**Date:** 2026-10-08
**Status:** Active
**Issue:** Limitations that past POVs ran into. A prescriptive POV keeps every row clear of them; a customer-led POV's gap check tests each customer item against them.

This is a list of where to look, not a source of answers. Before a line decides a verdict or cuts a row, re-read its doc in the same run (append `.md` to a langfuse.com URL for the raw page). When the doc no longer says it, fix or delete the line in the same change. Add a line when a POV hits a new limitation. Keep customer names out of this file.

## Evaluation

| Limitation | What it means for a POV | Doc | Checked |
|---|---|---|---|
| Online evaluators never see a dataset's expected output; it exists only in experiments | Reference-based metrics (factuality, correctness) on live traffic need a reference written onto the observation, an external job, or periodic experiments | https://langfuse.com/docs/evaluation/evaluation-methods/llm-as-a-judge | 2026-10-08 |
| Evaluators read only the matched observation, never sibling or child observations | Retrieved context must sit on the observation the judge scores (input or metadata); instrumentation decides whether RAG faithfulness works | https://langfuse.com/docs/evaluation/evaluation-methods/llm-as-a-judge | 2026-10-08 |
| No native session or multi-turn evaluator; roadmap lists it with no date | Conversation-level quality runs on one observation that carries the full history, or a session score written via API. Never promise a date | https://langfuse.com/docs/roadmap | 2026-10-08 |
| Trace-level evaluators are deprecated: Cloud stops them on 2026-11-16, self-hosted v4 stops them in `events_only` mode | Build every evaluator at observation level | https://langfuse.com/self-hosting/upgrade/versioning | 2026-10-08 |
| Observation-level evaluators need self-hosted v3 >= 3.153.0 or v4; real-time on v4 needs the header `x-langfuse-ingestion-version: 4` or SDK Python >= 4.7.0 / JS >= 5.4.0 | Ask a self-hosted customer for the server version before promising live evaluation | https://langfuse.com/self-hosting/upgrade/versioning | 2026-10-08 |
| Code evaluators: Python or TypeScript, stdlib only, no network, 2 s limit; self-hosted needs `LANGFUSE_CODE_EVAL_DISPATCHER`, Python needs `aws-lambda` | A metric that calls an LLM (atomic-fact decomposition, NLI) cannot be one code evaluator | https://langfuse.com/self-hosting/configuration/code-evaluators | 2026-10-08 |
| Evaluators live per project; reuse across teams is replication via API, with no org-level sharing documented | A "standard judge for every team" is a replication process, not a shared object | https://langfuse.com/docs/evaluation/core-concepts | 2026-10-08 |
| No managed prompt-injection or PII-leak evaluator template is documented | Security evaluators are custom judges; check the template gallery in the UI before promising a template | https://langfuse.com/docs/security-and-guardrails | 2026-10-08 |
| The judge runs on the worker: the worker needs a network path to the model, and private IPs are blocked unless allow-listed (`LANGFUSE_LLM_CONNECTION_WHITELISTED_HOST`) | Without egress, the judge model must be reachable inside their network and allow-listed | https://langfuse.com/docs/administration/llm-connection | 2026-10-08 |
| Promoting an annotation-queue correction into a dataset is manual; tags are set in code at creation | Budget the curation step; do not promise automatic dataset growth | https://langfuse.com/docs/evaluation/evaluation-methods/annotation-queues | 2026-09-23 |

## Tracing and integrations

| Limitation | What it means for a POV | Doc | Checked |
|---|---|---|---|
| No native n8n tracing; options are community nodes, an own OTel sender, or OpenRouter Broadcast (needs internet egress) | A LowCode/n8n tracing requirement is a Workaround at best; never a prescriptive row | https://langfuse.com/integrations/no-code/n8n | 2026-10-08 |
| No Java SDK with prompt caching or experiments; Java gets OpenTelemetry tracing and a generated API client | Spring AI or other JVM agents fetch prompts over REST and run experiments via OpenTelemetry | https://langfuse.com/docs/prompt-management/features/caching | 2026-10-08 |
| Spring AI needs the `ObservationFilter` from the guide, or generations arrive with null input and output | Put it in the row's notes; it saves a day of debugging | https://langfuse.com/integrations/frameworks/spring-ai | 2026-10-08 |
| The mapping from `gen_ai.operation.name` to observation types is undocumented; only an explicit `langfuse.observation.type` is guaranteed | Third-party OTel (OpenLIT, gateways) yields generations and plain spans; tool, retriever, and agent types need the attribute, set in their code or a collector | https://langfuse.com/integrations/native/opentelemetry | 2026-10-08 |
| No APM-vendor guide (Dynatrace or others); correlation is W3C trace context plus collector fan-out | APM correlation is the customer's collector work, documented only generically | https://langfuse.com/docs/observability/features/trace-ids-and-distributed-tracing | 2026-10-08 |
| Self-hosted media needs an S3 bucket with a publicly resolvable hostname for SDK uploads and browser fetch | Audio and image tracing can conflict with a private-only S3 design | https://langfuse.com/docs/observability/features/multi-modality | 2026-10-08 |
| Business KPIs (conversion, revenue, deflection) are not native; ratio and cohort metrics come from export | They live in the customer's BI, joined on session and user IDs | https://langfuse.com/docs/api-and-data-platform/overview | 2026-09-23 |
| Langfuse is not a runtime guardrail; it scores after the fact | Blocking belongs to their guardrail layer; Langfuse measures how often it fires | https://langfuse.com/docs/security-and-guardrails | 2026-10-08 |

## Prompts

| Limitation | What it means for a POV | Doc | Checked |
|---|---|---|---|
| A label change reaches running instances within the SDK cache, 60 seconds by default | Never promise an instant rollout or rollback | https://langfuse.com/docs/prompt-management/features/caching | 2026-10-08 |
| No native multi-step approval flow; protected labels (Enterprise) limit who moves a label | An approval requirement is protected labels, or a PR flow through the GitHub integration | https://langfuse.com/docs/prompt-management/features/prompt-version-control | 2026-10-08 |

## Security, governance, and self-hosting

| Limitation | What it means for a POV | Doc | Checked |
|---|---|---|---|
| Server-side masking is Enterprise, applies only to the OTel endpoint, and fails open by default (`LANGFUSE_INGESTION_MASKING_CALLBACK_FAIL_CLOSED=false`); raw events wait in S3 until the callback masks them | Recommend fail-closed, and name the S3 window to a regulated customer | https://langfuse.com/self-hosting/security/data-masking | 2026-10-08 |
| SDK masking works only when a Langfuse SDK exports the spans | A gateway or collector path has no Langfuse client-side masking | https://langfuse.com/docs/observability/features/masking | 2026-10-08 |
| Enterprise telemetry cannot be disabled; offline license validation is undocumented; air-gapped operation is listed as in development | Every self-hosted POV runs on the Enterprise key, so a no-egress customer needs a written answer from Langfuse before the POV starts | https://langfuse.com/self-hosting/security/telemetry | 2026-10-08 |
| SCIM docs cover Okta only and list no PATCH, PUT, or Groups endpoints | Entra ID (or other IdP) provisioning compatibility is unverified | https://langfuse.com/docs/administration/scim-and-org-api | 2026-10-08 |
| SSO is OIDC; SAML is not supported on Cloud and only OIDC is documented for self-hosted | A SAML-only identity requirement is a Gap | https://langfuse.com/docs/administration/authentication-and-sso | 2026-10-08 |
| Reads are not among the documented audit-log events; it records changes with before and after state | A "who viewed this trace" requirement is a Gap until the docs say otherwise | https://langfuse.com/docs/administration/audit-logs | 2026-10-08 |
| Trace deletion is asynchronous ("usually within 15 minutes"), with no upper bound | Erasure procedures poll until the trace is gone | https://langfuse.com/docs/administration/data-deletion | 2026-09-07 |
| Self-hosted ClickHouse multi-shard is not supported; HA is 3 replicas plus 3 Keeper | Scale-out claims for self-hosted stop at replicas; larger deployments go to ClickHouse Cloud or BYOC | https://langfuse.com/self-hosting/deployment/infrastructure/clickhouse | 2026-10-08 |
| The AWS Terraform module defaults to an internet-facing ALB, ingress from 0.0.0.0/0, and Redis without at-rest encryption | Review the defaults with a regulated customer before they deploy | https://langfuse.com/self-hosting/deployment/aws | 2026-10-08 |
| Cloud rate limits are per organization and per bucket; the General API bucket is far below the tracing bucket | Integrations hit the General API limit first | https://langfuse.com/faq/all/api-limits | 2026-10-02 |
