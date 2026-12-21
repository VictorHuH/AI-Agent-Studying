"""Agent 任务的 token 消耗对比：原始历史 vs 替换已读的工具结果。

用法：
    python -X utf8 Code/token_agent.py            # 基线：历史原样保留
    python -X utf8 Code/token_agent.py --shrink   # 改造：旧的工具结果换成占位符

key 只从环境变量 ARK_API_KEY 读取，不要写进本文件（仓库会推送 GitHub）。
"""
import argparse
import os
import re

from openai import OpenAI

MODEL = "deepseek-v4.1-flash-1214"
BASE_URL = "https://ark.cn-beijing.volces.com/api/plan/v3"
PARTS = 6

# 估算价格用的倍数（假设值，不是任何模型的实际报价）
PRICE_INPUT = 1.0
PRICE_CACHED = 0.2
PRICE_OUTPUT = 3.0

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "get_part",
            "description": f"读取资料的第 n 部分（n 为 1 到 {PARTS}）。必须按顺序读："
                           "只有上一个部分读完后，才能读下一个部分，跳着读会失败。",
            "parameters": {
                "type": "object",
                "properties": {
                    "n": {"type": "integer", "description": "要读取的部分编号"}
                },
                "required": ["n"],
            },
        },
    }
]

SYSTEM = (
    "你是资料整理助手。请按顺序读完资料的全部部分，"
    "然后回答：每个部分对应的项目名称和预算分别是多少，哪个项目的预算最高。"
)


def make_part(n: int) -> str:
    """生成第 n 部分资料：一行关键信息 + 大段明细，模拟搜索或读文档返回的大结果。"""
    projects = [("智慧路灯", 320), ("河道监测", 870), ("社区配送", 560),
                ("停车场改造", 430), ("校园节水", 210), ("园区巡检", 690)]
    name, budget = projects[n - 1]
    lines = [f"第{n}部分", f"项目名称：{name}；预算：{budget} 万元", "明细："]
    items = ["传感器", "网关", "摄像头", "控制器", "交换机", "电源", "机柜", "线缆",
             "支架", "软件许可", "安装服务", "运维服务"]
    for i in range(36):
        item = items[i % len(items)]
        qty = (n * 17 + i * 13) % 90 + 10
        price = (n * 29 + i * 7) % 400 + 50
        lines.append(f"{i + 1:02d} {item} 数量 {qty} 单价 {price} 元 小计 {qty * price} 元")
    return "\n".join(lines)


def key_line(text: str) -> str:
    """替换前要保留的关键信息：含项目名称和预算的那一行。"""
    m = re.search(r"项目名称.*", text)
    return m.group(0) if m else ""


def run(shrink: bool) -> None:
    client = OpenAI(api_key=os.environ["ARK_API_KEY"], base_url=BASE_URL)
    original = {}  # tool_call_id -> 原始工具结果
    messages = [{"role": "system", "content": SYSTEM}]
    total = {"input": 0, "cached": 0, "output": 0}
    last_round_ids = set()

    print(f"模式：{'替换旧工具结果' if shrink else '保留完整历史'}")
    print("轮次  输入token  其中缓存命中  输出token")
    for round_no in range(1, 21):
        if shrink:
            for m in messages:
                if m["role"] == "tool" and m["tool_call_id"] not in last_round_ids:
                    text = original[m["tool_call_id"]]
                    head = text.splitlines()[0]
                    m["content"] = f"[{head}已读取，明细已省略；要点：{key_line(text)}；需要原文可重新调用 get_part]"

        resp = client.chat.completions.create(model=MODEL, messages=messages, tools=TOOLS)
        u = resp.usage
        cached = u.prompt_tokens_details.cached_tokens or 0
        total["input"] += u.prompt_tokens
        total["cached"] += cached
        total["output"] += u.completion_tokens
        print(f"{round_no:>3}  {u.prompt_tokens:>8}  {cached:>10}  {u.completion_tokens:>8}")

        msg = resp.choices[0].message
        messages.append(msg.model_dump(exclude_none=True))
        if not msg.tool_calls:
            print("\n模型最终回答：")
            print(msg.content)
            break

        last_round_ids = {tc.id for tc in msg.tool_calls}
        for tc in msg.tool_calls:
            n = int(__import__("json").loads(tc.function.arguments)["n"])
            expected = len(original) + 1
            if n != expected:
                result = f"读取失败：必须先读第 {expected} 部分。"
            else:
                result = make_part(n)
            original[tc.id] = result
            messages.append({"role": "tool", "tool_call_id": tc.id, "content": result})

    uncached = total["input"] - total["cached"]
    cost = uncached * PRICE_INPUT + total["cached"] * PRICE_CACHED + total["output"] * PRICE_OUTPUT
    print(f"\n合计：输入 {total['input']}（其中缓存命中 {total['cached']}），输出 {total['output']}")
    print(f"按假设倍数折算的成本（输入=1，缓存命中=0.2，输出=3）：{cost:,.0f}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--shrink", action="store_true", help="把已读过的工具结果替换成占位符")
    args = parser.parse_args()
    run(args.shrink)
