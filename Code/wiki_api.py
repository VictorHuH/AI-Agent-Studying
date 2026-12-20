"""知识库问答 HTTP 服务。

启动（在项目根目录执行）：
    uvicorn wiki_api:app --app-dir Code --reload
接口文档：http://127.0.0.1:8000/docs
"""
import json
import logging

from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from ask_wiki import answer, answer_stream, retrieve
from guard import check_answer, check_question, find_leak

logger = logging.getLogger(__name__)

# 输出检查不通过时，不把内部原因返回给调用方，原因只写日志。
OUTPUT_REJECTED = "回答未通过安全检查，请换个问法重试"
HOLD_CHARS = 16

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
    # 输入检查：不通过就不检索、不调模型（硬防护，省下两次调用）
    reason = check_question(payload.question)
    if reason:
        raise HTTPException(status_code=400, detail=reason)

    hits = retrieve(payload.question)
    text = answer(payload.question, hits)

    # 输出检查：回答完整后才做，拦不住已经花掉的模型调用
    reason = check_answer(text, len(hits))
    if reason:
        logger.warning("Answer rejected: %s", reason)
        raise HTTPException(status_code=502, detail=OUTPUT_REJECTED)
    return {"answer": text}


@app.post("/ask/stream")
def ask_stream(payload: AskRequest):
    """流式：边收边推送；末尾 HOLD_CHARS 个字符先扣留，确认没有泄露特征后才发出。"""
    reason = check_question(payload.question)
    if reason:
        # 流还没开始，这里仍然可以返回 HTTP 400
        raise HTTPException(status_code=400, detail=reason)

    hits = retrieve(payload.question)

    def error_event(message):
        return f"data: {json.dumps({'error': message}, ensure_ascii=False)}\n\n"

    def events():
        # 扣留区：泄露特征（如 <资料>）可能被拆在相邻两段里，只看当前段会漏判。
        # 每次先检查"已发出 + 扣留 + 新段"，再只发出扣留区前面超出 HOLD_CHARS 的部分。
        # HOLD_CHARS 必须不短于 guard.LEAK_PATTERNS 里最长的特征，否则特征的前半截会先被发出去。
        sent, held = "", ""
        try:
            for text in answer_stream(payload.question, hits):
                held += text
                reason = find_leak(sent + held)
                if reason:
                    logger.warning("Stream blocked: %s", reason)
                    yield error_event(OUTPUT_REJECTED)
                    break
                if len(held) > HOLD_CHARS:
                    cut = len(held) - HOLD_CHARS
                    piece, held = held[:cut], held[cut:]
                    sent += piece
                    data = json.dumps({"text": piece}, ensure_ascii=False)
                    yield f"data: {data}\n\n"
            else:
                data = json.dumps({"text": held}, ensure_ascii=False)
                yield f"data: {data}\n\n"
                # 引用编号可能被拆开（[ 与 7]），只能在回答结束后检查；此时正文已经发完。
                reason = check_answer(sent + held, len(hits))
                if reason:
                    logger.warning("Stream answer rejected: %s", reason)
                    yield error_event(OUTPUT_REJECTED)
        except Exception:
            # 响应已经开始，不能再修改 HTTP 状态码；用流内事件通知客户端。
            logger.exception("Streaming model response failed")
            # 扣留的末尾已通过泄露检查，中断前先补发，不丢用户已经等到的内容。
            if held:
                data = json.dumps({"text": held}, ensure_ascii=False)
                yield f"data: {data}\n\n"
            data = json.dumps({"error": "模型连接中断，请重试"}, ensure_ascii=False)
            yield f"data: {data}\n\n"

        yield "data: [DONE]\n\n"

    return StreamingResponse(events(), media_type="text/event-stream")
