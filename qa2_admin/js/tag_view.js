// 標籤管理。
import * as manage from './manage.js';
import { $, ask, button, confirm, dialog, h, pick, toast } from './ui.js';

const words = (text) => [...new Set(text.split(/[\s、，,；;]+/).filter(Boolean))];

export class TagView {
    constructor({ store, fold, showTag, undo }) { Object.assign(this, { store, fold, showTag, undo }); }

    #did(text) { toast(text, 'good', button('復原', this.undo, { class: 'btn small' })); }

    // 篩選欄只建一次，重畫清單時才不會打斷輸入。
    #build() {
        if (this.list) return;
        this.find = h('input', { type: 'search', id: 'tag-find', placeholder: '篩選名稱、同義詞、定義', 'aria-label': '篩選標籤', autocomplete: 'off', oninput: () => this.draw() });
        this.count = h('span', { class: 'note', id: 'tag-count' });
        this.list = h('div', {});
        $('view-tags').append(h('div', { class: 'tools tag-tools' }, this.find, button('新增標籤', () => this.#add(), { class: 'btn primary', id: 'tag-new' }), this.count), this.list);
    }

    async #add() {
        const { store } = this;
        const name = await ask('新增標籤', '名稱（簡體）');
        if (!name) return;
        if (store.tags.some((t) => t.name === name)) toast('已有同名標籤。', 'bad');
        else await this.#edit(manage.addTag(store, name));
    }

    draw() {
        const { store } = this;
        this.#build();
        const key = (s) => this.fold(s).toLowerCase();
        const wanted = key(this.find.value.trim()).split(/\s+/).filter(Boolean);
        const shown = store.tags.filter((t) => {
            const hay = key([t.name, t.group, t.definition, ...t.synonyms].join(' '));
            return wanted.every((w) => hay.includes(w));
        });
        const used = new Map();
        for (const r of store.rows.values()) r.tags.forEach((t) => used.set(t, (used.get(t) || 0) + 1));
        const groups = Map.groupBy(shown, (t) => t.group);
        this.count.textContent = wanted.length ? `找到 ${shown.length} 個，共 ${store.tags.length} 個標籤` : `${store.tags.length} 個標籤，${groups.size} 組`;
        this.list.replaceChildren(
            shown.length ? '' : h('p', { class: 'note' }, store.tags.length ? '沒有符合的標籤。' : '還沒有標籤表。新增第一個標籤並儲存後，會建立 qa2_data/tags.json。'),
            ...[...groups].map(([group, tags]) => h('section', { class: 'group' }, h('h2', {}, group), tags.map((t) => h('div', { class: 'tag-row', data: { tag: t.id } },
                h('strong', {}, t.name), used.get(t.id) ? button(`${used.get(t.id)} 段`, () => this.showTag(t.name), { class: 'link', data: { act: 'show' }, title: '列出這些段落', 'aria-label': `列出「${t.name}」的 ${used.get(t.id)} 段` }) : h('small', {}, '0 段'),
                h('span', { class: 'definition' }, [t.definition, t.synonyms.length ? '同義：' + t.synonyms.join('、') : ''].filter(Boolean).join('　')),
                button('編輯', () => this.#edit(t), { class: 'btn small', data: { act: 'edit' } }),
                button('合併到…', () => this.#merge(t, used.get(t.id) || 0), { class: 'btn small', data: { act: 'merge' } }),
                button('刪除', () => this.#remove(t, used.get(t.id) || 0), { class: 'btn small danger', data: { act: 'remove' } }))))),
        );
    }

    async #edit(tag) {
        const { store } = this;
        const groups = [...new Set(store.tags.map((t) => t.group))];
        const field = (label, node) => h('label', { class: 'stack' }, label, node);
        const name = h('input', { type: 'text', value: tag.name, id: 'tag-name', autofocus: true });
        const group = h('input', { type: 'text', value: tag.group, id: 'tag-group' });
        const definition = h('textarea', { value: tag.definition, id: 'tag-definition', rows: 3 });
        const synonyms = h('input', { type: 'text', value: tag.synonyms.join(' '), id: 'tag-synonyms' });
        await dialog('編輯標籤', [
            field('名稱（簡體）', name), field('分組', group),
            h('div', { class: 'tools' }, groups.map((g) => button(g, () => { group.value = g; }, { class: 'btn small' }))),
            field('定義與使用時機', definition), field('同義詞（以空白分隔，供搜尋使用）', synonyms),
        ], [['取消', null], ['確定', () => {
            const stop = manage.editTag(store, tag.id, {
                name: name.value.trim(), group: group.value.trim() || manage.NO_GROUP,
                definition: definition.value.trim(), synonyms: words(synonyms.value),
            });
            if (stop) toast(stop, 'bad');
            return stop ? undefined : true;
        }, 'primary']]);
    }

    async #merge(tag, count) {
        const to = await pick({
            title: `把「${tag.name}」合併到`, fold: this.fold,
            items: this.store.tags.filter((t) => t !== tag).map((t) => ({ id: t.id, label: t.name, hint: t.group, search: t.synonyms.join(' ') })),
        });
        if (!to) return;
        const target = this.store.tagById.get(to);
        if (!await confirm('合併標籤', `${count} 段的「${tag.name}」會改為「${target.name}」，原名稱留作同義詞。`, '合併')) return;
        const stop = await manage.mergeTags(this.store, tag.id, to);
        if (stop) toast(stop, 'bad');
        else this.#did(`「${tag.name}」已併入「${target.name}」，儲存後生效。`);
    }

    async #remove(tag, count) {
        if (!await confirm('刪除標籤', `會從 ${count} 段移除「${tag.name}」。刪除後可以復原。`, '刪除', 'danger')) return;
        const stop = await manage.removeTag(this.store, tag.id);
        if (stop) toast(stop, 'bad');
        else this.#did(`已刪除「${tag.name}」，儲存後生效。`);
    }
}
