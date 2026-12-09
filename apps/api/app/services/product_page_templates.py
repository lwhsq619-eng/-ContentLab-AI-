"""详情页模板：版式（layout）× 配色（palette）的组合。

theme 字段直接存模板 id，旧数据里的 sage/amber/midnight 仍然有效。
"""

PALETTES = {
    "sage": {
        "bg": "#f4f6f1",
        "surface": "#ffffff",
        "ink": "#16211c",
        "muted": "#5f6f66",
        "accent": "#2f6b4f",
        "accent_soft": "#e4efe6",
        "line": "#dde5dd",
    },
    "amber": {
        "bg": "#fbf6ec",
        "surface": "#fffdf8",
        "ink": "#2b2117",
        "muted": "#7a6a56",
        "accent": "#a9660f",
        "accent_soft": "#f7e7cc",
        "line": "#ecdfc9",
    },
    "midnight": {
        "bg": "#0b0f0e",
        "surface": "#131d1b",
        "ink": "#f2f6f0",
        "muted": "#a9b7ae",
        "accent": "#c8ef6e",
        "accent_soft": "#243129",
        "line": "#2a3733",
    },
    "linen": {
        "bg": "#f7f3ec",
        "surface": "#fffdf8",
        "ink": "#211d19",
        "muted": "#786f63",
        "accent": "#2b2b28",
        "accent_soft": "#eee5d8",
        "line": "#e6ddcf",
        "brass": "#a9855a",
    },
    "ink": {
        "bg": "#f5f4f1",
        "surface": "#ffffff",
        "ink": "#15161a",
        "muted": "#6b6c72",
        "accent": "#1f4a3d",
        "accent_soft": "#e8eeea",
        "line": "#e2e2df",
    },
}

TEMPLATES = {
    "sage": {
        "name": "清爽极简",
        "layout": "classic",
        "palette": "sage",
        "tag": "通用",
        "desc": "白底绿调、卡片分块，适合大多数日用与美妆商品。",
    },
    "amber": {
        "name": "暖光琥珀",
        "layout": "classic",
        "palette": "amber",
        "tag": "食品 / 家居",
        "desc": "奶油底 + 琥珀强调色，温暖、有食欲。",
    },
    "midnight": {
        "name": "深夜科技",
        "layout": "classic",
        "palette": "midnight",
        "tag": "3C / 数码",
        "desc": "深色底 + 荧光绿，突出参数与质感。",
    },
    "linen": {
        "name": "暖调家居 · 编辑式",
        "layout": "editorial",
        "palette": "linen",
        "tag": "家居 / 灯具 / 生活方式",
        "desc": "米色大留白、衬线大标题、细线分割，像品牌画册。",
    },
    "journal": {
        "name": "杂志留白 · 编辑式",
        "layout": "editorial",
        "palette": "ink",
        "tag": "服饰 / 配饰 / 品牌",
        "desc": "灰白纸感 + 深墨标题，克制的编辑排版。",
    },
    "aplus": {
        "name": "A+ 深色模块",
        "layout": "aplus",
        "palette": "midnight",
        "tag": "3C / 耳机 / 硬件",
        "desc": "整屏主视觉 + 卖点九宫格 + 参数条，参考亚马逊 A+。",
    },
}

DEFAULT_TEMPLATE = "sage"


def resolve(theme: str) -> dict:
    """返回 {id, name, layout, palette, colors}；未知 id 回落到默认模板。"""
    template = TEMPLATES.get(theme) or TEMPLATES[DEFAULT_TEMPLATE]
    return {
        "id": theme if theme in TEMPLATES else DEFAULT_TEMPLATE,
        "name": template["name"],
        "layout": template["layout"],
        "palette": template["palette"],
        "colors": PALETTES[template["palette"]],
    }


def catalog() -> list[dict]:
    """给前端渲染模板选择器用，带配色色板和版式。"""
    items = []
    for key, template in TEMPLATES.items():
        colors = PALETTES[template["palette"]]
        items.append(
            {
                "id": key,
                "name": template["name"],
                "layout": template["layout"],
                "tag": template["tag"],
                "desc": template["desc"],
                "colors": {
                    "bg": colors["bg"],
                    "surface": colors["surface"],
                    "ink": colors["ink"],
                    "accent": colors["accent"],
                    "line": colors["line"],
                },
            }
        )
    return items
