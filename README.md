# 免费起步的 AI 内容工作台（落地页 + 选品后端 + 离线样片 Demo）

面向投流承接与内容试产：落地页与选品后端在免费托管跑通；AI 漫剧、数字人以离线样片方式验证流程。免费 GPU 不支持 7×24 直播与批量量产。

## 目录结构

```
new-chat-2/
├── landing/                # 落地页静态站 → Cloudflare Pages
│   └── index.html
├── functions/              # 选品后端（免卡 Pages Functions）→ 与落地页同站 /api/*
│   ├── health.js           # GET /health
│   ├── api/pick.js         # POST /api/pick
│   └── _lib/pick.js        # 规则打分 + 可选外部 LLM
├── backend/                # 备选 Python FastAPI 参考实现（Render 等容器平台用）
│   ├── main.py
│   ├── requirements.txt
│   └── .env.example
├── hf-space/               # 离线渲染 Demo → HF Space (ZeroGPU，待账号达标)
│   ├── app.py
│   ├── requirements.txt
│   └── README.md
└── README.md               # 本指南
```

## 一、部署落地页（Cloudflare Pages）

1. 把 `landing/` 目录推到一个 GitHub 仓库。
2. Cloudflare 后台 → **Workers & Pages → Create → Pages → Import an existing Git repository**，选中仓库。
3. 构建配置：
   - 构建命令：`exit 0`（纯静态）
   - 输出目录：`landing`（或按仓库实际路径填写）
4. 点 **Deploy**，完成后自动分配 `*.pages.dev` 子域。

## 二、部署选品后端（Cloudflare Pages Functions，免卡）

> 选型说明：Render / Koyeb / Railway / Fly / Cloud Run 新账号普遍要求绑卡或预授权；Vercel Hobby 免费档仅限个人用途、不可商用。因此选品后端用与落地页同站的 **Pages Functions**（JS 运行时），免新平台、免绑卡、同域无跨域问题。`backend/` 下的 Python FastAPI 仅作为容器平台备选参考。

1. 落地页 Pages 项目已连接仓库后，`functions/` 目录会被自动识别为接口：
   - `functions/health.js` → `GET /health`
   - `functions/api/pick.js` → `POST /api/pick`
2. 如需接外部大模型，在 Pages 项目 **Settings → Environment Variables** 配置（不要把 Key 写进代码或提交仓库）：

   | 变量 | 说明 | 免费示例（以官方后台为准） |
   |---|---|---|
   | `LLM_BASE_URL` | OpenAI 兼容接口地址，留空走本地规则 | 硅基流动：`https://api.siliconflow.cn/v1` |
   | `LLM_API_KEY` | 外部大模型 Key，在平台控制台生成 | 留空则不调用 |
   | `LLM_MODEL` | 模型名，在平台 Models 列表复制免费条目 | `Qwen/Qwen2.5-7B-Instruct`（示例） |

   免费通道（OpenAI 兼容，额度/免费模型/限速以后台为准）：
   - **硅基流动（主选，当前网络实测可达）**：`cloud.siliconflow.cn` 手机号注册 → API Keys 取 Key；≤9B 开源模型长期免费，新用户另有赠金，未实名会限速。产品分析信息会经国内云端。
   - **OpenRouter（备选，海外多模型 `:free`）**：`openrouter.ai/keys` 取 Key；部分网络/代理出口会被风控拒绝注册，以页面提示为准。
   - **Groq（备选，快）**：`console.groq.com/keys`；当前网络实测控制台与 API 均 403，仅在网络可达时使用。
   - 不接模型：三项留空，后端用本地规则打分兜底。
3. 部署后校验：
   - `GET https://你的站点.pages.dev/health` 返回 `{"status":"ok","llm_configured":...}`。
   - `POST https://你的站点.pages.dev/api/pick` 返回评分与建议。
4. 前端默认调用同站相对路径 `/api/pick`；`landing/index.html` 里 `BACKEND_URL` 留空即可，另接外部后端时再填其地址。

> Pages Functions 按请求执行、无常驻进程；规则打分与外部 API 调用均可承载，不适合在函数内加载开源模型权重。

## 三、部署开源模型工作台（Hugging Face Space）

> 2026-12 政策（以 HF 后台为准）：**Static Space** 纯前端、免费立即可建；**Gradio/Docker 跑在 CPU Basic 上创建需 PRO**（个人约 $9/月）。免费个人账号在**邮箱已验证 + 注册满 30 天、状态良好**的前提下，最多可建 **2 个 ZeroGPU Gradio Space**；ZeroGPU 按请求分配共享 GPU、访客每日有免费配额、可能排队或休眠。
>
> 当前账号 `yupengstudio` 为 2026-12-15 新注册，未满 30 天，新建页 Gradio/Docker 置灰（Paid），ZeroGPU 入口暂未开放。`hf-space/` 代码已备齐，待账号达标后再建 Space，当前先不创建无算力的 Static 空壳。

达标后的部署步骤：

1. HF → **New Space** → SDK 选 **Gradio** → 硬件选 **ZeroGPU**（免费账号上限 2 个）。
2. 上传 `hf-space/` 内 `app.py`、`requirements.txt`。
3. 构建完成后 **Restart**，通过 Space 子域访问；首次进对话/出图/视频 Tab 会下载权重。
4. 数字人为接入位，见 `hf-space/README.md` 与 `app.py` 内 TODO 注释。

### 已接入的开源模型

| Tab | 模型 / 服务 | 用途 | 显存/资源参考 | 许可 |
|---|---|---|---|---|
| 对话助手 | `Qwen/Qwen2.5-1.5B-Instruct` | 选品/内容对话 | BF16 约 3GB | Apache-2.0 |
| 漫剧关键帧 | `black-forest-labs/FLUX.1-schnell` | 文生图、分镜首帧 | 约 12GB | Apache-2.0 |
| 漫剧片段 | `Lightricks/LTX-Video` | 轻量文生视频短样片 | 480p 短片段 | LTX 社区许可，商用前核对 |
| AI 配音 | edge-tts（在线语音） | 中文/多语种 TTS 出 MP3 | CPU 可跑 | 在线服务条款，商用前核对 |
| 数字人口播 | SadTalker（接入位） | 照片+音频对口型 | 最低 4GB | 见仓库 LICENSE |

> 图像模型省显存切换：编辑 `app.py` 顶部 `IMAGE_MODEL_ID`，可改为 `stabilityai/sdxl-turbo`（6~8GB，许可为 Stability RAIL，商用前核对）。

### 后端接开源模型的路线

Pages Function 不在进程内加载权重。后端接开源模型走 HTTP：在有 GPU 的机器上跑 llama.cpp / vLLM / Ollama 开放接口，把 `LLM_BASE_URL` 指向该兼容端点即可。

## 四、绑定免费域名

1. 申请域名：
   - **eu.org**：`nic.eu.org` 注册 Contact Handle → 邮箱验证 → 提交域名与 NS（人工审核约 1–7 天）。
   - **is-a.dev**：fork `github.com/is-a-dev/register`，在 `domains/` 加配置文件提 PR。
2. DNS 托管放 Cloudflare 免费版：**Add site** → 选 **Free** 计划，拿到两个 nameserver 填入域名注册商处。
3. Cloudflare 状态变 **Active** 后，在 **DNS** 加记录：
   - 指向 Pages 站点：CNAME → `xxx.pages.dev`
4. 回到 Pages 项目的 **Custom Domains** 填入域名，完成校验。

## 五、免费额度与限制（以各平台后台为准）

| 能力 | 免费是否可做 | 说明 |
|---|---|---|
| 落地页静态站 | ✅ | Cloudflare Pages 免费带宽 |
| 选品后端 / 接外部 API | ✅ | Cloudflare Pages Functions，按请求执行、免绑卡；规则打分与外部 API 调用均可承载 |
| 开源对话 LLM（1.5B） | ⚠️ 受限 | 满 30 天 + 邮箱验证后，可在 2 个 ZeroGPU Gradio Space 上跑 Qwen2.5-1.5B；新账号当前不可建 |
| 开源文生图（关键帧） | ⚠️ 受限 | 同上 ZeroGPU 额度内跑 FLUX.1-schnell / SDXL-Turbo；免费共享 GPU 有配额与排队 |
| 后端内加载开源模型权重 | ❌ | Pages Function 内存/执行时长受限，跑不动权重；需另备算力机或走外部免费 API |
| 漫剧/数字人离线短样片 | ⚠️ | 免费 GPU 额度有限、会话制，不能量产 |
| 7×24 直播数字人 | ❌ | 需常驻 GPU + 推流通道，免费档不具备 |
| 自托管开源大模型常驻线上服务 | ❌ | 免费无常驻 GPU；可行替代为本机 Ollama/llama.cpp、Colab/Kaggle 临时会话，或付费按需 GPU |

## 六、商用提醒

- 开源模型授权不同：Wan2.1 为 Apache 2.0；HunyuanVideo 为腾讯社区许可；LTX 为双许可。投流商用前核对对应仓库 LICENSE。
- API Key、密钥只放后端环境变量，不要进前端页面或公开仓库。
- 免费服务可能随时调整额度、休眠或回收，重要数据定期备份。

## 七、后续扩展方向

- 样片流程跑通后，漫剧/数字人量产可改为**按时计费的付费 GPU**（如按需租 24GB 级显卡，不用常开）。
- 选品后端稳定后，再升级到常驻后端或独立 VPS。
