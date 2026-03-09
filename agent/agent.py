"""Data Agent - intelligent planning and tool execution."""
from typing import Any, Optional

from langchain_core.messages import HumanMessage
from langchain_openai import ChatOpenAI
from langgraph.prebuilt import create_react_agent

import config
from .prompts import get_system_message
from .tools import DATA_AGENT_TOOLS


def _get_llm():
    """Get LLM based on config."""
    provider = config.LLM_PROVIDER.lower()
    model = config.LLM_MODEL

    if provider == "openai":
        return ChatOpenAI(model=model, temperature=0)
    if provider == "anthropic":
        from langchain_anthropic import ChatAnthropic
        return ChatAnthropic(model=model, temperature=0)
    if provider == "deepseek":
        return ChatOpenAI(
            model=model or "deepseek-chat",
            temperature=0,
            base_url="https://api.deepseek.com",
            api_key=config.DEEPSEEK_API_KEY,
        )
    # default to OpenAI
    return ChatOpenAI(model=model, temperature=0)


def create_data_agent():
    """Create the data agent with tools and system prompt."""
    llm = _get_llm()
    agent = create_react_agent(
        llm,
        tools=DATA_AGENT_TOOLS,
        prompt=get_system_message(),
    )
    return agent


def run_agent(
    question: str,
    agent=None,
    stream: bool = False,
) -> Any:
    """
    Run the data agent with a user question.

    Args:
        question: User's question about the corpus or knowledge graph
        agent: Optional pre-created agent. If None, creates a new one.
        stream: If True, stream the response. If False, return final result.

    Returns:
        Final answer dict with "messages" key, or stream events
    """
    if agent is None:
        agent = create_data_agent()

    input_state = {"messages": [HumanMessage(content=question)]}

    if stream:
        return agent.stream(input_state, stream_mode="values")
    return agent.invoke(input_state)


def run_agent_interactive(agent=None):
    """
    Run the agent in interactive mode - REPL for asking questions.
    """
    if agent is None:
        agent = create_data_agent()

    print("=" * 60)
    print("智能 Data Agent Demo")
    print("可查询：本体定义、Neo4j 知识图谱、ES 原文 chunks、hyperedges 映射")
    print("输入 'quit' 或 'exit' 退出")
    print("=" * 60)

    while True:
        try:
            question = input("\n你的问题: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n再见!")
            break

        if not question:
            continue
        if question.lower() in ("quit", "exit", "q"):
            print("再见!")
            break

        print("\n[Agent 思考中...]\n")
        result = run_agent(question, agent=agent, stream=False)
        messages = result.get("messages", [])

        # Get the last assistant message with content as the final answer
        for msg in reversed(messages):
            if hasattr(msg, "content") and msg.content:
                tool_calls = getattr(msg, "tool_calls", None) or []
                if not tool_calls:
                    print("回答:", msg.content)
                    break
        else:
            print("(未生成最终回答)")
