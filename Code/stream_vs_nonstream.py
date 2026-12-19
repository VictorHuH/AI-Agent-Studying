"""流式 vs 非流式：同一个问题，两种调用方式，对比首字出现时间。
用法: python -X utf8 Code/stream_vs_nonstream.py
"""
import os
import time

from openai import OpenAI

client = OpenAI(
    api_key=os.getenv("ARK_API_KEY"),
    base_url="https://ark.cn-beijing.volces.com/api/plan/v3",
)
MODEL = "deepseek-v4.1-flash-1214"
MESSAGES = [{"role": "user", "content": "用三句话介绍什么是 RAG"}]


def non_stream():
    """非流式：等模型全部生成完，一次性拿到完整字符串"""
    t0 = time.time()
    resp = client.chat.completions.create(model=MODEL, messages=MESSAGES)
    first = time.time() - t0
    print(resp.choices[0].message.content)
    print(f"\n[非流式] 首字 {first:.2f}s / 总耗时 {time.time() - t0:.2f}s")


def stream():
    """流式：模型每生成一小段就返回一个 chunk，收到就立刻打印"""
    t0 = time.time()
    resp = client.chat.completions.create(model=MODEL, messages=MESSAGES, stream=True)
    first = None
    answer = ""                      # 循环前
    for chunk in resp:
        thinking = chunk.choices[0].delta.reasoning_content
        if thinking:
            print(thinking, end="", flush=True)
        text = chunk.choices[0].delta.content   # 注意：是 delta.content，不是 message.content
        if text:
            answer += text               # 累积：留到循环结束后使用
            if first is None:
                first = time.time() - t0
            print(text, end="", flush=True)     # 不换行、立刻刷出，所以能看见逐字出现
    print(f"\n[流式]   首字 {first:.2f}s / 总耗时 {time.time() - t0:.2f}s")
    print(len(answer))


if __name__ == "__main__":
    print("===== 非流式 =====")
    non_stream()
    print("\n===== 流式 =====")
    stream()
