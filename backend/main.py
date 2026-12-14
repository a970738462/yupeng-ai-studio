"""
选品后端骨架（适配 Render 免费档）
- GET  /health        健康检查
- POST /api/pick      选品分析：无 LLM Key 时走本地规则；配置后对接 OpenAI 兼容接口

模型接入路线（按资源条件三选一）：
  1. 外部闭源/商用 API：LLM_BASE_URL + LLM_API_KEY + LLM_MODEL 指向对应服务。
  2. 自托管开源模型：把 LLM_BASE_URL 指向你自己 GPU 机器上的 OpenAI 兼容端点
     （llama.cpp server / vLLM / Ollama 开放接口），LLM_API_KEY 按端点要求填。
  3. 不接模型：留空，走本地规则打分兜底。

注意：Render 免费档 512MB 内存 / 共享 CPU，不适合在进程内直接加载开源权重；
本地开源模型请跑在有算力的机器上，后端通过 HTTP 调用其兼容端点。

启动命令（Render）：uvicorn main:app --host 0.0.0.0 --port $PORT
"""

import os
import re
from typing import List, Optional

import httpx
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

# ===== 环境变量 =====
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "").rstrip("/")
LLM_API_KEY = os.getenv("LLM_API_KEY", "")
LLM_MODEL = os.getenv("LLM_MODEL", "")
CORS_ORIGINS = [
    origin.strip()
    for origin in os.getenv("CORS_ORIGINS", "*").split(",")
    if origin.strip()
]

app = FastAPI(title="Yupeng Pick Backend", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


class PickRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    category: str = Field("other", max_length=40)
    price: Optional[float] = Field(None, ge=0)
    margin: Optional[float] = Field(None, ge=0, le=100)
    desc: Optional[str] = Field("", max_length=2000)


class PickResult(BaseModel):
    score: int
    notes: List[str]
    source: str  # "rule" | "llm"


CATEGORY_LABELS = {
    "beauty": "美妆个护",
    "home": "家居生活",
    "3c": "3C 数码",
    "apparel": "服饰配饰",
    "health": "健康保健",
    "other": "其他",
}


def rule_score(req: PickRequest) -> PickResult:
    """本地规则打分：无外部模型时的兜底，便于免费环境先跑通。"""
    score = 50
    notes: List[str] = []

    if req.price is not None:
        if 15 <= req.price <= 60:
            score += 12
            notes.append("售价处于常见投流测试客单区间。")
        else:
            notes.append("售价偏离常见投流区间，建议核对定价与运费。")
    else:
        notes.append("未填售价，建议补充后再评估。")

    if req.margin is not None:
        if req.margin >= 35:
            score += 15
            notes.append("毛利空间可覆盖一部分投放成本。")
        else:
            notes.append("毛利偏薄，需重点关注广告消耗与退货率。")
    else:
        notes.append("未填毛利，建议核算采购、物流与退款成本。")

    if req.desc and len(req.desc) >= 20:
        score += 10
        notes.append("卖点描述较完整，可继续提炼主图与短视频文案。")
    else:
        notes.append("卖点信息不足，建议补充材质、目标人群与差异化。")

    score = max(5, min(98, round(score)))
    return PickResult(score=score, notes=notes, source="rule")


async def llm_score(req: PickRequest) -> Optional[PickResult]:
    """调用 OpenAI 兼容 /chat/completions；失败返回 None 由调用方兜底。"""
    if not (LLM_BASE_URL and LLM_API_KEY and LLM_MODEL):
        return None

    category = CATEGORY_LABELS.get(req.category, req.category)
    prompt = (
        "你是跨境电商选品分析师。根据以下产品信息给出选品评估，"
        '严格返回 JSON：{"score": 0-100 的整数, "notes": ["建议1", "建议2", "建议3"]}。\n'
        f"标题：{req.title}\n品类：{category}\n售价(USD)：{req.price}\n"
        f"预估毛利(%)：{req.margin}\n描述：{req.desc or '无'}"
    )

    payload = {
        "model": LLM_MODEL,
        "messages": [
            {"role": "system", "content": "只输出 JSON，不要多余解释。"},
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.3,
    }
    headers = {"Authorization": f"Bearer {LLM_API_KEY}", "Content-Type": "application/json"}

    try:
        async with httpx.AsyncClient(timeout=20) as client:
            resp = await client.post(
                f"{LLM_BASE_URL}/chat/completions", headers=headers, json=payload
            )
            resp.raise_for_status()
            data = resp.json()
        content = data["choices"][0]["message"]["content"]
        match = re.search(r"\{.*\}", content, re.S)
        if not match:
            return None
        import json

        parsed = json.loads(match.group(0))
        score = int(max(5, min(98, float(parsed.get("score", 50)))))
        notes = [str(n) for n in parsed.get("notes", [])][:5]
        return PickResult(score=score, notes=notes, source="llm")
    except Exception:
        return None


@app.get("/health")
async def health():
    return {"status": "ok", "llm_configured": bool(LLM_API_KEY and LLM_MODEL)}


@app.post("/api/pick", response_model=PickResult)
async def analyze(req: PickRequest):
    llm_result = await llm_score(req)
    if llm_result is not None:
        return llm_result
    return rule_score(req)
