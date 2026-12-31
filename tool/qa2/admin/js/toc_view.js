// 目錄管理：左邊（手機在上面）是可收合的樹，右邊是選取的節點與它的段落。
import * as manage from './manage.js';
import { SOURCES } from './model.js';
import { NONE, TOP, pickNode, placedText } from './toc_pick.js';
import { $, LongList, ask, button, confirm, h, toast } from './ui.js';

const DRAG = 'application/x-qa2';      // 只接受這個頁面自己拖出來的東西

export class TocView {
    #drag = null;           // 正在拖的 { ids } 或 { node }
    #hover = null;          // 停在收合的節點上，過一會兒自動展開
    #more = false;          // 「更多」是否打開
    #node = null;
    #picked = new Set();
    #open;                  // 展開的節點
    #list = null;
    #shown = null;          // 右邊目前畫的節點，重畫時用來保留捲動位置

    constructor({ store, prefs, open, fold }) {
        Object.assign(this, { store, prefs, open, fold });
        this.#open = new Set(prefs.get('tocOpen', []));
    }

    #say(text) { toast(text, 'bad'); }

    // back 是復原之後要選回的節點。
    #did(text, back = this.#node) {
        this.draw();
        toast(text, 'good', button('復原', () => {
            this.#node = back;
            toast(this.store.undo() ? '已復原。' : '沒有可以復原的動作。');
            this.#reveal();
        }, { class: 'btn small' }));
    }

    // ---- 樹 ----

    #build() {
        const root = $('view-toc');
        if (root.children.length) return;
        this.find = h('input', { type: 'search', id: 'toc-find', placeholder: '篩選節點', 'aria-label': '篩選節點', autocomplete: 'off', oninput: () => this.#tree() });
        this.tree = h('div', { class: 'tree', id: 'toc-tree' });
        this.detail = h('div', { class: 'detail' });
        const nav = h('nav', { class: 'toc-nav', 'aria-label': '目錄節點' },
            h('div', { class: 'toc-tools' }, this.find,
                button('全部展開', () => this.#expand(this.store.toc.nodes.map((n) => n.id)), { class: 'btn small', id: 'toc-expand' }),
                button('全部收合', () => this.#expand([]), { class: 'btn small', id: 'toc-collapse' }),
                button('新增最上層', () => this.#add(null), { class: 'btn small', id: 'root-add' })),
            this.tree);
        nav.addEventListener('keydown', (e) => this.#keys(e));
        root.append(nav, this.detail);
        this.#dropOn(this.tree, '.node-row', (row, y) => this.#treeSpot(row, y));
        this.#dropOn(this.detail, '.segments .row', (row, y) => this.#rowSpot(row, y));
        root.addEventListener('dragend', () => this.#dragDone());
    }

    // 從校對畫面跳過來。
    go(id) {
        if (this.store.toc.byId.has(id)) this.#select(id);
    }

    // ---- 拖曳。鍵盤與觸控用「移到…」「改位置」做同樣的事。 ----

    #dragStart(e, what) {
        if (!e.dataTransfer) return;
        this.#drag = what;
        e.dataTransfer.setData(DRAG, '');
        e.dataTransfer.effectAllowed = 'move';
        $('view-toc').classList.add('dragging');
    }

    #dragDone() {
        this.#drag = null;
        clearTimeout(this.#hover?.timer);
        this.#hover = null;
        $('view-toc').classList.remove('dragging');
        this.#mark(null);
    }

    #mark(row, where) {
        for (const old of $('view-toc').querySelectorAll('[data-drop]')) if (old !== row) delete old.dataset.drop;
        if (row) row.dataset.drop = where;
    }

    // spot(列, 游標在列內的高度比例) 回傳 { where, run }；不能放就回傳 null。
    #dropOn(box, selector, spot) {
        const at = (e) => {
            const row = this.#drag && e.dataTransfer?.types.includes(DRAG) && e.target.closest?.(selector);
            if (!row) return null;
            const { top, height } = row.getBoundingClientRect();
            const found = spot(row, (e.clientY - top) / height);
            return found && { row, ...found };
        };
        box.addEventListener('dragover', (e) => {
            const found = at(e);
            this.#mark(found?.row, found?.where);
            if (!found) return;
            e.preventDefault();
            e.dataTransfer.dropEffect = 'move';
        });
        box.addEventListener('dragleave', (e) => { if (!box.contains(e.relatedTarget)) this.#mark(null); });
        box.addEventListener('drop', (e) => {
            const found = at(e);
            this.#dragDone();
            if (!found) return;
            e.preventDefault();
            found.run();
        });
    }

    #treeSpot(row, y) {
        const { store } = this;
        const { toc } = store;
        const id = row.querySelector('.node').dataset.node;
        this.#hoverOpen(id);
        const { ids, node } = this.#drag;
        if (ids) return id === this.#node ? null : { where: 'in', run: () => this.#putIn(ids, id) };
        if (toc.inside(id, node)) return null;
        const where = y < 0.25 ? 'before' : y > 0.75 ? 'after' : 'in';
        const parent = where === 'in' ? id : toc.byId.has(toc.byId.get(id).parent) ? toc.byId.get(id).parent : null;
        const layer = toc.children(parent).filter((n) => n.id !== node);
        const before = where === 'in' ? null : where === 'before' ? id : layer[layer.findIndex((n) => n.id === id) + 1]?.id ?? null;
        return {
            where,
            run: () => {
                const stop = manage.reparentNode(store, node, parent, before);
                if (stop) { this.#say(stop); return; }
                const back = this.#node;
                this.#select(node);
                this.#did(`已移動「${toc.byId.get(node).title}」，現在在「${this.store.toc.path(node)}」，儲存後生效。`, back);
            },
        };
    }

    #hoverOpen(id) {
        if (this.#hover?.id === id) return;
        clearTimeout(this.#hover?.timer);
        const closed = this.store.toc.children(id).length && !this.#open.has(id) && !this.find.value.trim();
        this.#hover = { id, timer: closed ? setTimeout(() => this.#drag && !this.#open.has(id) && this.#toggle(id), 700) : 0 };
    }

    #rowSpot(row, y) {
        const { ids } = this.#drag;
        const id = row.dataset.row;
        if (!ids || ids.includes(id)) return null;
        const where = y < 0.5 ? 'before' : 'after';
        const rest = this.store.inNode(this.#node).filter((r) => !ids.includes(r.id));
        const index = rest.findIndex((r) => r.id === id) + (where === 'after' ? 1 : 0);
        return { where, run: () => this.#order(this.store.inNode(this.#node), ids, index) };
    }

    draw() {
        const { store } = this;
        this.#build();
        if (!store.toc.byId.has(this.#node)) this.#node = store.toc.roots[0]?.id ?? null;
        const active = document.activeElement;
        const focus = active?.closest('#view-toc') && (active.id ? '#' + active.id : active.dataset.move && `[data-move="${active.dataset.move}"]`);
        this.#tree();
        if (this.#node) this.#detail();
        else this.detail.replaceChildren();
        if (focus && !active.isConnected) document.querySelector(focus)?.focus({ preventScroll: true });
    }

    #tree() {
        const { store, tree } = this;
        const { toc } = store;
        const all = new Map();
        for (const r of store.rows.values()) for (const n of toc.trail(r.toc)) all.set(n.id, (all.get(n.id) || 0) + 1);
        const key = (s) => this.fold(s).toLowerCase();
        const words = key(this.find.value.trim()).split(/\s+/).filter(Boolean);
        const found = new Set();
        if (words.length) {
            for (const { node } of toc.ordered) {
                const path = key(toc.path(node.id));
                if (words.every((w) => path.includes(w))) toc.trail(node.id).forEach((n) => found.add(n.id));
            }
        }
        const visible = toc.ordered.filter(({ node }) => (words.length ? found.has(node.id)
            : toc.trail(node.id).slice(0, -1).every((n) => this.#open.has(n.id))));
        const focus = tree.contains(document.activeElement) && document.activeElement.dataset;
        const top = tree.scrollTop;
        tree.replaceChildren(...visible.map(({ node, depth }) => {
            const { id, title } = node;
            const open = words.length > 0 || this.#open.has(id);
            const row = h('div', { class: 'node-row' + (id === this.#node ? ' on' : ''), draggable: true, ondragstart: (e) => this.#dragStart(e, { node: id }) },
                toc.children(id).length ? button(open ? '▾' : '▸', () => this.#toggle(id), {
                    class: 'twist', data: { twist: id }, 'aria-expanded': String(open), 'aria-label': `${open ? '收合' : '展開'}「${title}」`, disabled: words.length > 0,
                }) : h('span', { class: 'twist' }),
                h('button', { type: 'button', class: 'node', data: { node: id }, 'aria-current': id === this.#node ? 'true' : null, onclick: () => this.#choose(id) },
                    h('span', {}, title, store.drafts.get('toc:' + id) ? h('span', { class: 'mark', title: '未儲存' }, ' ●') : null),
                    h('small', {}, String(all.get(id) || 0))));
            row.style.paddingInlineStart = depth * 16 + 'px';
            return row;
        }), visible.length ? '' : h('p', { class: 'empty' }, '沒有符合的節點。'));
        tree.scrollTop = top;
        const same = focus && (focus.node ? `[data-node="${focus.node}"]` : focus.twist && `[data-twist="${focus.twist}"]`);
        if (same) tree.querySelector(same)?.focus({ preventScroll: true });
    }

    #expand(ids) {
        this.#open = new Set(ids);
        this.#remember();
        this.#tree();
    }

    #toggle(id) {
        if (!this.#open.delete(id)) this.#open.add(id);
        this.#remember();
        this.#tree();
    }

    #remember() { this.prefs.set('tocOpen', [...this.#open].filter((id) => this.store.toc.byId.has(id))); }

    // 展開到選取的節點，並捲到看得見的地方。
    #reveal() {
        const above = this.store.toc.trail(this.#node).slice(0, -1).filter((n) => !this.#open.has(n.id));
        above.forEach((n) => this.#open.add(n.id));
        if (above.length) this.#remember();
        this.draw();
        this.tree.querySelector('.on')?.scrollIntoView({ block: 'nearest' });
    }

    #select(id) {
        this.#node = id;
        this.#picked.clear();
        this.#reveal();
    }

    #choose(id) {
        this.#select(id);
        if (innerWidth <= 800) this.detail.scrollIntoView();
    }

    // ↑↓ 移動，→ 展開或進入下一層，← 收合或回到上一層。
    #keys(e) {
        const rows = [...this.tree.querySelectorAll('.node')];
        if (e.target === this.find) {
            if (e.key !== 'ArrowDown' || e.isComposing) return;
            rows[0]?.focus();
        } else {
            const id = e.target.dataset.node || e.target.dataset.twist;
            if (!id) return;
            const at = rows.findIndex((r) => r.dataset.node === id);
            const { toc } = this.store;
            const twist = rows[at].previousElementSibling;
            const open = twist.getAttribute('aria-expanded');
            if (e.key === 'ArrowDown') rows[at + 1]?.focus();
            else if (e.key === 'ArrowUp') (rows[at - 1] || this.find).focus();
            else if (e.key === 'ArrowRight') {
                if (open === 'false') this.#toggle(id);
                else if (open) rows[at + 1]?.focus();
            } else if (e.key === 'ArrowLeft') {
                if (open === 'true' && !twist.disabled) this.#toggle(id);
                else rows.find((r) => r.dataset.node === toc.byId.get(id).parent)?.focus();
            } else return;
        }
        e.preventDefault();
    }

    // ---- 節點 ----

    async #add(parent, before = null) {
        const { store } = this;
        const where = parent ? `「${store.toc.byId.get(parent).title}」底下` : '最上層';
        const name = await ask(`在${where}新增節點`, '節點名稱');
        if (!name) return;
        const back = this.#node;
        this.#select(manage.addNode(store, parent, name, before));
        this.#did(`已新增「${store.toc.path(this.#node)}」，儲存後生效。`, back);
    }

    async #rename(id, title) {
        const name = await ask('改名', '節點名稱', title);
        if (!name || name === title) return;
        manage.renameNode(this.store, id, name);
        this.#did(`已改名為「${name}」，儲存後生效。`);
    }

    #step(id, step) {
        const stop = manage.moveNode(this.store, id, step);
        if (stop) this.#say(stop);
        else this.#did('已調整順序，儲存後生效。');
    }

    async #reparent(id, title, parent) {
        const { store, fold } = this;
        const to = await pickNode({ store, fold, without: id, top: parent !== null, title: `把「${title}」移到哪個節點底下`, selected: (n) => n === parent });
        if (!to || to === parent) return;
        const stop = manage.reparentNode(store, id, to === TOP ? null : to);
        if (stop) { this.#say(stop); return; }
        this.#reveal();
        this.#did(`已移到「${store.toc.path(id)}」，儲存後生效。`);
    }

    // 刪除有內容的節點與合併是同一件事：先選好去處，搬走之後才刪。
    async #absorb(id, { title, act, note }) {
        const { store, fold } = this;
        if (!store.ready) { this.#say(manage.WAIT); return; }
        if (manage.isLastRoot(store, id)) { this.#say(manage.LAST_ROOT); return; }
        const name = store.toc.byId.get(id).title;
        const to = await pickNode({ store, fold, without: id, title, act, head: () => h('p', {}, note) });
        if (!to) return;
        const stop = await manage.mergeNodes(store, id, to);
        if (stop) { this.#say(stop); return; }
        this.#select(to);
        this.#did(`「${name}」的內容已移到「${store.toc.path(to)}」，並刪除「${name}」，儲存後生效。`, id);
    }

    async #remove(id, title, holds) {
        const { store } = this;
        if (holds) {
            await this.#absorb(id, { title: `刪除「${title}」`, act: '移過去並刪除', note: `「${title}」${holds}。選擇要把內容移到哪裡，移過去之後才會刪除。` });
            return;
        }
        if (!store.ready) { this.#say(manage.WAIT); return; }
        if (manage.isLastRoot(store, id)) { this.#say(manage.LAST_ROOT); return; }
        if (!await confirm('刪除節點', `「${title}」是空的，刪除後可以復原。`, '刪除', 'danger')) return;
        const { parent } = store.toc.byId.get(id);
        const stop = manage.removeNode(store, id);
        if (stop) { this.#say(stop); return; }
        this.#select(parent);
        this.#did(`已刪除「${title}」，儲存後生效。`, id);
    }

    #detail() {
        const { store, detail } = this;
        const { toc } = store;
        const id = this.#node;
        const { title, parent } = toc.byId.get(id);
        const rows = store.inNode(id);
        const spot = new Map(rows.map((r, i) => [r.id, i]));
        const kids = toc.children(id).length;
        const below = [...store.rows.values()].reduce((n, r) => n + (toc.inside(r.toc, id) ? 1 : 0), 0);
        const holds = rows.length || kids
            ? [rows.length && `直接放了 ${rows.length} 段`, kids && `有 ${kids} 個子節點（連同底下共 ${below} 段）`].filter(Boolean).join('，') : '';
        const layer = toc.children(toc.byId.has(parent) ? parent : null);
        const next = layer[layer.findIndex((n) => n.id === id) + 1]?.id ?? null;
        for (const sid of this.#picked) if (!spot.has(sid)) this.#picked.delete(sid);

        const holder = h('div', { class: 'segments', hidden: !rows.length });
        const top = this.#shown === id ? detail.querySelector('.segments')?.scrollTop || 0 : 0;
        this.#shown = id;
        const act = (fn) => () => {
            const ids = rows.map((r) => r.id).filter((sid) => this.#picked.has(sid));
            if (ids.length) fn(ids);
            else this.#say('請先勾選段落。');
        };
        detail.replaceChildren(
            button('↑ 回到目錄樹', () => $('view-toc').scrollIntoView(), { class: 'btn small to-tree' }),
            h('h2', { id: 'node-path' }, toc.path(id), ' ', store.drafts.get('toc:' + id) ? h('span', { class: 'badge warn' }, '未儲存') : null),
            h('p', { class: 'note', id: 'node-holds' }, holds ? `這個節點${holds}。` : '這個節點是空的。'),
            h('div', { class: 'tools' },
                button('改名…', () => this.#rename(id, title), { id: 'node-rename' }),
                button('新增子節點…', () => this.#add(id), { id: 'node-add' }),
                button('移到其他節點底下…', () => this.#reparent(id, title, parent), { id: 'node-reparent' }),
                button('刪除…', () => this.#remove(id, title, holds), { class: 'btn danger', id: 'node-delete' }),
                button(this.#more ? '收起' : '更多', () => { this.#more = !this.#more; this.draw(); }, { id: 'node-more', 'aria-expanded': String(this.#more) })),
            this.#more ? h('div', { class: 'tools' },
                button('上移', () => this.#step(id, -1), { id: 'node-up', disabled: layer[0]?.id === id }),
                button('下移', () => this.#step(id, 1), { id: 'node-down', disabled: next === null }),
                button('在前面新增…', () => this.#add(parent, id), { id: 'node-before' }),
                button('在後面新增…', () => this.#add(parent, next), { id: 'node-after' }),
                button('合併到…', () => this.#absorb(id, {
                    title: `把「${title}」合併到`, act: '合併', note: `「${title}」${holds || '是空的'}。內容會移到選取的節點，然後刪除「${title}」。`,
                }), { id: 'node-merge' })) : '',
            rows.length || !kids ? '' : h('div', { class: 'kids', id: 'node-kids' }, h('p', { class: 'note' }, '段落都放在子節點裡：'),
                toc.children(id).map((n) => button(n.title, () => this.#select(n.id), { class: 'btn small' }))),
            h('div', { class: 'tools', id: 'node-segments', hidden: !rows.length && !!kids },
                h('span', { id: 'node-count' }, `直接在此節點：${rows.length} 段`), h('strong', { id: 'picked' }),
                button('全選', () => {
                    if (this.#picked.size === rows.length) this.#picked.clear();
                    else rows.forEach((r) => this.#picked.add(r.id));
                    this.#list.paint();
                    this.#countPicked();
                }, { class: 'btn small', id: 'segments-all' }),
                button('移到其他節點…', act((ids) => this.place(ids)), { class: 'btn small', id: 'segments-move' }),
                button('往前一格', act((ids) => this.#shift(rows, ids, -1)), { class: 'btn small', id: 'segments-up' }),
                button('往後一格', act((ids) => this.#shift(rows, ids, 1)), { class: 'btn small', id: 'segments-down' }),
                button('移到最前', act((ids) => this.#order(rows, ids, 0)), { class: 'btn small', id: 'segments-first' }),
                button('移到最後', act((ids) => this.#order(rows, ids, null)), { class: 'btn small', id: 'segments-last' })),
            holder,
        );
        this.#list = new LongList(holder, 52, (sid) => {
            const r = store.rows.get(sid);
            return h('div', {
                class: 'row pickable', data: { row: sid }, draggable: true,
                ondragstart: (e) => this.#dragStart(e, { ids: this.#picked.has(sid) ? rows.map((x) => x.id).filter((x) => this.#picked.has(x)) : [sid] }),
            },
                h('label', { class: 'tick' }, h('input', {
                    type: 'checkbox', checked: this.#picked.has(sid), 'aria-label': `選取 ${r.name}`, data: { id: sid },
                    onchange: (e) => {
                        if (e.target.checked) this.#picked.add(sid);
                        else this.#picked.delete(sid);
                        this.#countPicked();
                    },
                })),
                h('button', { type: 'button', class: 'row-body', onclick: () => this.open(sid) },
                    h('span', { class: 'row-text' }, `${spot.get(sid) + 1}. ${r.name}：${r.text}`),
                    h('small', { class: 'row-text' }, `${r.edited ? '● 未儲存　' : ''}${r.date} ${SOURCES[r.source]} 第 ${r.seq} 題`)),
                button('改位置', () => this.#replace(rows, sid), { class: 'btn small', data: { move: sid }, 'aria-label': `改變位置：${r.name}` }));
        });
        this.#list.set(rows.map((r) => r.id));
        holder.scrollTop = top;
        this.#list.paint();
        this.#countPicked();
    }

    // ---- 段落 ----

    #countPicked() {
        const n = this.#picked.size;
        $('picked').textContent = n ? `已選 ${n} 段` : '';
        for (const name of ['move', 'up', 'down', 'first', 'last']) $('segments-' + name).disabled = !n;
        $('segments-all').textContent = n && n === this.#list.ids.length ? '取消全選' : '全選';
    }

    // 單一段落：同一個對話框可以換節點，也可以調整節點內的順序。
    async #replace(rows, sid) {
        const at = rows.findIndex((r) => r.id === sid);
        const near = (rows[at + 1] || rows[at - 1])?.id;
        const order = [['往前一格', at > 0, () => this.#shift(rows, [sid], -1)], ['往後一格', at < rows.length - 1, () => this.#shift(rows, [sid], 1)],
            ['移到最前', at > 0, () => this.#order(rows, [sid], 0)], ['移到最後', at < rows.length - 1, () => this.#order(rows, [sid], null)]];
        const head = (close) => [
            h('p', { class: 'note' }, `目前位置：${this.store.toc.path(this.#node)}，第 ${at + 1} 段（共 ${rows.length} 段）`),
            rows.length > 1 ? h('div', { class: 'tools' }, order.map(([label, can, run]) => button(label, () => { close(null); run(); }, { class: 'btn small', disabled: !can }))) : null,
        ];
        if (await this.place([sid], head)) document.querySelector(`[data-move="${near}"]`)?.focus({ preventScroll: true });
    }

    async place(ids, head) {
        const { store, fold } = this;
        const here = ids.every((id) => store.rows.get(id).toc === this.#node) ? this.#node : null;
        const to = await pickNode({
            store, fold, head, none: true, selected: (n) => n === here,
            title: ids.length > 1 ? `把 ${ids.length} 段移到` : `把「${store.rows.get(ids[0]).name}」這段移到`,
        });
        if (!to || to === here) return false;
        await this.#putIn(ids, to);
        return true;
    }

    async #putIn(ids, to) {
        const n = await manage.placeMany(this.store, ids, to === NONE ? null : to);
        this.#picked.clear();
        this.#did(placedText(this.store, to, n));
    }

    // index 是放在其餘段落的第幾個之前，null 代表最後。
    async #order(rows, ids, index) {
        const rest = rows.filter((r) => !ids.includes(r.id));
        await manage.orderMany(this.store, this.#node, ids, index === null ? null : rest[index]?.id ?? null);
        this.#did('已調整段落順序，儲存後生效。');
    }

    #shift(rows, ids, step) {
        return this.#order(rows, ids, Math.max(0, rows.findIndex((r) => ids.includes(r.id)) + step));
    }
}
