// 搜尋頁：查詢、篩選與結果列表。狀態都在網址，可分享、可返回。
import { h, ui, lang, fill, read, load, place, playButton, badge, origin, pick } from './render.js?v=ffcffb6d4f';
import { Engine, TIER } from './search.js?v=ffcffb6d4f';
import { toast } from './app.js?v=ffcffb6d4f';
import { unpack } from './text.js?v=ffcffb6d4f';

const PAGE = 10;
const box = document.getElementById('app');
const form = document.querySelector('.find'), input = form.elements.q;
const params = new URLSearchParams(location.search);
const FILTERS = ['new', 'legacy', 'tag', 'from', 'to', 'source', 'status'];
let engine = null, turn = 0;

async function getEngine() {
    if (!engine) engine = new Engine({ read, lang, synonyms: await load('data/synonyms.json') });
    return engine;
}

// ---- 篩選：只在用到時才載入對照檔 ----

const sets = {
    async node(name, id) {
        const rows = await load(`data/${name}.json`), out = new Set();
        const inside = new Set([id]);
        for (const [key, parent, , , ns] of rows) {
            if (inside.has(parent)) inside.add(key);
            if (inside.has(key)) ns.forEach((n) => out.add(n));
        }
        return out;
    },
    async tag(id) {
        return new Set(unpack((await load('data/tags.json')).find((t) => t[0] === id)?.[5] || ''));
    },
    async days(from, to, source) {
        const out = new Set();
        for (const [key, runs] of await load('data/sessions.json')) {
            const month = key.slice(0, 7);
            if ((from && month < from) || (to && month > to) || (source && key.slice(11) !== source)) continue;
            for (const [n, size] of runs) for (let i = 0; i < size; i++) out.add(n + i);
        }
        return out;
    },
    async status(name) {
        const lists = await load('data/status.json');
        const known = Object.fromEntries(Object.entries(lists).map(([k, v]) => [k, new Set(unpack(v))]));
        if (name === 'none') return { has: (n) => !known.reviewed.has(n) && !known.ai.has(n) };
        return known[name] || new Set();
    },
};

async function filter() {
    const jobs = [], get = (k) => params.get(k);
    if (get('new')) jobs.push(sets.node('new', get('new')));
    if (get('legacy')) jobs.push(sets.node('legacy', get('legacy')));
    params.getAll('tag').forEach((t) => jobs.push(sets.tag(t)));
    if (get('from') || get('to') || get('source')) jobs.push(sets.days(get('from'), get('to'), get('source')));
    if (get('status')) jobs.push(sets.status(get('status')));
    const all = await Promise.all(jobs);
    return (n) => all.every((s) => s.has(n));
}

async function panel() {
    const [fresh, old, tags] = await Promise.all([load('data/new.json'), load('data/legacy.json'), load('data/tags.json')]);
    const pickOne = (label, name, options) => h('label', {}, h('span', {}, label), h('select', { name },
        h('option', { value: '' }, ui.any), options.map(([value, text]) => h('option', { value, selected: params.get(name) === value ? '' : null }, text))));
    const nodes = (rows, deep) => {
        const depth = new Map([[null, -1]]);
        return rows.filter(([key, parent]) => { depth.set(key, depth.get(parent) + 1); return depth.get(key) < deep; })
            .map(([key, , s, t]) => [key, '　'.repeat(depth.get(key)) + (lang === 's' ? s : t)]);
    };
    const month = (label, name) => h('label', {}, h('span', {}, label), h('input', { type: 'month', name, value: params.get(name) || '' }));
    const area = h('div', { class: 'grid' },
        pickOne(ui.toc_new, 'new', nodes(fresh, 9)), pickOne(ui.toc_legacy, 'legacy', nodes(old, 2)),
        month(ui.from, 'from'), month(ui.to, 'to'),
        pickOne(ui.source, 'source', ['main', 'wechat', 'tieba', 'guanwang'].map((x) => [x, ui[x]])),
        pickOne(ui.status, 'status', ['reviewed', 'ai', 'none'].map((x) => [x, ui['status_' + x]])));
    const picks = tags.length ? h('div', { class: 'tags' }, tags.map(([key, s, t]) => h('label', { class: 'tag' },
        h('input', { type: 'checkbox', name: 'tag', value: key, checked: params.getAll('tag').includes(key) ? '' : null }), lang === 's' ? s : t))) : null;
    return h('div', { class: 'choices' }, area, picks, h('button', { type: 'button', onclick: () => {
        FILTERS.forEach((k) => params.delete(k));
        details.replaceChildren(details.firstChild);
        details.open = false;
        go();
    } }, ui.clear));
}

const details = h('details', { class: 'filters' }, h('summary', {}, ui.filters));
details.addEventListener('toggle', async () => {
    if (!details.open || details.children.length > 1) return;
    try { details.append(await panel()); } catch { details.open = false; toast(ui.load_failed); }
});
details.addEventListener('change', () => {
    FILTERS.forEach((k) => params.delete(k));
    details.querySelectorAll('select, input').forEach((el) => {
        if (el.type === 'checkbox' ? el.checked : el.value) params.append(el.name, el.value);
    });
    go();
});

// ---- 結果 ----

function snippet(text, spans) {
    const sorted = [...spans].sort((a, b) => a.from - b.from);
    const first = sorted[0]?.from ?? 0;
    let from = Math.max(0, first - 40), to = Math.min(text.length, Math.max(first + 120, (sorted[0]?.to ?? 0) + 40));
    const out = [from ? '…' : null];
    for (const s of sorted) {
        if (s.from < from || s.to > to) continue;
        out.push(text.slice(from, s.from), h('mark', {}, text.slice(s.from, s.to)));
        from = s.to;
    }
    out.push(text.slice(from, to), to < text.length ? '…' : null);
    return out;
}

function hit({ rec, tier, field, spans, synonym }) {
    const book = field > 1;
    const name = pick(rec.status, book || rec.status === 'none' ? 'book' : 'verbatim')[1];
    // 相符的文字不是讀者點進去會看到的那一種時，連結帶上文字模式
    const found = book ? 'book' : 'verbatim', shown = pick(rec.status)[0] === found ? null : found;
    const answer = field % 2 === 1;
    const q = rec.text[book ? 2 : 0].replace(/\s+/g, ' ');
    return h('article', { class: 'hit', 'data-id': rec.id },
        h('div', { class: 'bar' }, playButton(rec.parts), badge(name),
            tier < TIER.all ? h('span', { class: 'badge badge-near' }, ui.near) : synonym ? h('span', { class: 'badge badge-near' }, ui.synonym) : null),
        h('a', { class: 'open', href: place(rec, shown) },
            answer ? h('p', { class: 'ask' }, q.slice(0, 60) + (q.length > 60 ? '…' : '')) : null,
            h('p', { class: 'text' }, h('b', { class: 'who' }, (answer ? ui.answer : ui.asker) + ui.colon), snippet(rec.text[field], spans))),
        h('div', { class: 'meta' }, origin(rec.day)));
}

async function run() {
    const mine = ++turn, q = (params.get('q') || '').trim();
    input.value = q;
    document.title = `${q ? q + '｜' : ''}${ui.search}｜${ui.site}`;
    if (!q) { box.replaceChildren(h('p', { class: 'lede' }, ui.search_note), details); return; }
    const status = h('p', { class: 'lede', role: 'status' }, ui.searching);
    box.replaceChildren(details, status);
    try {
        const [eng, allow] = await Promise.all([getEngine(), filter()]);
        const results = await eng.search(q, allow);
        if (mine !== turn) return;
        const total = results.total, hint = results.suggestion();
        status.textContent = total ? fill(ui.found, { n: total }) : results.found.length ? ui.found_near : fill(ui.found_none, { q });
        if (hint) {
            const next = new URLSearchParams(params);
            next.set('q', hint);
            status.after(h('p', { class: 'hint' }, ui.did_you_mean, h('a', { href: '?' + next }, hint)));
        }
        const rows = h('div', { class: 'hits' }), more = h('button', { type: 'button', class: 'more' }, ui.more);
        let shown = 0;
        const next = async () => {
            more.disabled = true;
            try {
                while (results.found.length < shown + PAGE && !results.done) await results.more();
                rows.append(...results.found.slice(shown, shown + PAGE).map(hit));
                shown = Math.min(shown + PAGE, results.found.length);
                if (shown >= results.found.length && results.done) more.remove();
            } catch { toast(ui.load_failed); }
            more.disabled = false;
        };
        more.addEventListener('click', next);
        if (results.found.length) { box.append(rows, more); await next(); }
        box.dataset.ready = q;
    } catch {
        if (mine === turn) status.replaceChildren(ui.load_failed, ' ', h('button', { type: 'button', onclick: run }, ui.retry));
    }
}

function go() {
    history.pushState(null, '', String(params) ? '?' + params : location.pathname);
    run();
}

export function start() {
    form.addEventListener('submit', (e) => {
        e.preventDefault();
        params.set('q', input.value.trim());
        go();
    });
    addEventListener('popstate', () => {
        for (const k of [...params.keys()]) params.delete(k);
        new URLSearchParams(location.search).forEach((v, k) => params.append(k, v));
        run();
    });
    if (FILTERS.some((k) => params.has(k))) details.open = true;
    run();
}
