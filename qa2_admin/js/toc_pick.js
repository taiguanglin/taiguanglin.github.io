// 選擇目錄節點的對話框，校對畫面與目錄頁共用。
import * as manage from './manage.js';
import { ask, button, h, pick } from './ui.js';

export const TOP = 'top';       // 最上層
export const NONE = 'none';     // 清除位置
const SAVE = '儲存後生效。';
const RECENT = 6;
let recent = [];                // 最近選過的節點，連續歸類時不必重找

/**
 * 回傳節點 id、TOP 或 NONE；取消是 null。其餘參數見 ui.js 的 pick。
 * without   不列出這個節點與它底下的節點
 * top、none 是否提供「最上層」「清除位置」
 * create    是否可以當場新增節點
 */
export async function pickNode({ store, without = null, top = false, none = false, create = true, head, ...rest }) {
    const item = (id) => ({ id, label: store.toc.byId.get(id).title, hint: store.toc.path(id) });
    const near = rest.act ? [] : recent.filter((id) => store.toc.byId.has(id) && !(without && store.toc.inside(id, without)) && !rest.selected?.(id));
    const to = await pick({
        ...rest,
        head: (close) => [
            head?.(close),
            near.length ? h('div', { class: 'recent' }, h('span', { class: 'note' }, '最近用過'),
                near.map((id) => button(store.toc.byId.get(id).title, () => close(id), { class: 'btn small', title: store.toc.path(id), data: { recent: id } }))) : null,
        ].flat().filter(Boolean),
        items: () => [
            ...(top ? [{ id: TOP, label: '最上層', hint: '不放在任何節點底下' }] : []),
            ...store.toc.ordered.filter(({ node }) => !without || !store.toc.inside(node.id, without)).map(({ node }) => item(node.id)),
            ...(none ? [{ id: NONE, label: '（清除位置）' }] : []),
        ],
        ...(create && {
            createLabel: '新增節點…',
            create: async (text) => {
                const id = await createNode({ store, title: text, fold: rest.fold, without });
                return id && item(id);
            },
        }),
    });
    if (store.toc.byId.has(to)) recent = [to, ...recent.filter((id) => id !== to)].slice(0, RECENT);
    return to;
}

// 問名稱（已有就略過）與放在哪裡，然後新增。
async function createNode({ store, title, fold, without }) {
    const name = title || await ask('新增節點', '節點名稱');
    if (!name) return null;
    const parent = await pickNode({ store, fold, without, top: true, create: false, title: `「${name}」要放在哪個節點底下` });
    return parent && manage.addNode(store, parent === TOP ? null : parent, name);
}

export const placedText = (store, to, n = 1) => (to === NONE
    ? `已清除${n > 1 ? ` ${n} 段的` : ''}目錄位置，${SAVE}`
    : `已移${n > 1 ? `動 ${n} 段` : ''}到「${store.toc.path(to)}」，${SAVE}`);
