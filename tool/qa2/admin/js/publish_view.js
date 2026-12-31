// 尚未儲存與尚未發布的清單。
import { unpublished } from './publish.js';
import { db } from './db.js';
import { $, button, h, toast } from './ui.js';

const AUTO = 40;        // 變動的場次超過這個數量，要使用者按了才逐檔比對（每檔一次 API）
const KINDS = { segment: '段落', toc: '目錄節點', tag: '標籤' };

export class PublishView {
    #turn = 0;
    result = null;

    constructor({ store, open, onCount }) { Object.assign(this, { store, open, onCount }); }

    async check(limit = AUTO) {
        const turn = ++this.#turn;
        const result = await unpublished(this.store, { limit }).catch((error) => ({ state: 'error', error }));
        if (turn !== this.#turn) return;
        this.result = result;
        this.onCount(this.summary());
        if (!$('view-publish').hidden) this.draw();
    }

    summary() {
        const r = this.result;
        if (!r) return '';
        if (r.state === 'ok') return r.segments.length || r.docs.length ? `${r.segments.length} 段尚未發布` + (r.docs.length ? '，目錄或標籤有變動' : '') : '已全部發布';
        if (r.state === 'many') return `至少 ${r.files} 場尚未發布`;
        return r.state === 'none' ? '讀者頁尚未發布過' : '未發布數量無法計算';
    }

    #place(id) {
        const r = this.store.rows.get(id);
        return r ? `${r.date} 第 ${r.seq} 題 ${r.name}` : id;
    }

    async draw() {
        const { store } = this;
        const r = this.result;
        const drafts = store.drafts.values();
        const archive = await db.all('archive').catch(() => []);
        const link = (id) => button(this.#place(id), () => this.open(id), { class: 'link' });
        const notes = {
            none: '找不到 qa2/build_manifest.json，讀者頁還沒有發布過。',
            unknown: '發布清單沒有可用的提交編號，無法比對。',
            error: '讀取時發生問題：' + r?.error?.message,
            many: `有 ${r?.files} 場在上次發布後改過。逐段比對約需 ${r?.files} 次 API 讀取。`,
        };
        $('view-publish').replaceChildren(
            h('section', {}, h('h2', { id: 'unpublished' }, r ? this.summary() : '計算中…'),
                h('p', { class: 'note' }, '在本機執行 python3 tool/qa2/publish.py --push 後，讀者才會看到。'),
                notes[r?.state] ? h('p', {}, notes[r.state]) : null,
                h('div', { class: 'tools' }, r?.state === 'many' ? button('逐段比對', () => this.check(Infinity)) : button('重新計算', () => this.check())),
                r?.docs?.length ? h('p', {}, '有變動的檔案：' + r.docs.join('、')) : null,
                h('ul', { class: 'plain' }, (r?.segments || []).slice(0, 500).map((s) => h('li', {}, link(s.id), h('small', {}, s.units.join('、')))))),
            h('section', {}, h('h2', {}, `${drafts.length} 筆還沒儲存`),
                h('div', { class: 'tools' }, drafts.length || archive.length ? button('下載備份', () => download({ drafts, archive })) : null),
                h('ul', { class: 'plain' }, drafts.slice(0, 500).map((d) => h('li', {}, d.kind === 'segment' ? link(d.id) : `${KINDS[d.kind]}：${(d.mine || d.base)?.title || (d.mine || d.base)?.name}`,
                    h('small', {}, d.mine ? '' : '刪除'))))),
            archive.length ? h('section', {}, h('h2', {}, `${archive.length} 筆因衝突而捨棄的修改`), h('p', { class: 'note' }, '選擇「用 GitHub 上的版本」時，這台裝置上的修改會留在這裡。可用「下載備份」取出。'),
                button('清除', async () => {
                    await db.clear(['archive']);
                    this.draw();
                }, { class: 'btn small' })) : null,
        );
    }
}

function download(value) {
    const url = URL.createObjectURL(new Blob([JSON.stringify(value, null, 2)], { type: 'application/json' }));
    h('a', { href: url, download: 'qa2-drafts.json' }).click();
    setTimeout(() => URL.revokeObjectURL(url), 10_000);
    toast('已下載備份。');
}
