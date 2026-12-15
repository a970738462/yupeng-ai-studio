// Pages Function: GET /health
export async function onRequestGet({ env }) {
  const configured = Boolean(env.LLM_API_KEY && env.LLM_MODEL);
  return new Response(
    JSON.stringify({
      status: "ok",
      llm_configured: configured,
      backend: "cf-pages-function",
    }),
    {
      status: 200,
      headers: { "Content-Type": "application/json; charset=utf-8" },
    }
  );
}
