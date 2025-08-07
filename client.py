import os
import asyncio
from dotenv import load_dotenv
from google.adk.agents.llm_agent import LlmAgent
from google.adk.sessions import InMemorySessionService
from google.adk.runners import Runner
from google.adk.tools.mcp_tool.mcp_toolset import MCPToolset, SseServerParams
from google.genai import types

load_dotenv()

# Use SSE or streamable transport depending on your MCP server
REMOTE_URL = os.getenv("REMOTE_MCP_URL", "http://0.0.0.0:8001/sse")
MCP_TOKEN = os.getenv("REMOTE_MCP_AUTH_TOKEN", None)

async def make_agent():
    session_params = SseServerParams(
        url=REMOTE_URL,
        headers={"Authorization": f"Bearer {MCP_TOKEN}"} if MCP_TOKEN else None
    )
    tools, exit_stack = await MCPToolset.from_server(connection_params=session_params)
    print(len(tools))

    agent = LlmAgent(
        name="System_Monitor_Agent",
        model="gemini-2.5-flash",        # or any Gemini variant
        instruction=(
             "You are a system monitoring assistant. "
    "Use available tools to check memory or CPU usage, compare current and past usage, "
    "alert on high memory, or summarize system performance. Be concise and accurate."
          "You have access to external tools via MCP. "
          "Use them when needed."
        ),
        tools=tools
    )

    return agent, exit_stack

async def main():
    agent, exit_stack = await make_agent()
    session_service = InMemorySessionService()
    session_service.create_session(
        app_name="Monitor_agent_app", user_id="user1", session_id="sess1"
    )
    runner = Runner(agent=agent, app_name="Monitor_agent_app", session_service=session_service)

    prompt = types.Content(role="user", parts=[types.Part(text="give me memory usage 10 mins ago")])
    async for evt in runner.run_async(user_id="user1", session_id="sess1", new_message=prompt):
        if evt.is_final_response():
            print("\n**Agent response**:\n")
            for p in evt.content.parts:
                print(p.text)
    await exit_stack.aclose()

if __name__ == "__main__":
    asyncio.run(main())
