// 頁面共用功能：語言、閱讀設定、文字模式、書籤、分享、播放器；再依頁型載入內容。
import { shard } from './text.js?v=bf33da8094';
import { h, ui, lang, suffix, fill, load, records, segment, tagNames } from './render.js?v=bf33da8094';
import { mountPlayer } from './player.js?v=bf33da8094';
import { enhance, mountSide } from './toc.js?v=bf33da8094';

const root = document.documentElement;
const params = new URLSearchParams(location.search);

// PWA：與舊版電子書共用根目錄 service worker（只在正式 /qa2/ 註冊，預覽與測試資料不註冊）
if (/^\/qa2\//.test(location.pathname) && 'serviceWorker' in navigator) {
    navigator.serviceWorker.register('/sw.js', { scope: '/' }).catch(() => {});
}

// ---- 書稿與口語稿：預設書稿，每段各自切換 ----

const own = new Map();        // 切換過的段落：ID → 顯示哪一種文字
export const shownAs = (id) => own.get(id) || 'book';
// 網址的 ?mode=verbatim 只套用在連結指向的那一段
if (params.get('mode') === 'verbatim') {
    const hash = location.hash.slice(1);
    own.set(new URLSearchParams(hash).get('at') || hash, 'verbatim');
}

// 導覽列下方第一個看得到的段落
function current() {
    const edge = document.querySelector('.top').getBoundingClientRect().bottom + 8;
    return [...document.querySelectorAll('.seg')].find((el) => el.getBoundingClientRect().bottom > edge);
}

function swap(el, now) {
    const from = el.querySelector('.play'), to = now.querySelector('.play');
    now.classList.toggle('target', el.classList.contains('target'));
    el.replaceWith(now);
    if (from && to) player.reattach(from, to);
}

// 換一段的文字，這一段的頂端（按鈕所在）留在原位
async function show(el, next) {
    const [[row], tags] = await Promise.all([records([Number(el.dataset.n)]), tagNames()]);
    if (!row || !el.isConnected) return null;
    const now = segment(row, next, tags), top = el.getBoundingClientRect().top;
    own.set(el.id, next);
    swap(el, now);
    paintMarks();
    scrollBy({ top: now.getBoundingClientRect().top - top, behavior: 'instant' });
    return now;
}

async function flip(el) {
    const now = await show(el, el.dataset.shown === 'book' ? 'verbatim' : 'book');
    now?.querySelector('.flip').focus({ preventScroll: true });
}

// ---- 書籤 ----

export function marks() {
    try {
        const rows = JSON.parse(QA2.get('qa2-marks') || '[]');
        return Array.isArray(rows) ? rows.filter((r) => Array.isArray(r) && Number.isInteger(r[1])) : [];
    } catch { return []; }
}

export function paintMarks() {
    const kept = new Set(marks().map((m) => m[0]));
    document.querySelectorAll('.seg').forEach((el) => {
        const on = kept.has(el.id), button = el.querySelector('.mark');
        button.textContent = on ? ui.unmark : ui.mark;
        button.setAttribute('aria-pressed', on);
    });
}

function toggleMark(el) {
    const rows = marks(), at = rows.findIndex((m) => m[0] === el.id);
    if (at < 0) rows.unshift([el.id, Number(el.dataset.n)]);
    else rows.splice(at, 1);
    QA2.set('qa2-marks', JSON.stringify(rows));
    paintMarks();
}

// ---- 提示與分享 ----

export function toast(text) {
    document.querySelector('.toast')?.remove();
    const el = h('div', { class: 'toast', role: 'status' }, text);
    document.body.append(el);
    setTimeout(() => el.remove(), 4000);
}

async function share(id) {
    const url = new URL('s.html', location.href);
    if (shownAs(id) !== 'book') url.searchParams.set('mode', shownAs(id));
    url.hash = id;
    try {
        await navigator.clipboard.writeText(url.href);
        toast(ui.copied);
    } catch { toast(fill(ui.copy_failed, { url: url.href })); }
}

// ---- 閱讀設定 ----

function settings() {
    const number = (key) => parseInt(QA2.get(key), 10) || 0;
    const choice = (label, key, options) => {
        const buttons = options.map(([name, value]) => h('button', { type: 'button', onclick: () => { QA2.set(key, value); QA2.apply(); paint(); } }, name));
        const paint = () => buttons.forEach((b, i) => b.setAttribute('aria-pressed', String(QA2.get(key)) === String(options[i][1])));
        paint();
        return h('div', { class: 'row', role: 'group', 'aria-label': label }, h('span', {}, label), buttons);
    };
    const step = (by, name, label) => h('button', { type: 'button', 'aria-label': label, onclick: () => {
        QA2.set('fontStep', String(Math.max(-4, Math.min(4, number('fontStep') + by))));
        QA2.apply();
    } }, name);
    const panel = h('details', { class: 'settings' }, h('summary', {}, ui.settings), h('div', { class: 'panel' },
        h('div', { class: 'row', role: 'group', 'aria-label': ui.font }, h('span', {}, ui.font), step(-1, 'A−', ui.smaller), step(1, 'A＋', ui.larger)),
        choice(ui.line, 'lineHeight', [[ui.line_tight, '1.6'], [ui.line_normal, null], [ui.line_loose, '2.1']]),
        choice(ui.width, 'contentWidth', [[ui.width_narrow, '640'], [ui.width_normal, null], [ui.width_wide, '1000']]),
        choice(ui.theme, 'darkMode', [[ui.theme_auto, null], [ui.theme_light, 'false'], [ui.theme_dark, 'true']])));
    document.addEventListener('click', (e) => { if (!panel.contains(e.target)) panel.open = false; });
    document.addEventListener('keydown', (e) => { if (e.key === 'Escape') panel.open = false; });
    return panel;
}

// ---- 分享連結與舊錨點 ----

export async function locate(id) {
    const rows = await load(`data/id/${shard(id)}.json`).catch((e) => { if (e.status === 404) return []; throw e; });
    return rows.find((r) => r[0] === id);
}

async function forward() {
    const id = decodeURIComponent(location.hash.slice(1)), box = document.getElementById('app');
    const row = id && await locate(id);
    if (!row) { box.textContent = ui.not_found; return; }
    const [, n, at, extra] = row;
    const query = location.search;
    if (at.startsWith('t-')) location.replace(`${at}${suffix}.html${query}#${extra || id}`);
    else if (at.startsWith('l-')) location.replace(`view${suffix}.html${query}#legacy=${at}&at=${extra || id}`);
    else location.replace(`view${suffix}.html${query}#date=${at}&at=${n ? extra || id : `${at}-${extra}`}`);
}

// 內容比錨點晚載入，或版面因圖片而移動時，重新對準
export function settle(id) {
    const el = id && document.getElementById(id);
    if (!el) return false;
    el.scrollIntoView({ block: 'start', behavior: 'instant' });
    document.querySelectorAll('.target').forEach((x) => x.classList.remove('target'));
    el.classList.add('target');
    return true;
}

// ---- 啟動 ----

const player = mountPlayer(ui, h);
export const side = mountSide();
document.querySelector('.tools').prepend(settings());
document.querySelector('a.lang').addEventListener('click', (e) => {
    e.preventDefault();
    QA2.set('tgl-lang', lang === 's' ? 'trad' : 'simp');
    const search = new URLSearchParams(location.search);
    search.delete('lang');
    const near = root.dataset.page === 'section' && current();
    const hash = near ? '#' + near.id : location.hash;
    if (near) {                 // 換到目前看的這一段，也帶上它顯示的文字
        search.delete('mode');
        if (shownAs(near.id) !== 'book') search.set('mode', shownAs(near.id));
    }
    location.href = e.currentTarget.getAttribute('href') + (String(search) ? '?' + search : '') + hash;
});
document.addEventListener('click', (e) => {
    const el = e.target.closest?.('.flip, .mark, .share');
    if (!el) return;
    if (el.matches('.flip')) flip(el.closest('.seg')).catch(() => toast(ui.load_failed));
    else if (el.matches('.mark')) toggleMark(el.closest('.seg'));
    else { e.preventDefault(); share(el.hash.slice(1)); }
});

paintMarks();
const kind = root.dataset.page;
if (kind === 's') {
    forward().catch(() => { document.getElementById('app').textContent = ui.load_failed; });
    addEventListener('hashchange', () => location.reload());
} else if (kind === 'index') {
    enhance(document.querySelector('.toc-tools'), document.querySelector('.toc'), { page: true });
} else if (kind === 'section') {
    side.at('new', root.dataset.node);
    document.querySelector('.order')?.addEventListener('click', (e) => {
        if (!e.target.dataset.order) return;
        QA2.set('qa2-order', e.target.dataset.order === 'desc' ? 'desc' : null);
        QA2.order();
    });
    const jump = () => {
        const id = location.hash.slice(1);
        // 段落已移到別節時，交給對照表
        if (id && !settle(id) && /^(question|answer)-/.test(id)) location.replace('s.html' + location.search + '#' + id);
    };
    const el = document.getElementById(location.hash.slice(1)), asked = el ? shownAs(el.id) : 'book';
    const ready = el?.matches('.seg') && el.dataset.shown !== asked && asked !== 'book' ? show(el, asked).catch(() => toast(ui.load_failed)) : Promise.resolve();
    ready.then(jump);
    addEventListener('hashchange', jump);
} else if (kind === 'view') {
    import('./view.js?v=bf33da8094').then((m) => m.start());
} else if (kind === 'search') {
    import('./find.js?v=bf33da8094').then((m) => m.start());
}
