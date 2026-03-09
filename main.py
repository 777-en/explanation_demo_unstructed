#!/usr/bin/env python3
"""Data Agent Demo - 智能数据代理入口."""
import argparse
import logging

from agent import create_data_agent, run_agent

# 配置日志，便于调试 ES/Neo4j 等工具调用
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%H:%M:%S",
)


def main():
    parser = argparse.ArgumentParser(description="智能 Data Agent - 查询知识图谱与原文语料")
    parser.add_argument(
        "-q", "--question",
        type=str,
        help="直接传入问题，非交互模式",
    )
    parser.add_argument(
        "-i", "--interactive",
        action="store_true",
        help="交互模式，持续接受用户输入",
    )
    parser.add_argument(
        "--stream",
        action="store_true",
        help="流式输出（仅与 -q 一起使用时有效）",
    )
    args = parser.parse_args()

    agent = create_data_agent()

    if args.question:
        result = run_agent(args.question, agent=agent, stream=args.stream)
        if args.stream:
            for event in result:
                msgs = event.get("messages", [])
                for m in msgs:
                    if hasattr(m, "content") and m.content:
                        tc = getattr(m, "tool_calls", None) or []
                        if not tc:
                            print(m.content, end="", flush=True)
            print()
        else:
            messages = result.get("messages", [])
            for msg in reversed(messages):
                if hasattr(msg, "content") and msg.content:
                    if not (getattr(msg, "tool_calls", None) or []):
                        print("回答:", msg.content)
                        break
    elif args.interactive:
        from agent.agent import run_agent_interactive
        run_agent_interactive(agent)
    else:
        parser.print_help()
        print("\n示例:")
        print('  python main.py -q "知识图谱中有哪些类型的实体和关系？"')
        print('  python main.py -q "星舰系统试飞从哪里升空？"')
        print("  python main.py -i")


if __name__ == "__main__":
    main()
