// 畫面元件。所有文字都經由文字節點放進頁面，這個目錄裡不使用 innerHTML。

export const $ = (id) => document.getElementById(id);

export function h(tag, props = {}, ...kids) {
    const node = document.createElement(tag);
    for (const [key, value] of Object.entries(props)) {
        if (value === undefined || value === null || value === false) continue;
        if (key.startsWith('on')) node.addEventListener(key.slice(2), value);
        else if (key === 'data') Object.assign(node.dataset, value);
        else if (key === 'class') node.className = value;
        else if (key in node) node[key] = value;
        else node.setAttribute(key, value === true ? '' : value);
    }
    node.append(...kids.flat().filter((k) => k !== null && k !== undefined && k !== false));
    return node;
}

export const button = (text, onclick, props = {}) => h('button', { type: 'button', class: 'btn', onclick, ...props }, text);

export function options(select, entries, value) {
    select.replaceChildren(...entries.map(([id, label]) => h('option', { value: id }, label)));
    select.value = value;
    if (select.selectedIndex < 0) select.selectedIndex = 0;
}

// ---- 提示 ----

let hiding = 0;
export function toast(text, tone = '', ...actions) {
    const box = $('toast');
    box.replaceChildren(h('span', {}, text), ...actions);
    box.dataset.tone = tone;
    box.hidden = false;
    clearTimeout(hiding);
    hiding = setTimeout(() => { box.hidden = true; }, tone === 'bad' || actions.length ? 9000 : 4000);
}

// 持續顯示的警告；同一個 key 只有一則，text 為空就移除。
export function alertBar(key, text, ...actions) {
    const box = $('alerts');
    const old = box.querySelector(`[data-key="${key}"]`);
    if (!text) { old?.remove(); return; }
    const row = h('div', { class: 'alert', role: 'alert', data: { key } }, h('span', {}, text), ...actions);
    if (old) old.replaceWith(row);
    else box.append(row);
}

// ---- 對話框 ----

export const dialogOpen = () => !!document.querySelector('dialog[open]');

// 按鈕是 [文字, 值, 樣式]；值若是函式就呼叫它，回傳 undefined 代表先不關閉。Esc 回傳 null。
export function dialog(title, body, buttons = [['關閉', null]], { wide = false } = {}) {
    return new Promise((resolve) => {
        const close = (value) => {
            node.close();
            node.remove();
            back?.focus?.({ preventScroll: true });
            resolve(value);
        };
        const press = (value) => async () => {
            const result = typeof value === 'function' ? await value() : value;
            if (result !== undefined) close(result);
        };
        const back = document.activeElement;
        const node = h('dialog', { class: wide ? 'wide' : '', oncancel: (e) => { e.preventDefault(); close(null); } },
            h('h2', {}, title), h('div', { class: 'dialog-body' }, body),
            h('div', { class: 'dialog-buttons' }, buttons.map(([text, value, tone = '']) => button(text, press(value), { class: 'btn ' + tone }))));
        document.body.append(node);
        node.showModal();
        node.querySelector('[autofocus]')?.focus();
    });
}

export const confirm = (title, text, yes = '確定', tone = 'primary') =>
    dialog(title, h('p', {}, text), [['取消', null], [yes, true, tone]]);

export async function ask(title, label, value = '') {
    const input = h('input', { type: 'text', value, autofocus: true, class: 'fill' });
    input.addEventListener('keydown', (e) => {
        if (e.key !== 'Enter' || e.isComposing) return;
        e.preventDefault();
        input.closest('dialog').querySelector('.primary').click();
    });
    const answer = await dialog(title, h('label', {}, label, input), [['取消', null], ['確定', () => input.value.trim() || undefined, 'primary']]);
    return answer;
}

/**
 * 用打字篩選的選單。items：[{ id, label, hint, search }]，或回傳它的函式。
 * 單選回傳 id；multi 時每次選取呼叫 toggle(id)，按 Esc 或「完成」結束。
 * create(文字) 提供新增，回傳新的 item（可以是 promise；沒有值代表取消）。multi 時同名就不提供。
 * createLabel 另外顯示一個不必先打字的新增按鈕，此時傳入的文字可能是空的。
 * act 是確認按鈕的文字：選取後要再按一次才送出，用於會刪除東西的動作。
 * head(close) 回傳放在最上面的內容；close(value) 直接結束選單。
 */
let menus = 0;
export async function pick({ title, items, fold = (s) => s, selected = () => false, multi, toggle, create, createLabel, act, head }) {
    const LIMIT = 500;
    const menu = `menu-${++menus}`;
    const all = () => (typeof items === 'function' ? items() : items);
    let at = 0;
    let shown = [];
    let chosen = null;
    let finish;
    const input = h('input', {
        type: 'text', class: 'fill', autofocus: true, placeholder: '輸入文字篩選', autocomplete: 'off', role: 'combobox',
        'aria-label': title, 'aria-expanded': 'true', 'aria-controls': menu, 'aria-autocomplete': 'list',
    });
    const list = h('ul', { class: 'pick', role: 'listbox', id: menu, 'aria-label': title });
    const status = h('p', { class: 'chosen', role: 'status' });
    const isOn = (row) => !row.make && (act ? row.id === chosen?.id : selected(row.id));
    const take = (item) => {
        if (act) {
            chosen = item;
            status.textContent = `已選：${item.hint || item.label}`;
            draw(true);
            const go = input.closest('dialog').querySelector('.dialog-buttons .go');
            go.disabled = false;
            go.focus();
        } else if (multi) {
            toggle(item.id);
            input.value = '';
            input.focus();
            draw();
        } else finish(item.id);
    };
    const make = async (text) => {
        const item = await create(text);
        if (!item) return;
        if (typeof items !== 'function') items.push(item);
        take(item);
    };
    const choose = (row) => {
        if (row?.make) make(row.make);
        else if (row) take(row);
    };
    const draw = (keep = false) => {
        const key = (s) => fold(s).toLowerCase();
        const query = input.value.trim();
        const words = key(query).split(/\s+/).filter(Boolean);
        const found = all().filter((i) => words.every((w) => key(`${i.label} ${i.hint || ''} ${i.search || ''}`).includes(w)));
        shown = found.slice(0, LIMIT);
        if (create && query && !(multi && all().some((i) => key(i.label) === key(query)))) shown.push({ make: query, label: `新增「${query}」` });
        at = keep ? Math.min(at, shown.length - 1) : 0;
        list.replaceChildren(...shown.map((row, i) => h('li', {
            role: 'option', id: `${menu}-${i}`, class: i === at ? 'on' : '', 'aria-selected': String(isOn(row)), onclick: () => choose(row),
        }, h('span', {}, (isOn(row) ? '✓ ' : '') + row.label), row.hint ? h('small', {}, row.hint) : null)),
        found.length > LIMIT ? h('li', { class: 'note', role: 'presentation' }, `只列出前 ${LIMIT} 項，請輸入文字篩選。`) : '');
        input.setAttribute('aria-activedescendant', shown[at] ? `${menu}-${at}` : '');
        list.children[at]?.scrollIntoView({ block: 'nearest' });
    };
    input.addEventListener('input', () => draw());
    input.addEventListener('keydown', (e) => {
        if (e.isComposing || e.keyCode === 229) return;
        if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
            at = Math.max(0, Math.min(shown.length - 1, at + (e.key === 'ArrowDown' ? 1 : -1)));
            draw(true);
        } else if (e.key === 'Enter') choose(shown[at]);
        else return;
        e.preventDefault();
    });
    let result = null;
    finish = (value) => {
        result = value;
        input.closest('dialog').querySelector('.dialog-buttons button').click();
    };
    draw();
    const closed = dialog(title, [head ? head(finish) : null, input, list, act ? status : null].flat().filter(Boolean), [
        [multi ? '完成' : '取消', null],
        ...(createLabel ? [[createLabel, () => { make(input.value.trim()); }]] : []),
        ...(act ? [[act, () => chosen.id, 'danger go']] : []),
    ]);
    if (act) input.closest('dialog').querySelector('.go').disabled = true;
    if (!multi) at = Math.max(0, shown.findIndex(isOn));
    draw(true);
    return await closed ?? result;
}

// ---- 長清單：只產生看得到的列 ----

export class LongList {
    constructor(box, height, draw) {
        Object.assign(this, { box, height, draw, ids: [] });
        this.inner = h('div', { class: 'long' });
        box.append(this.inner);
        box.addEventListener('scroll', () => this.#paint(), { passive: true });
        box.addEventListener('pointerdown', () => this.#hold());
        new ResizeObserver(() => this.paint()).observe(box);
    }

    // 按下到放開之間若換掉該列，瀏覽器不會送出 click，所以等放開後再重畫。
    #held = false;
    #late = false;
    #rows = new Map();
    #hold() {
        this.#held = true;
        const end = new AbortController();
        const release = () => {
            end.abort();
            setTimeout(() => {
                this.#held = false;
                if (this.#late) this.#paint();
            });
        };
        for (const type of ['pointerup', 'pointercancel']) window.addEventListener(type, release, { signal: end.signal });
    }
    set(ids) {
        this.ids = ids;
        this.inner.style.height = ids.length * this.height + 'px';
        this.paint();
    }
    paint() {
        if (this.#held) this.#late = true;
        else this.#paint();
    }
    #paint() {
        this.#late = false;
        const from = Math.max(0, Math.floor(this.box.scrollTop / this.height) - 5);
        const to = Math.min(this.ids.length, Math.ceil((this.box.scrollTop + this.box.clientHeight) / this.height) + 5);
        // 重畫會換掉整列，鍵盤焦點要放回同一列的同一個元件。
        const parts = (row) => [row, ...row.querySelectorAll('*')];
        const active = document.activeElement;
        const [id, old] = [...this.#rows].find(([, row]) => row.contains(active)) || [];
        const nth = old ? parts(old).indexOf(active) : -1;
        this.#rows = new Map();
        for (let i = from; i < to; i++) {
            const row = this.draw(this.ids[i], i);
            row.style.top = i * this.height + 'px';
            this.#rows.set(this.ids[i], row);
        }
        this.inner.replaceChildren(...this.#rows.values());
        if (old && this.#rows.has(id)) parts(this.#rows.get(id))[nth]?.focus({ preventScroll: true });
    }
    show(index) {
        const top = index * this.height;
        if (top < this.box.scrollTop) this.box.scrollTop = top - this.height;
        else if (top + this.height > this.box.scrollTop + this.box.clientHeight) this.box.scrollTop = top - this.box.clientHeight + 2 * this.height;
        this.paint();
    }
}
