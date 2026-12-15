// Pages Function: POST /api/pick
// 选品分析：配置了 LLM_* 环境变量则调外部兼容接口，否则走本地规则兜底。
import { ruleScore, llmScore } from "../_lib/pick.js";

const jsonHeaders = {
  "Content-Type": "application/json; charset=utf-8",
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Methods": "GET,POST,OPTIONS",
  "Access-Control-Allow-Headers": "Content-Type",
};

export async function onRequestOptions() {
  return new Response(null, { status: 204, headers: jsonHeaders });
}

export async function onRequestPost(context) {
  const { request, env } = context;
  let body;
  try {
    body = await request.json();
  } catch {
    body = {};
  }

  const title = String(body.title || "").trim();
  if (!title) {
    return new Response(JSON.stringify({ error: "title is required" }), {
      status: 400,
      headers: jsonHeaders,
    });
  }

  const data = {
    title,
    category: String(body.category || "other"),
    price: body.price,
    margin: body.margin,
    desc: String(body.desc || ""),
  };

  const llm = await llmScore(data, env);
  const result = llm || ruleScore(data);

  return new Response(JSON.stringify(result), {
    status: 200,
    headers: jsonHeaders,
  });
}
