// 目錄與標籤管理。不碰畫面；不能做的事一律回傳說明文字，成功回傳空字串。
import { place, reorder, replaceTag } from './model.js';

const fresh = (prefix) => prefix + crypto.randomUUID().replaceAll('-', '').slice(0, 10);
export const NO_GROUP = '未分組';
export const WAIT = '索引還沒建立完成，無法確定有哪些段落會受影響。請稍候再試。';

const node = (store, id, change) => store.docChange('toc', id, change && { ...store.toc.byId.get(id), ...change });
const tag = (store, id, change) => store.docChange('tag', id, change && { ...store.tagById.get(id), ...change });
const lastOrder = (list) => list.reduce((max, n) => Math.max(max, n.order), 0);

// ---- 目錄。最上層與其他節點規則相同，只是至少要留一個。parent 為 null 代表最上層。 ----

export const LAST_ROOT = '至少要保留一個最上層節點。請先新增另一個。';
export const isLastRoot = (store, id) => store.toc.roots.length === 1 && store.toc.roots[0].id === id;

// 把 id 排到同層的 before 之前（null 代表最後）；回傳其他節點與它自己需要的新順序。
const slots = (store, parent, id, before) => reorder(store.toc.children(parent), [id], before);
const shifted = (store, orders, except) => [...orders].filter(([id]) => id !== except).map(([id, order]) => node(store, id, { order }));

export function addNode(store, parent, title, before = null) {
    const id = fresh('t-');
    const orders = slots(store, parent, id, before);
    store.editDocs([store.docChange('toc', id, { id, title, parent, order: orders.get(id) }), ...shifted(store, orders, id)]);
    return id;
}

export function renameNode(store, id, title) {
    store.editDocs([node(store, id, { title })]);
    return '';
}

export function moveNode(store, id, step) {
    const me = store.toc.byId.get(id);
    const list = store.toc.children(store.toc.byId.has(me.parent) ? me.parent : null);
    const other = list[list.indexOf(me) + step];
    if (!other) return step < 0 ? '已經是第一個。' : '已經是最後一個。';
    const [upper, lower] = step < 0 ? [other, me] : [me, other];
    store.editDocs(shifted(store, reorder(list, [lower.id], upper.id)));
    return '';
}

// 放到 parent 底下、before 之前（null 代表最後）；同一層也可以，等於調整順序。
export function reparentNode(store, id, parent, before = null) {
    if (store.toc.inside(parent, id)) return '不能移到自己底下。';
    const orders = slots(store, parent, id, before);
    store.editDocs([node(store, id, { parent, order: orders.get(id) ?? store.toc.byId.get(id).order }), ...shifted(store, orders, id)]);
    return '';
}

// 只刪空節點；有內容的用 mergeNodes 搬走再刪。
export function removeNode(store, id) {
    if (!store.ready) return WAIT;
    if (store.toc.children(id).length) return '這個節點底下還有子節點，請先移走或合併。';
    const used = store.count('toc', id);
    if (used) return `這個節點還有 ${used} 段，請先移走或合併到其他節點。`;
    if (isLastRoot(store, id)) return LAST_ROOT;
    store.editDocs([node(store, id, null)]);
    return '';
}

// 段落與子節點都移到 to，然後刪除 from。to 不可在 from 底下，所以最上層一定還有節點。
export async function mergeNodes(store, from, to) {
    if (!store.ready) return WAIT;
    if (!store.toc.byId.has(to)) return '找不到要合併過去的節點。';
    if (store.toc.inside(to, from)) return '不能合併到自己或自己底下的節點。';
    const start = lastOrder(store.toc.children(to));
    const ids = store.inNode(from).map((r) => r.id);
    const next = store.nextOrder(to);
    const at = new Map(ids.map((id, i) => [id, next + i]));
    await store.editMany(ids, (seg) => place(seg, to, at.get(seg.id)), [
        ...store.toc.children(from).map((n, i) => node(store, n.id, { parent: to, order: start + 1 + i })),
        node(store, from, null),
    ]);
    return '';
}

// 兩台裝置同時改目錄，重新讀取後本機可能是存不進去的組合。每一項都附上不會遺失內容的修法：
// run 直接修好；ids 是需要另選位置的段落。
export function troubles(store) {
    const { toc } = store;
    const out = [];
    const used = new Set([...store.rows.values()].map((r) => r.toc));
    const removed = new Map(store.drafts.values().filter((d) => d.kind === 'toc' && !d.mine && d.base).map((d) => [d.id, d.base]));
    for (const [id, base] of removed) {
        if (!used.has(id) && !toc.nodes.some((n) => n.parent === id)) continue;
        out.push({
            text: `你刪除的「${base.title}」裡，還有別處剛放進去的段落或子節點。`, fix: '放回這個節點',
            run: () => store.editDocs([store.docChange('toc', id, { ...base, parent: toc.byId.has(base.parent) ? base.parent : null })]),
        });
    }
    for (const n of toc.nodes) {
        const orphan = n.parent !== null && !toc.byId.has(n.parent) && !removed.has(n.parent);
        if (!orphan && !toc.inside(n.parent, n.id)) continue;
        out.push({
            text: orphan ? `「${n.title}」的上層節點已在別處被刪除。` : `「${n.title}」與別處搬動的節點互為上下層。`, fix: '移到最上層',
            run: () => reparentNode(store, n.id, null),
        });
    }
    const ids = store.ready ? [...store.rows.values()].filter((r) => r.toc && !toc.byId.has(r.toc) && !removed.has(r.toc)).map((r) => r.id) : [];
    if (ids.length) out.push({ text: `有 ${ids.length} 段所在的目錄節點已在別處被刪除。`, fix: '選擇新位置', ids });
    return out;
}

// to 為 null 代表清除位置。
export function placeMany(store, ids, to) {
    const next = store.nextOrder(to);
    const at = new Map(ids.map((id, i) => [id, next + i]));
    return store.editMany(ids, (seg) => place(seg, to, at.get(seg.id)));
}

export function orderMany(store, id, moving, before) {
    const changes = reorder(store.inNode(id), moving, before);
    return store.editMany([...changes.keys()], (seg) => { seg.toc.new_order = changes.get(seg.id); });
}

// ---- 標籤 ----

export function addTag(store, name, group = NO_GROUP) {
    const made = { id: fresh('tag-'), name, group, definition: '', synonyms: [] };
    store.editDocs([store.docChange('tag', made.id, made)]);
    return made;
}

export function editTag(store, id, change) {
    if (!change.name) return '標籤名稱不能空白。';
    if (store.tags.some((t) => t.id !== id && t.name === change.name)) return '已有同名標籤，請改用「合併」。';
    store.editDocs([tag(store, id, change)]);
    return '';
}

// 被併入的名稱與同義詞都留作同義詞，搜尋才不會因此找不到。
export async function mergeTags(store, from, to) {
    if (from === to) return '不能合併到自己。';
    if (!store.ready) return WAIT;
    const [a, b] = [store.tagById.get(from), store.tagById.get(to)];
    const synonyms = [...new Set([...b.synonyms, a.name, ...a.synonyms])].filter((s) => s !== b.name);
    const ids = [...store.rows.values()].filter((r) => r.tags.includes(from)).map((r) => r.id);
    await store.editMany(ids, (seg) => replaceTag(seg, from, to), [tag(store, to, { synonyms }), tag(store, from, null)]);
    return '';
}

export async function removeTag(store, id) {
    if (!store.ready) return WAIT;
    const ids = [...store.rows.values()].filter((r) => r.tags.includes(id)).map((r) => r.id);
    await store.editMany(ids, (seg) => replaceTag(seg, id, null), [tag(store, id, null)]);
    return '';
}
