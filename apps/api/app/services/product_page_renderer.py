import base64
import io
from html import escape
from pathlib import Path

from app.schemas.business import ProductPageOutput
from app.services.product_page_templates import resolve as resolve_template

SECTION_LABELS = {
    "hero": "产品概览",
    "benefits": "核心优势",
    "feature": "功能亮点",
    "story": "品牌故事",
    "usage": "使用方式",
    "material": "材质工艺",
    "specifications": "规格参数",
    "custom": "更多信息",
}

SERIF = '"Songti SC","Noto Serif SC","Source Han Serif SC","STSong","SimSun",serif'
SANS = '"PingFang SC","HarmonyOS Sans SC","Microsoft YaHei","Noto Sans SC",system-ui,-apple-system,sans-serif'

SERVICES = [
    ("正品保障", "官方渠道供货，支持验真"),
    ("顺丰发货", "付款后 24 小时内发出"),
    ("7 天无理由", "不影响二次销售可退换"),
    ("在线客服", "工作日 9:00–21:00 响应"),
]


def money(price: str) -> str:
    """纯数字价格补上人民币符号，已经带符号或带文字的原样输出。"""
    text = (price or "").strip()
    if not text:
        return ""
    digits = text.replace(",", "").replace(".", "", 1)
    if digits.isdigit() and "¥" not in text and "$" not in text:
        return f"¥{text}"
    return text


class ProductPageRenderer:
    """只渲染校验过的结构化数据，不执行模型给的任何标记。

    图片从调用方校验过的上传目录读出并内嵌成 data URI，导出的页面自带图片、
    不暴露服务器路径，也不需要登录态。
    """

    def render_html(
        self,
        page: ProductPageOutput,
        theme: str,
        images: list[str] | None = None,
        embed_images: bool = True,
    ) -> str:
        template = resolve_template(theme)
        sources = self._image_sources(images or [], embed_images)
        if template["layout"] == "aplus":
            return self._render_aplus(page, sources, template["colors"], template["id"])
        if template["layout"] == "editorial":
            return self._render_editorial(page, sources, template["colors"], template["id"])
        return self._render_classic(page, sources, template["colors"], template["id"])

    # ------------------------------------------------------------------ images
    def _image_sources(self, images: list[str], embed: bool) -> list[str]:
        sources: list[str] = []
        for image in images:
            path = Path(image)
            if not path.is_file():
                continue
            uri = self._data_uri(path) if embed else image
            if uri:
                sources.append(uri)
        return sources

    @staticmethod
    def _data_uri(path: Path) -> str:
        suffix = path.suffix.lower()
        mime = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}.get(suffix)
        if mime is None:
            return ""
        raw = path.read_bytes()
        try:
            from PIL import Image

            with Image.open(io.BytesIO(raw)) as image:
                if image.mode in {"RGBA", "LA", "P"}:
                    rgba = image.convert("RGBA")
                    canvas = Image.new("RGB", rgba.size, (255, 255, 255))
                    canvas.paste(rgba, mask=rgba.split()[-1])
                    image = canvas
                else:
                    image = image.convert("RGB")
                image.thumbnail((1600, 1600))
                buffer = io.BytesIO()
                image.save(buffer, format="JPEG", quality=84, optimize=True, progressive=True)
                raw = buffer.getvalue()
                mime = "image/jpeg"
        except Exception:
            pass
        return f"data:{mime};base64,{base64.b64encode(raw).decode('ascii')}"

    # ---------------------------------------------------------------- classic
    def _render_classic(self, page, sources, p, template_id) -> str:
        return (
            "<!doctype html><html lang='zh-CN'><head><meta charset='utf-8'>"
            "<meta name='viewport' content='width=device-width, initial-scale=1'>"
            f"<title>{escape(page.title)}</title>"
            f"<style>{self._css_classic(p)}</style></head>"
            f"<body class='layout-classic theme-{escape(template_id)}'>"
            f"{self._topbar(page, p)}"
            "<main class='wrap'>"
            f"{self._hero(page, sources)}"
            f"{self._highlights(page)}"
            f"{self._sections(page)}"
            f"{self._specs(page)}"
            f"{self._faq_classic(page)}"
            f"{self._footer_classic(page)}"
            "</main></body></html>"
        )

    def _topbar(self, page, p) -> str:
        badge = escape(page.badge) if page.badge else escape(page.product_facts.get("brand", "商品详情"))
        return (
            "<header class='topbar'><div class='topbar-inner'>"
            f"<span class='brand'>{escape(page.product_facts.get('brand', 'AI STUDIO'))}</span>"
            f"<span class='top-badge'>{badge}</span>"
            "</div></header>"
        )

    def _hero(self, page, sources) -> str:
        gallery = ""
        if sources:
            thumbs = ""
            if len(sources) > 1:
                thumbs = "<div class='thumbs'>" + "".join(
                    f"<figure class='thumb'><img src='{src}' alt='{escape(page.title)} 细节图 {index + 1}'></figure>"
                    for index, src in enumerate(sources[:9])
                ) + "</div>"
            gallery = (
                "<div class='gallery'>"
                f"<div class='stage'><img src='{sources[0]}' alt='{escape(page.title)}'></div>"
                f"{thumbs}</div>"
            )
        points = "".join(f"<li>{escape(point)}</li>" for point in page.selling_points)
        points_block = f"<ul class='points'>{points}</ul>" if points else ""
        audience = (
            f"<p class='audience'>适合人群：{escape(page.target_audience)}</p>"
            if page.target_audience
            else ""
        )
        subtitle = f"<p class='subtitle'>{escape(page.subtitle)}</p>" if page.subtitle else ""
        return (
            f"<section class='hero{' no-images' if not sources else ''}'>"
            f"{gallery}"
            "<div class='summary'>"
            f"<p class='eyebrow'>{escape(page.positioning)}</p>"
            f"<h1>{escape(page.title)}</h1>{subtitle}"
            f"<p class='price'>{escape(money(page.price))}</p>"
            f"{points_block}{audience}"
            "<div class='cta'>立即咨询 · 演示页面</div>"
            "</div></section>"
        )

    def _highlights(self, page) -> str:
        if not page.highlights:
            return ""
        cards = "".join(
            "<article class='highlight'>"
            f"<span class='num'>{index + 1:02d}</span>"
            f"<h3>{escape(item.title)}</h3><p>{escape(item.body)}</p></article>"
            for index, item in enumerate(page.highlights)
        )
        return f"<section class='block'><h2>为什么选择它</h2><div class='highlight-grid'>{cards}</div></section>"

    def _sections(self, page) -> str:
        if not page.sections:
            return ""
        blocks = []
        for section in page.sections:
            label = SECTION_LABELS.get(section.type, SECTION_LABELS["custom"])
            blocks.append(
                "<article class='section'>"
                f"<p class='section-label'>{escape(label)}</p>"
                f"<h3>{escape(section.title)}</h3><p>{escape(section.body)}</p></article>"
            )
        return f"<section class='block'><h2>产品详情</h2><div class='section-grid'>{''.join(blocks)}</div></section>"

    def _specs(self, page) -> str:
        if not page.specs:
            return ""
        rows = "".join(
            f"<div class='spec-row'><dt>{escape(spec.label)}</dt><dd>{escape(spec.value)}</dd></div>"
            for spec in page.specs
        )
        return f"<section class='block'><h2>规格参数</h2><dl class='specs'>{rows}</dl></section>"

    def _faq_classic(self, page) -> str:
        if not page.faq:
            return ""
        items = "".join(
            f"<details><summary>{escape(item.question)}</summary><p>{escape(item.answer)}</p></details>"
            for item in page.faq
        )
        return f"<section class='block' aria-label='FAQ'><h2>常见问题</h2><div class='faq'>{items}</div></section>"

    def _footer_classic(self, page) -> str:
        return "<footer class='footer'>" + self._review(page) + "</footer>"

    @staticmethod
    def _review(page) -> str:
        inferences = "".join(f"<li>{escape(item)}</li>" for item in page.inferences)
        notes = "".join(f"<li>{escape(item)}</li>" for item in page.source_notes)
        review = ""
        if inferences or notes:
            review = (
                "<details class='review'><summary>生成与来源说明（商家核对用）</summary>"
                f"{'<p>推测内容</p><ul>' + inferences + '</ul>' if inferences else ''}"
                f"{'<p>信息来源</p><ul>' + notes + '</ul>' if notes else ''}"
                "</details>"
            )
        return f"<p class='notice'>{escape(page.notice)}</p>{review}"

    # ------------------------------------------------------------------- A+
    def _render_aplus(self, page, sources, p, template_id) -> str:
        return (
            "<!doctype html><html lang='zh-CN'><head><meta charset='utf-8'>"
            "<meta name='viewport' content='width=device-width, initial-scale=1'>"
            f"<title>{escape(page.title)}</title>"
            f"<style>{self._css_aplus(p)}</style></head>"
            f"<body class='layout-aplus theme-{escape(template_id)}'>"
            f"{self._ap_topbar(page, p)}"
            f"{self._ap_hero(page, sources, p)}"
            f"{self._ap_strip(page)}"
            f"{self._ap_mosaic(page, sources)}"
            f"{self._ap_specs(page)}"
            f"{self._ap_blocks(page)}"
            f"{self._ap_faq(page)}"
            f"{self._ap_buybar(page, p)}"
            f"{self._ap_footer(page)}"
            "</body></html>"
        )

    def _ap_topbar(self, page, p) -> str:
        brand = escape(page.product_facts.get("brand", "AI STUDIO"))
        badge = escape(page.badge) if page.badge else "A+ 详情页"
        return (
            "<header class='ap-top'><div class='ap-top-inner'>"
            f"<span class='ap-brand'>{brand}</span>"
            "<span class='ap-top-links'>"
            f"<a href='#feature'>核心功能</a><a href='#specs'>规格</a><a href='#faq'>FAQ</a>"
            "</span>"
            f"<span class='ap-pill'>{badge}</span>"
            "</div></header>"
        )

    def _ap_hero(self, page, sources, p) -> str:
        visual = ""
        if sources:
            thumbs = ""
            if len(sources) > 1:
                thumbs = "<div class='ap-thumbs'>" + "".join(
                    f"<img src='{src}' alt='{escape(page.title)} 细节图 {i + 1}'>" for i, src in enumerate(sources[1:5])
                ) + "</div>"
            visual = (
                "<div class='ap-visual'>"
                f"<div class='ap-visual-main'><img src='{sources[0]}' alt='{escape(page.title)}'></div>"
                f"{thumbs}</div>"
            )
        points = "".join(f"<li>{escape(point)}</li>" for point in page.selling_points[:4])
        subtitle = f"<p class='ap-sub'>{escape(page.subtitle)}</p>" if page.subtitle else ""
        return (
            f"<section class='ap-hero{' ap-hero--text' if not sources else ''}'>"
            "<div class='ap-glow'></div>"
            "<div class='ap-hero-inner'>"
            "<div class='ap-copy'>"
            f"<p class='ap-eyebrow'>{escape(page.positioning)}</p>"
            f"<h1>{escape(page.title)}</h1>{subtitle}"
            f"<ul class='ap-points'>{points}</ul>"
            f"<p class='ap-price'>{escape(money(page.price))}</p>"
            "<div class='ap-cta-row'>"
            "<a class='ap-cta' href='#feature'>查看核心功能</a>"
            f"<span class='ap-meta'>{escape(page.target_audience)}</span>"
            "</div>"
            "</div>"
            f"{visual}"
            "</div>"
            "</section>"
        )

    def _ap_strip(self, page) -> str:
        if not page.selling_points:
            return ""
        items = "".join(
            "<li><span class='ap-ico'></span>"
            f"<span class='ap-strip-text'>{escape(point)}</span></li>"
            for point in page.selling_points[:6]
        )
        return f"<section class='ap-strip' aria-label='卖点'><ul>{items}</ul></section>"

    def _ap_mosaic(self, page, sources) -> str:
        cards = []
        highlights = page.highlights[:6]
        for index, item in enumerate(highlights):
            image = sources[(index + 1) % len(sources)] if sources else ""
            media = f"<img src='{image}' alt='{escape(item.title)}'>" if image else "<div class='ap-tile-plain'></div>"
            cards.append(
                "<article class='ap-tile'>"
                f"{media}"
                "<div class='ap-tile-body'>"
                f"<span class='ap-tile-no'>{index + 1:02d}</span>"
                f"<h3>{escape(item.title)}</h3><p>{escape(item.body)}</p>"
                "</div></article>"
            )
        if not cards:
            return ""
        return (
            "<section class='ap-section' id='feature'>"
            "<div class='ap-head'><p class='ap-kicker'>CORE FEATURES</p><h2>把参数讲清楚，也把体验讲明白</h2></div>"
            f"<div class='ap-mosaic'>{''.join(cards)}</div>"
            "</section>"
        )

    def _ap_specs(self, page) -> str:
        if not page.specs:
            return ""
        rows = "".join(
            f"<div class='ap-spec'><dt>{escape(spec.label)}</dt><dd>{escape(spec.value)}</dd></div>"
            for spec in page.specs
        )
        return (
            "<section class='ap-section' id='specs'>"
            "<div class='ap-head'><p class='ap-kicker'>SPECIFICATIONS</p><h2>规格参数</h2></div>"
            f"<dl class='ap-specs'>{rows}</dl></section>"
        )

    def _ap_blocks(self, page) -> str:
        if not page.sections:
            return ""
        rows = []
        for index, section in enumerate(page.sections[:4]):
            label = SECTION_LABELS.get(section.type, SECTION_LABELS["custom"])
            rows.append(
                f"<article class='ap-block{' ap-block--alt' if index % 2 else ''}'>"
                f"<p class='ap-kicker'>{escape(label)}</p>"
                f"<h3>{escape(section.title)}</h3><p>{escape(section.body)}</p></article>"
            )
        return f"<section class='ap-section'><div class='ap-blocks'>{''.join(rows)}</div></section>"

    def _ap_faq(self, page) -> str:
        if not page.faq:
            return ""
        items = "".join(
            f"<details><summary>{escape(item.question)}</summary><p>{escape(item.answer)}</p></details>"
            for item in page.faq
        )
        return (
            "<section class='ap-section' id='faq' aria-label='FAQ'>"
            "<div class='ap-head'><p class='ap-kicker'>FAQ</p><h2>常见问题</h2></div>"
            f"<div class='ap-faq'>{items}</div></section>"
        )

    def _ap_buybar(self, page, p) -> str:
        return (
            "<div class='ap-buybar'>"
            "<div class='ap-buybar-inner'>"
            f"<div><span class='ap-buybar-label'>到手价</span><strong>{escape(money(page.price))}</strong>"
            f"<span class='ap-buybar-note'>示例页面 · 下单前请核对实际价格与库存</span></div>"
            f"<a class='ap-buy' href='#feature'>立即购买</a>"
            "</div></div>"
        )

    def _ap_footer(self, page) -> str:
        return f"<footer class='ap-footer'><div class='ap-footer-inner'>{self._review(page)}</div></footer>"

    # ------------------------------------------------------------- editorial
    def _render_editorial(self, page, sources, p, template_id) -> str:
        return (
            "<!doctype html><html lang='zh-CN'><head><meta charset='utf-8'>"
            "<meta name='viewport' content='width=device-width, initial-scale=1'>"
            f"<title>{escape(page.title)}</title>"
            f"<style>{self._css_editorial(p)}</style></head>"
            f"<body class='layout-editorial theme-{escape(template_id)}'>"
            f"{self._ed_topbar(page, p)}"
            f"{self._ed_hero(page, sources)}"
            f"{self._ed_circles(page, sources)}"
            f"{self._ed_why(page)}"
            f"{self._ed_banner(page, sources)}"
            f"{self._ed_grid(page, sources)}"
            f"{self._ed_specs(page)}"
            f"{self._ed_services()}"
            f"{self._ed_faq(page)}"
            f"{self._ed_footer(page)}"
            "</body></html>"
        )

    def _ed_topbar(self, page, p) -> str:
        brand = escape(page.product_facts.get("brand", "AI STUDIO"))
        badge = escape(page.badge) if page.badge else escape(page.product_facts.get("brand", "商品详情"))
        return (
            "<header class='ed-top'><div class='ed-top-inner'>"
            f"<span class='ed-brand'>{brand}</span>"
            "<nav class='ed-nav'><a href='#details'>商品</a><a href='#specs'>参数</a><a href='#faq'>FAQ</a></nav>"
            f"<span class='ed-badge'>{badge}</span>"
            "</div></header>"
        )

    def _ed_hero(self, page, sources) -> str:
        visual = ""
        if sources:
            visual = (
                "<div class='ed-visual'>"
                f"<img src='{sources[0]}' alt='{escape(page.title)}'>"
                "</div>"
            )
        subtitle = f"<p class='ed-sub'>{escape(page.subtitle)}</p>" if page.subtitle else ""
        points = "".join(f"<li>{escape(point)}</li>" for point in page.selling_points[:3])
        return (
            "<section class='ed-hero'>"
            "<div class='ed-copy'>"
            f"<p class='ed-eyebrow'>{escape(page.positioning)}</p>"
            f"<h1>{escape(page.title)}</h1>{subtitle}"
            f"<ul class='ed-points'>{points}</ul>"
            "<div class='ed-hero-actions'>"
            f"<span class='ed-price'>{escape(money(page.price))}</span>"
            "<a class='ed-btn' href='#details'>查看细节</a>"
            "</div>"
            "</div>"
            f"{visual}"
            "</section>"
        )

    def _ed_circles(self, page, sources) -> str:
        if not sources or len(sources) < 2:
            return ""
        labels = [item.title for item in page.highlights] or page.selling_points
        chips = []
        for index, src in enumerate(sources[:6]):
            label = labels[index] if index < len(labels) else "细节"
            chips.append(
                "<figure class='ed-chip'>"
                f"<img src='{src}' alt='{escape(label)}'>"
                f"<figcaption>{escape(label)}</figcaption>"
                "</figure>"
            )
        return f"<section class='ed-circles'>{''.join(chips)}</section>"

    def _ed_why(self, page) -> str:
        if not page.highlights:
            return ""
        items = "".join(
            "<article class='ed-why-item'>"
            f"<span class='ed-no'>{index + 1:02d}</span>"
            f"<h3>{escape(item.title)}</h3><p>{escape(item.body)}</p></article>"
            for index, item in enumerate(page.highlights[:3])
        )
        return (
            "<section class='ed-why' id='details'>"
            "<div class='ed-why-head'><p class='ed-kicker'>WHY IT WORKS</p>"
            "<h2>为日常使用而设计</h2></div>"
            f"<div class='ed-why-grid'>{items}</div></section>"
        )

    def _ed_banner(self, page, sources) -> str:
        if not page.sections:
            return ""
        blocks = []
        for index, section in enumerate(page.sections[:2]):
            image = sources[(index + 2) % len(sources)] if sources else ""
            media = f"<div class='ed-banner-img'><img src='{image}' alt='{escape(section.title)}'></div>" if image else ""
            blocks.append(
                f"<article class='ed-banner{' ed-banner--reverse' if index % 2 else ''}'>"
                "<div class='ed-banner-text'>"
                f"<p class='ed-kicker'>{escape(SECTION_LABELS.get(section.type, '更多信息'))}</p>"
                f"<h3>{escape(section.title)}</h3><p>{escape(section.body)}</p></div>"
                f"{media}</article>"
            )
        return f"<section class='ed-banners'>{''.join(blocks)}</section>"

    def _ed_grid(self, page, sources) -> str:
        if len(sources) < 2:
            return ""
        cards = []
        for index, src in enumerate(sources[1:7]):
            caption = (page.selling_points + [page.title])[index % max(1, len(page.selling_points) + 1)]
            cards.append(
                "<figure class='ed-card'>"
                f"<div class='ed-card-img'><img src='{src}' alt='{escape(page.title)} 场景图 {index + 1}'></div>"
                f"<figcaption><span>{escape(caption)}</span><span class='ed-card-price'>{escape(money(page.price))}</span></figcaption>"
                "</figure>"
            )
        return (
            "<section class='ed-gallery'>"
            "<div class='ed-gallery-head'><h2>更多细节</h2>"
            f"<span>共 {len(sources)} 张实拍图</span></div>"
            f"<div class='ed-gallery-grid'>{''.join(cards)}</div></section>"
        )

    def _ed_specs(self, page) -> str:
        if not page.specs:
            return ""
        rows = "".join(
            f"<div class='ed-spec'><dt>{escape(spec.label)}</dt><dd>{escape(spec.value)}</dd></div>"
            for spec in page.specs
        )
        return (
            "<section class='ed-specs' id='specs'>"
            "<div class='ed-specs-head'><p class='ed-kicker'>DETAILS</p><h2>规格参数</h2></div>"
            f"<dl class='ed-spec-list'>{rows}</dl></section>"
        )

    def _ed_services(self) -> str:
        items = "".join(
            "<li><span class='ed-svc-dot'></span><div><strong>" + escape(title) + "</strong><p>" + escape(note) + "</p></div></li>"
            for title, note in SERVICES
        )
        return f"<section class='ed-services' aria-label='服务承诺'><ul>{items}</ul></section>"

    def _ed_faq(self, page) -> str:
        if not page.faq:
            return ""
        items = "".join(
            f"<details><summary>{escape(item.question)}</summary><p>{escape(item.answer)}</p></details>"
            for item in page.faq
        )
        return (
            "<section class='ed-faq' id='faq' aria-label='FAQ'>"
            "<div class='ed-faq-head'><h2>常见问题</h2><p>下单前想确认的，都在这里。</p></div>"
            f"<div class='ed-faq-list'>{items}</div></section>"
        )

    def _ed_footer(self, page) -> str:
        brand = escape(page.product_facts.get("brand", "AI STUDIO"))
        return (
            "<footer class='ed-footer'>"
            f"<div class='ed-footer-word'>{brand}</div>"
            f"<div class='ed-footer-body'>{self._review(page)}"
            "<p class='ed-footer-hint'>服务承诺与价格为示例文案，发布前请按店铺实际情况修改。</p></div>"
            "</footer>"
        )

    # ------------------------------------------------------------------- CSS
    @staticmethod
    def _css_classic(p: dict) -> str:
        return f"""
*{{box-sizing:border-box}}
body{{margin:0;background:{p['bg']};color:{p['ink']};font-family:{SANS};line-height:1.7;-webkit-font-smoothing:antialiased}}
img{{max-width:100%;display:block}}
.topbar{{border-bottom:1px solid {p['line']};background:{p['surface']}}}
.topbar-inner{{max-width:1180px;margin:0 auto;padding:18px 28px;display:flex;align-items:center;justify-content:space-between;gap:16px}}
.brand{{font-size:13px;letter-spacing:.28em;text-transform:uppercase;font-weight:600;color:{p['accent']}}}
.top-badge{{font-size:12px;padding:6px 14px;border-radius:999px;background:{p['accent_soft']};color:{p['accent']};font-weight:600}}
.wrap{{max-width:1180px;margin:0 auto;padding:40px 28px 72px}}
.hero{{display:grid;grid-template-columns:minmax(0,1.1fr) minmax(0,.9fr);gap:52px;align-items:center;padding:36px;background:{p['surface']};border:1px solid {p['line']};border-radius:28px}}
.hero.no-images{{grid-template-columns:1fr;max-width:760px;margin:0 auto}}
.gallery{{min-width:0}}
.stage{{border-radius:20px;background:{p['bg']};border:1px solid {p['line']};padding:20px;display:flex;align-items:center;justify-content:center;min-height:420px}}
.stage img{{max-height:520px;width:auto;max-width:100%;border-radius:12px;object-fit:contain}}
.thumbs{{display:grid;grid-template-columns:repeat(auto-fit,minmax(64px,1fr));gap:10px;margin:14px 0 0}}
.thumb{{margin:0;border-radius:12px;border:1px solid {p['line']};background:{p['bg']};padding:6px;overflow:hidden}}
.thumb img{{height:72px;width:100%;object-fit:contain}}
.summary .eyebrow{{margin:0 0 14px;font-size:12px;letter-spacing:.18em;color:{p['accent']};font-weight:600}}
.summary h1{{margin:0;font-size:clamp(28px,3.4vw,44px);line-height:1.22;letter-spacing:-.01em}}
.subtitle{{margin:12px 0 0;color:{p['muted']};font-size:16px}}
.price{{margin:22px 0 0;font-size:36px;font-weight:700;color:{p['accent']}}}
.points{{list-style:none;margin:22px 0 0;padding:0;display:grid;gap:10px}}
.points li{{position:relative;padding-left:22px;font-size:15px}}
.points li::before{{content:"";position:absolute;left:0;top:9px;width:8px;height:8px;border-radius:2px;background:{p['accent']}}}
.audience{{margin:18px 0 0;font-size:13px;color:{p['muted']}}}
.cta{{margin-top:28px;display:inline-flex;align-items:center;justify-content:center;padding:15px 32px;border-radius:999px;background:{p['accent']};color:{p['bg']};font-weight:700;font-size:15px}}
.block{{margin-top:64px}}
.block h2{{margin:0 0 22px;font-size:22px;letter-spacing:-.01em}}
.highlight-grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:16px}}
.highlight{{background:{p['surface']};border:1px solid {p['line']};border-radius:20px;padding:24px}}
.highlight .num{{font-size:12px;font-weight:700;color:{p['accent']};letter-spacing:.16em}}
.highlight h3{{margin:10px 0 6px;font-size:17px}}
.highlight p{{margin:0;font-size:14px;color:{p['muted']}}}
.section-grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:16px}}
.section{{background:{p['surface']};border:1px solid {p['line']};border-radius:20px;padding:26px}}
.section-label{{margin:0 0 10px;font-size:11px;letter-spacing:.18em;color:{p['accent']};font-weight:700}}
.section h3{{margin:0 0 10px;font-size:18px}}
.section p{{margin:0;font-size:15px;color:{p['muted']}}}
.specs{{margin:0;background:{p['surface']};border:1px solid {p['line']};border-radius:20px;overflow:hidden}}
.spec-row{{display:grid;grid-template-columns:180px minmax(0,1fr);gap:16px;padding:15px 24px;border-top:1px solid {p['line']}}}
.spec-row:first-child{{border-top:0}}
.spec-row dt{{margin:0;font-size:13px;color:{p['muted']}}}
.spec-row dd{{margin:0;font-size:14px;font-weight:500}}
.faq{{display:grid;gap:10px}}
.faq details{{background:{p['surface']};border:1px solid {p['line']};border-radius:16px;padding:16px 22px}}
.faq summary{{cursor:pointer;font-weight:600;font-size:15px}}
.faq p{{margin:10px 0 0;font-size:14px;color:{p['muted']}}}
.footer{{margin-top:64px;border-top:1px solid {p['line']};padding-top:22px}}
.notice{{margin:0;font-size:12px;color:{p['muted']}}}
.review{{margin-top:14px;font-size:12px;color:{p['muted']}}}
.review summary{{cursor:pointer}}
.review ul{{margin:8px 0 0;padding-left:18px}}
@media (max-width:900px){{
  .hero{{grid-template-columns:1fr;gap:28px;padding:22px}}
  .stage{{min-height:300px}}
  .wrap{{padding:24px 16px 56px}}
  .spec-row{{grid-template-columns:110px minmax(0,1fr);padding:13px 16px}}
  .block{{margin-top:44px}}
  .price{{font-size:30px}}
}}
"""

    @staticmethod
    def _css_aplus(p: dict) -> str:
        return f"""
*{{box-sizing:border-box}}
body{{margin:0;background:{p['bg']};color:{p['ink']};font-family:{SANS};line-height:1.7;-webkit-font-smoothing:antialiased}}
img{{max-width:100%;display:block}}
a{{color:inherit;text-decoration:none}}
.ap-top{{position:sticky;top:0;z-index:20;background:rgba(11,15,14,.72);backdrop-filter:blur(14px);border-bottom:1px solid {p['line']}}}
.ap-top-inner{{max-width:1240px;margin:0 auto;padding:16px 32px;display:flex;align-items:center;gap:28px}}
.ap-brand{{font-size:13px;letter-spacing:.3em;text-transform:uppercase;font-weight:700;color:{p['accent']}}}
.ap-top-links{{display:flex;gap:22px;font-size:13px;color:{p['muted']};margin-left:auto}}
.ap-top-links a:hover{{color:{p['ink']}}}
.ap-pill{{font-size:11px;padding:6px 14px;border:1px solid {p['line']};border-radius:999px;color:{p['muted']}}}
.ap-hero{{position:relative;overflow:hidden;border-bottom:1px solid {p['line']}}}
.ap-glow{{position:absolute;inset:-30% 20% auto -10%;height:720px;background:radial-gradient(60% 60% at 50% 40%,rgba(200,239,110,.14),transparent 70%)}}
.ap-hero-inner{{position:relative;max-width:1240px;margin:0 auto;padding:78px 32px 64px;display:grid;grid-template-columns:minmax(0,1fr) minmax(0,.92fr);gap:56px;align-items:center}}
.ap-hero--text .ap-hero-inner{{grid-template-columns:1fr;max-width:820px}}
.ap-eyebrow{{margin:0 0 18px;font-size:12px;letter-spacing:.24em;text-transform:uppercase;color:{p['accent']};font-weight:600}}
.ap-copy h1{{margin:0;font-size:clamp(34px,4.4vw,58px);line-height:1.1;letter-spacing:-.02em;font-weight:700}}
.ap-sub{{margin:18px 0 0;font-size:16px;color:{p['muted']};max-width:520px}}
.ap-points{{list-style:none;margin:28px 0 0;padding:0;display:flex;flex-wrap:wrap;gap:10px 18px;font-size:13px;color:{p['muted']}}}
.ap-points li{{display:flex;align-items:center;gap:8px}}
.ap-points li::before{{content:"";width:6px;height:6px;border-radius:999px;background:{p['accent']}}}
.ap-price{{margin:26px 0 0;font-size:40px;font-weight:700;letter-spacing:-.02em;color:{p['ink']}}}
.ap-cta-row{{margin-top:26px;display:flex;align-items:center;gap:18px;flex-wrap:wrap}}
.ap-cta{{display:inline-flex;align-items:center;gap:10px;padding:14px 28px;border-radius:999px;background:{p['accent']};color:#0b0f0e;font-weight:700;font-size:15px}}
.ap-meta{{font-size:12px;color:{p['muted']}}}
.ap-visual{{position:relative}}
.ap-visual-main{{border-radius:26px;overflow:hidden;border:1px solid {p['line']};background:{p['surface']};padding:16px}}
.ap-visual-main img{{width:100%;max-height:520px;object-fit:contain}}
.ap-thumbs{{display:grid;grid-auto-flow:column;grid-auto-columns:86px;gap:10px;margin-top:14px;justify-content:start}}
.ap-thumbs img{{width:86px;height:86px;object-fit:cover;border-radius:12px;border:1px solid {p['line']};opacity:.85}}
.ap-strip{{border-bottom:1px solid {p['line']};background:{p['surface']}}}
.ap-strip ul{{max-width:1240px;margin:0 auto;padding:22px 32px;list-style:none;display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:16px}}
.ap-strip li{{display:flex;align-items:center;gap:10px;font-size:13px;color:{p['muted']}}}
.ap-ico{{width:26px;height:26px;border-radius:8px;border:1px solid {p['line']};background:{p['accent_soft']};flex:none;position:relative}}
.ap-ico::after{{content:"";position:absolute;inset:8px;border-radius:3px;background:{p['accent']};opacity:.7}}
.ap-section{{max-width:1240px;margin:0 auto;padding:76px 32px 0}}
.ap-head{{margin-bottom:30px}}
.ap-kicker{{margin:0 0 10px;font-size:11px;letter-spacing:.26em;color:{p['accent']};font-weight:700}}
.ap-head h2{{margin:0;font-size:clamp(24px,2.6vw,34px);line-height:1.25;letter-spacing:-.01em}}
.ap-mosaic{{display:grid;grid-template-columns:repeat(6,1fr);gap:14px}}
.ap-tile{{position:relative;grid-column:span 2;border-radius:20px;overflow:hidden;border:1px solid {p['line']};background:{p['surface']};min-height:240px}}
.ap-tile:nth-child(1),.ap-tile:nth-child(6){{grid-column:span 3}}
.ap-tile img{{width:100%;height:190px;object-fit:cover;opacity:.92}}
.ap-tile-plain{{height:190px;background:linear-gradient(135deg,{p['accent_soft']},transparent)}}
.ap-tile-body{{padding:18px 20px 22px}}
.ap-tile-no{{font-size:11px;letter-spacing:.18em;color:{p['accent']};font-weight:700}}
.ap-tile h3{{margin:6px 0 6px;font-size:17px}}
.ap-tile p{{margin:0;font-size:13px;color:{p['muted']}}}
.ap-specs{{margin:0;display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:0 40px;border-top:1px solid {p['line']}}}
.ap-spec{{display:flex;justify-content:space-between;gap:18px;padding:16px 2px;border-bottom:1px solid {p['line']};font-size:14px}}
.ap-spec dt{{margin:0;color:{p['muted']}}}
.ap-spec dd{{margin:0;font-weight:600;text-align:right}}
.ap-blocks{{display:grid;gap:18px}}
.ap-block{{padding:30px 32px;border:1px solid {p['line']};border-radius:22px;background:{p['surface']}}}
.ap-block--alt{{background:transparent}}
.ap-block h3{{margin:8px 0 10px;font-size:22px;letter-spacing:-.01em}}
.ap-block p{{margin:0;font-size:15px;color:{p['muted']};max-width:760px}}
.ap-faq{{display:grid;gap:10px}}
.ap-faq details{{border-bottom:1px solid {p['line']};padding:18px 2px}}
.ap-faq summary{{cursor:pointer;font-weight:600;font-size:15px}}
.ap-faq p{{margin:10px 0 0;color:{p['muted']};font-size:14px}}
.ap-buybar{{position:sticky;bottom:0;z-index:20;background:rgba(11,15,14,.9);backdrop-filter:blur(14px);border-top:1px solid {p['line']};margin-top:72px}}
.ap-buybar-inner{{max-width:1240px;margin:0 auto;padding:14px 32px;display:flex;align-items:center;justify-content:space-between;gap:20px}}
.ap-buybar-label{{font-size:11px;letter-spacing:.2em;color:{p['muted']};margin-right:12px}}
.ap-buybar strong{{font-size:26px;letter-spacing:-.01em}}
.ap-buybar-note{{display:block;font-size:11px;color:{p['muted']};margin-top:4px}}
.ap-buy{{padding:13px 30px;border-radius:999px;background:{p['accent']};color:#0b0f0e;font-weight:700;font-size:15px}}
.ap-footer{{max-width:1240px;margin:0 auto;padding:34px 32px 66px;border-top:1px solid {p['line']}}}
.notice{{margin:0;font-size:12px;color:{p['muted']}}}
.review{{margin-top:14px;font-size:12px;color:{p['muted']}}}
.review summary{{cursor:pointer}}
.review ul{{margin:8px 0 0;padding-left:18px}}
@media (max-width:960px){{
  .ap-hero-inner{{grid-template-columns:1fr;gap:34px;padding:48px 20px 40px}}
  .ap-top-inner{{padding:14px 20px;gap:14px}}
  .ap-top-links{{display:none}}
  .ap-section{{padding:52px 20px 0}}
  .ap-mosaic{{grid-template-columns:1fr}}
  .ap-tile,.ap-tile:nth-child(1),.ap-tile:nth-child(6){{grid-column:span 1}}
  .ap-strip ul{{padding:18px 20px}}
  .ap-buybar-inner{{padding:12px 20px}}
  .ap-price{{font-size:32px}}
}}
"""

    @staticmethod
    def _css_editorial(p: dict) -> str:
        return f"""
*{{box-sizing:border-box}}
body{{margin:0;background:{p['bg']};color:{p['ink']};font-family:{SANS};line-height:1.75;-webkit-font-smoothing:antialiased}}
img{{max-width:100%;display:block}}
a{{color:inherit;text-decoration:none}}
.ed-top{{background:{p['bg']};border-bottom:1px solid {p['line']};position:sticky;top:0;z-index:10}}
.ed-top-inner{{max-width:1200px;margin:0 auto;padding:18px 40px;display:flex;align-items:center;gap:32px}}
.ed-brand{{font-family:{SERIF};font-size:19px;letter-spacing:.04em}}
.ed-nav{{display:flex;gap:26px;font-size:13px;color:{p['muted']};margin:0 auto}}
.ed-nav a:hover{{color:{p['ink']}}}
.ed-badge{{font-size:11px;letter-spacing:.16em;color:{p['muted']};border:1px solid {p['line']};border-radius:999px;padding:6px 14px}}
.ed-hero{{max-width:1200px;margin:0 auto;padding:70px 40px 56px;display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.02fr);gap:56px;align-items:center}}
.ed-eyebrow{{margin:0 0 22px;font-size:12px;letter-spacing:.2em;text-transform:uppercase;color:{p.get('brass', p['accent'])}}}
.ed-eyebrow::after{{content:"";display:block;width:52px;height:1px;background:{p.get('brass', p['accent'])};margin-top:14px;opacity:.6}}
.ed-copy h1{{margin:0;font-family:{SERIF};font-weight:400;font-size:clamp(38px,5vw,64px);line-height:1.12;letter-spacing:.01em}}
.ed-sub{{margin:20px 0 0;font-size:15px;color:{p['muted']};max-width:420px}}
.ed-points{{list-style:none;margin:26px 0 0;padding:0;display:grid;gap:8px;font-size:14px;color:{p['muted']}}}
.ed-points li{{padding-left:16px;position:relative}}
.ed-points li::before{{content:"";position:absolute;left:0;top:11px;width:5px;height:5px;border-radius:999px;background:{p.get('brass', p['accent'])}}}
.ed-hero-actions{{margin-top:32px;display:flex;align-items:center;gap:22px;flex-wrap:wrap}}
.ed-price{{font-size:26px;font-family:{SERIF}}}
.ed-btn{{display:inline-flex;align-items:center;justify-content:center;padding:14px 30px;background:{p['ink']};color:{p['bg']};font-size:14px;letter-spacing:.02em}}
.ed-visual{{background:{p['surface']};border:1px solid {p['line']};padding:18px}}
.ed-visual img{{width:100%;max-height:560px;object-fit:contain}}
.ed-circles{{max-width:1200px;margin:0 auto;padding:8px 40px 24px;display:flex;gap:28px;overflow-x:auto}}
.ed-chip{{margin:0;text-align:center;min-width:104px}}
.ed-chip img{{width:104px;height:104px;border-radius:999px;object-fit:cover;background:{p['surface']};border:1px solid {p['line']}}}
.ed-chip figcaption{{margin-top:10px;font-size:12px;color:{p['muted']}}}
.ed-why{{max-width:1200px;margin:0 auto;padding:64px 40px 40px;border-top:1px solid {p['line']}}}
.ed-kicker{{margin:0 0 12px;font-size:11px;letter-spacing:.24em;color:{p['muted']}}}
.ed-why-head h2{{margin:0;font-family:{SERIF};font-weight:400;font-size:clamp(24px,3vw,36px)}}
.ed-why-grid{{margin-top:34px;display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:36px}}
.ed-why-item{{border-top:1px solid {p['line']};padding-top:18px}}
.ed-no{{font-size:11px;letter-spacing:.2em;color:{p.get('brass', p['accent'])}}}
.ed-why-item h3{{margin:10px 0 8px;font-size:17px;font-weight:600}}
.ed-why-item p{{margin:0;font-size:14px;color:{p['muted']}}}
.ed-banners{{max-width:1200px;margin:0 auto;padding:26px 40px 10px;display:grid;gap:26px}}
.ed-banner{{display:grid;grid-template-columns:minmax(0,.9fr) minmax(0,1.1fr);background:{p['surface']};border:1px solid {p['line']};align-items:center}}
.ed-banner--reverse{{grid-template-columns:minmax(0,1.1fr) minmax(0,.9fr)}}
.ed-banner--reverse .ed-banner-text{{order:2}}
.ed-banner-text{{padding:44px 44px}}
.ed-banner-text h3{{margin:0 0 12px;font-family:{SERIF};font-weight:400;font-size:28px}}
.ed-banner-text p{{margin:0;font-size:14px;color:{p['muted']};max-width:420px}}
.ed-banner-img img{{width:100%;height:100%;max-height:380px;object-fit:cover}}
.ed-gallery{{max-width:1200px;margin:0 auto;padding:64px 40px 10px}}
.ed-gallery-head{{display:flex;align-items:baseline;justify-content:space-between;gap:16px;border-bottom:1px solid {p['line']};padding-bottom:14px}}
.ed-gallery-head h2{{margin:0;font-family:{SERIF};font-weight:400;font-size:26px}}
.ed-gallery-head span{{font-size:12px;color:{p['muted']}}}
.ed-gallery-grid{{margin-top:26px;display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:22px}}
.ed-card{{margin:0}}
.ed-card-img{{background:{p['surface']};border:1px solid {p['line']};padding:12px}}
.ed-card-img img{{width:100%;height:230px;object-fit:cover}}
.ed-card figcaption{{margin-top:12px;display:flex;justify-content:space-between;gap:12px;font-size:13px}}
.ed-card-price{{color:{p['muted']}}}
.ed-specs{{max-width:1200px;margin:0 auto;padding:64px 40px 10px}}
.ed-specs-head{{border-bottom:1px solid {p['line']};padding-bottom:14px}}
.ed-specs-head h2{{margin:0;font-family:{SERIF};font-weight:400;font-size:26px}}
.ed-spec-list{{margin:0;display:grid;grid-template-columns:repeat(auto-fit,minmax(320px,1fr));gap:0 48px}}
.ed-spec{{display:flex;justify-content:space-between;gap:18px;padding:15px 0;border-bottom:1px solid {p['line']};font-size:14px}}
.ed-spec dt{{margin:0;color:{p['muted']}}}
.ed-spec dd{{margin:0}}
.ed-services{{max-width:1200px;margin:0 auto;padding:56px 40px 8px}}
.ed-services ul{{list-style:none;margin:0;padding:0;display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:20px}}
.ed-services li{{display:flex;gap:12px;padding:18px 20px;background:{p['surface']};border:1px solid {p['line']}}}
.ed-svc-dot{{width:8px;height:8px;border-radius:999px;background:{p.get('brass', p['accent'])};margin-top:8px;flex:none}}
.ed-services strong{{font-size:14px;display:block}}
.ed-services p{{margin:4px 0 0;font-size:12px;color:{p['muted']}}}
.ed-faq{{max-width:1200px;margin:0 auto;padding:64px 40px 0;display:grid;grid-template-columns:minmax(0,.7fr) minmax(0,1.3fr);gap:48px}}
.ed-faq-head h2{{margin:0;font-family:{SERIF};font-weight:400;font-size:30px}}
.ed-faq-head p{{margin:12px 0 0;font-size:13px;color:{p['muted']}}}
.ed-faq-list details{{border-bottom:1px solid {p['line']};padding:16px 0}}
.ed-faq-list summary{{cursor:pointer;font-size:15px;font-weight:500;list-style:none}}
.ed-faq-list summary::-webkit-details-marker{{display:none}}
.ed-faq-list p{{margin:10px 0 0;font-size:14px;color:{p['muted']}}}
.ed-footer{{max-width:1200px;margin:64px auto 0;padding:44px 40px 64px;border-top:1px solid {p['line']}}}
.ed-footer-word{{font-family:{SERIF};font-size:clamp(48px,9vw,120px);line-height:.9;letter-spacing:.02em;color:{p['ink']};opacity:.08;margin-bottom:26px}}
.ed-footer-body{{max-width:720px}}
.notice{{margin:0;font-size:12px;color:{p['muted']}}}
.review{{margin-top:14px;font-size:12px;color:{p['muted']}}}
.review summary{{cursor:pointer}}
.review ul{{margin:8px 0 0;padding-left:18px}}
.ed-footer-hint{{margin:18px 0 0;font-size:11px;color:{p['muted']};opacity:.85}}
@media (max-width:900px){{
  .ed-top-inner{{padding:14px 20px}}
  .ed-nav{{display:none}}
  .ed-hero{{grid-template-columns:1fr;gap:30px;padding:36px 20px 30px}}
  .ed-circles,.ed-why,.ed-banners,.ed-gallery,.ed-specs,.ed-services,.ed-faq,.ed-footer{{padding-left:20px;padding-right:20px}}
  .ed-banner,.ed-banner--reverse{{grid-template-columns:1fr}}
  .ed-banner--reverse .ed-banner-text{{order:0}}
  .ed-banner-text{{padding:26px 24px}}
  .ed-faq{{grid-template-columns:1fr;gap:20px}}
  .ed-copy h1{{font-size:36px}}
  .ed-footer-word{{font-size:56px}}
}}
"""
