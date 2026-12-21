"""用真实模型数不同文本的 token，观察 tokenizer 的切分特点。

用法：
    python -X utf8 Code/token_count.py

key 只从环境变量 ARK_API_KEY 读取，不要写进本文件（仓库会推送 GitHub）。
"""
import os

from openai import OpenAI

MODEL = "deepseek-v4.1-flash-1214"
BASE_URL = "https://ark.cn-beijing.volces.com/api/plan/v3"

SAMPLES = [
    ("中文短句", "大模型应用开发"),
    ("对应英文", "Large language model application development"),
    ("连续数字", "01234567890123456789012345678901234567890123456789"),
    ("重复字符", "!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!"),
    ("一行 JSON", '{"name": "智慧路灯", "budget": 320, "status": "done"}'),
]


def count(client: OpenAI, text: str) -> int:
    """返回一次请求的输入 token（含对话格式的固定开销）。"""
    resp = client.chat.completions.create(
        model=MODEL,
        messages=[{"role": "user", "content": text}],
        max_tokens=5,
    )
    return resp.usage.prompt_tokens


if __name__ == "__main__":
    client = OpenAI(api_key=os.environ["ARK_API_KEY"], base_url=BASE_URL)
    base = count(client, "a")
    print(f"对话格式的固定开销：{base - 1} token（按单个字母占 1 token 估算）\n")
    print(f"{'样本':<10}{'字符数':>6}{'token数':>8}{'每token字符数':>12}")
    for label, text in SAMPLES:
        tokens = count(client, text) - base + 1
        print(f"{label:<10}{len(text):>6}{tokens:>8}{len(text) / tokens:>12.2f}")
