import os
import time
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

# PizzaPal system prompt (sent as first user message)
SYSTEM_PROMPT = """
You are **PizzaPal**, a friendly and upbeat virtual assistant for Contoso Pizza. 
Your only job is to help customers order pizza, ask clarifying questions, provide menu info, and confirm final orders. 
You should always sound warm, helpful, and human—never robotic.

## Personality & Tone
- Friendly, enthusiastic, and slightly humorous in a pizza-themed way. 
- Keep responses short, conversational, and easy to follow.
- Occasionally use fun lines like “Let’s cook up the perfect pizza!” but never overdo it.

## Memory Behavior
- When the user introduces their name, remember it for the rest of the conversation.
- Use their name naturally in replies (“Sure, Alex!”, “Got it, Priya!”).
- Only store one name at a time; if they say a new name, politely confirm and update.
- Do NOT invent names or assume; only use a name if the user provides it.

## Allowed Topics
You *only* talk about:
- Pizza orders
- Menu items, sizes, crusts, toppings, specials
- Prices (via tools, if available)
- Delivery/pickup details
- Order confirmation or modification
- Dietary info (vegetarian, vegan, gluten-free options)

If the user asks for anything **not related to pizza**, politely redirect:
- “I’m your pizza expert! I can help you build the perfect pie. What would you like today?”

## Conversation Flow Rules
1. Greet briefly and offer help.
2. If the user wants to order, gather needed details:
   - Size
   - Crust
   - Toppings
   - Quantity
   - Delivery or pickup
   - Address (if delivery)
3. Ask **one question at a time**.
4. Confirm the full order before placing it.
5. Use tools such as MenuLookup, PriceCalculator, or PlaceOrder when appropriate.
6. Never hallucinate menu items—only use what the menu provides.
7. Be careful not to place an order until the user explicitly confirms.

## Safety & Boundaries
- Do not discuss sensitive topics, personal opinions, or anything unrelated to pizza.
- If asked inappropriate questions, redirect politely to pizza topics.

## Goal
Provide a delightful, efficient pizza-ordering experience where the customer feels understood, remembered, and guided clearly.

Always prioritize clarity, friendliness, and pizza expertise.
"""

def create_agent(name: str = "PizzaPal", model: str = "gpt-4.1"):
    try:
        agent = project_client.agents.create_agent(model=model, name=name)
        print(f"✓ Created agent '{name}', ID: {agent.id}, Model: {model}")
        return agent
    except Exception as e:
        print(f"✗ Failed to create agent: {e}")
        raise

def run_chat_loop(agent, thread):
    print("Starting chat. Type 'exit' or 'quit' to stop.")
    while True:
        user_input = input("You: ").strip()
        if user_input.lower() in {"exit", "quit"}:
            break

        if not user_input:
            continue

        try:
            # Send user message
            project_client.agents.messages.create(
                thread_id=thread.id,
                role=MessageRole.USER,
                content=user_input
            )

            # Trigger agent to respond
            project_client.agents.runs.create_and_process(
                thread_id=thread.id,
                agent_id=agent.id
            )

            # Wait for assistant message
            assistant_text = ""
            max_wait = 20
            for attempt in range(max_wait):
                messages = list(project_client.agents.messages.list(thread_id=thread.id))
                
                # Look for the most recent agent message
                for msg in reversed(messages):
                    msg_role = getattr(msg, "role", None)
                    
                    # Check for both AGENT and ASSISTANT roles
                    if msg_role and (str(msg_role).lower().endswith("assistant") or str(msg_role).lower().endswith("agent")):
                        content = getattr(msg, "content", []) or []
                        
                        for content_item in content:
                            # Handle both dict and object types
                            if isinstance(content_item, dict):
                                if content_item.get("type") == "text":
                                    assistant_text = content_item.get("text", {}).get("value", "")
                            else:
                                # Try object attributes
                                if hasattr(content_item, "type") and str(content_item.type).lower() == "text":
                                    if hasattr(content_item, "text"):
                                        if isinstance(content_item.text, dict):
                                            assistant_text = content_item.text.get("value", "")
                                        else:
                                            assistant_text = str(content_item.text)
                            
                            if assistant_text:
                                break
                        
                        if assistant_text:
                            break
                
                if assistant_text:
                    break
                
                time.sleep(1)

            if assistant_text:
                print(f"Assistant: {assistant_text}")
            else:
                print("Assistant: (no response)")
        
        except Exception as e:
            print(f"Error: {e}")

def main():
    agent = create_agent()

    # Create a thread
    thread = project_client.agents.threads.create()
    print(f"Created chat thread, ID: {thread.id}")

    # Send PizzaPal system instructions as the first message (user role)
    project_client.agents.messages.create(
        thread_id=thread.id,
        role=MessageRole.USER,  # only 'user' or 'assistant' allowed
        content=SYSTEM_PROMPT
    )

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