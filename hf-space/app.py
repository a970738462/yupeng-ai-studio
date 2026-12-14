"""
HF Space 开源模型工作台（ZeroGPU / Gradio）

已接入真实开源模型（懒加载，首次调用才下载权重）：
  1. 对话助手：Qwen/Qwen2.5-1.5B-Instruct（Apache-2.0，GPU 推理）
  2. 漫剧关键帧：black-forest-labs/FLUX.1-schnell（Apache-2.0，文生图）
     —— 显存紧张时可切换为 stabilityai/sdxl-turbo（6~8GB，许可见其 RAIL）

保留接入位（重模型，免费额度仅适合短样片）：
  3. 数字人口播：SadTalker 照片+音频对口型
  4. 漫剧片段：轻量文生/图生视频

注意：ZeroGPU 按请求分配、有每日时长配额；本 Space 不能做 7×24 直播数字人。
"""

import torch
import gradio as gr

# ===== 模型 ID 与全局缓存 =====
CHAT_MODEL_ID = "Qwen/Qwen2.5-1.5B-Instruct"
# 图像模型：默认 FLUX.1-schnell（Apache-2.0，约 12GB 显存）；省显存可换 "stabilityai/sdxl-turbo"
IMAGE_MODEL_ID = "black-forest-labs/FLUX.1-schnell"
IMAGE_IS_TURBO = IMAGE_MODEL_ID == "stabilityai/sdxl-turbo"

_DEVICE = "cuda" if torch.cuda.is_available() else "cpu"
_CACHE = {}


def _chat_model():
    """懒加载对话模型，返回 (tokenizer, model)。"""
    if "chat" not in _CACHE:
        from transformers import AutoModelForCausalLM, AutoTokenizer

        tokenizer = AutoTokenizer.from_pretrained(CHAT_MODEL_ID)
        model = AutoModelForCausalLM.from_pretrained(
            CHAT_MODEL_ID,
            torch_dtype=torch.bfloat16,
            device_map="auto",
        )
        _CACHE["chat"] = (tokenizer, model)
    return _CACHE["chat"]


def _image_pipe():
    """懒加载文生图流水线。"""
    if "image" not in _CACHE:
        from diffusers import AutoPipelineForText2Image

        dtype = torch.bfloat16 if _DEVICE == "cuda" else torch.float32
        pipe = AutoPipelineForText2Image.from_pretrained(IMAGE_MODEL_ID, torch_dtype=dtype)
        pipe = pipe.to(_DEVICE)
        _CACHE["image"] = pipe
    return _CACHE["image"]


# ===== 1. 对话助手（真实开源 LLM）=====
def chat_reply(message, history, system_prompt, max_new_tokens, temperature):
    if not message.strip():
        return ""
    try:
        tokenizer, model = _chat_model()
        # history 为 Gradio messages 格式，按 user/assistant 还原
        messages = [{"role": "system", "content": system_prompt}]
        for turn in history:
            messages.append({"role": turn["role"], "content": turn["content"]})
        messages.append({"role": "user", "content": message})

        text = tokenizer.apply_chat_template(
            messages, tokenize=False, add_generation_prompt=True
        )
        inputs = tokenizer(text, return_tensors="pt").to(model.device)
        out = model.generate(
            **inputs,
            max_new_tokens=int(max_new_tokens),
            do_sample=True,
            temperature=float(temperature),
            top_p=0.9,
        )
        reply = tokenizer.decode(out[0][inputs["input_ids"].shape[1]:], skip_special_tokens=True)
        return reply.strip() or "（模型未返回内容，请换个问法）"
    except Exception as e:
        return f"对话模型加载或推理失败：{type(e).__name__}: {e}"


# ===== 2. 漫剧关键帧（真实开源文生图）=====
def generate_image(prompt, negative, width, height, steps, seed):
    if not prompt.strip():
        return None, "请输入画面提示词。"
    try:
        pipe = _image_pipe()
        generator = torch.Generator(device=_DEVICE).manual_seed(int(seed))
        kwargs = {
            "prompt": prompt,
            "negative_prompt": negative or "",
            "width": int(width),
            "height": int(height),
            "generator": generator,
        }
        if IMAGE_IS_TURBO:
            # SDXL-Turbo：guidance_scale=0，1~4 步
            kwargs["num_inference_steps"] = min(int(steps), 4)
            kwargs["guidance_scale"] = 0.0
        else:
            # FLUX.1-schnell：4 步，guidance_scale=0
            kwargs["num_inference_steps"] = 4
            kwargs["guidance_scale"] = 0.0
        image = pipe(**kwargs).images[0]
        return image, f"已用 {IMAGE_MODEL_ID} 生成关键帧（{width}×{height}）。"
    except Exception as e:
        return None, f"图像模型加载或推理失败：{type(e).__name__}: {e}"


# ===== 3. 数字人口播（SadTalker 接入位，重模型）=====
def render_talker(source_image, audio, size, batch_size, use_enhancer, still_mode):
    """TODO 接入 SadTalker：
    1. 克隆仓库与权重到 Space（或从 HF Hub 拉取）；
    2. 调用 inference：--source_image 照片 --driven_audio 音频
       --size {size} --batch_size {batch_size} --preprocess crop --still {still_mode}；
       enhancer 仅在 use_enhancer 时传 gfpgan；
    3. 返回生成的 MP4。
    低显存默认：256 / batch 1 / 关增强；高清与增强需 8GB+ 显存。
    """
    if source_image is None or audio is None:
        return None, "请先上传正面照片和音频（WAV/MP3）。"
    return None, (
        "数字人推理占位已就绪。参数："
        f"分辨率 {size}，batch {batch_size}，增强 {'开' if use_enhancer else '关'}，"
        f"still {'开' if still_mode else '关'}。\n"
        "接入 SadTalker 权重后此处返回对口型 MP4；免费额度仅适合短样片。"
    )


# ===== 4. 漫剧片段（视频模型接入位，重模型）=====
def render_video(prompt, image, resolution, seconds):
    """TODO 接入轻量文生/图生视频模型（如 Wan2.1-1.3B 量化版）：
    先 480p、短片段，权重从 HF Hub 拉取；720p 与大参数模型免费额度跑不动。
    """
    if not prompt.strip():
        return None, "请输入画面提示词。"
    return None, (
        "漫剧片段推理占位已就绪。参数："
        f"分辨率 {resolution}，时长约 {seconds} 秒。\n"
        "接入轻量视频模型后此处返回片段 MP4；免费额度仅够短样片验证。"
    )


with gr.Blocks(title="开源 AI 内容工作台") as demo:
    gr.Markdown(
        "## 开源 AI 内容工作台\n"
        "对话与关键帧已接入开源模型真实推理；数字人、视频为离线样片接入位。"
        "免费 ZeroGPU 仅适合短样片，不支持 7×24 直播。"
    )

    # --- Tab 1：对话助手 ---
    with gr.Tab("对话助手"):
        gr.Markdown(f"模型：`{CHAT_MODEL_ID}`（Apache-2.0，GPU 推理）")
        chat = gr.Chatbot(type="messages", height=360)
        chat_msg = gr.Textbox(placeholder="输入问题，例如：帮我分析这个跨境选品的卖点……")
        with gr.Row():
            system_prompt = gr.Textbox(
                value="你是跨境电商选品与内容助手，回答简洁、分点。",
                label="系统提示词", scale=2,
            )
            max_tokens = gr.Slider(128, 1024, value=512, step=64, label="最大回复长度")
            temperature = gr.Slider(0.1, 1.0, value=0.7, step=0.1, label="随机性")
        chat_msg.submit(
            chat_reply,
            [chat_msg, chat, system_prompt, max_tokens, temperature],
            [chat],
        )

    # --- Tab 2：漫剧关键帧 ---
    with gr.Tab("漫剧关键帧"):
        gr.Markdown(f"模型：`{IMAGE_MODEL_ID}`（文生图，漫剧分镜首帧）")
        img_prompt = gr.Textbox(label="画面提示词", lines=3, placeholder="例：夜晚都市天台，动漫风格，少女回头，镜头缓慢推进")
        img_neg = gr.Textbox(label="反向提示词（可选）", lines=1, placeholder="模糊、低质、畸变、多余手指")
        with gr.Row():
            img_width = gr.Dropdown([512, 768, 1024], value=768, label="宽")
            img_height = gr.Dropdown([512, 768, 1024], value=768, label="高")
            img_steps = gr.Slider(1, 8, value=4, step=1, label="采样步数")
            img_seed = gr.Number(value=42, label="Seed")
        img_btn = gr.Button("生成关键帧", variant="primary")
        img_out = gr.Image(label="生成结果")
        img_msg = gr.Textbox(label="状态", lines=2)
        img_btn.click(generate_image, [img_prompt, img_neg, img_width, img_height, img_steps, img_seed], [img_out, img_msg])

    # --- Tab 3：数字人口播 ---
    with gr.Tab("数字人口播"):
        with gr.Row():
            talker_img = gr.Image(label="正面照片（人脸清晰）", type="filepath")
            talker_audio = gr.Audio(label="语音音频（WAV/MP3）", type="filepath")
        with gr.Row():
            talker_size = gr.Dropdown(["256", "512"], value="256", label="人脸分辨率")
            talker_batch = gr.Slider(1, 2, value=1, step=1, label="Batch size")
            talker_enhancer = gr.Checkbox(value=False, label="人脸增强（更耗显存）")
            talker_still = gr.Checkbox(value=True, label="Still 模式（减少头部晃动）")
        talker_btn = gr.Button("生成口播样片", variant="primary")
        talker_video = gr.Video(label="生成结果")
        talker_msg = gr.Textbox(label="状态", lines=3)
        talker_btn.click(
            render_talker,
            [talker_img, talker_audio, talker_size, talker_batch, talker_enhancer, talker_still],
            [talker_video, talker_msg],
        )

    # --- Tab 4：漫剧片段 ---
    with gr.Tab("漫剧片段"):
        video_prompt = gr.Textbox(label="画面提示词", lines=3)
        with gr.Row():
            video_image = gr.Image(label="参考图（图生视频，可选）", type="filepath")
            video_res = gr.Dropdown(["480p", "720p"], value="480p", label="分辨率")
            video_sec = gr.Slider(2, 8, value=5, step=1, label="时长（秒）")
        video_btn = gr.Button("生成片段", variant="primary")
        video_out = gr.Video(label="生成结果")
        video_msg = gr.Textbox(label="状态", lines=3)
        video_btn.click(
            render_video,
            [video_prompt, video_image, video_res, video_sec],
            [video_out, video_msg],
        )

    gr.Markdown(
        "### 显存与许可提醒\n"
        "- 对话 1.5B：BF16 权重约 3GB，量化后更低；ZeroGPU 可承载。\n"
        "- 图像 FLUX.1-schnell：约 12GB 显存；省显存可在代码顶部切到 SDXL-Turbo（6~8GB）。\n"
        "- 数字人/视频：免费额度仅够短样片；商用前核对各模型 LICENSE。"
    )

if __name__ == "__main__":
    demo.launch()
