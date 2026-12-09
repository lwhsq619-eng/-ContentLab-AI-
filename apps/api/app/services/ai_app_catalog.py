"""RunningHub「AI App」目录：三个已发布应用的输入字段、节点映射与计费。

每个 App 都是一条已发布的工作流，靠 nodeInfoList 把值填进固定节点。
这里的 nodeId / fieldName 来自 RunningHub 接口页给出的 cURL 示例，改动时以页面为准。
"""

from __future__ import annotations

from typing import Literal

FieldType = Literal["image", "audio", "text"]

APPS: dict[str, dict] = {
    "product-grid": {
        "id": "product-grid",
        "webapp_id": "2129476783962681345",
        "name": "电商主图全套",
        "tagline": "一张商品图，出 6 张商业级主图",
        "description": "按商品图和参考图生成整套电商主图，中文排版，适合主图、详情页首屏和投放素材。",
        "instance_type": "default",
        "cost": 30,
        "timeout_seconds": 1800,
        "output_kind": "image",
        "output_hint": "多张方形电商主图，可逐张下载",
        "fields": [
            {
                "key": "product_image",
                "label": "商品主图",
                "type": "image",
                "required": True,
                "node": ("233", "image"),
                "help": "商品本体清晰，白底或浅色背景最佳。",
            },
            {
                "key": "ref_1",
                "label": "参考图 1",
                "type": "image",
                "required": False,
                "node": ("265", "image"),
                "help": "参考配色、光线和版式，不会照抄文案。",
            },
            {
                "key": "ref_2",
                "label": "参考图 2",
                "type": "image",
                "required": False,
                "node": ("266", "image"),
                "help": "第二张参考图，可不传。",
            },
            {
                "key": "ref_3",
                "label": "参考图 3",
                "type": "image",
                "required": False,
                "node": ("267", "image"),
                "help": "第三张参考图，可不传。",
            },
            {
                "key": "brief",
                "label": "商品描述 / 卖点",
                "type": "text",
                "required": True,
                "node": ("255", "text"),
                "multiline": True,
                "default": "",
                "placeholder": "清雅芬芳，适合年轻女士；前调柑橘，中调白花，后调木质麝香。",
                "help": "写清商品是什么、卖给谁、核心卖点。",
            },
        ],
        "constants": [
            {"node": ("254", "text"), "value": "不要出现人物，不要出现英文"},
            {
                "node": ("238", "text"),
                "value": "生成完整商业级高品质电商产品全套6张主图全案（中文）。所有主图均为 1:1 正方形比例。",
            },
            {"node": ("236", "model"), "value": "gemini-3.1-pro-preview"},
            {"node": ("230", "aspectRatio"), "value": "2:3"},
            {"node": ("230", "resolution"), "value": "4k"},
            {"node": ("228", "aspect_ratio"), "value": "original"},
        ],
    },
    "detail-sheet": {
        "id": "detail-sheet",
        "webapp_id": "2009248572398637058",
        "hidden": True,
        "name": "电商一键详情页",
        "tagline": "商品图进，中文详情页长图出",
        "description": "给一张产品白底图和 1–2 张风格参考截图，自动写文案、排中文版式，一次出多屏详情页长图。",
        "instance_type": "default",
        "cost": 30,
        "timeout_seconds": 1200,
        "output_kind": "image",
        "output_hint": "多张详情页长图，可逐张下载",
        "fields": [
            {
                "key": "product_image",
                "label": "产品白底图",
                "type": "image",
                "required": True,
                "node": ("11", "image"),
                "help": "单张产品图，白底最佳；不是白底也能识别。",
            },
            {
                "key": "ref_1",
                "label": "风格参考图 1",
                "type": "image",
                "required": False,
                "node": ("34", "image"),
                "help": "截 2–3 屏参考排版，风格会照着它走。",
            },
            {
                "key": "ref_2",
                "label": "风格参考图 2",
                "type": "image",
                "required": False,
                "node": ("29", "image"),
                "help": "第二张参考图，可不传。",
            },
            {
                "key": "brief",
                "label": "产品名 / 图片数量 / 卖点",
                "type": "text",
                "required": True,
                "node": ("14", "text"),
                "multiline": True,
                "default": "",
                "placeholder": "帮我设计一个【运动水壶】的提示词，生成【10】张图片，\n【卖点】：\n2000ML 大容量，告别频繁接水\n双便携配置，手提 + 挂绳",
                "help": "写成一段话：产品名、要几张、卖点逐条列。留空会用商品库里的信息。",
            },
        ],
    },
    "infinite-talk": {
        "id": "infinite-talk",
        "webapp_id": "2073634796697378818",
        "name": "InfiniTetalk 数字人",
        "tagline": "一张照片 + 一段音频，说话视频",
        "description": "单人图像驱动：给一张正面人像和一段录音，生成口型、表情自然的说话视频，适合口播和讲解。",
        "instance_type": "default",
        "cost": 40,
        "timeout_seconds": 1800,
        "output_kind": "video",
        "output_hint": "一条 MP4 成片",
        "fields": [
            {
                "key": "portrait",
                "label": "人物图片",
                "type": "image",
                "required": True,
                "node": ("180", "image"),
                "help": "只要一个人，正面、五官清晰、光线均匀。",
            },
            {
                "key": "audio",
                "label": "参考音频",
                "type": "audio",
                "required": True,
                "node": ("6", "audio"),
                "help": "MP3 / WAV / M4A / OGG，5 分钟内效果最稳。",
            },
            {
                "key": "resolution",
                "label": "最长边分辨率",
                "type": "text",
                "required": False,
                "node": ("186", "value"),
                "default": "1024",
                "placeholder": "1024",
            },
            {
                "key": "start_time",
                "label": "音频开始时间",
                "type": "text",
                "required": False,
                "node": ("7", "start_time"),
                "default": "0:00",
                "placeholder": "0:00",
            },
            {
                "key": "end_time",
                "label": "音频结束时间",
                "type": "text",
                "required": False,
                "node": ("7", "end_time"),
                "default": "5:00",
                "placeholder": "5:00",
            },
            {
                "key": "prompt",
                "label": "动作提示词",
                "type": "text",
                "required": False,
                "node": ("114", "positive_prompt"),
                "multiline": True,
                "default": "他在自然地说话，偶尔使用克制的手势强调观点，动作自然",
            },
        ],
    },
    "ltx-talk": {
        "id": "ltx-talk",
        "webapp_id": "2083070009328357378",
        "name": "LTX2.3 对口型",
        "tagline": "说话、唱歌都能对，时长可调",
        "description": "LTX2.3 驱动：人物图 + 音频生成对口型视频，支持说话和唱歌，生成快、口型准。",
        "instance_type": "default",
        "cost": 20,
        "timeout_seconds": 1200,
        "output_kind": "video",
        "output_hint": "一条 MP4 成片",
        "fields": [
            {
                "key": "portrait",
                "label": "人物图片（单人）",
                "type": "image",
                "required": True,
                "node": ("444", "image"),
                "help": "单人正脸照，半身或头像都行。",
            },
            {
                "key": "audio",
                "label": "音频",
                "type": "audio",
                "required": True,
                "node": ("1782", "audio"),
                "help": "说话或唱歌都行，建议 10–30 秒。",
            },
            {
                "key": "max_edge",
                "label": "视频最长边",
                "type": "text",
                "required": False,
                "node": ("1606", "value"),
                "default": "1280",
                "placeholder": "1280",
            },
            {
                "key": "duration",
                "label": "视频时长（秒）",
                "type": "text",
                "required": False,
                "node": ("1583", "value"),
                "default": "10",
                "placeholder": "10",
            },
            {
                "key": "audio_start",
                "label": "音频从第几秒开始",
                "type": "text",
                "required": False,
                "node": ("1776", "value"),
                "default": "0",
                "placeholder": "0",
            },
            {
                "key": "prompt",
                "label": "简单提示词",
                "type": "text",
                "required": False,
                "node": ("1624", "value"),
                "default": "角色面向镜头深情的说话，固定镜头。",
                "multiline": True,
            },
        ],
    },
}


def catalog() -> list[dict]:
    """给前端用的精简目录：不带节点号，避免把内部映射暴露到浏览器。"""
    items = []
    for app in APPS.values():
        if app.get("hidden"):
            continue
        items.append(
            {
                "id": app["id"],
                "name": app["name"],
                "tagline": app["tagline"],
                "description": app["description"],
                "cost": app["cost"],
                "output_kind": app["output_kind"],
                "output_hint": app["output_hint"],
                "fields": [
                    {
                        "key": field["key"],
                        "label": field["label"],
                        "type": field["type"],
                        "required": field["required"],
                        "help": field.get("help", ""),
                        "multiline": field.get("multiline", False),
                        "default": field.get("default", ""),
                        "placeholder": field.get("placeholder", ""),
                    }
                    for field in app["fields"]
                ],
            }
        )
    return items


def resolve(app_id: str) -> dict:
    app = APPS.get(app_id)
    if app is None:
        raise KeyError(app_id)
    return app
