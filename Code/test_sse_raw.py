"""看 SDK 的 for 循环背后：HTTP 流上真实传过来的每一行（SSE 原始格式）。
绕开 SDK 的解析，直接用 httpx 读原始响应流；配置复用 stream_vs_nonstream.py。
用法: python -X utf8 Code/test_sse_raw.py
"""
import httpx

from stream_vs_nonstream import MESSAGES, MODEL, client

url = str(client.base_url) + "chat/completions"
body = {"model": MODEL, "messages": MESSAGES, "stream": True}
headers = {"Authorization": f"Bearer {client.api_key}"}

with httpx.stream("POST", url, headers=headers, json=body) as resp:
    print("状态码:", resp.status_code)
    print("Content-Type:", resp.headers.get("content-type"))
    for line in resp.iter_lines():
        print(line)
