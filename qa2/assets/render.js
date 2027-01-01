// 資料檔與畫面元件。段落結構與 pages.py 的 segment() 相同；所有文字一律以文字節點插入。
import UI from './ui.js?v=c931c43e21';

export const lang = document.documentElement.dataset.page === 's' ? QA2.lang : document.documentElement.dataset.lang;
export const ui = UI[lang];
export const suffix = lang === 't' ? '_trad' : '';
const CHUNK = 8;

export function h(tag, attrs = {}, ...children) {
    const el = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs)) {
        if (v === null || v === undefined) continue;
        if (typeof v === 'function') el[k] = v;
        else el.setAttribute(k, v);
    }
    el.append(...children.flat().filter((c) => c !== null && c !== undefined && c !== ''));
    return el;
}

export const fill = (text, values) => text.replace(/\{(\w+)\}/g, (_, k) => values[k]);

// ---- 資料檔 ----

export async function read(path) {
    const reply = await fetch(path);
    if (!reply.ok) throw Object.assign(new Error(path), { status: reply.status });
    return reply.text();
}

const memo = new Map();
export function load(path) {
    if (!memo.has(path)) {
        const job = read(path).then(JSON.parse);
        memo.set(path, job);
        job.catch(() => memo.delete(path));
    }
    return memo.get(path);
}

export async function records(numbers) {
    const chunks = [...new Set(numbers.map((n) => Math.floor(n / CHUNK)))];
    const rows = new Map((await Promise.all(chunks.map((k) => load(`data/${lang}/${k}.json`)))).flat().map((r) => [r.n, r]));
    return numbers.map((n) => rows.get(n)).filter(Boolean);
}

export async function tagNames() {
    const rows = await load('data/tags.json');
    return new Map(rows.map((t) => [t[0], lang === 's' ? t[1] : t[2]]));
}

// ---- 段落 ----

// 口語稿以外一律當成書稿，包含舊網址的 auto
export function pick(status, mode = 'book') {
    if (mode === 'verbatim') return ['verbatim', 'badge_verbatim'];
    return status === 'reviewed' ? ['book', 'badge_book'] : status === 'ai' ? ['book', 'badge_ai'] : ['verbatim', 'badge_wait'];
}

// 目前顯示哪一種文字，按下去就換另一種。只有一種文字的段落不顯示
function flipButton(status, kind, name) {
    if (status !== 'reviewed' && status !== 'ai') return null;
    const now = ui[name], to = kind === 'book' ? ui.to_verbatim : ui.to_book;
    return h('button', { type: 'button', class: `badge ${name.replace('_', '-')} flip`, 'aria-label': `${now}，${to}` },
        h('span', { class: 'now' }, now), h('span', { class: 'to' }, to));
}

export function clock(seconds) {
    const t = Math.floor(seconds + 0.5), pad = (n) => String(n).padStart(2, '0');
    const hours = Math.floor(t / 3600), minutes = Math.floor(t / 60) % 60;
    return hours ? `${hours}:${pad(minutes)}:${pad(t % 60)}` : `${minutes}:${pad(t % 60)}`;
}

export const place = (r, mode) => (r.new ? `${r.new}${suffix}.html` : 's.html') + (mode ? `?mode=${mode}` : '') + '#' + r.id;

function paragraphs(text, who, tail = '') {
    const lines = text.split('\n').map((x) => x.trim()).filter(Boolean);
    if (!lines.length) lines.push('');
    lines[lines.length - 1] += tail;
    return lines.map((line, i) => h('p', {}, i ? null : h('b', { class: 'who' }, who), line));
}

const figures = (r, places) => (r.img || []).filter((i) => places.includes(i[1]))
    .map(([file, , width, height, alt]) => h('img', { src: 'img/' + encodeURIComponent(file), alt, width, height, loading: 'lazy' }));

export function playButton(parts) {
    if (!parts.length) return null;
    const length = clock(parts.reduce((sum, p) => sum + p[2] - p[1], 0));
    return h('button', { type: 'button', class: 'play', 'data-parts': JSON.stringify(parts) },
        h('span', { class: 'ico', 'aria-hidden': 'true' }), h('span', { class: 'lbl' }, ui.play), ' ', h('span', { class: 'len' }, length));
}

export function badge(name) {
    return h('span', { class: `badge ${name.replace('_', '-')}` }, ui[name]);
}

export function audioLinks(parts) {
    if (!parts.length) return null;
    return h('span', { class: 'file' }, ui.audio_file, parts.flatMap(([file, start, end], i) =>
        [i ? '、' : null, h('a', { href: `../audio/${encodeURIComponent(file)}#t=${start},${end}` }, file)]));
}

export const dayName = (day) => `${day.slice(0, 10)} ${ui[day.slice(11)]}`;

export function origin(day) {
    return h('a', { class: 'from', href: `view${suffix}.html#date=${day}` }, ui.origin + dayName(day));
}

export function segment(r, mode, tags = new Map()) {
    const [kind, name] = pick(r.status, mode);
    const [q, a] = kind === 'verbatim' ? r.text : r.text.slice(2);
    const who = r.anon ? ui.anonymous : r.who || ui.asker;
    const when = (r.asked || r.day.slice(0, 10)) + (r.time ? ' ' + r.time : '');
    return h('article', { class: 'seg', id: r.id, 'data-n': r.n, 'data-day': r.day, 'data-shown': kind },
        h('div', { class: 'bar' }, playButton(r.parts), h('span', { class: 'when' }, when), flipButton(r.status, kind, name) || badge(name)),
        h('div', { class: 'q' }, paragraphs(q || ui.empty_q, who + ui.colon), figures(r, ['q'])),
        h('div', { class: 'a' }, paragraphs(a || ui.empty_a, ui.answerer + ui.colon), figures(r, ['a', 'after'])),
        h('div', { class: 'meta' }, (r.tags || []).map((t) => h('a', { class: 'tag', href: `view${suffix}.html#tags=${t}` }, tags.get(t) || t)),
            h('div', { class: 'acts' }, h('button', { type: 'button', class: 'mark' }, ui.mark),
                h('a', { class: 'share', href: 's.html#' + r.id }, ui.share))));
}

export function edge(kind, [text, parts], day) {
    return h('section', { class: 'edge', id: `${day}-${kind}` },
        h('div', { class: 'bar' }, playButton(parts), h('b', {}, ui[kind])),
        paragraphs(text, ''), h('div', { class: 'meta' }, audioLinks(parts)));
}
