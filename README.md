# 免费起步的 AI 内容工作台（落地页 + 选品后端 + 离线样片 Demo）

面向投流承接与内容试产：落地页与选品后端在免费托管跑通；AI 漫剧、数字人以离线样片方式验证流程。免费 GPU 不支持 7×24 直播与批量量产。

## 目录结构

```
landing/                # 落地页静态站 → 部署到 Cloudflare Pages
  └── index.html
backend/                # 选品后端 → 部署到 Render 免费档
  ├── main.py
  ├── requirements.txt
  └── .env.example
hf-space/               # 开源模型工作台 → 部署到 Hugging Face Space (ZeroGPU)
  ├── app.py
  ├── requirements.txt
  └── README.md
```

## 一、部署落地页（Cloudflare Pages）

1. 把 `landing/` 目录推到 GitHub 仓库（本仓库已含）。
2. Cloudflare 后台 → **Workers & Pages → Create → Pages → Import an existing Git repository**，选中仓库。
3. 构建配置：构建命令 `exit 0`（纯静态），输出目录 `landing`。
4. 点 **Deploy**，完成后自动分配 `*.pages.dev` 子域。

## 二、部署选品后端（Render）

1. Render Dashboard → **New → Web Service**，连接后端所在仓库。
2. 运行时选 Python；启动命令：`uvicorn main:app --host 0.0.0.0 --port $PORT`；根目录设为 `backend/`。
3. 计算计划选 **Free**。
4. **Environment** 面板配置环境变量（不要把 Key 写进代码或提交仓库）：

   | 变量 | 说明 | 示例 |
   |---|---|---|
   | `LLM_BASE_URL` | OpenAI 兼容接口地址，留空走本地规则 | `https://api.deepseek.com/v1` |
   | `LLM_API_KEY` | 外部大模型 Key | 留空则不调用 |
   | `LLM_MODEL` | 模型名 | `deepseek-chat` |
   | `CORS_ORIGINS` | 前端地址，逗号分隔；调试可填 `*` | `https://xxx.pages.dev` |

5. 部署后访问 `https://你的服务.onrender.com/health` 检查状态。
6. 回到 `landing/index.html`，把脚本里的 `BACKEND_URL` 改成后端地址，重新部署 Pages。

> Render 免费档：空闲 15 分钟休眠，下次请求唤醒（约 60 秒冷启动）；带宽与实例小时数有月度上限，不建议用于生产。

## 三、部署开源模型工作台（Hugging Face Space）

1. HF → **New Space** → SDK 选 **Gradio** → 硬件选 **ZeroGPU**。
2. 上传 `hf-space/` 内 `app.py`、`requirements.txt`。
3. 构建完成后 **Restart**，通过 Space 子域访问；首次进对话/出图 Tab 会下载权重。
4. 数字人、视频模型为接入位，见 `hf-space/README.md` 与 `app.py` 内 TODO 注释。

### 已接入的开源模型

| Tab | 模型 ID | 用途 | 显存参考 | 许可 |
|---|---|---|---|---|
| 对话助手 | `Qwen/Qwen2.5-1.5B-Instruct` | 选品/内容对话 | BF16 约 3GB | Apache-2.0 |
| 漫剧关键帧 | `black-forest-labs/FLUX.1-schnell` | 文生图、分镜首帧 | 约 12GB | Apache-2.0 |
| 数字人口播 | SadTalker（接入位） | 照片+音频对口型 | 最低 4GB | 见仓库 LICENSE |
| 漫剧片段 | 轻量视频模型（接入位） | 文生/图生视频 | 480p 轻量版 8GB 起 | 见仓库 LICENSE |

> 图像模型省显存切换：编辑 `app.py` 顶部 `IMAGE_MODEL_ID`，可改为 `stabilityai/sdxl-turbo`（6~8GB，许可为 Stability RAIL，商用前核对）。

### 后端接开源模型的路线

Render 免费档内存 512MB，不在进程内直接加载权重。后端接开源模型走 HTTP：在有 GPU 的机器上跑 llama.cpp / vLLM / Ollama 开放接口，把后端 `LLM_BASE_URL` 指向该兼容端点即可。

## 四、绑定免费域名

1. 申请域名：**eu.org**（`nic.eu.org` 注册 Contact Handle → 邮箱验证 → 提交域名与 NS，人工审核约 1–7 天）；或 **is-a.dev**（fork `github.com/is-a-dev/register`，在 `domains/` 加配置文件提 PR）。
2. DNS 托管放 Cloudflare 免费版：**Add site** → 选 **Free** 计划，拿到两个 nameserver 填入域名注册商处。
3. Cloudflare 状态变 **Active** 后，在 **DNS** 加记录：指向 Pages 的 CNAME → `xxx.pages.dev`；指向 Render 的 CNAME → Render 后台地址。
4. 回到 Pages / Render 的 **Custom Domains** 填入域名，完成校验。

## 五、免费额度与限制（以各平台后台为准）

| 能力 | 免费是否可做 | 说明 |
|---|---|---|
| 落地页静态站 | ✅ | Cloudflare Pages 免费带宽 |
| 选品后端 / 接外部 API | ✅ | Render 免费档会休眠，内存 512MB |
| 开源对话 LLM（1.5B） | ✅ | Space ZeroGPU 上跑 Qwen2.5-1.5B |
| 开源文生图（关键帧） | ✅ | Space ZeroGPU 上跑 FLUX.1-schnell / SDXL-Turbo |
| 选品小模型后端本地推理 | ⚠️ | Render 免费档跑不动，需另备算力机 |
| 漫剧/数字人离线短样片 | ⚠️ | 免费 GPU 额度有限，不能量产 |
| 7×24 直播数字人 | ❌ | 需常驻 GPU + 推流通道，免费档不具备 |

## 六、商用提醒

- 开源模型授权不同：Wan2.1 为 Apache 2.0；HunyuanVideo 为腾讯社区许可；LTX 为双许可。投流商用前核对对应仓库 LICENSE。
- API Key、密钥只放后端环境变量，不要进前端页面或公开仓库。
- 免费服务可能随时调整额度、休眠或回收，重要数据定期备份。
