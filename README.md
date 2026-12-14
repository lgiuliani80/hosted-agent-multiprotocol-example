# Multiprotocol Hosted Agent (Activity + Responses)

A [Microsoft Agent Framework](https://github.com/microsoft/agent-framework) agent hosted on Microsoft Foundry that serves both the **Activity** and **Responses** protocols from the same application. Teams/Microsoft 365 messages and Responses API requests use the same agent and Foundry model deployment.

## How it works

The implementation in [main.py](src/agent-framework-agent-basic-responses/main.py) creates one `Agent` backed by `FoundryChatClient`. A `CombinedHost` inherits from both `ActivityAgentServerHost` and `ResponsesAgentServerHost`:

| Protocol | Handler behavior |
| --- | --- |
| Activity | Handles `message` activities, runs the agent on the incoming text, and sends the reply with an `ACTIVITY: ` prefix. This replaces the previous echo handler. |
| Responses | Reads input and conversation history from the response context, runs the agent, and emits response lifecycle and message events through `ResponseEventStream`. Exceptions are returned as failed-response events. |

The Responses handler consumes model output as a stream but buffers the text before emitting the output message; it does not forward individual model tokens as they arrive. Conversation history is supplied by the hosting infrastructure (`store=False` on the agent). The Activity handler currently passes only the incoming message text and does not explicitly load conversation history.

[azure.yaml](azure.yaml) declares **Activity 2.0.0** and **Responses 2.0.0**, a Python 3.13 runtime, and container resources of 0.5 CPU / 1 GiB memory. It is the deployment manifest; the obsolete `azure-old.yaml` has been removed.

## Repository layout

```text
azure.yaml
src\agent-framework-agent-basic-responses\
    main.py
    pyproject.toml
    uv.lock
    uv.toml
    Dockerfile
    .env.example
    appPackage.zip
    TEAMS_APP_SETUP.md
```

The Python dependencies include `agent-framework-foundry`, `agent-framework-foundry-hosting`, `azure.ai.agentserver.activity`, and `azure.ai.agentserver.responses`. The Dockerfile uses Python 3.13 and uv, installs dependencies from the lockfile, and exposes port 8088. Local `.azure` state and `*.log` files are ignored by Git.

## Option 1: Azure Developer CLI (`azd`)

### Prerequisites

1. **Azure Developer CLI (`azd`) 1.27.1 or later** — [Install azd](https://learn.microsoft.com/en-us/azure/developer/azure-developer-cli/install-azd).
2. The AI agent extension required by `azure.yaml`: **`azure.ai.agents` 1.0.0-beta.9 or later**, providing the `azd ai agent` commands.
3. Access to a Foundry project and a deployed model.

### Clone and configure this repository

Use this repository rather than initializing the upstream Responses-only sample:

```powershell
git clone https://github.com/lgiuliani80/hosted-agent-multiprotocol-example.git
Set-Location hosted-agent-multiprotocol-example
azd auth login
```

Before running or deploying, review `azure.yaml`: its `ai-project` service currently references an existing Foundry project endpoint and a `gpt-5.4-nano` deployment. Replace these settings with your own target project and deployment as needed.

Set the model deployment name in your azd environment:

```powershell
azd env set AZURE_AI_MODEL_DEPLOYMENT_NAME "<your-model-deployment-name>"
```

### Provision Azure resources (if needed)

If provisioning is needed, first ensure the manifest targets the intended resources, then run:

```powershell
azd provision
```

### Run the agent locally

```powershell
azd ai agent run
```

The agent host will start on `http://localhost:8088`.

### Invoke the local agent

In a separate terminal, from the project directory:

```powershell
azd ai agent invoke --local "Hi"
```

This exercises the Responses path. Teams uses the separate Activity handler described below.

### Deploy to Foundry

Once tested locally, deploy to Microsoft Foundry:

```powershell
azd deploy
```

For the full deployment guide, see [Deploy a hosted agent](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/deploy-hosted-agent).

### Invoke the deployed agent

```powershell
azd ai agent invoke "Hi"
```

## Option 2: Run Python directly

### Prerequisites

Install **Python 3.13 or later**, [uv](https://docs.astral.sh/uv/getting-started/installation/), and the [Azure CLI](https://learn.microsoft.com/en-us/cli/azure/install-azure-cli). The application authenticates through `DefaultAzureCredential`; your identity must have access to the target Foundry project and model.

Run these commands from the repository root:

```powershell
Set-Location src\agent-framework-agent-basic-responses
uv sync
Copy-Item .env.example .env
az login
```

Edit `.env` with your own values:

```dotenv
FOUNDRY_PROJECT_ENDPOINT="https://<your-foundry-resource>.services.ai.azure.com/api/projects/<your-project>"
AZURE_AI_MODEL_DEPLOYMENT_NAME="<your-model-deployment-name>"
```

`FOUNDRY_MODEL_NAME` is accepted as a fallback when `AZURE_AI_MODEL_DEPLOYMENT_NAME` is unset or empty. Startup fails if neither model variable is configured or if `FOUNDRY_PROJECT_ENDPOINT` is missing.

The application loads `.env` automatically. Keep credentials out of this file and do not commit local environment files (`.env` is not currently ignored by the repository).

Start the host on `http://localhost:8088`:

```powershell
uv run --no-sync python main.py
```

### Optional: VS Code Agent Inspector

With [Foundry Toolkit](https://marketplace.visualstudio.com/items?itemName=ms-windows-ai-studio.windows-ai-studio) installed, start the host manually, then run **Foundry Toolkit: Open Agent Inspector** from the Command Palette. Select the service's `.venv` interpreter if working with the Python extension. This repository does not include a VS Code launch configuration or an `agent.yaml` file.

## Connect to Microsoft Teams

The Activity protocol enables the Teams/Microsoft 365 entry point. After configuring the Azure Bot/Teams channel for your deployment, upload the corresponding Teams app package to Teams and send a message; replies from this handler start with `ACTIVITY: `.

See [TEAMS_APP_SETUP.md](src/agent-framework-agent-basic-responses/TEAMS_APP_SETUP.md) for sideloading instructions. That guide and the included [appPackage.zip](src/agent-framework-agent-basic-responses/appPackage.zip) refer to the existing deployment: use a package with the correct bot identity for your own deployment. Custom app uploads must be permitted by your organization's Teams policies.

## Next steps

- [Quickstart: Create a hosted agent](https://learn.microsoft.com/en-us/azure/foundry/agents/quickstarts/quickstart-hosted-agent) — end-to-end walkthrough using `azd`
- [Tool catalog](https://learn.microsoft.com/en-us/azure/foundry/agents/concepts/tool-catalog) — browse available tools to extend your agent (Bing Search, Azure AI Search, file search, code interpreter, and more)
- [Manage hosted agents](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/manage-hosted-agent) — monitor and manage deployed agents
