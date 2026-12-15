// 选品打分共享逻辑（Cloudflare Pages Functions 运行时，JS/TS）
// 由 backend/main.py 的规则打分与可选 LLM 调用平移而来。
// 未配置 LLM_* 环境变量时，仅走本地规则兜底。

export const CATEGORY_LABELS = {
  beauty: "美妆个护",
  home: "家居生活",
  "3c": "3C 数码",
  apparel: "服饰配饰",
  health: "健康保健",
  other: "其他",
};

function toNumberOrNull(v) {
  if (v === null || v === undefined || v === "") return null;
  const n = Number(v);
  return Number.isNaN(n) ? null : n;
}

// 本地规则打分：无外部模型时的兜底，便于免费环境先跑通。
export function ruleScore(data) {
  let score = 50;
  const notes = [];
  const price = toNumberOrNull(data.price);
  const margin = toNumberOrNull(data.margin);
  const desc = String(data.desc || "");

  if (price === null) {
    notes.push("未填售价，建议补充后再评估。");
  } else if (price >= 15 && price <= 60) {
    score += 12;
    notes.push("售价处于常见投流测试客单区间。");
  } else {
    notes.push("售价偏离常见投流区间，建议核对定价与运费。");
  }

  if (margin === null) {
    notes.push("未填毛利，建议核算采购、物流与退款成本。");
  } else if (margin >= 35) {
    score += 15;
    notes.push("毛利空间可覆盖一部分投放成本。");
  } else {
    notes.push("毛利偏薄，需重点关注广告消耗与退货率。");
  }

  if (desc.length >= 20) {
    score += 10;
    notes.push("卖点描述较完整，可继续提炼主图与短视频文案。");
  } else {
    notes.push("卖点信息不足，建议补充材质、目标人群与差异化。");
  }

  score = Math.max(5, Math.min(98, Math.round(score)));
  return { score, notes, source: "rule" };
}

// 调用 OpenAI 兼容 /chat/completions；失败或未配置返回 null，由调用方兜底。
export async function llmScore(data, env) {
  const base = (env.LLM_BASE_URL || "").replace(/\/+$/, "");
  const key = env.LLM_API_KEY || "";
  const model = env.LLM_MODEL || "";
  if (!base || !key || !model) return null;

  const category = CATEGORY_LABELS[data.category] || data.category || "其他";
  const prompt =
    "你是跨境电商选品分析师。根据以下产品信息给出选品评估，" +
    '严格返回 JSON：{"score": 0-100 的整数, "notes": ["建议1", "建议2", "建议3"]}。\n' +
    `标题：${data.title}\n品类：${category}\n售价(USD)：${data.price ?? "无"}\n` +
    `预估毛利(%)：${data.margin ?? "无"}\n描述：${data.desc || "无"}`;

  try {
    const resp = await fetch(`${base}/chat/completions`, {
      method: "POST",
      headers: {
        Authorization: `Bearer ${key}`,
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        model,
        messages: [
          { role: "system", content: "只输出 JSON，不要多余解释。" },
          { role: "user", content: prompt },
        ],
        temperature: 0.3,
      }),
    });
    if (!resp.ok) return null;
    const j = await resp.json();
    const content = j?.choices?.[0]?.message?.content || "";
    const match = content.match(/\{[\s\S]*\}/);
    if (!match) return null;
    const parsed = JSON.parse(match[0]);
    const score = Math.max(5, Math.min(98, Math.round(Number(parsed.score) || 50)));
    const notes = (Array.isArray(parsed.notes) ? parsed.notes : []).map(String).slice(0, 5);
    return { score, notes, source: "llm" };
  } catch {
    return null;
  }
}
