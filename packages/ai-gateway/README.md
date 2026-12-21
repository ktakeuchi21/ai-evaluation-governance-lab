# ai-gateway

`AIProvider` exposes asynchronous `generate` and `generate_structured` methods.
`MockProvider` is the default: it returns fixed text and validates an explicit
`structured_fixture`. It performs no inference and needs no credentials.

## Optional Microsoft Foundry adapter

The `azure_foundry` adapter uses the async Azure AI Projects SDK, its authenticated
Responses client, and `AzureCliCredential`. Authentication uses your explicit
local `az login` session; there is no API key or automatic credential discovery.
No credentials or network calls are made when settings or the provider are constructed.

Configure these variables only for an intentional CLI run:

- `AI_PROVIDER=azure_foundry`
- `AI_MODEL`: the actual deployment name in your Foundry project
- `AZURE_FOUNDRY_PROJECT_ENDPOINT`: the project endpoint copied from Foundry,
  shaped like `https://RESOURCE.services.ai.azure.com/api/projects/PROJECT`
- `AZURE_FOUNDRY_TIMEOUT_SECONDS`: total per-call deadline, default 60 (1–300)
- `AZURE_FOUNDRY_MAX_OUTPUT_TOKENS`: output cap including reasoning tokens where
  applicable, default 4096 (1–16384)

Only public Azure project endpoints are accepted in this initial adapter.
Resource URLs, arbitrary hosts, credentials in URLs, and placeholder values fail validation.
Both ordinary text and Pydantic-validated structured output are supported.
Structured output requires a deployment that supports Responses structured outputs.
The request uses Azure's supported strict JSON-schema subset. Length and range
constraints are retained in local Pydantic validation after the response, because
Azure does not accept those keywords on the wire. Unsupported schema structures
such as open dictionaries fail before authentication.
Each call disables automatic retries, requests `store=False`, and closes the
credential, project client, and Responses client. `store=False` controls response
storage for this API request; it does not define all Azure data-retention policies.

`FoundryProvider.last_metadata` is reset before each call and retains only the
response ID, returned model name, and token counts when the SDK returns them.
Failures raise `FoundryError` with a safe `code` and `detail`; SDK exception bodies,
model refusals, and malformed output are not included in the error text. Incomplete
and refused responses fail explicitly, without substituting a mock result.
Provider instances are intended for sequential calls, because metadata describes
the most recent attempt.

The web application does not invoke this adapter. Its status endpoint reports
Foundry as disabled even when configured; a healthy local app is not evidence of
a successful Azure connection. No agent, cloud resources, approval workflow,
or production governance controls are provisioned by this package.

References: [async project client](https://learn.microsoft.com/en-us/python/api/azure-ai-projects/azure.ai.projects.aio.aiprojectclient?view=azure-python),
[structured outputs](https://learn.microsoft.com/en-us/azure/foundry/openai/how-to/structured-outputs).
