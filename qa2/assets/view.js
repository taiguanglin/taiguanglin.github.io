// 由資料檔組成的頁面：舊目錄、日期與來源、標籤、書籤。位置記在網址的 # 之後。
//   #legacy  #legacy=l-01-01  #date  #date=2025-06-09-wechat  #tags=tag-a,tag-b  #bookmarks  （&at=段落 ID）
import { h, ui, lang, fill, load, records, segment, edge, tagNames, dayName } from './render.js?v=bf33da8094';
import { shownAs, marks, paintMarks, settle, side } from './app.js?v=bf33da8094';
import { build, enhance } from './toc.js?v=bf33da8094';
import { unpack } from './text.js?v=bf33da8094';

const PAGE = 20;
const box = document.getElementById('app');
const heading = document.querySelector('h1'), head = heading.parentElement;       // 標題、段數與排序同一列
let turn = 0;

// Map.groupBy 與 Set.intersection 在較舊的手機上沒有
function groupBy(rows, key) {
    const out = new Map();
    for (const row of rows) out.set(key(row), [...(out.get(key(row)) || []), row]);
    return out;
}

const count = (n) => h('small', {}, fill(ui.count, { n }));

function title(text, nav) {
    heading.textContent = text;
    document.title = `${text}｜${ui.site}`;
    document.querySelectorAll('[data-nav]').forEach((a) => {
        if (a.dataset.nav === nav) a.setAttribute('aria-current', 'page');
        else a.removeAttribute('aria-current');
    });
}

// 每次先載入一批，捲到底再接下一批；at 所在的批次會先載入完
async function list(numbers, at, before = null, after = null) {
    const mine = turn, tags = await tagNames();
    const segs = h('div', { class: 'segs' }), more = h('button', { type: 'button', class: 'more' }, ui.more);
    let shown = 0, busy = false;
    const next = async () => {
        if (busy || shown >= numbers.length) return;
        busy = true;
        try {
            const rows = await records(numbers.slice(shown, shown + PAGE));
            if (mine !== turn) return;
            segs.append(...rows.map((r) => segment(r, shownAs(r.id), tags)));
            shown += PAGE;
            more.textContent = ui.more;
            paintMarks();
        } catch { more.textContent = `${ui.load_failed} ${ui.retry}`; }
        busy = false;
        if (shown >= numbers.length) { more.remove(); if (after) segs.after(after); }
    };
    more.addEventListener('click', next);
    box.append(...[before, segs, more].filter(Boolean));
    await next();
    while (at && shown && shown < numbers.length && !document.getElementById(at)) {
        const last = shown;
        await next();
        if (shown === last) break;
    }
    if (mine !== turn) return;
    if (at) settle(at);
    new IntersectionObserver((seen) => { if (seen.some((x) => x.isIntersecting)) next(); }, { rootMargin: '800px' }).observe(more);
}

async function contents(name, note) {
    const mine = turn, [tools, tree] = await build(name);
    if (mine !== turn) return;
    title(ui['toc_' + name], name);
    box.append(...[note && h('p', { class: 'lede' }, note), tools, tree].filter(Boolean));
    enhance(tools, tree, { page: true });
}

async function legacy(id, at) {
    const nodes = (await load('data/legacy.json')).map(([key, parent, s, t, ns]) => ({ key, parent, title: lang === 's' ? s : t, ns }));
    const by = new Map(nodes.map((x) => [x.key, x]));
    if (id && by.has(id)) {
        const node = by.get(id), path = [];
        for (let x = by.get(node.parent); x; x = by.get(x.parent)) path.unshift(h('span', {}, x.title));
        title(node.title, 'legacy');
        side.at('legacy', id);
        box.append(h('nav', { class: 'crumbs' }, h('a', { href: '#legacy' }, ui.toc_legacy), path));
        head.append(h('p', { class: 'lede' }, count(node.ns.length)));
        return dated(node.ns, at, head);
    }
    side.at(null);
    await contents('legacy', ui.legacy_note);
}

const days = async () => (await load('data/sessions.json')).map(([key, runs, opening, closing]) =>
    ({ key, opening, closing, ns: runs.flatMap(([from, size]) => Array.from({ length: size }, (_, i) => from + i)) }));

// 結構同 pages.py 的 order_bar()
const orderBar = (redraw) => h('div', { class: 'order js', role: 'group', 'aria-label': ui.order, onclick: (e) => {
    if (!e.target.dataset.order) return;
    QA2.set('qa2-order', e.target.dataset.order === 'desc' ? 'desc' : null);
    redraw();
} }, ['asc', 'desc'].map((x) => h('button', { type: 'button', 'data-order': x }, ui['order_' + x])));

// 可選日期正序或倒序的清單。序號不完全照日期，順序以 sessions.json 為準
async function dated(numbers, at, row) {
    const mine = turn, wanted = new Set(numbers), day = new Map();
    for (const d of await days()) for (const n of d.ns) if (wanted.has(n)) day.set(n, d.key.slice(0, 10));
    if (mine !== turn) return;
    const draw = (to) => {
        QA2.paintOrder();
        return list(QA2.byDate([...day.keys()], (n) => day.get(n)), to);
    };
    if (new Set(day.values()).size > 1) {
        const kept = box.childNodes.length;
        row.append(orderBar(() => {
            turn++;             // 停掉還在載入的舊清單
            while (box.childNodes.length > kept) box.lastChild.remove();
            draw();
        }));
    }
    await draw(at);
}

async function date(id, at) {
    const day = (await days()).find((d) => d.key === id);
    if (day) {
        title(dayName(id), 'date');
        side.at('date', id);
        box.append(h('nav', { class: 'crumbs' }, h('a', { href: '#date' }, ui.toc_date)));
        head.append(h('p', { class: 'lede' }, count(day.ns.length)));
        const edges = day.opening || day.closing ? await load(`data/day/${id}.${lang}.json`) : {};
        return list(day.ns, at, edges.opening && edge('opening', edges.opening, id), edges.closing && edge('closing', edges.closing, id));
    }
    side.at(null);
    await contents('date');
}

async function tags(chosen, at) {
    title(ui.toc_tags, 'tags');
    const rows = (await load('data/tags.json')).map(([key, s, t, gs, gt, ns]) =>
        ({ key, name: lang === 's' ? s : t, group: lang === 's' ? gs : gt, ns: unpack(ns) }));
    const picked = rows.filter((t) => chosen.includes(t.key));
    const go = (key) => {
        const now = chosen.includes(key) ? chosen.filter((x) => x !== key) : [...chosen, key];
        return '#tags' + (now.length ? '=' + now.join(',') : '');
    };
    box.append(h('p', { class: 'lede' }, ui.tags_note), h('div', { class: 'tags' }, [...groupBy(rows, (t) => t.group)].map(([group, items]) =>
        h('p', {}, h('b', {}, group), items.map((t) => h('a', { class: 'tag', href: go(t.key), 'aria-current': chosen.includes(t.key) ? 'true' : null },
            t.name, ' ', h('small', {}, String(t.ns.length))))))));
    if (!picked.length) return;
    const both = picked.map((t) => new Set(t.ns)).reduce((a, b) => new Set([...a].filter((n) => b.has(n))));
    const row = h('div', { class: 'head' }, h('p', {}, both.size ? count(both.size) : ui.tags_none, ' ', h('a', { href: '#tags' }, ui.clear)));
    box.append(row);
    if (both.size) await dated([...both], at, row);
}

async function bookmarks() {
    title(ui.bookmarks, 'bookmarks');
    const rows = marks();
    box.append(h('p', { class: 'lede' }, rows.length ? count(rows.length) : ui.no_marks));
    if (rows.length) await list(rows.map((m) => m[1]));
}

async function show() {
    turn++;
    const args = new URLSearchParams(location.hash.slice(1));
    const at = args.get('at');
    if (!args.get('legacy') && !args.get('date')) side.at(null);
    box.replaceChildren();
    head.replaceChildren(heading);
    if (args.has('date')) await date(args.get('date'), at);
    else if (args.has('tags')) await tags(args.get('tags').split(',').filter(Boolean), at);
    else if (args.has('bookmarks')) await bookmarks();
    else await legacy(args.get('legacy'), at);
}

export function start() {
    const run = (e) => {
        show().catch(() => { box.replaceChildren(h('p', { class: 'note' }, ui.load_failed, ' ', h('button', { type: 'button', onclick: run }, ui.retry))); });
        if (e?.type === 'hashchange') scrollTo({ top: 0, behavior: 'instant' });
    };
    addEventListener('hashchange', run);
    run();
}
