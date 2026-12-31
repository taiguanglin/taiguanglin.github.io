import { API_ROOT, BRANCH, MOCK, OWNER, REPO, SHARED, audioUrl, siteUrl } from './config.js';
import { dumps } from '../shared/canonical.js';
import { db } from './db.js';
import { diff } from './diff.js';
import { Drafts } from './drafts.js';
import { GitHub, redact } from './github.js';
import { addTag, troubles } from './manage.js';
import { changedUnits } from './merge.js';
import { formatTime } from './model.js';
import { Player } from './player.js';
import { PublishView } from './publish_view.js';
import { Review } from './review.js';
import { Cancelled } from './save.js';
import { Store } from './store.js';
import { TagView } from './tag_view.js';
import { TocView } from './toc_view.js';
import { token } from './token.js';
import { Trad } from './trad.js';
import { $, alertBar, button, dialog, dialogOpen, h, options, toast } from './ui.js';

const RECHECK = 120_000;        // 回到分頁時，距上次檢查超過這麼久才重讀 main

const prefs = {
    key: 'qa2admin:prefs',
    all() { try { return JSON.parse(localStorage.getItem(this.key)) || {}; } catch { return {}; } },
    get(name, fallback) { return this.all()[name] ?? fallback; },
    set(name, value) { try { localStorage.setItem(this.key, JSON.stringify({ ...this.all(), [name]: value })); } catch { /* 偏好設定存不進去不影響校對 */ } },
};

const safe = (error) => redact(error?.message || String(error), token.get());

let rate = null;
let checkedAt = 0;
let view = 'review';
let frozen = false;

async function shared(name) {
    const response = await fetch(SHARED + name);
    if (!response.ok) throw new Error('讀不到 ' + name);
    return response.json();
}

// 同一瀏覽器只讓一個分頁編輯，否則兩邊的草稿會互相覆蓋。
function claim(steal = false) {
    return new Promise((resolve) => {
        if (!navigator.locks) { resolve(true); return; }
        navigator.locks.request('qa2admin', steal ? { steal: true } : { ifAvailable: true }, (lock) => {
            resolve(!!lock);
            return lock ? new Promise(() => {}) : undefined;
        }).catch(() => freeze());
    });
}

function freeze() {
    frozen = true;
    app?.player.pause();
    app?.drafts.flush();
    document.body.replaceChildren(h('p', { class: 'empty' }, '管理頁已在另一個分頁開啟。這個分頁已停用，修改都已保存。'),
        button('改用這個分頁', () => location.reload(), { class: 'btn primary center' }));
    sessionStorage.setItem('qa2admin:steal', '1');
}

let app = null;

async function boot() {
    const steal = sessionStorage.getItem('qa2admin:steal');
    sessionStorage.removeItem('qa2admin:steal');
    if (!await claim(!!steal)) { freeze(); return; }

    const [segment, toc, tag] = await Promise.all(['segments', 'toc', 'tags'].map((n) => shared(n + '.schema.json')));
    const schemas = { segment, toc, tag };
    const github = new GitHub({ api: API_ROOT, owner: OWNER, repo: REPO, branch: BRANCH, getToken: token.get, onRate: (r) => { rate = r; state(); } });
    let store = null;
    const drafts = new Drafts({ db, local: localStorage, freeSpace: () => store.freeSpace(), onState: draftState });
    const fetchSite = async (path) => {
        const response = await fetch(siteUrl(path), { cache: 'no-cache' }).catch(() => null);
        return response?.ok ? response.text() : null;
    };
    store = new Store({ github, db, drafts, fetchSite, dumps: (kind, doc) => dumps(doc, schemas[kind]), schemas });
    store.addTag = (name) => addTag(store, name);

    const player = new Player({
        url: audioUrl, onChange: () => app?.review.drawPlayer(), onTime: () => app?.review.drawTime(),
        onError: (file) => toast(`音檔無法播放：${file}`, 'bad'),
    });
    const review = new Review({ store, player, prefs });
    const fold = (s) => review.fold(s);
    const open = (id) => { show('review'); review.open(id); };
    review.showNode = (id) => { show('toc'); app.toc.go(id); };
    const publish = new PublishView({ store, open, onCount: () => state() });
    app = { store, drafts, github, player, review, publish, toc: new TocView({ store, prefs, open, fold }), tags: new TagView({ store, fold, showTag: (name) => { show('review'); review.showTag(name); }, undo }) };

    shared('s2t.json').then((table) => {
        review.trad = new Trad(table);
        review.fold = (s) => review.trad.fold(s);
        if ($('compare').value === 'trad') review.render();
    }).catch((error) => alertBar('trad', safe(error)));

    store.on('remote', () => {
        review.drawParts();
        review.rebuild();
        review.reload();
        redraw();
    });
    let last = 0;
    store.on('progress', ({ done, total }) => {
        alertBar('index', done < total ? `正在建立索引 ${done}/${total}，可以先開始校對。` : '');
        if (Date.now() - last < 1000) return;
        last = Date.now();
        review.rebuild();
    });
    store.on('indexed', () => {
        alertBar('index', '');
        review.rebuild();
        redraw();
        publish.check();
    });
    store.on('change', ({ ids }) => {
        review.changed(ids);
        redraw();
        state();
    });
    store.on('saving', state);
    store.on('problem', (error) => problem(error));

    await drafts.load();
    const wanted = location.hash.slice(1) || prefs.get('last', '');
    if (/^question-[0-9a-f-]+$/.test(wanted)) review.wanted = wanted;
    await connect();
}

async function connect() {
    const { store } = app;
    try {
        await (store.head ? store.refresh() : store.start());
        checkedAt = Date.now();
        if (!store.offline) alertBar('problem', '');
    } catch (error) {
        problem(error);
    }
    state();
}

function problem(error) {
    const kind = error?.kind;
    const actions = [button('重試', connect, { class: 'btn small' })];
    if (['auth', 'forbidden', 'rate'].includes(kind)) actions.push(button('設定權杖', settings, { class: 'btn small' }));
    alertBar('problem', safe(error), ...actions);
}

function draftState(state_, name) {
    const text = {
        ok: '',
        backup: `這台裝置的主要草稿庫無法寫入（${name}）。修改暫存在備用空間，請盡快儲存。`,
        failed: `草稿無法寫入這台裝置（${name}）。關閉分頁會遺失修改，請立刻儲存或下載備份。`,
    }[state_];
    alertBar('draft', text, button('立刻儲存', save, { class: 'btn small' }), button('查看備份', () => show('publish'), { class: 'btn small' }));
}

function state() {
    if (!app) return;
    const { store, drafts, publish } = app;
    const n = drafts.size;
    $('save').textContent = store.saving ? '儲存中…' : n ? `儲存（${n}）` : '儲存';
    $('save').disabled = store.saving || !n;
    const parts = [n && !store.saving ? `${n} 筆修改已留在這台裝置，按「儲存」才會送出` : '', MOCK ? '試用模式，不會寫入 GitHub' : '', store.offline ? '離線' : '', token.get() ? '' : '尚未輸入權杖', publish.summary()];
    if (rate && rate.remaining < rate.limit * 0.2) parts.push(`API 剩 ${rate.remaining} 次`);
    $('state').textContent = parts.filter(Boolean).join('　');
}

function redraw() {
    const [trouble, ...more] = troubles(app.store);
    alertBar('toc', trouble ? `目錄要先處理才能儲存：${trouble.text}${more.length ? `（另有 ${more.length} 處）` : ''}` : '',
        trouble && button(trouble.fix, () => (trouble.run ? trouble.run() : app.toc.place(trouble.ids)), { class: 'btn small' }));
    if (view === 'toc') app.toc.draw();
    if (view === 'tags') app.tags.draw();
    if (view === 'publish') app.publish.draw();
}

function show(name) {
    view = name;
    for (const tab of $('tabs').children) {
        if (tab.dataset.view === name) tab.setAttribute('aria-current', 'page');
        else tab.removeAttribute('aria-current');
        $('view-' + tab.dataset.view).hidden = tab.dataset.view !== name;
    }
    redraw();
    if (name === 'review') app.review.render();
    else app.player.pause();
}

// ---- 儲存 ----

async function save() {
    if (!app || app.store.saving || !app.drafts.size) return;
    if (!token.get() && !await settings()) return;
    try {
        const { files, head, saved, later, problems } = await app.store.save(askConflicts);
        checkedAt = Date.now();
        alertBar('problem', '');
        const segments = saved.filter((s) => s.draft.kind === 'segment').length;
        const lines = [files.size ? `已存成一次提交 ${head.commit.slice(0, 7)}（${segments} 段${saved.length > segments ? `，目錄與標籤 ${saved.length - segments} 項` : ''}）。` : '內容與上次儲存的相同，不需要再存。'];
        if (later.length) lines.push(`${later.length} 筆留待之後處理。`);
        toast(lines.join(''), 'good');
        alertBar('invalid', problems.length ? `${problems.length} 段有問題，沒有儲存，修改仍在這台裝置：` + problems.slice(0, 3).map((p) => p.errors[0]).join('；') : '',
            button('前往第一段', () => { show('review'); app.review.open(problems[0].draft.id); }, { class: 'btn small' }));
    } catch (error) {
        if (error instanceof Cancelled) toast(safe(error));
        else problem(error);
    }
    state();
}

const LABELS = { mine: '用我的修改', both: '兩邊都保留', theirs: '用 GitHub 上的版本', later: '這筆先不存' };

async function askConflicts(conflicts) {
    const answers = conflicts.map(({ combined, missing }) => (missing ? 'later' : combined ? 'both' : 'mine'));
    const { toc, tagById, rows } = app.store;
    const text = (kind, key, value) => {
        const v = value?.[key];
        if (key === 'toc') return toc.path(v?.new) || '沒有位置';
        if (key === 'parent') return v === null ? '最上層' : toc.path(v) || v;
        if (key === 'tags') return v.map((t) => tagById.get(t)?.name || t).join('、') || '沒有標籤';
        if (key === 'audio') return v.parts.map((p) => `${formatTime(p.start)}–${formatTime(p.end)}`).join('、') + (v.tail?.checked_at ? '，結尾已確認' : '');
        if (key === 'verbatim' || key === 'book') return `${v.q}\n\n${v.a}`;
        return typeof v === 'string' ? v : JSON.stringify(v);
    };
    const body = conflicts.map(({ draft, theirs, combined, missing }, i) => {
        const { kind, base, mine } = draft;
        const row = rows.get(draft.id);
        const title = kind === 'segment' ? `${row?.date || ''} 第 ${mine.seq} 題 ${mine.asker.name}` : (mine || base || theirs)?.title || (mine || base || theirs)?.name || draft.id;
        const units = changedUnits(kind, mine, theirs);
        const choices = missing ? ['later', 'theirs'] : ['mine', ...(combined ? ['both'] : []), 'theirs', 'later'];
        return h('section', { class: 'conflict', data: { id: draft.id } }, h('h3', {}, title),
            missing ? h('p', {}, 'GitHub 上已經沒有這一段。') : null,
            !missing && (!mine || !theirs) ? h('p', {}, mine ? 'GitHub 上已刪除，你這邊有修改。' : '你要刪除，但 GitHub 上有人改過。') : null,
            units.map(({ key, label }) => h('div', {}, h('h4', {}, label + '（刪除線＝GitHub 上的，底線＝我的）'),
                h('div', { class: 'text' }, diff(text(kind, key, theirs), text(kind, key, mine)).map(({ op, text: t }) => (op === '=' ? t : h(op === '+' ? 'ins' : 'del', {}, t)))))),
            h('div', { class: 'tools' }, choices.map((c) => h('label', { class: 'check' },
                h('input', { type: 'radio', name: 'conflict-' + i, value: c, checked: answers[i] === c, onchange: () => { answers[i] = c; } }), LABELS[c]))));
    });
    return dialog(`${conflicts.length} 筆在你修改期間也被別人改過`, body, [['取消，先不儲存', null], ['依選擇儲存', () => answers, 'primary']], { wide: true });
}

// ---- 設定與說明 ----

async function settings() {
    const input = h('input', { type: 'password', class: 'fill', id: 'token', autocomplete: 'off', spellcheck: false, autofocus: true, placeholder: token.get() ? '已輸入，留空代表不更換' : '' });
    const remember = h('input', { type: 'checkbox', id: 'remember', checked: token.remembered() });
    const autoplay = h('input', { type: 'checkbox', checked: prefs.get('autoplay', true), onchange: (e) => prefs.set('autoplay', e.target.checked) });
    const size = h('select', { id: 'size', onchange: () => { prefs.set('size', size.value); textSize(); } });
    options(size, [['', '標準'], ['large', '大'], ['larger', '特大']], prefs.get('size', ''));
    const note = h('p', { class: 'note', id: 'token-note', role: 'status' });
    const result = await dialog('設定', [
        h('label', { class: 'stack' }, 'GitHub 權杖（fine-grained，只授權此 repo 的 Contents 讀寫）', input),
        h('label', { class: 'check' }, remember, '在此裝置記住（不勾選時，關閉分頁就清除）'),
        note,
        h('label', { class: 'check' }, autoplay, '通過或跳過後，自動播放下一段'),
        h('label', { class: 'check' }, '文稿字級', size),
        rate ? h('p', { class: 'note' }, `API 額度：剩 ${rate.remaining}/${rate.limit}，${rate.reset.toLocaleTimeString('zh-TW')} 重置`) : null,
    ], [
        ['清除權杖', () => { token.clear(); return false; }, 'danger'],
        ['取消', null],
        ['檢查並使用', async () => {
            const old = token.get();
            const kept = token.remembered();
            const value = input.value.trim() || old;
            if (!value) { note.textContent = '請輸入權杖。'; return undefined; }
            note.textContent = '檢查中…';
            token.set(value, remember.checked);
            try {
                await app.github.checkToken();
            } catch (error) {
                note.textContent = safe(error);
                if (error.kind === 'network' || error.kind === 'server') return undefined;
                if (old && old !== value) token.set(old, kept);
                else token.clear();
                return undefined;
            }
            return true;
        }, 'primary'],
    ]);
    input.value = '';
    state();
    if (result) connect();
    return result;
}

function textSize() {
    document.documentElement.dataset.size = prefs.get('size', '');
    dispatchEvent(new Event('resize'));     // 輸入框的高度要重算
}
textSize();

const HELP = [
    ['Enter', '通過並到下一段（輸入文字時用 Ctrl／⌘＋Enter）'], ['J、K', '跳過、上一段'], ['P 或空白鍵', '播放、暫停'], ['R', '從頭播放'],
    ['L', '最後 3 秒'], ['Shift＋L', '聽結尾後 3 秒'], ['← →', '後退、前進 5 秒'], ['- =', '減速、加速'],
    ['[ ]', '起點 −0.1、+0.1 秒（加 Shift 為 0.5 秒）'], [', .', '終點 −0.1、+0.1 秒（加 Shift 為 0.5 秒）'], ['S、D', '起點、終點設為目前位置'], ['T', '接受建議結尾'],
    ['E、Q', '編輯書稿回答、提問；Esc 離開'], ['B', '以口語稿為底'], ['C、G', '改目錄位置、標籤'], ['↑ ↓ ← →', '在目錄頁的樹：移動、收合、展開'], ['拖曳', '在目錄頁：把段落或節點拖到新位置；停在收合的節點上會自動展開'], ['M、N', '收入書稿、匿名'], ['U', '復原'],
    ['Ctrl／⌘＋S', '儲存到 GitHub'], ['Alt＋P、Alt＋L', '輸入文字時播放、聽最後 3 秒'], ['?', '這份說明'],
];
const help = () => dialog('快捷鍵', h('dl', { class: 'keys' }, HELP.map(([k, v]) => [h('dt', {}, k), h('dd', {}, v)])));

function undo() {
    const done = app?.store.undo();
    if (!done) toast('沒有可以復原的動作。');
    else if (view !== 'review') toast('已復原。');
    else if (done.id && done.id !== app.review.id) app.review.open(done.id);
}

function keys(e) {
    if (frozen || !app || e.isComposing || e.keyCode === 229) return;
    const mod = e.ctrlKey || e.metaKey;
    if (mod && !e.altKey && e.code === 'KeyS') {
        e.preventDefault();
        if (!dialogOpen()) save();
        return;
    }
    if (dialogOpen() || view !== 'review' || !app.review.view()) return;
    const { review, player } = app;
    const at = e.target;
    const typing = at.matches?.('textarea, select, input:not([type=checkbox], [type=range])');
    let act = null;
    if (mod) {
        if (e.key === 'Enter') act = () => review.approve();
    } else if (e.altKey) {
        act = { KeyP: () => player.toggle(), KeyL: () => player.last() }[e.code];
    } else if (typing) {
        if (e.key === 'Escape') act = () => $('segment').focus({ preventScroll: true });
    } else if (!((e.key === 'Enter' || e.key === ' ') && at.matches?.('button, summary, input'))) {
        const far = e.shiftKey ? 0.5 : 0.1;
        act = {
            Enter: () => review.approve(), KeyJ: () => review.move(1), KeyK: () => review.move(-1),
            KeyP: () => player.toggle(), Space: () => player.toggle(), KeyR: () => player.restart(),
            KeyL: () => (e.shiftKey ? review.hearAround('end') : player.last()),
            ArrowLeft: () => player.seek(player.elapsed - 5), ArrowRight: () => player.seek(player.elapsed + 5),
            Minus: () => review.faster(-1), Equal: () => review.faster(1),
            BracketLeft: () => review.nudge('start', -far), BracketRight: () => review.nudge('start', far),
            Comma: () => review.nudge('end', -far), Period: () => review.nudge('end', far),
            KeyS: () => review.setHere('start'), KeyD: () => review.setHere('end'), KeyT: () => review.acceptTail(),
            KeyE: () => { review.pane('book'); $('book-a').focus(); }, KeyQ: () => { review.pane('book'); $('book-q').focus(); },
            KeyB: () => review.fromVerbatim(), KeyC: () => review.pickToc(), KeyG: () => review.pickTags(),
            KeyM: () => review.toggleBook(), KeyN: () => review.toggleAnonymous(), KeyU: undo,
            Slash: () => e.shiftKey && help(),
        }[e.key === 'Enter' ? 'Enter' : e.code];
        // 按住不放時只允許微調類的動作連發，避免一口氣通過好幾段。
        if (e.repeat && !/^(Bracket|Comma|Period|Arrow)/.test(e.code)) act = act && (() => {});
    }
    if (!act) return;
    e.preventDefault();
    act();
}

document.addEventListener('keydown', keys);
// 用滑鼠或手指按過按鈕後，把焦點還給段落，Enter 與空白鍵才會是「通過」與「播放」。
// 在按鈕自己的處理之前執行，關閉對話框後焦點也才會回到段落。
document.addEventListener('click', (e) => {
    if (!e.detail || !e.target.closest?.('button') || e.target.closest('dialog') || !document.activeElement?.closest('button')) return;
    if (view === 'review') $('segment').focus({ preventScroll: true });
    else document.activeElement.blur();
}, true);
for (const tab of $('tabs').children) tab.addEventListener('click', () => app && show(tab.dataset.view));
$('save').addEventListener('click', save);
$('undo').addEventListener('click', undo);
$('settings').addEventListener('click', () => app && settings());
$('help').addEventListener('click', help);

document.addEventListener('visibilitychange', () => {
    if (frozen || !app) return;
    if (document.visibilityState === 'hidden') app.drafts.flush();
    else if (Date.now() - checkedAt > RECHECK && !app.store.saving) connect();
});
window.addEventListener('pagehide', () => app?.drafts.flush());
window.addEventListener('beforeunload', (e) => {
    app?.drafts.flush();
    if (app && (app.drafts.state === 'failed' || app.store.saving)) e.preventDefault();
});
window.addEventListener('error', (e) => alertBar('bug', '程式發生錯誤：' + safe(e.error || e.message)));
window.addEventListener('unhandledrejection', (e) => {
    e.preventDefault();         // 不讓瀏覽器把可能含權杖的物件寫進主控台
    alertBar('bug', '程式發生錯誤：' + safe(e.reason));
});

boot().catch((error) => alertBar('boot', '無法啟動：' + safe(error), button('重新載入', () => location.reload(), { class: 'btn small' })));
