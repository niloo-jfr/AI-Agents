import os
from dotenv import load_dotenv

try:
    from azure.ai.projects import AIProjectClient
    from azure.identity import DefaultAzureCredential
    from azure.ai.agents.models import MessageRole
except Exception:
    raise RuntimeError("Missing Azure SDK packages. Install 'azure-ai-projects' and 'azure-identity'.")

# Load environment variables from a .env file if present
load_dotenv(override=True)

# Default endpoint (can be overridden by PROJECT_ENDPOINT env var)
DEFAULT_PROJECT_ENDPOINT = (
    "https://odl-user-1993411-0331-resource.services.ai.azure.com/api/projects/odl_user_1993411-0331"
)

endpoint = os.environ.get("PROJECT_ENDPOINT", DEFAULT_PROJECT_ENDPOINT)

project_client = AIProjectClient(endpoint=endpoint, credential=DefaultAzureCredential())


def create_agent(name: str = "my-agent", model: str = "gpt-4o"):
    agent = project_client.agents.create_agent(model=model, name=name)
    print(f"Created agent, ID: {agent.id}")
    return agent


def run_chat_loop(agent, thread):
    print("Starting chat. Type 'exit' or 'quit' to stop.")
    while True:
        user_input = input("You: ")
        if user_input.strip().lower() in {"exit", "quit"}:
            break

        # Add user message to the thread
        project_client.agents.messages.create(
            thread_id=thread.id,
            role=MessageRole.USER,
            content=user_input,
        )

        # Trigger the agent to process the thread
        project_client.agents.runs.create_and_process(thread_id=thread.id, agent_id=agent.id)

        # Retrieve messages for the thread and print assistant responses
        messages = list(project_client.agents.messages.list(thread_id=thread.id))
        if not messages:
            print("(no messages returned)")
            continue

        # Find the last assistant message with text content
        assistant_text = ""
        for msg in reversed(messages):
            if getattr(msg, "role", None) and str(msg.role).lower().endswith("assistant"):
                for content_item in getattr(msg, "content", []) or []:
                    if isinstance(content_item, dict) and content_item.get("type") == "text":
                        assistant_text = content_item.get("text", {}).get("value", "")
                        if assistant_text:
                            break
            if assistant_text:
                break

        if assistant_text:
            print("Assistant:", assistant_text)
        else:
            # Fallback: print last text block found in any message
            fallback = ""
            for msg in reversed(messages):
                for content_item in getattr(msg, "content", []) or []:
                    if isinstance(content_item, dict) and content_item.get("type") == "text":
                        fallback = content_item.get("text", {}).get("value", "")
                        if fallback:
                            break
                if fallback:
                    break
            print("Assistant:", fallback or "(no text response)")


def main():
    agent = create_agent()
    thread = project_client.agents.threads.create()
    print(f"Created thread, ID: {thread.id}")

    try:
        run_chat_loop(agent, thread)
    finally:
        try:
            project_client.agents.delete_agent(agent.id)
            print("Deleted agent")
        except Exception:
            pass


if __name__ == "__main__":
    main()
