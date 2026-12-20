"""知识库问答 HTTP 服务。

启动（在项目根目录执行）：
    uvicorn wiki_api:app --app-dir Code --reload
接口文档：http://127.0.0.1:8000/docs
"""
import json
import logging

from fastapi import FastAPI
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from ask_wiki import answer, answer_stream, retrieve

logger = logging.getLogger(__name__)

app = FastAPI(title="Wiki QA Service")


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=1000)


class AskResponse(BaseModel):
    answer: str


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/ask", response_model=AskResponse)
def ask(payload: AskRequest):
    """非流式：等模型完整生成后，一次性返回答案。"""
    hits = retrieve(payload.question)
    text = answer(payload.question, hits)
    return {"answer": text}


@app.post("/ask/stream")
def ask_stream(payload: AskRequest):
    """流式：收到模型正文增量后，立即包装成 SSE 推送。"""
    hits = retrieve(payload.question)

    def events():
        try:
            for text in answer_stream(payload.question, hits):
                data = json.dumps({"text": text}, ensure_ascii=False)
                yield f"data: {data}\n\n"
        except Exception:
            # 响应已经开始，不能再修改 HTTP 状态码；用流内事件通知客户端。
            logger.exception("Streaming model response failed")
            data = json.dumps({"error": "模型连接中断，请重试"}, ensure_ascii=False)
            yield f"data: {data}\n\n"

        yield "data: [DONE]\n\n"

    return StreamingResponse(events(), media_type="text/event-stream")
