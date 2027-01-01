// 校對畫面：佇列、文字、音頻、欄位。
import { imageUrl } from './config.js';
import { diff } from './diff.js';
import {
    FLAGS, QUEUES, SORTS, SOURCES, STATUS, UNFINISHED, acceptTail, approve, approveBlock, buildQueue, formatTime, keepTail,
    overlaps, parseTime, place, progress, restoreTail, round, setBook, setEdge, startFromVerbatim, toggleTag,
} from './model.js';
import { NONE, pickNode, placedText } from './toc_pick.js';
import { applyOverrides, makeOverride } from './trad.js';
import { $, LongList, ask, button, confirm, h, options, pick, toast } from './ui.js';

const RATES = [0.8, 1, 1.25, 1.5, 1.75, 2, 2.5];
const BOXES = [['verbatim-q', 'verbatim', 'q'], ['verbatim-a', 'verbatim', 'a'], ['book-q', 'book', 'q'], ['book-a', 'book', 'a']];

export class Review {
    #ids = [];
    #at = -1;
    #from = -1;             // 目前這段已離開佇列時，從這裡往下找
    #trail = [];            // 看過的段落，供「上一段」返回
    #spot = -1;
    #opening = 0;
    #asked = '';            // 已提示過、再按一次就通過的段落與原因
    #timer = 0;
    #counting = 0;
    #boxPath = '';
    #toc = null;            // 上次畫佇列時的目錄

    id = null;
    wanted = '';            // 開頁時要回到的段落
    showNode = () => {};    // 在目錄頁打開一個節點，由 main.js 指定
    trad = null;
    fold = (s) => s;

    constructor({ store, player, prefs }) {
        Object.assign(this, { store, player, prefs });
        this.list = new LongList($('list'), 52, (id, i) => this.#row(id, i));
        this.#wire();
    }

    // ---- 佇列 ----

    #wire() {
        const { prefs } = this;
        options($('queue'), Object.entries(QUEUES).map(([k, v]) => [k, v.label]), prefs.get('queue', 'todo'));
        options($('sort'), Object.entries(SORTS).map(([k, v]) => [k, v.label]), prefs.get('sort', 'date'));
        options($('rate'), RATES.map((r) => [String(r), `${r}×`]), String(prefs.get('rate', 1)));
        this.player.setRate(Number($('rate').value));
        for (const name of ['queue', 'sort', 'part']) {
            $(name).addEventListener('change', () => {
                prefs.set(name, $(name).value);
                this.rebuild({ first: true });
            });
        }
        let typing = 0;
        $('find').addEventListener('input', () => {
            clearTimeout(typing);
            typing = setTimeout(() => this.rebuild(), 200);
        });
        $('rate').addEventListener('change', () => this.setRate(Number($('rate').value)));
        $('edges-box').open = prefs.get('edges', false);
        $('edges-box').addEventListener('toggle', () => prefs.set('edges', $('edges-box').open));
        $('queue-toggle').addEventListener('click', () => this.#panel(!$('queue-panel').classList.contains('open')));

        $('play').addEventListener('click', () => this.player.toggle());
        $('action-play').addEventListener('click', () => this.player.toggle());
        $('restart').addEventListener('click', () => this.player.restart());
        $('last').addEventListener('click', () => this.player.last());
        $('seek').addEventListener('input', () => this.player.seek(Number($('seek').value)));
        $('approve').addEventListener('click', () => this.approve());
        $('skip').addEventListener('click', () => this.move(1));
        $('previous').addEventListener('click', () => this.move(-1));
        $('from-verbatim').addEventListener('click', () => this.fromVerbatim());
        $('verbatim-edit').addEventListener('click', () => this.#editVerbatim($('verbatim-q').hidden));
        $('compare').value = prefs.get('compare', 'verbatim');
        $('compare').addEventListener('change', () => {
            prefs.set('compare', $('compare').value);
            this.#drawCompare();
        });
        $('trad-fix').addEventListener('click', () => this.#fixTrad());
        // 點按鈕會清掉選取範圍，先擋下來。
        $('trad-fix').addEventListener('mousedown', (e) => e.preventDefault());
        for (const tab of $('pane-tabs').children) tab.addEventListener('click', () => this.pane(tab.dataset.pane));
        for (const [name, area, field] of BOXES) {
            $(name).addEventListener('input', () => this.#type($(name), area, field));
            $(name).addEventListener('blur', () => this.store.breakUndoGroup());
        }
        window.addEventListener('resize', () => BOXES.forEach(([name]) => fit($(name))));
    }

    #panel(open) {
        $('queue-panel').classList.toggle('open', open);
        $('queue-toggle').setAttribute('aria-expanded', String(open));
        if (open) this.list.show(Math.max(0, this.#at));
    }

    pane(name) {
        $('panes').dataset.pane = name;
        for (const tab of $('pane-tabs').children) tab.setAttribute('aria-current', String(tab.dataset.pane === name));
        BOXES.forEach(([box]) => fit($(box)));
    }

    drawParts() {
        const { roots } = this.store.toc;
        this.#toc = this.store.toc;
        const value = $('part').options.length ? $('part').value : this.prefs.get('part', '');
        options($('part'), [['', '全部'], ...roots.map((n) => [n.id, n.title]), ['none', '未歸類']], value);
    }

    // 列出有這個標籤的段落。佇列只是暫時換掉，不記進偏好設定。
    showTag(name) {
        $('queue').value = 'all';
        $('part').value = '';
        $('find').value = '#' + name;
        this.rebuild({ first: true });
    }

    // 重新產生佇列。目前這一段即使已不符合條件也留在畫面上。
    rebuild({ first = false } = {}) {
        const { store } = this;
        const rest = this.#ids.slice(Math.max(0, this.#at, this.#from + 1));
        this.#ids = buildQueue(store.rows.values(), {
            queue: $('queue').value, sort: $('sort').value, part: $('part').value, find: $('find').value,
        }, store.toc, this.fold, (id) => store.tagById.get(id)?.name || '');
        this.#at = this.#ids.indexOf(this.id);
        const places = new Map(this.#ids.map((id, i) => [id, i]));
        this.#from = this.#at >= 0 || first ? this.#at : (places.get(rest.find((id) => places.has(id))) ?? this.#ids.length) - 1;
        this.list.set(this.#ids);
        this.#counts();
        const { wanted } = this;
        if (wanted && store.rows.has(wanted)) this.open(wanted);
        else if (wanted && !store.ready) { /* 上次的段落還沒索引到，先不要開別段 */ }
        else if ((first || !this.id) && this.#ids.length) this.open(this.#at >= 0 ? this.id : this.#ids[0]);
        if (!this.id) $('empty').textContent = store.ready ? '這個佇列沒有段落。' : '正在建立索引…';
    }

    #counts() {
        const { ready, rows } = this.store;
        const test = QUEUES[$('queue').value].test;
        const all = this.#ids.length;
        const left = this.#ids.reduce((n, id) => n + (test(rows.get(id)) ? 1 : 0), 0);
        $('count').textContent = (this.#at >= 0 ? `第 ${(this.#at + 1).toLocaleString()} 段，` : '') + `共 ${all.toLocaleString()} 段`
            + (left < all ? `，剩 ${left.toLocaleString()} 段` : '') + (ready ? '' : '（索引建立中，數字還會變）');
        for (const option of $('queue').options) {
            let n = 0;
            for (const row of rows.values()) if (QUEUES[option.value].test(row)) n++;
            const text = `${QUEUES[option.value].label}（${n.toLocaleString()}）`;
            if (option.text !== text) option.text = text;
        }
        this.#drawNone(!all && ready);
        $('progress').replaceChildren(...progress(this.store.rows.values(), this.store.toc).map((p) => h('div', { class: 'bar', data: { part: p.id || 'all' } },
            h('span', {}, p.title), h('progress', { max: p.total || 1, value: p.done }), h('span', { class: 'num' }, `${p.done}/${p.total}`))));
    }

    // 清單是空的時候說明原因，並給下一步。
    #drawNone(empty) {
        const box = $('none');
        const key = empty && [$('queue').value, $('part').value, $('find').value].join('|');
        box.hidden = !empty;
        if (!empty || box.dataset.key === key) return;
        box.dataset.key = key;
        const go = (change) => () => {
            for (const [id, value] of Object.entries(change)) {
                $(id).value = value;
                if (id !== 'find') this.prefs.set(id, value);
            }
            this.rebuild();
        };
        const find = $('find').value.trim();
        const narrowed = find || $('part').value;
        box.replaceChildren(h('p', {}, narrowed ? '這個佇列裡沒有符合條件的段落。' : '這個佇列已經清空。'), ...[
            find && $('queue').value !== 'all' && button('改在全部段落尋找', go({ queue: 'all', part: '' }), { class: 'btn small', id: 'find-all' }),
            narrowed && button('清除條件', go({ part: '', find: '' }), { class: 'btn small', id: 'find-clear' }),
            !narrowed && $('queue').value !== 'todo' && button('回到待校對', go({ queue: 'todo' }), { class: 'btn small' }),
        ].filter(Boolean));
    }

    #row(id, i) {
        const r = this.store.rows.get(id);
        const [mark, means] = r.edited ? ['●', '未儲存'] : r.status === 'reviewed' ? ['✓', '已校對'] : r.failed ? ['!', '檢查未通過'] : r.status === 'ai' ? ['○', '待校對'] : ['', ''];
        return h('button', { type: 'button', class: 'row' + (i === this.#at ? ' on' : ''), data: { id }, onclick: () => { this.#panel(false); this.open(id); } },
            h('span', { class: 'mark', title: means }, mark), h('span', { class: 'row-text' }, `${r.name}：${r.text}`),
            h('small', {}, `${r.date} ${SOURCES[r.source]} 第 ${r.seq} 題${means && r.status !== 'ai' || r.failed || r.edited ? `・${means}` : ''}`));
    }

    // 下一筆仍符合條件的段落；已處理過的自動略過。
    #neighbour(step) {
        const test = QUEUES[$('queue').value].test;
        const start = this.#at < 0 ? this.#from : this.#at;
        for (let i = start + step; i >= 0 && i < this.#ids.length; i += step) {
            const row = this.store.rows.get(this.#ids[i]);
            if (row && (step < 0 || test(row))) return this.#ids[i];
        }
        return null;
    }

    async move(step, { play = false } = {}) {
        const seen = this.#trail[this.#spot + step];
        const next = seen || this.#neighbour(step);
        if (!next) {
            toast(step > 0 ? '這個佇列已經到底了。' : '已經是第一段。');
            this.#counts();
            this.list.paint();
            return;
        }
        await this.open(next, { spot: seen ? this.#spot + step : -1, play: play || (step > 0 && this.prefs.get('autoplay', true) && this.player.played) });
    }

    // ---- 開啟 ----

    async open(id, { play = false, spot = -1 } = {}) {
        const turn = ++this.#opening;
        this.store.breakUndoGroup();
        let view;
        try {
            view = await this.store.open(id);
        } catch (error) {
            if (turn === this.#opening) toast(error.message, 'bad');
            return false;
        }
        if (turn !== this.#opening) return false;
        if (!view) {
            toast('找不到這一段。', 'bad');
            return false;
        }
        this.store.pin(id);
        this.id = id;
        this.wanted = '';
        this.#asked = '';
        this.#at = this.#from = this.#ids.indexOf(id);
        if (spot < 0 && this.#trail[this.#spot] !== id) spot = this.#trail.push(id) - 1;
        if (spot >= 0) this.#spot = spot;
        $('empty').hidden = true;
        $('segment').hidden = false;
        this.#editVerbatim(false);
        this.player.load(view.seg.audio.parts);
        this.render();
        if (document.activeElement?.closest('#segment, #queue-panel')) $('segment').focus({ preventScroll: true });
        $('segment').scrollTop = 0;
        window.scrollTo(0, 0);
        this.list.show(this.#at);
        this.#counts();
        this.prefs.set('last', id);
        history.replaceState(null, '', '#' + id);
        if (play && view.seg.audio.parts.length) this.player.restart();
        this.#prepareNext(turn);
        return true;
    }

    async #prepareNext(turn) {
        const next = this.#neighbour(1);
        if (!next) return;
        const view = await this.store.open(next).catch(() => null);
        if (turn === this.#opening) this.player.prepare(view?.seg.audio.parts[0]);
    }

    // 遠端更新後，把目前這段換成新內容；草稿仍在，不受影響。
    async reload() {
        if (!this.id) return;
        const id = this.id;
        await this.store.open(id).catch(() => null);
        if (id === this.id) this.render();
    }

    view() { return this.id ? this.store.view(this.id) : null; }

    // ---- 修改 ----

    edit(fn, group = '') {
        if (!this.view()) return '這一段還沒載入。';
        const stop = this.store.edit(this.id, fn, group);
        if (stop) toast(stop, 'bad');
        return stop;
    }

    #type(box, area, field) {
        fit(box);
        this.edit((seg, base) => {
            if (area === 'book') setBook(seg, base, field, box.value);
            else seg.verbatim[field] = box.value;
        }, `${area}.${field}`);
    }

    fromVerbatim() {
        const { seg } = this.view();
        const go = () => {
            this.edit((s, base) => startFromVerbatim(s, base));
            this.pane('book');
            $('book-a').focus();
        };
        if (!seg.book.q && !seg.book.a) return go();
        return confirm('以口語稿為底', '目前的書稿會被口語稿取代，可以按「復原」還原。', '取代').then((yes) => yes && go());
    }

    #editVerbatim(on) {
        for (const f of ['q', 'a']) {
            $('verbatim-' + f).hidden = !on;
            $(`verbatim-${f}-text`).hidden = on;
            fit($('verbatim-' + f));
        }
        $('verbatim-edit').textContent = on ? '完成修正' : '修正錯字';
    }

    async approve() {
        const view = this.view();
        if (!view) return;
        const { stop, ask: empty } = approveBlock(view.seg);
        if (stop) {
            toast(stop, 'bad');
            return;
        }
        const before = new Set(overlaps(view.base, view.now).map((o) => `${o.part} ${o.id} ${o.label}`));
        const fresh = overlaps(view.seg, view.now).find((o) => !before.has(`${o.part} ${o.id} ${o.label}`));
        const why = empty || (fresh && `起訖與${fresh.label}重疊 ${fresh.seconds} 秒。再按一次「通過」確定。`);
        if (why && this.#asked !== this.id + why) {
            this.#asked = this.id + why;
            toast(why, 'bad');
            return;
        }
        const { played, heardEnd } = this.player;
        const { name } = view.seg.asker;
        this.edit((seg) => approve(seg, { played, heardEnd }));
        $('done').replaceChildren(h('span', {}, `✓ 已通過：${name || '（無暱稱）'}`), button('復原', () => $('undo').click(), { class: 'link', id: 'done-undo' }));
        const tail = this.view().seg.audio.tail;
        if (this.store.rows.get(this.id).tail && tail) toast('已通過。結尾還沒聽過，仍留在「結尾待確認」。');
        await this.move(1);
    }

    nudge(edge, change) {
        const { seg } = this.view();
        const part = this.#part(seg, edge);
        const p = seg.audio.parts[part];
        if (p) this.#setEdge(part, edge, p[edge] + change, `edge.${part}.${edge}`);
    }
    setHere(edge) {
        const { seg } = this.view();
        const { part, time } = this.player.position;
        if (seg.audio.parts[part]) this.#setEdge(part, edge, time);
    }
    #part(seg, edge) {
        if (seg.audio.parts.length < 2) return 0;
        return this.player.played ? this.player.position.part : edge === 'start' ? 0 : seg.audio.parts.length - 1;
    }
    #setEdge(part, edge, seconds, group) {
        const { session } = this.view();
        return this.edit((seg) => {
            const file = seg.audio.parts[part]?.file;
            return setEdge(seg, part, edge, seconds, session.audio_files.find((f) => f.file === file)?.duration);
        }, group);
    }

    tail(action) {
        if (!this.edit((seg) => action(seg))) this.#drawFields();
    }
    acceptTail() { this.tail(acceptTail); }

    toggleBook() { this.edit((seg) => { seg.publish.in_book = !seg.publish.in_book; }); }
    toggleAnonymous() { this.edit((seg) => { seg.asker.anonymous = !seg.asker.anonymous; }); }

    async pickToc() {
        const { store, fold, id } = this;
        const { seg } = this.view();
        const to = await pickNode({
            store, fold, none: true, title: '這段要放在目錄的哪裡', selected: (n) => n === seg.toc.new,
            head: () => h('p', { class: 'note' }, `目前位置：${store.toc.path(seg.toc.new) || '還沒有位置'}`),
        });
        if (!to || to === (seg.toc.new ?? NONE) || id !== this.id) return;
        if (!this.edit((s) => place(s, to === NONE ? null : to, store.nextOrder(to)))) toast(placedText(store, to), 'good');
    }

    async pickTags() {
        await pick({
            title: '標籤', fold: this.fold, multi: true,
            selected: (id) => this.view().seg.tags.includes(id),
            toggle: (id) => this.edit((seg) => toggleTag(seg, id)),
            items: this.store.tags.map((t) => ({ id: t.id, label: t.name, hint: t.group, search: t.synonyms.join(' ') })),
            create: (name) => {
                const tag = this.store.addTag(name);
                return { id: tag.id, label: tag.name, hint: tag.group };
            },
        });
    }

    setRate(rate) {
        const at = RATES.reduce((best, r, i) => (Math.abs(r - rate) < Math.abs(RATES[best] - rate) ? i : best), 0);
        $('rate').value = String(RATES[at]);
        this.prefs.set('rate', RATES[at]);
        this.player.setRate(RATES[at]);
    }
    faster(step) {
        const at = RATES.indexOf(this.player.rate);
        this.setRate(RATES[Math.max(0, Math.min(RATES.length - 1, at + step))]);
        toast(`速度 ${this.player.rate}×`);
    }

    // ---- 畫面 ----

    render() {
        const view = this.view();
        if (!view) return;
        const { seg, session, edited } = view;
        this.player.update(seg.audio.parts);

        $('seg-head').replaceChildren(
            h('strong', { id: 'asker' }, seg.asker.name || '（無暱稱）'),
            h('span', {}, `${session.date} ${SOURCES[session.source]} 第 ${seg.seq} 題`),
            h('span', {}, seg.asked_on ? `提問 ${seg.asked_on}` : ''),
            edited ? h('span', { class: 'badge warn' }, '未儲存') : null,
            edited ? button('放棄這段的修改', () => this.#revert(), { class: 'link' }) : null,
        );
        const issues = (seg.book.checks?.issues || []).filter((i) => i !== UNFINISHED);
        const unfinished = seg.book.checks?.issues.includes(UNFINISHED);
        $('book-status').textContent = unfinished ? '改稿中，尚未通過' : STATUS[seg.book.status];
        $('book-status').className = 'badge ' + seg.book.status;
        $('from-verbatim').textContent = seg.book.q || seg.book.a ? '改以口語稿為底' : '以口語稿為底';

        for (const [name, area, field] of BOXES) {
            const value = seg[area][field];
            if ($(name).value !== value) $(name).value = value;
            fit($(name));
        }
        $('verbatim-q-text').textContent = seg.verbatim.q || '（沒有提問文字）';
        $('verbatim-a-text').textContent = seg.verbatim.a || '（沒有回答文字）';
        const pictures = seg.images.map((i) => `${i.file} ${i.place}`).join();
        if (this.#boxPath !== this.id + pictures) {
            this.#boxPath = this.id + pictures;
            const where = { q: '提問內', a: '回答內', after: '段落後' };
            $('images').replaceChildren(...seg.images.map((i) => h('figure', {},
                h('img', { loading: 'lazy', alt: i.alt, width: i.width, height: i.height, src: imageUrl(i.file) }), h('figcaption', {}, `插圖（${where[i.place]}）`))));
        }

        this.#drawAlerts(view, issues);
        this.#drawEdges(view);
        this.#drawFields();
        clearTimeout(this.#timer);
        this.#timer = setTimeout(() => this.#drawCompare(), document.activeElement?.tagName === 'TEXTAREA' ? 150 : 0);
        this.drawPlayer();
    }

    async #revert() {
        if (!await confirm('放棄修改', '這一段會回到上次儲存的內容。可以按「復原」還原。', '放棄', 'danger')) return;
        this.store.revert(this.id);
    }

    #drawAlerts({ seg, now }, issues) {
        const rows = [];
        if (issues.length) rows.push(h('div', { class: 'alert' }, '自動檢查：' + issues.join('；')));
        for (const o of overlaps(seg, now)) {
            const p = seg.audio.parts[o.part];
            const edge = o.before ? 'end' : 'start';
            const value = o.before ? p.start : p.end;
            rows.push(h('div', { class: 'alert', data: { overlap: o.id || o.label } }, h('span', {}, `與${o.label}重疊 ${o.seconds} 秒。`),
                o.id ? button(`把${o.label}的${o.before ? '終點' : '起點'}改為 ${formatTime(value)}`, () => {
                    const stop = this.store.edit(o.id, (s) => setEdge(s, o.otherPart, edge, value));
                    if (stop) toast(`${o.label}：${stop}`, 'bad');
                }, { class: 'btn small' }) : null,
                o.id ? button('前往', () => this.open(o.id), { class: 'btn small' }) : null));
        }
        $('seg-alerts').replaceChildren(...rows);
    }

    // 重畫會讓輸入中的時間欄失去焦點，所以只在區間數量改變時重建。
    #drawEdges({ seg }) {
        const { parts, none } = seg.audio;
        const box = $('edges');
        $('edges-now').textContent = none ? '這段沒有錄音' : parts.map((p) => `${formatTime(p.start)} – ${formatTime(p.end)}`).join('、');
        const key = this.id + parts.map((p) => p.file).join('|');
        if (box.dataset.key !== key) {
            box.dataset.key = key;
            box.replaceChildren(...(none ? [h('p', { class: 'note' }, '這段沒有錄音。')] : parts.map((p, i) => h('fieldset', { class: 'part', data: { part: i } },
                parts.length > 1 ? h('legend', {}, `區間 ${i + 1}：${p.file}`) : null,
                this.#edgeRow(i, 'start', '起點'), this.#edgeRow(i, 'end', '終點')))));
        }
        for (const input of box.querySelectorAll('input')) {
            const value = formatTime(parts[input.dataset.part][input.dataset.edge]);
            if (document.activeElement !== input || !input.dataset.typing) input.value = value;
        }
    }

    #edgeRow(part, edge, label) {
        const step = (n) => button((n > 0 ? '+' : '−') + Math.abs(n), () => {
            const p = this.view().seg.audio.parts[part];
            this.#setEdge(part, edge, p[edge] + n, `edge.${part}.${edge}`);
        }, { class: 'btn small', 'aria-label': `${label}${n > 0 ? '延後' : '提前'} ${Math.abs(n)} 秒`, data: { step: n } });
        const input = h('input', { type: 'text', class: 'clock', inputMode: 'decimal', 'aria-label': label, data: { part, edge }, autocomplete: 'off' });
        input.addEventListener('input', () => { input.dataset.typing = '1'; });
        input.addEventListener('change', () => {
            delete input.dataset.typing;
            this.#setEdge(part, edge, parseTime(input.value));
            this.#drawEdges(this.view());
        });
        const beyond = edge === 'start'
            ? button('聽起點前 2 秒', () => this.hearAround('start', part), { class: 'btn small' })
            : button('聽結尾後 3 秒', () => this.hearAround('end', part), { class: 'btn small' });
        return h('div', { class: 'edge', data: { edge } }, h('span', {}, label), step(-0.5), step(-0.1), input, step(0.1), step(0.5),
            button('設為目前位置', () => {
                const at = this.player.position;
                if (at.part !== part) toast('目前播放的是另一個區間。', 'bad');
                else this.#setEdge(part, edge, at.time);
            }, { class: 'btn small' }), beyond);
    }

    hearAround(edge, part = this.#part(this.view().seg, edge)) {
        const p = this.view().seg.audio.parts[part];
        if (!p) return;
        if (edge === 'start') this.player.extra(part, p.start - 2, Math.min(p.start + 1, p.end));
        else this.player.extra(part, Math.max(p.start, p.end - 1), p.end + 3);
    }

    #drawFields() {
        const { seg, base } = this.view();
        const { store } = this;
        const check = (label, checked, onchange, id) => h('label', { class: 'check' }, h('input', { type: 'checkbox', checked, onchange, id }), label);
        const { tail } = seg.audio;
        const notices = [];
        const rows = [];

        if (tail) {
            const last = seg.audio.parts.at(-1);
            const gain = last && tail.suggested_end !== null ? round(last.end - tail.suggested_end) : 0;
            notices.push(h('div', { class: 'field', id: 'tail' }, h('span', { class: 'name' }, '結尾'),
                h('span', {}, tail.checked_at ? `已確認（${tail.checked_at}）` : `${tail.tier} 級，尚未確認`),
                gain > 0 ? h('strong', {}, `建議提前 ${gain} 秒`) : null,
                gain > 0 ? button('試聽建議結尾', () => this.player.extra(seg.audio.parts.length - 1, tail.suggested_end - 3, tail.suggested_end), { class: 'btn small' }) : null,
                gain > 0 ? button('接受建議', () => this.acceptTail(), { class: 'btn small', id: 'tail-accept', title: 'T' }) : null,
                tail.checked_at ? null : button('維持目前結尾', () => this.tail(keepTail), { class: 'btn small', id: 'tail-keep' }),
                last && last.end !== tail.original_end ? button(`還原為 ${formatTime(tail.original_end)}`, () => this.tail(restoreTail), { class: 'btn small', id: 'tail-restore' }) : null));
        }
        if (seg.publish.suggest_exclude) {
            notices.push(h('div', { class: 'field', id: 'suggest' }, h('span', { class: 'name' }, '建議不收'), h('span', {}, seg.publish.suggest_exclude),
                seg.publish.in_book ? button('同意，不收', () => this.toggleBook(), { class: 'btn small' }) : null,
                button('照收，清除建議', () => this.edit((s) => { s.publish = { in_book: true, suggest_exclude: null }; }), { class: 'btn small' })));
        }
        const place = [
            h('span', { class: 'name' }, '目錄'), h('strong', { id: 'toc-path' }, store.toc.path(seg.toc.new) || '還沒有位置'),
            button('變更目錄位置', () => this.pickToc(), { class: 'btn small', id: 'toc-change', title: '變更目錄位置（C）', data: { key: 'C' } }),
            store.toc.byId.has(seg.toc.new) ? button('看同節點的段落', () => this.showNode(seg.toc.new), { class: 'link', id: 'toc-show' }) : null,
            seg.toc.new !== base.toc.new ? h('span', { class: 'badge warn', id: 'toc-moved' }, `原本在：${store.toc.path(base.toc.new) || '沒有位置'}，儲存後生效`) : null,
        ].filter(Boolean);
        rows.push(
            h('div', { class: 'field', id: 'tags' }, h('span', { class: 'name' }, '標籤'),
                seg.tags.map((id) => h('span', { class: 'chip' }, store.tagById.get(id)?.name || `${id}（不在標籤表）`,
                    button('×', () => this.edit((s) => toggleTag(s, id)), { class: 'link', 'aria-label': `移除標籤 ${store.tagById.get(id)?.name || id}` }))),
                button('加標籤', () => this.pickTags(), { class: 'btn small', id: 'tag-add', title: '加標籤（G）', data: { key: 'G' } })),
            h('div', { class: 'field' }, h('span', { class: 'name' }, '其他'),
                check('收入書稿', seg.publish.in_book, () => this.toggleBook(), 'in-book'),
                check('匿名', seg.asker.anonymous, () => this.toggleAnonymous(), 'anonymous'),
                Object.entries(FLAGS).map(([flag, label]) => check(label, seg.flags.includes(flag), () => this.edit((s) => {
                    s.flags = Object.keys(FLAGS).filter((f) => (f === flag ? !s.flags.includes(f) : s.flags.includes(f)));
                }), 'flag-' + flag))),
        );
        const focus = document.activeElement?.closest('#place, #notices, #fields') && document.activeElement.id;
        $('place').replaceChildren(...place);
        $('notices').replaceChildren(...notices);
        $('fields').replaceChildren(...rows);
        if (focus) $(focus)?.focus({ preventScroll: true });
    }

    #drawCompare() {
        const view = this.view();
        if (!view) return;
        const { seg, base } = view;
        const mode = $('compare').value;
        $('trad-note').hidden = mode !== 'trad';
        $('overrides').replaceChildren();
        if (mode === 'trad') {
            this.#drawTrad(seg);
            return;
        }
        const written = seg.book.q || seg.book.a;
        for (const f of ['q', 'a']) {
            const box = $('compare-' + f);
            if (!written) {
                box.replaceChildren(h('span', { class: 'note' }, '還沒有書稿。'));
                continue;
            }
            const from = mode === 'saved' ? base.book[f] : seg.verbatim[f];
            box.replaceChildren(...diff(from, seg.book[f]).map(({ op, text }) => (op === '=' ? text : h(op === '+' ? 'ins' : 'del', {}, text))));
        }
    }

    // ---- 繁體 ----

    #tradArea(seg) { return seg.book.q || seg.book.a ? 'book' : 'verbatim'; }

    #drawTrad(seg) {
        if (!this.trad) {
            $('compare-q').textContent = '簡繁對照表載入中…';
            $('compare-a').textContent = '';
            return;
        }
        const area = this.#tradArea(seg);
        const lost = [];
        for (const f of ['q', 'a']) {
            const result = applyOverrides(this.trad.convert(seg[area][f]), `${area}.${f}`, seg.trad_overrides);
            $('compare-' + f).textContent = result.text;
            lost.push(...result.lost);
        }
        $('overrides').replaceChildren(...seg.trad_overrides.map((o, i) => h('div', { class: 'field' + (lost.includes(o) ? ' bad' : '') },
            h('span', {}, `${o.before.slice(-4)}【${o.auto} → ${o.fixed}】${o.after.slice(0, 4)}`),
            h('small', {}, (o.field.startsWith('book') ? '書稿' : '口語稿') + (lost.includes(o) ? '，找不到原位置，已失效' : '')),
            button('刪除', () => this.edit((s) => { s.trad_overrides.splice(i, 1); }), { class: 'btn small' }))));
    }

    async #fixTrad() {
        const selection = getSelection();
        const range = selection.rangeCount && !selection.isCollapsed ? selection.getRangeAt(0) : null;
        const box = range && ['compare-q', 'compare-a'].map($).find((b) => b.contains(range.startContainer) && b.contains(range.endContainer));
        if (!box) {
            toast('請先在繁體預覽中選取轉錯的字。', 'bad');
            return;
        }
        const lead = document.createRange();
        lead.selectNodeContents(box);
        lead.setEnd(range.startContainer, range.startOffset);
        const start = lead.toString().length;
        const text = box.textContent;
        const auto = range.toString();
        const { id } = this;
        const fixed = await ask('繁體例外', `「${auto}」應改為`, auto);
        if (!fixed || fixed === auto || id !== this.id) return;
        const override = makeOverride(text, `${this.#tradArea(this.view().seg)}.${box.id.slice(-1)}`, start, start + auto.length, fixed);
        if (!override) toast('前後文重複太多，無法定位。請多選幾個字再試。', 'bad');
        else this.edit((s) => { s.trad_overrides.push(override); });
    }

    // ---- 播放器 ----

    drawPlayer() {
        const { player } = this;
        const none = !player.parts.length;
        for (const id of ['play', 'restart', 'last', 'action-play', 'seek']) $(id).disabled = none;
        for (const id of ['play', 'action-play']) $(id).textContent = player.playing ? '暫停' : '播放';
        this.drawTime();
    }

    drawTime() {
        const { player } = this;
        $('seek').max = Math.max(player.total, 0.01);
        $('seek').value = player.elapsed;
        $('time').textContent = player.parts.length ? `${formatTime(player.elapsed)} / ${formatTime(player.total)}　檔內 ${formatTime(player.position.time)}` : '';
    }

    // 資料變動後由 main.js 呼叫。
    changed(ids) {
        $('done').replaceChildren();        // 「復原」只對剛才那次通過有效
        // 目錄變了，篇別選單與依目錄篩選、排序的佇列都要跟著更新。
        if (this.#toc !== this.store.toc) {
            this.drawParts();
            if (this.prefs.get('part', '') || $('sort').value === 'toc') this.rebuild();
        }
        clearTimeout(this.#counting);
        this.#counting = setTimeout(() => {
            this.#counts();
            this.list.paint();
        }, 150);
        const view = this.view();
        if (!view) return;
        // 同場其他段落的起訖會影響重疊提示。
        if (!ids || view.session.segments.some((s) => ids.includes(s.id))) this.render();
        else this.#drawFields();
    }
}

function fit(box) {
    if (box.hidden || !box.offsetParent) return;
    box.style.height = 'auto';
    box.style.height = box.scrollHeight + 2 + 'px';
}
