"""靜態頁的 HTML。段落的結構與 `assets/render.js` 相同，`browser_check.mjs` 會比對兩者。"""
from __future__ import annotations

import json
from html import escape
from urllib.parse import quote

BASE = "https://taiguanglin.info/qa2/"
AUDIO = "../audio/"
LANG = {"s": "zh-Hans", "t": "zh-Hant-TW"}
SUFFIX = {"s": "", "t": "_trad"}


def pick(status: str, mode: str = "book") -> tuple[str, str]:
    """（顯示哪一種文字, 標示）。DESIGN §7.1；JavaScript 版在 `assets/render.js`。
    口語稿以外一律當成書稿，包含舊網址的 `auto`。"""
    if mode == "verbatim":
        return "verbatim", "badge_verbatim"
    return {"reviewed": ("book", "badge_book"), "ai": ("book", "badge_ai")}.get(status, ("verbatim", "badge_wait"))


def flip(status: str, kind: str, badge: str, ui: dict) -> str:
    """目前顯示哪一種文字，按下去就換另一種。只有一種文字的段落不顯示。"""
    if status not in ("reviewed", "ai"):
        return ""
    now, to = ui[badge], ui["to_verbatim" if kind == "book" else "to_book"]
    return (f'<button type="button" class="badge {badge.replace("_", "-")} flip" aria-label="{now}，{to}">'
            f'<span class="now">{now}</span><span class="to">{to}</span></button>')


def clock(seconds: float) -> str:
    s = int(seconds + 0.5)
    h, m, s = s // 3600, s % 3600 // 60, s % 60
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def attrs(**kv) -> str:
    return "".join(f' {k.rstrip("_").replace("_", "-")}="{escape(str(v))}"' for k, v in kv.items() if v is not None)


class Pages:
    def __init__(self, site, ui: dict, version: str):
        self.site, self.ui, self.version = site, ui, version
        self.titles = {lang: {n["id"]: n["title"] if lang == "s" else site.trad(n["title"])
                              for nodes in site.toc.values() for n in nodes} for lang in "st"}
        self.children: dict[str | None, list[dict]] = {}
        for node in sorted(site.toc["new"], key=lambda n: n["order"]):
            self.children.setdefault(node["parent"], []).append(node)
        self.parent = {n["id"]: n["parent"] for n in site.toc["new"]}
        self.by_node: dict[str, list] = {}
        for seg in site.segs:       # 已照日期排好；範本順序（new_order）只用在匯出
            if seg.new:
                self.by_node.setdefault(seg.new, []).append(seg)
        self.order = [n for n in self.walk(None) if n in self.by_node]
        self.tag_names = {t["id"]: t["name"] for t in site.tags}

    def walk(self, parent):
        for node in self.children.get(parent, []):
            yield node["id"]
            yield from self.walk(node["id"])

    def total(self, node: str) -> int:
        return len(self.by_node.get(node, [])) + sum(self.total(c["id"]) for c in self.children.get(node, []))

    def path(self, node: str) -> list[str]:
        out = []
        while node:
            out.append(node)
            node = self.parent[node]
        return out[::-1]

    # ---- 段落 ----

    def paragraphs(self, text: str, who: str, tail: str = "") -> str:
        lines = [x.strip() for x in text.split("\n") if x.strip()] or [""]
        lines[-1] += tail
        lines = [escape(x, quote=False) for x in lines]
        return f'<p><b class="who">{escape(who, quote=False)}</b>{lines[0]}</p>' + "".join(f"<p>{x}</p>" for x in lines[1:])

    def figures(self, seg, places: tuple[str, ...]) -> str:
        return "".join(f'<img{attrs(src="img/" + quote(i["file"]), alt=i["alt"], width=i["width"], height=i["height"], loading="lazy")}>'
                       for i in seg.images if i["place"] in places)

    def play(self, parts: list[dict], ui: dict) -> str:
        if not parts:
            return ""
        data = json.dumps([[p["file"], p["start"], p["end"]] for p in parts], ensure_ascii=False, separators=(",", ":"))
        length = clock(sum(p["end"] - p["start"] for p in parts))
        return (f'<button type="button" class="play"{attrs(data_parts=data)}><span class="ico" aria-hidden="true"></span>'
                f'<span class="lbl">{ui["play"]}</span> <span class="len">{length}</span></button>')

    def audio_links(self, parts: list[dict], ui: dict) -> str:
        if not parts:
            return ""
        links = "、".join(
            f'<a{attrs(href=AUDIO + quote(p["file"], safe="!*()'") + f"#t={p["start"]},{p["end"]}")}>'
            f'{escape(p["file"], quote=False)}</a>' for p in parts)
        return f'<span class="file">{ui["audio_file"]}{links}</span>'

    def segment(self, seg, lang: str, mode: str = "book") -> str:
        ui = self.ui[lang]
        kind, badge = pick(seg.status, mode)
        label = flip(seg.status, kind, badge, ui) or f'<span class="badge {badge.replace("_", "-")}">{ui[badge]}</span>'
        q, a = seg.text[lang][:2] if kind == "verbatim" else seg.text[lang][2:]
        name = ui["anonymous"] if seg.anonymous else seg.name or ui["asker"]
        asked = ui["asked_on"].format(date=seg.asked_on) if seg.asked_on else ""
        date, source = seg.session[:10], seg.source
        tags = "".join(f'<a class="tag"{attrs(href=f"view{SUFFIX[lang]}.html#tags={t}")}>{escape(self.tag(t, lang), quote=False)}</a>'
                       for t in seg.tags)
        return (
            f'<article class="seg"{attrs(id=seg.id, data_n=seg.n, data_shown=kind)}>'
            f'<div class="bar">{self.play(seg.parts, ui)}{label}</div>'
            f'<div class="q">{self.paragraphs(q or ui["empty_q"], name + ui["colon"], asked)}{self.figures(seg, ("q",))}</div>'
            f'<div class="a">{self.paragraphs(a or ui["empty_a"], ui["answerer"] + ui["colon"])}{self.figures(seg, ("a", "after"))}</div>'
            f'<div class="meta">{tags}<a class="from"{attrs(href=f"view{SUFFIX[lang]}.html#date={seg.session}")}>'
            f'{ui["origin"]}{date} {ui[source]}</a>{self.audio_links(seg.parts, ui)}</div>'
            f'<div class="acts"><button type="button" class="mark">{ui["mark"]}</button>'
            f'<a class="share"{attrs(href="s.html#" + seg.id)}>{ui["share"]}</a></div></article>\n')

    def tag(self, tag: str, lang: str) -> str:
        return self.tag_names[tag] if lang == "s" else self.site.trad(self.tag_names[tag])

    # ---- 版型 ----

    def page(self, lang: str, name: str, kind: str, title: str, about: str, body: str,
             index: bool = True, ld: dict | None = None, **data) -> str:
        ui, v = self.ui[lang], self.version
        url = BASE + ("" if name == "index" and lang == "s" else f"{name}{SUFFIX[lang]}.html")
        other = "t" if lang == "s" else "s"
        head = [f'<title>{escape(title, quote=False)}</title>', f'<meta name="description"{attrs(content=about)}>']
        if index:
            head += [f'<link rel="canonical" href="{url}">']
            head += [f'<link rel="alternate" hreflang="{LANG[x]}" href="{BASE}{name}{SUFFIX[x]}.html">' for x in "st"]
            head += [f'<meta property="og:title"{attrs(content=title)}>', f'<meta property="og:description"{attrs(content=about)}>',
                     f'<meta property="og:url" content="{url}">', '<meta property="og:type" content="website">']
            block = {"@context": "https://schema.org", "@type": "CollectionPage", "name": title, "description": about,
                     "url": url, "inLanguage": LANG[lang], **(ld or {})}
            text = json.dumps(block, ensure_ascii=False).replace("<", "\\u003c")
            head += [f'<script type="application/ld+json">{text}</script>']
        else:
            head += ['<meta name="robots" content="noindex,follow">']
        nav = [("toc", f"index{SUFFIX[lang]}.html", "index"), ("toc_legacy", f"view{SUFFIX[lang]}.html#legacy", "legacy"),
               ("toc_date", f"view{SUFFIX[lang]}.html#date", "date")]
        if self.site.tags:
            nav.append(("toc_tags", f"view{SUFFIX[lang]}.html#tags", "tags"))
        nav += [("search", f"search{SUFFIX[lang]}.html", "search"), ("bookmarks", f"view{SUFFIX[lang]}.html#bookmarks", "bookmarks")]
        opener = aside = ""
        if kind in ("section", "view"):       # 閱讀時隨時叫得出目錄，內容由 assets/toc.js 載入
            opener = f'<button type="button" class="toc-open js" aria-controls="toc" aria-expanded="false">{ui["toc"]}</button>'
            aside = f'<nav class="side js" id="toc" aria-label="{ui["toc"]}"></nav>\n'
        links = "".join(f'<a href="{href}" data-nav="{key}"{attrs(aria_current="page" if key == name else None)}>{ui[label]}</a>'
                        for label, href, key in nav)
        return (
            f'<!DOCTYPE html>\n<html lang="{LANG[lang]}"{attrs(data_lang=lang, data_page=kind, **{f"data_{k}": x for k, x in data.items()})}>\n<head>\n'
            '<meta charset="utf-8">\n<meta name="viewport" content="width=device-width, initial-scale=1">\n'
            + "\n".join(head) +
            '\n<link rel="icon" href="/images/favicon.ico">\n' + ('<link rel="stylesheet" href="/fonts/fonts.css">\n' if lang == "t" else "") +
            f'<link rel="stylesheet" href="assets/site.css?v={v}">\n<script src="assets/prepaint.js?v={v}"></script>\n'
            f'<script type="module" src="assets/app.js?v={v}"></script>\n</head>\n<body>\n'
            f'<header class="top"><div class="wrap">{opener}<a class="brand" href="index{SUFFIX[lang]}.html">{ui["site"]}</a>'
            f'<nav aria-label="{ui["toc"]}">{links}</nav>'
            f'<span class="tools"><a class="lang" href="{name}{SUFFIX[other]}.html" hreflang="{LANG[other]}" lang="{LANG[other]}" '
            f'aria-label="{ui["lang_label"]}">{ui["lang"]}</a></span></div></header>\n'
            f'<div class="layout">\n{aside}<main class="wrap">\n{body}</main>\n</div>\n'
            f'<footer class="foot"><div class="wrap"><a href="/">{ui["home"]}</a></div></footer>\n</body>\n</html>\n')

    def search_form(self, lang: str) -> str:
        ui = self.ui[lang]
        return (f'<form class="find" action="search{SUFFIX[lang]}.html" role="search"><input type="search" name="q" '
                f'aria-label="{ui["search"]}"{attrs(placeholder=ui["search_hint"])} autocomplete="off" enterkeyhint="search">'
                f'<button type="submit">{ui["search"]}</button></form>\n')

    def prefaces(self, lang: str) -> str:
        return "".join(f'<details class="preface"><summary>{escape(title, quote=False)}</summary>'
                       + "".join(f"<p>{escape(p, quote=False)}</p>" for p in paragraphs) + "</details>\n"
                       for title, *paragraphs in self.site.prefaces[lang])

    def tree(self, parent, lang: str) -> str:
        """目錄。`assets/toc.js` 的 branch() 組出相同的結構，`browser_check.mjs` 會比對兩者。"""
        ui, rows = self.ui[lang], []
        for node in self.children.get(parent, []):
            key, n, inner = node["id"], self.total(node["id"]), self.children.get(node["id"])
            title = escape(self.titles[lang][key], quote=False)
            href = f"{key}{SUFFIX[lang]}.html" if key in self.by_node else None
            tag, dim = "a" if href else "span", "" if n else " empty"
            size = f'<small>{ui["count"].format(n=n) if n else ui["pending_section"]}</small>'
            if not inner:
                rows.append(f'<li><{tag}{attrs(class_="row" + dim, href=href, data_key=key)}>'
                            f'<span class="t">{title}</span>{size}</{tag}></li>')
                continue
            # 大篇收合時先列出裡面有什麼，展開後就不顯示
            names = "、".join(self.titles[lang][c["id"]] for c in inner)
            peek = "" if parent else f'<span class="peek" aria-hidden="true">{escape(names, quote=False)}</span>'
            rows.append(f'<li><details{attrs(class_="node" + dim, data_key=key)}><summary>'
                        f'<{tag}{attrs(class_="t", href=href)}>{title}</{tag}>{size}{peek}</summary>{self.tree(key, lang)}</details></li>')
        return f'<ul>{"".join(rows)}</ul>' if rows else ""

    def toc_tools(self, lang: str) -> str:
        ui = self.ui[lang]
        return (f'<div class="toc-tools js"><input{attrs(type="search", aria_label=ui["toc_filter"], placeholder=ui["toc_filter"])} '
                f'autocomplete="off" enterkeyhint="done"><button type="button" data-all="open">{ui["expand_all"]}</button>'
                f'<button type="button" data-all="">{ui["collapse_all"]}</button><p role="status"></p></div>\n')

    def index(self, lang: str) -> str:
        ui = self.ui[lang]
        left = sum(1 for s in self.site.segs if not s.new)
        note = f'<p class="note">{ui["unplaced"].format(n=left)}</p>\n' if left else ""
        body = (f'<h1>{ui["site"]}</h1>\n<p class="lede">{ui["lede"]}</p>\n{self.search_form(lang)}{self.prefaces(lang)}'
                f'<h2>{ui["toc_new"]}</h2>\n{self.toc_tools(lang)}'
                f'<div class="toc" data-toc="new">{self.tree(None, lang)}</div>\n'
                # 首繪前還原上次展開的地方
                f'<script>QA2.unfold(document.querySelector(".toc"))</script>\n{note}')
        return self.page(lang, "index", "index", f'{ui["site"]}｜TaiGuangLin', ui["lede"], body)

    def order_bar(self, lang: str) -> str:
        """日期正序／倒序。`assets/view.js` 的 orderBar() 組出相同的結構。"""
        ui = self.ui[lang]
        return (f'<div class="order js" role="group"{attrs(aria_label=ui["order"])}>'
                f'<button type="button" data-order="asc" aria-pressed="true">{ui["order_asc"]}</button>'
                f'<button type="button" data-order="desc" aria-pressed="false">{ui["order_desc"]}</button></div>\n')

    def section(self, node: str, lang: str) -> str:
        ui, titles, rows = self.ui[lang], self.titles[lang], self.by_node[node]
        path = [titles[x] for x in self.path(node)]
        i = self.order.index(node)
        around = []
        for key, at in (("prev", i - 1), ("next", i + 1)):
            if 0 <= at < len(self.order):
                x = self.order[at]
                around.append(f'<a class="{key}" rel="{key}" href="{x}{SUFFIX[lang]}.html"><small>{ui[key]}</small>'
                              f'{escape(titles[x], quote=False)}</a>')
        crumbs = "".join(f"<span>{escape(t, quote=False)}</span>" for t in path[:-1])
        several = len({s.session[:10] for s in rows}) > 1
        body = (f'<nav class="crumbs"><a href="index{SUFFIX[lang]}.html">{ui["toc_new"]}</a>{crumbs}</nav>\n'
                f'<div class="head"><h1>{escape(path[-1], quote=False)}</h1>\n<p class="lede">{ui["count"].format(n=len(rows))}</p>\n'
                 + (self.order_bar(lang) if several else "") + "</div>\n"
                '<div class="segs">\n' + "".join(self.segment(s, lang) for s in rows) + "</div>\n"
                # 首繪前套用讀者選的順序
                + ("<script>QA2.order()</script>\n" if several else "") +
                f'<nav class="around">{"".join(around)}</nav>\n')
        first = rows[0]
        kind = pick(first.status)[0]
        about = "｜".join(path) + "。" + first.text[lang][0 if kind == "verbatim" else 2].replace("\n", " ")[:90]
        crumb = {"isPartOf": {"@type": "Book", "name": f'TaiGuangLin {ui["site"]}', "url": BASE}, "about": " / ".join(path)}
        return self.page(lang, node, "section", f'{" · ".join(path[::-1])}｜{ui["site"]}', about, body, ld=crumb, node=node)

    def shell(self, lang: str, kind: str, title: str) -> str:
        """由瀏覽器載入資料檔組成的頁面。"""
        ui = self.ui[lang]
        form = self.search_form(lang) if kind == "search" else ""
        body = f'<div class="head"><h1>{ui[title]}</h1></div>\n{form}<noscript><p class="note">{ui["noscript"]}</p></noscript>\n<div id="app"></div>\n'
        return self.page(lang, kind, kind, f'{ui[title]}｜{ui["site"]}', ui["lede"], body, index=False)

    def share(self) -> str:
        """分享連結的入口，不分簡繁；`assets/app.js` 依讀者的偏好轉到實際頁面。"""
        ui = self.ui["t"]
        body = f'<p id="app">{ui["loading"]}</p>\n<noscript><p class="note">{ui["noscript"]}</p></noscript>\n'
        page = self.page("t", "s", "s", ui["site"], ui["lede"], body, index=False)
        return page.replace('href="s.html" hreflang', 'href="index.html" hreflang')

    def build(self) -> dict[str, str]:
        files = {"s.html": self.share()}
        for lang in "st":
            x = SUFFIX[lang]
            files[f"index{x}.html"] = self.index(lang)
            files[f"view{x}.html"] = self.shell(lang, "view", "toc")
            files[f"search{x}.html"] = self.shell(lang, "search", "search")
            files |= {f"{node}{x}.html": self.section(node, lang) for node in self.order}
        return files
