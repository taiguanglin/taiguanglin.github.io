// 目錄元件：首頁、原 12 章、日期與來源，以及閱讀時的側欄（桌面）與抽屜（手機）共用。
// 展開收合用原生 details，這裡只加上記住、篩選與標示目前位置。首頁的內容由 pages.py 的 tree() 輸出，結構相同。
import { h, ui, lang, suffix, fill, load, dayName } from './render.js?v=99560800f5';
import { Tables } from './text.js?v=99560800f5';

const root = document.documentElement;

// ---- 各目錄的節點：[{ key, parent, title, href, n（本節段數）, find（另外可用的寫法） }]，依顯示順序 ----

const nodes = async (name, href) => (await load(`data/${name}.json`))
    .map(([key, parent, s, t, ns]) => ({ key, parent, title: lang === 's' ? s : t, n: ns.length, href: href(key) }));

const SOURCES = {
    new: () => nodes('new', (key) => `${key}${suffix}.html`),
    legacy: () => nodes('legacy', (key) => '#legacy=' + key),
    async date() {
        const out = new Map();
        for (const [key, runs] of [...await load('data/sessions.json')].reverse()) {
            const [y, m, d] = key.slice(0, 10).split('-').map(Number), year = String(y), month = key.slice(0, 7);
            if (!out.has(year)) out.set(year, { key: year, parent: null, title: fill(ui.year, { n: y }), n: 0 });
            if (!out.has(month)) out.set(month, { key: month, parent: year, title: fill(ui.month, { n: m }), n: 0, find: `${month} ${y}年${m}月` });
            out.set(key, { key, parent: month, title: dayName(key), n: runs.reduce((sum, r) => sum + r[1], 0), href: '#date=' + key, find: `${y}年${m}月${d}日` });
        }
        return [...out.values()];
    },
};

// ---- 畫面 ----

function branch(kids, parent = null) {
    const total = (x) => x.n + (kids.get(x.key) || []).reduce((sum, y) => sum + total(y), 0);
    return h('ul', {}, kids.get(parent).map((x) => {
        const inner = kids.get(x.key), n = total(x), dim = n ? '' : ' empty', tag = x.n ? 'a' : 'span', href = x.n ? x.href : null;
        const size = h('small', {}, n ? fill(ui.count, { n }) : ui.pending_section);
        const own = { 'data-key': x.key, 'data-find': x.find };
        if (!inner) return h('li', {}, h(tag, { class: 'row' + dim, href, ...own }, h('span', { class: 't' }, x.title), size));
        const peek = parent ? null : h('span', { class: 'peek', 'aria-hidden': 'true' }, inner.map((y) => y.title).join('、'));
        return h('li', {}, h('details', { class: 'node' + dim, ...own },
            h('summary', {}, h(tag, { class: 't', href }, x.title), size, peek), branch(kids, x.key)));
    }));
}

export async function build(name) {
    const kids = new Map();
    for (const x of await SOURCES[name]()) kids.set(x.parent, [...(kids.get(x.parent) || []), x]);
    const button = (all, text) => h('button', { type: 'button', 'data-all': all }, text);
    return [
        h('div', { class: 'toc-tools js' },
            h('input', { type: 'search', 'aria-label': ui.toc_filter, placeholder: ui.toc_filter, autocomplete: 'off', enterkeyhint: 'done' }),
            button('open', ui.expand_all), button('', ui.collapse_all), h('p', { role: 'status' })),
        h('div', { class: 'toc', 'data-toc': name }, kids.size ? branch(kids) : null)];
}

// 篩選與搜尋用同一張字形對照表，所以簡繁都找得到；讀音用不到
let table = null;
const folder = () => (table ??= load('data/fold.json').then((fold) => new Tables(fold, { rows: [] }), (e) => { table = null; throw e; }));

// 把標題中符合的字包進 <mark>
function highlight(el, { chars, at, size }, words) {
    const text = el.textContent, folded = chars.join(''), hot = new Array(text.length).fill(false);
    for (const w of words) {
        for (let i = folded.indexOf(w); i >= 0; i = folded.indexOf(w, i + 1)) {
            const last = i + w.length - 1;
            hot.fill(true, at[i], at[last] + size[last]);
        }
    }
    const out = [];
    for (let i = 0, j; i < text.length; i = j) {
        for (j = i + 1; j < text.length && hot[j] === hot[i]; j++);
        out.push(hot[i] ? h('mark', {}, text.slice(i, j)) : text.slice(i, j));
    }
    el.replaceChildren(...out);
}

// current：目前閱讀的節點；page：整頁的目錄（要記住離開時的位置），而不是側欄
export function enhance(tools, tree, { current = null, page = false } = {}) {
    const input = tools.querySelector('input'), status = tools.querySelector('[role=status]');
    const all = [...tree.querySelectorAll('details')];
    const here = current && tree.querySelector(`[data-key="${CSS.escape(current)}"]`);
    let open = new Set(QA2.opened(tree.dataset.toc)), turn = 0;

    // 只記讀者自己的操作；因篩選或目前位置而展開的不算
    const save = () => QA2.set('qa2-toc-' + tree.dataset.toc, JSON.stringify([...open]));
    const rest = () => all.forEach((d) => { d.open = open.has(d.dataset.key) || d.contains(here); });
    const filtering = () => input.value.trim() !== '';

    if (here) (here.matches('details') ? here.querySelector('.t') : here).setAttribute('aria-current', 'page');
    rest();

    tree.addEventListener('click', (e) => {
        if (e.target.closest('a')) {
            if (page) history.replaceState({ ...history.state, toc: [input.value, scrollY] }, '');
            return;
        }
        const d = e.target.closest('summary')?.parentElement;
        if (!d) return;
        const closing = d.open;           // click 在展開收合之前觸發
        if (!filtering()) {
            if (closing) open.delete(d.dataset.key); else open.add(d.dataset.key);
            save();
        }
        // 從黏在上方的篇名收合時，內容縮短會讓畫面跳到很後面，所以捲回篇名
        if (closing) {
            const stuck = d.getBoundingClientRect().top < d.firstElementChild.getBoundingClientRect().top - 1;
            if (stuck) d.addEventListener('toggle', () => d.scrollIntoView({ block: 'start', behavior: 'instant' }), { once: true });
        }
    });
    tools.addEventListener('click', (e) => {
        const button = e.target.closest('[data-all]');
        if (!button) return;
        const on = button.dataset.all === 'open';
        all.forEach((d) => { d.open = on; });
        if (filtering()) return;
        open = new Set(on ? all.map((d) => d.dataset.key) : []);
        save();
    });

    async function sift() {
        const mine = ++turn, q = input.value.trim();
        const fold = q && await folder().catch(() => null);
        if (mine !== turn) return;
        new Set([...tree.querySelectorAll('mark')].map((m) => m.parentElement)).forEach((el) => el.replaceChildren(el.textContent));
        if (!q || !fold) {
            tree.querySelectorAll('li[hidden]').forEach((li) => { li.hidden = false; });
            rest();
            status.replaceChildren(q ? ui.load_failed : '');
            return;
        }
        const plain = (text) => fold.fold(text).chars.join('');
        const words = q.split(/\s+/).map(plain).filter(Boolean);
        let n = 0;
        // 每個詞都要在自己或上層的標題裡，且至少一個在自己的標題裡；符合的節點連同下層一起留著
        const walk = (list, above, within) => [...list.children].reduce((any, li) => {
            const el = li.firstElementChild, title = el.querySelector('.t'), folded = fold.fold(title.textContent);
            const own = `${folded.chars.join('')}\n${plain(el.dataset.find || '')}`, path = `${above}\n${own}`;
            const hit = words.length > 0 && words.every((w) => path.includes(w)) && words.some((w) => own.includes(w));
            const inner = el.matches('details') && walk(el.lastElementChild, path, within || hit);
            li.hidden = !(hit || inner || within);
            if (el.matches('details')) el.open = hit || inner;
            if (hit) { n++; highlight(title, folded, words); }
            return any || hit || inner;
        }, false);
        if (tree.firstElementChild) walk(tree.firstElementChild, '', false);
        status.replaceChildren(...n ? [fill(ui.toc_found, { n })]
            : [fill(ui.toc_none, { q }), h('a', { href: `search${suffix}.html?q=${encodeURIComponent(q)}` }, ui.toc_search)]);
    }
    input.addEventListener('focus', () => folder().catch(() => {}), { once: true });
    input.addEventListener('input', (e) => { if (!e.isComposing) sift(); });      // 注音、拼音選字前不篩
    input.addEventListener('compositionend', sift);
    input.addEventListener('keydown', (e) => { if (e.key === 'Enter' && !e.isComposing) input.blur(); });      // 收起手機鍵盤

    // 從某一節返回：還原篩選與捲動位置
    const back = page && history.state?.toc;
    if (back) {
        history.replaceState({ ...history.state, toc: null }, '');
        input.value = back[0];
        sift().then(() => scrollTo({ top: back[1], behavior: 'instant' }));
    }
    return here;
}

// ---- 閱讀時的目錄 ----

const wide = matchMedia('(min-width: 1200px)');       // 與 site.css 相同

export function mountSide() {
    const box = document.getElementById('toc'), button = document.querySelector('.toc-open');
    if (!box) return { at() {} };
    const veil = h('div', { class: 'veil', onclick: () => close() });
    box.after(veil);
    let want = [null, null], made = '';

    const shown = () => root.classList.contains('reading') && (wide.matches ? !root.classList.contains('noside') : root.classList.contains('drawer'));

    async function fillBox() {
        const [name, current] = want, id = `${name}=${current}`;
        if (made === id) return;
        made = id;
        const head = h('div', { class: 'side-head' }, h('b', {}, ui[name === 'new' ? 'toc_new' : 'toc_' + name]),
            h('button', { type: 'button', class: 'side-close', 'aria-label': ui.toc_close, onclick: close }, '×'));
        try {
            const [tools, tree] = await build(name);
            if (made !== id) return;
            box.replaceChildren(head, tools, tree);
            const here = enhance(tools, tree, { current });
            if (here) {
                const row = here.querySelector('summary') || here;
                tree.scrollTop += row.getBoundingClientRect().top - tree.getBoundingClientRect().top - tree.clientHeight / 2;
            }
        } catch {
            made = '';
            box.replaceChildren(head, h('p', { class: 'note' }, ui.load_failed, ' ', h('button', { type: 'button', onclick: fillBox }, ui.retry)));
        }
    }

    // 抽屜開著時，網址紀錄多一筆，所以返回鍵會關閉它；其餘內容不可操作，播放器除外
    async function paint() {
        const drawer = !wide.matches && !!history.state?.drawer && root.classList.contains('reading');
        const was = root.classList.contains('drawer');
        root.classList.toggle('drawer', drawer);
        document.querySelectorAll('.top, main, .foot').forEach((el) => { el.inert = drawer; });
        button.setAttribute('aria-expanded', shown());
        if (shown()) await fillBox();
        if (drawer && !was) (box.querySelector('[aria-current]') || box.querySelector('.side-close')).focus({ preventScroll: true });
        if (was && !drawer) button.focus({ preventScroll: true });
    }
    function close() {
        if (wide.matches) {
            root.classList.add('noside');
            QA2.set('qa2-side', 'off');
            paint();
            button.focus({ preventScroll: true });
        } else if (history.state?.drawer) history.back();
    }

    button.addEventListener('click', () => {
        if (!wide.matches) history.pushState({ ...history.state, drawer: true }, '');
        else QA2.set('qa2-side', root.classList.toggle('noside') ? 'off' : null);
        paint();
    });
    box.addEventListener('click', (e) => {
        const link = e.target.closest('a');
        if (!link || wide.matches || e.metaKey || e.ctrlKey || e.shiftKey) return;
        e.preventDefault();
        if (link.hasAttribute('aria-current')) return close();
        // 取代抽屜那一筆紀錄，之後按返回才會回到原本這一節
        history.replaceState({ ...history.state, drawer: false }, '');
        paint();
        location.replace(link.href);
    });
    document.addEventListener('keydown', (e) => {
        // 篩選欄有字時，Esc 先清除文字
        if (e.key === 'Escape' && root.classList.contains('drawer') && !(e.target.matches?.('input[type=search]') && e.target.value)) close();
    });
    addEventListener('popstate', paint);
    addEventListener('pageshow', (e) => { if (e.persisted) paint(); });
    wide.addEventListener('change', () => { if (wide.matches && history.state?.drawer) history.back(); else paint(); });

    return {
        // name 為 null 表示目前這一頁不是閱讀頁
        at(name, current) {
            want = [name, current];
            root.classList.toggle('reading', !!name);
            paint();
        },
    };
}
