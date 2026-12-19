"""流式 + 工具调用（完整版）：拼装工具调用 → 执行 → 回填 → 流式输出最终回答。
和手写 Agent 循环是同一套流程，只是每一轮模型输出改成了流式。
用法: python -X utf8 Code/stream_tool_call.py
"""
import json

from stream_vs_nonstream import MODEL, client

TOOLS = [{
    "type": "function",
    "function": {
        "name": "get_weather",
        "description": "查询指定城市的天气",
        "parameters": {
            "type": "object",
            "properties": {"city": {"type": "string", "description": "城市名"}},
            "required": ["city"],
        },
    },
}]


def get_weather(city: str) -> str:
    return f"{city}：晴，12℃"          # 模拟工具


def stream_turn(messages):
    """跑一轮：正文边收边打印；工具调用按 index 拼装。返回 (完整正文, 拼好的工具调用列表)"""
    answer = ""
    calls = []                            # calls[i] 对应 index=i 的那次调用
    resp = client.chat.completions.create(
        model=MODEL, messages=messages, tools=TOOLS, stream=True)
    for chunk in resp:
        delta = chunk.choices[0].delta
        if delta.content:
            answer += delta.content
            print(delta.content, end="", flush=True)
        for tc in delta.tool_calls or []:
            while len(calls) <= tc.index:  # 第一次见到 index=i 时，先建一个空位
                calls.append({"id": "", "name": "", "arguments": ""})
            c = calls[tc.index]
            c["id"] += tc.id or ""         # id 和 name 只在第一个碎片里出现
            c["name"] += tc.function.name or ""
            c["arguments"] += tc.function.arguments or ""   # arguments 是 JSON 文本的碎片
    return answer, calls


if __name__ == "__main__":
    messages = [{"role": "user", "content": "上海今天天气怎么样？"}]

    print("===== 第一轮：模型决定调用工具 =====")
    answer, calls = stream_turn(messages)
    print("\n拼装后的工具调用:", calls)

    print("\n===== 执行工具并回填 =====")
    messages.append({
        "role": "assistant", "content": answer or None,
        "tool_calls": [{"id": c["id"], "type": "function",
                        "function": {"name": c["name"], "arguments": c["arguments"]}} for c in calls]})
    for c in calls:
        result = get_weather(**json.loads(c["arguments"]))   # 拼完整后才能解析
        print(f"{c['name']}({c['arguments']}) -> {result}")
        messages.append({"role": "tool", "tool_call_id": c["id"], "content": result})

    print("\n===== 第二轮：模型根据工具结果回答 =====")
    stream_turn(messages)
    print()
