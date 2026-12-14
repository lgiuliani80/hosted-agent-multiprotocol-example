# Copyright (c) Microsoft. All rights reserved.

import os

from agent_framework import Agent
from agent_framework.foundry import FoundryChatClient
from azure.identity import DefaultAzureCredential
from azure.ai.agentserver.activity import ActivityAgentServerHost
from azure.ai.agentserver.responses import ResponseEventStream
from azure.ai.agentserver.responses import ResponsesAgentServerHost
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

model_name = os.getenv("AZURE_AI_MODEL_DEPLOYMENT_NAME") or os.getenv("FOUNDRY_MODEL_NAME")
if not model_name:
    raise RuntimeError(
        "Model deployment name is not configured. Set "
        "AZURE_AI_MODEL_DEPLOYMENT_NAME or FOUNDRY_MODEL_NAME."
    )

client = FoundryChatClient(
    project_endpoint=os.environ["FOUNDRY_PROJECT_ENDPOINT"],
    model=model_name,
    credential=DefaultAzureCredential(),
)

agent = Agent(
    client=client,
    instructions="You are a friendly assistant. Keep your answers brief.",
    # History will be managed by the hosting infrastructure, thus there
    # is no need to store history by the service. Learn more at:
    # https://developers.openai.com/api/reference/resources/responses/methods/create
    default_options={"store": False},
)

class CombinedHost(ActivityAgentServerHost, ResponsesAgentServerHost):
    pass

# Initialize the host and access the built M365 AgentApplication
app = CombinedHost()
agent_app = app.agent_app

# Register an activity handler
@agent_app.activity("message")
async def on_message(context, state):
    # Esegue lo stesso agente sulla richiesta proveniente da Teams/M365
    result = await agent.run(context.activity.text)

    # Invia la risposta indietro al canale Activity
    await context.send_activity("ACTIVITY: " + result.text)

# Register a response handler for the agent's responses
@app.response_handler
async def handle_response(request, context, cancellation_signal):
    stream = ResponseEventStream(response_id=context.response_id, request=request)
    yield stream.emit_created()
    yield stream.emit_in_progress()

    try:
        # Helper integrato in ResponseContext: gestisce str, dict e list[dict] in automatico
        user_input = await context.get_input_text()
        history = await context.get_history()

        # Costruisci l'input per l'agente (o passa i messaggi strutturati)
        messages = [*history, user_input] if history else user_input

        full_text = []
        async for chunk in agent.run(messages, stream=True):
            if cancellation_signal.is_set():
                break
            if chunk.text:
                full_text.append(chunk.text)

        for event in stream.output_item_message("".join(full_text)):
            yield event

        yield stream.emit_completed()
    except Exception as exc:
        yield stream.emit_failed(error={"message": str(exc)})

if __name__ == "__main__":
    app.run()
