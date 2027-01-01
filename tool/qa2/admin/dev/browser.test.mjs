// 用真的 Chrome 操作整個頁面：node --test tool/qa2/admin/dev/browser.test.mjs
import assert from 'node:assert/strict';
import { existsSync } from 'node:fs';
import { after, before, test } from 'node:test';
import { CHROME, launch } from './chrome.mjs';
import { EVIL, SESSIONS, TAGS, TOC, edited, fixture, pathOf, segmentId, write } from './fixture.mjs';
import { MockGitHub } from './mock_github.mjs';
import { readData, serve, silence } from './serve.mjs';

const CTRL = 2;
const ALT = 1;
const skip = existsSync(CHROME) ? false : '沒有 Chrome';
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
let chrome;
const sites = [];

before(async () => { if (!skip) chrome = await launch(); });
after(async () => {
    await chrome?.close();
    sites.forEach((s) => s.close());
});

// 每個測試一個新的 origin，IndexedDB 與權杖互不影響。
async function site(files = fixture()) {
    const github = new MockGitHub(files);
    const overlay = new Map([...files].map(([path, text]) => ['/' + path, text]));
    // 明確 404：不讓磁碟上的 qa2/（發布產物）影響「尚未發布」的測試前提。
    overlay.set('/qa2/build_manifest.json', null);
    const at = await serve({ github, overlay, audio: silence(60) });
    sites.push(at);
    return { ...at, github, overlay, page: at.origin + '/tool/qa2/admin/' };
}

const ready = (page) => page.wait("!document.querySelector('#segment').hidden && !document.querySelector('[data-key=index]')");
const current = (page) => page.eval('location.hash.slice(1)');
const at = (page, n) => page.wait(`location.hash === '#${segmentId(n)}' && document.querySelector('#asker').textContent.includes(${JSON.stringify(n === 2 ? '<script>' : '测试者' + n)})`);

async function signIn(page, value = 'test-token', remember = false) {
    await page.click('#settings');
    await page.wait("document.activeElement.id === 'token'");
    await page.insert(value);
    if (remember) await page.click('#remember');
    await page.click('dialog .primary');
}
async function start(where, options) {
    const page = await chrome.open(where.page, options);
    await ready(page);
    await signIn(page);
    await page.wait("!document.querySelector('dialog')");
    return page;
}
async function setBook(page, text) {
    await page.key('e');
    await page.eval("document.activeElement.select()");
    await page.insert(text);
}
const saved = (page) => page.wait("document.querySelector('#save').textContent === '儲存' && document.querySelector('#toast').textContent.includes('提交')");
const segment = (github, n) => {
    for (const s of SESSIONS) {
        const found = JSON.parse(github.read(pathOf(s))).segments.find((x) => x.id === segmentId(n));
        if (found) return found;
    }
    return null;
};
const overflow = `(() => {
    const wide = document.documentElement.clientWidth;
    const bad = [...document.querySelectorAll('body *')].filter((e) => {
        const r = e.getBoundingClientRect();
        if (!r.width || !r.height || r.right <= wide + 1 && r.left >= -1) return false;
        for (let p = e.parentElement; p; p = p.parentElement) if (/auto|scroll|hidden/.test(getComputedStyle(p).overflowX) && p.getBoundingClientRect().right <= wide + 1) return false;
        return true;
    }).map((e) => e.tagName + '#' + e.id + '.' + e.className);
    return JSON.stringify({ scroll: document.documentElement.scrollWidth - wide, bad });
})()`;

// 觸控目標小於 44px 的元件；勾選框以外面的 label 為準。
const small = (root) => `JSON.stringify([...document.querySelectorAll('${root} :is(button, input, select, label, li[role=option])')]
    .filter((e) => { const r = e.getBoundingClientRect(); return r.width && !(e.type === 'checkbox' && e.closest('label')) && (r.width < 43.9 || r.height < 43.9); }).map((e) => e.tagName + '#' + e.id + e.textContent))`;

test('兩個路徑都能載入；noindex、CSP、沒有第三方請求與錯誤', { skip }, async () => {
    const where = await site();
    for (const path of ['/tool/qa2/admin/', '/qa2_admin/']) {
        const page = await chrome.open(where.origin + path);
        await ready(page);
        await page.wait("document.querySelector('#state').textContent.includes('讀者頁尚未發布過')");
        assert.match(await page.eval("document.querySelector('meta[name=robots]').content"), /noindex/);
        assert.match(await page.eval("document.querySelector('meta[http-equiv]').content"), /connect-src 'self' https:\/\/api\.github\.com;/);
        assert.deepEqual(page.urls.filter((u) => !u.startsWith(where.origin) && u !== 'about:blank'), []);
        // 尚未發布時讀不到清單的 404 是預期的。
        assert.deepEqual(page.logs.filter((l) => !/build_manifest\.json|favicon\.ico/.test(l)), []);
        // CSP 真的有擋：外部連線與行內程式碼都不會執行。
        assert.equal(await page.eval("fetch('https://example.com/').then(() => 'ok', () => 'blocked')"), 'blocked');
        await page.eval("(() => { const s = document.createElement('script'); s.textContent = 'window.inline = 1'; document.head.append(s); })()");
        assert.equal(await page.eval('window.inline'), undefined);
        await page.close();
        await sleep(100);
    }
});

test('內容含 <script> 只顯示為文字', { skip }, async () => {
    const where = await site();
    const page = await chrome.open(where.page + '#' + segmentId(2));
    await at(page, 2);
    assert.ok((await page.text('#verbatim-q-text')).includes(EVIL));
    assert.equal(await page.eval("document.querySelector('#asker').textContent"), EVIL);
    assert.ok((await page.text('#list')).includes('<script>'));
    for (const mode of ['saved', 'trad', 'verbatim']) {
        await page.eval(`(() => { const s = document.querySelector('#compare'); s.value = '${mode}'; s.dispatchEvent(new Event('change')); })()`);
        await page.wait("document.querySelector('#compare-q').textContent.includes('<script>')");
    }
    assert.equal(await page.eval('window.hacked'), undefined);
    assert.equal(await page.eval("document.querySelectorAll('body script, #segment img, #list img').length"), 0);
    await page.close();
});

test('權杖：錯的被拒、只存在分頁、勾選才記住、不外洩', { skip }, async () => {
    const where = await site();
    const page = await chrome.open(where.page);
    await ready(page);
    await signIn(page, 'github_pat_WRONGWRONG');
    await page.wait("document.querySelector('#token-note').textContent.includes('權杖無效')");
    assert.ok(!(await page.eval("document.body.innerText + JSON.stringify(sessionStorage) + JSON.stringify(localStorage)")).includes('WRONG'));
    await page.key('Escape');
    await signIn(page);
    await page.wait("!document.querySelector('dialog')");
    assert.ok((await page.eval('JSON.stringify(sessionStorage)')).includes('test-token'));
    assert.ok(!(await page.eval('JSON.stringify(localStorage)')).includes('test-token'));
    assert.ok(!(await page.eval("document.documentElement.outerHTML + location.href + [...document.querySelectorAll('input')].map((i) => i.value)")).includes('test-token'));
    assert.ok(![...page.urls, ...page.logs].some((t) => t.includes('test-token') || t.includes('WRONG')));
    await page.close();
    await sleep(200);

    const second = await chrome.open(where.page);
    await ready(second);
    assert.equal(await second.eval("sessionStorage.getItem('qa2admin:token') || localStorage.getItem('qa2admin:token')"), null);
    assert.match(await second.text('#state'), /尚未輸入權杖/);
    await signIn(second, 'test-token', true);
    await second.wait("!document.querySelector('dialog')");
    await second.close();
    await sleep(200);
    const third = await chrome.open(where.page);
    await ready(third);
    assert.doesNotMatch(await third.text('#state'), /尚未輸入權杖/);
    await third.close();
});

test('打完字立刻關閉分頁，重開可復原', { skip }, async () => {
    const where = await site();
    const page = await start(where);
    await setBook(page, '關閉前最後打的字');
    await page.close();
    await sleep(300);
    const again = await chrome.open(where.page);
    await ready(again);
    assert.equal(await current(again), segmentId(1));
    assert.equal(await again.eval("document.querySelector('#book-a').value"), '關閉前最後打的字');
    assert.equal(await again.text('#save'), '儲存（1）');
    await again.close();
});

test('只用鍵盤連續校對 10 段，存成一次提交', { skip }, async (t) => {
    const where = await site();
    const page = await start(where);
    const times = [];
    for (let n = 1; n <= 10; n++) {
        await at(page, n);
        if (n === 1) {
            await page.key('p');
            await page.wait("document.querySelector('#play').textContent === '暫停'");
        }
        if (n === 3) {
            await setBook(page, '第三段改過');
            const begin = performance.now();
            await page.key('Enter', CTRL);
            await at(page, n + 1);
            times.push(performance.now() - begin);
            continue;
        }
        const begin = performance.now();
        await page.key('Enter');
        await at(page, n + 1);
        times.push(performance.now() - begin);
    }
    t.diagnostic(`通過到下一段畫面：中位 ${times.sort((a, b) => a - b)[5].toFixed(0)} ms，最慢 ${times.at(-1).toFixed(0)} ms`);
    // 第 1 段播放過，所以之後自動播放。
    await page.wait("document.querySelector('#play').textContent === '暫停'");
    await page.key('s', CTRL);
    await saved(page);
    assert.equal(where.github.history().length, 2);
    for (let n = 1; n <= 12; n++) assert.equal(segment(where.github, n).book.status, n <= 10 ? 'reviewed' : 'ai');
    assert.equal(segment(where.github, 3).book.a, '第三段改過');
    assert.equal(segment(where.github, 1).audio.heard_at !== null, true);
    assert.match(await page.text('#progress [data-part=all] .num'), /^11\/36$/);
    // 上一段、跳過、復原。
    await page.key('k');
    await at(page, 10);
    await page.key('j');
    await at(page, 11);
    await page.key('Enter');
    await at(page, 12);
    await page.key('u');
    await at(page, 11);
    assert.equal(await page.text('#save'), '儲存');
    await page.close();
});

test('沒有書稿時不能通過；B 以口語稿為底', { skip }, async () => {
    const where = await site();
    const page = await start(where);
    await page.eval(`location.hash = ''`);
    await page.eval("(() => { const s = document.querySelector('#find'); s.value = '2025-01-03 測試者25'; s.dispatchEvent(new Event('input')); })()");
    await page.wait("document.querySelectorAll('#list .row').length === 1");
    await page.click('#list .row');
    await at(page, 25);
    await page.key('Enter');
    await page.wait("document.querySelector('#toast').textContent.includes('還沒有書稿')");
    await page.key('b');
    await page.wait("document.activeElement.id === 'book-a' && document.activeElement.value.includes('第25个回答')");
    await page.insert('。補充');
    await page.key('Enter', CTRL);
    await page.wait("document.querySelector('#book-status').textContent === '已校對'");
    await page.key('Escape');
    assert.notEqual(await page.eval('document.activeElement.tagName'), 'TEXTAREA');
    await page.close();
});

test('音頻：到結尾停止、最後 3 秒、微調、跨檔、建議結尾、重疊', { skip }, async (t) => {
    const where = await site();
    const page = await start(where);
    const place = async () => Number((await page.text('#time')).match(/檔內 (\d+):([\d.]+)/).slice(1).reduce((m, s) => m * 60 + Number(s), 0));
    const stopped = () => page.wait("document.querySelector('#play').textContent === '播放'");
    await page.key('p');
    await page.wait("document.querySelector('#play').textContent === '暫停'");
    await stopped();
    const end = await place();
    t.diagnostic(`結尾 5.00 秒，實際停在 ${end}`);
    assert.ok(end > 4.85 && end < 5.12, String(end));
    await page.key('l');
    await page.wait("document.querySelector('#play').textContent === '暫停'");
    const from = await place();
    assert.ok(from >= 1.99 && from < 3, String(from));
    await page.key('p');
    await stopped();

    // 微調：終點 −0.1 −0.5，起點 +0.1；設為目前位置。
    await page.key(',');
    await page.key(',', 8);
    await page.key(']');
    const clock = (edge) => page.eval(`document.querySelector('#edges input[data-edge=${edge}]').value`);
    assert.deepEqual([await clock('start'), await clock('end')], ['00:01.10', '00:04.40']);
    await page.eval("(() => { const s = document.querySelector('#seek'); s.value = 2; s.dispatchEvent(new Event('input')); })()");
    await page.key('d');
    await page.wait("document.querySelector('#edges input[data-edge=end]').value === '00:03.10'");

    // 變速。
    await page.key('=');
    assert.equal(await page.eval("document.querySelector('#rate').value"), '1.25');

    // 第 2 段起點往前：只提示，不改第 1 段；第一次通過要再確認。
    await page.key('j');
    await at(page, 2);
    await page.eval("(() => { const i = document.querySelector('#edges input[data-edge=start]'); i.focus(); i.value = '0:02.9'; i.dispatchEvent(new Event('input')); i.dispatchEvent(new Event('change')); i.blur(); })()");
    await page.wait("document.querySelector('[data-overlap]')?.textContent.includes('第 1 題重疊 0.2 秒')");
    await page.key('Enter');
    await page.wait("document.querySelector('#toast').textContent.includes('再按一次')");
    assert.equal(await current(page), segmentId(2));
    await page.key('k');
    await at(page, 1);
    assert.equal(await clock('end'), '00:03.10');
    await page.key('j');
    await at(page, 2);
    await page.click('[data-overlap] button');
    await page.wait("!document.querySelector('[data-overlap]')");

    // 第 3 段：T 接受建議結尾。
    await page.key('j');
    await at(page, 3);
    assert.match(await page.text('#tail'), /建議提前 1\.5 秒/);
    await page.key('t');
    await page.wait("document.querySelector('#edges input[data-edge=end]').value === '00:11.50'");
    assert.match(await page.text('#tail'), /已確認/);

    // 第 24 段跨兩個檔案。
    await page.eval("(() => { const s = document.querySelector('#find'); s.value = '#24'; s.dispatchEvent(new Event('input')); })()");
    await page.wait("document.querySelectorAll('#list .row').length === 1");
    await page.click('#list .row');
    await at(page, 24);
    assert.equal(await page.eval("document.querySelectorAll('#edges .part').length"), 2);
    await page.key('p');
    await page.wait("document.querySelector('#play').textContent === '暫停'");
    await stopped();
    assert.match(await page.text('#time'), /^00:0[23]\.\d+ \/ 00:03\.00　檔內 00:0[01]\./);

    await page.key('s', CTRL);
    await saved(page);
    assert.deepEqual([1, 2, 3].map((n) => segment(where.github, n).audio.parts[0]).map((p) => [p.start, p.end]), [[1.1, 2.9], [2.9, 9], [9, 11.5]]);
    assert.equal(segment(where.github, 24).audio.parts.length, 2);
    await page.close();
});

test('欄位：標籤、目錄、收入書稿、匿名，只用鍵盤', { skip }, async () => {
    const where = await site();
    const page = await start(where);
    await page.key('g');
    await page.wait("document.activeElement.tagName === 'INPUT'");
    await page.insert('双盘');
    await page.wait("document.querySelector('.pick li')?.textContent.includes('新增')");
    await page.key('Enter');
    await page.wait("document.querySelector('.pick li')?.textContent.includes('✓ 双盘')");
    await page.key('Escape');
    await page.wait("!document.querySelector('dialog')");
    assert.match(await page.text('#tags'), /双盘/);
    await page.key('c');
    await page.wait("document.querySelector('dialog')");
    await page.insert('雙盤');          // 繁體也找得到簡體節點
    await page.wait("document.querySelectorAll('.pick li').length === 2");      // 節點與「新增」
    await page.key('Enter');
    await page.wait("document.querySelector('#toc-path').textContent === '修心 › 双盘'");
    await page.key('m');
    await page.key('n');
    await page.key('s', CTRL);
    await saved(page);
    const seg = segment(where.github, 1);
    const tags = JSON.parse(where.github.read(TAGS)).tags;
    assert.deepEqual(seg.tags, [tags[0].id]);
    assert.equal(tags[0].name, '双盘');
    assert.deepEqual([seg.toc.new, seg.publish.in_book, seg.asker.anonymous], ['t-xiuxin-01', false, true]);
    assert.equal(where.github.history().length, 2);
    await page.close();
});

test('衝突對話框：顯示兩邊內容，依選擇儲存', { skip }, async () => {
    const where = await site();
    const page = await start(where);
    await setBook(page, '這台裝置改的');
    const path = pathOf(SESSIONS[0]);
    where.github.push({ [path]: edited(where.github.read(path), segmentId(1), (s) => { s.book.a = '另一台' + EVIL; }) });
    await page.key('s', CTRL);
    await page.wait("document.querySelector('dialog .conflict')");
    assert.match(await page.text('dialog'), /另一台/);
    assert.match(await page.text('dialog'), /這台裝置改的/);
    await page.key('Escape');
    await page.wait("!document.querySelector('dialog')");
    assert.equal(await page.text('#save'), '儲存（1）');
    await page.key('s', CTRL);
    await page.wait("document.querySelector('dialog .conflict')");
    await page.click('dialog input[value=mine]');
    await page.click('dialog .primary');
    await saved(page);
    assert.equal(segment(where.github, 1).book.a, '這台裝置改的');
    assert.equal(where.github.history().length, 3);
    assert.equal(await page.eval('window.hacked'), undefined);
    await page.close();
});

test('繁體預覽標示為預覽；選字建立例外', { skip }, async () => {
    const where = await site();
    const page = await start(where);
    await page.eval("(() => { const s = document.querySelector('#compare'); s.value = 'trad'; s.dispatchEvent(new Event('change')); })()");
    await page.wait("document.querySelector('#compare-a').textContent.includes('測試者')");
    assert.match(await page.text('#trad-note'), /預覽，以發布結果為準/);
    await page.eval(`(() => { const n = document.querySelector('#compare-a').firstChild; const i = n.data.indexOf('坐'); getSelection().setBaseAndExtent(n, i, n, i + 1); })()`);
    await page.click('#trad-fix');
    await page.wait("document.querySelector('dialog input')");
    await page.eval("document.querySelector('dialog input').select()");
    await page.insert('座');
    await page.key('Enter');
    await page.wait("document.querySelector('#compare-a').textContent.includes('座')");
    await page.key('s', CTRL);
    await saved(page);
    const [o] = segment(where.github, 1).trad_overrides;
    assert.deepEqual([o.field, o.auto, o.fixed], ['book.a', '坐', '座']);
    // 簡體改掉後，例外標示為失效。
    await setBook(page, '全部改寫');
    await page.wait("document.querySelector('#overrides').textContent.includes('已失效')");
    await page.close();
});

test('草稿寫不進去：持續警告、可繼續打字、照樣能儲存', { skip }, async () => {
    const where = await site();
    const page = await start(where);
    await page.eval(`(() => {
        const full = () => { throw new DOMException('full', 'QuotaExceededError'); };
        IDBObjectStore.prototype.put = full;
        Storage.prototype.setItem = full;
    })()`);
    await setBook(page, '寫不進去');
    await page.wait("document.querySelector('[data-key=draft]')?.textContent.includes('關閉分頁會遺失修改')");
    await page.insert('，仍可打字');
    await page.key('s', CTRL);
    await saved(page);
    assert.equal(segment(where.github, 1).book.a, '寫不進去，仍可打字');
    await page.close();
});

test('第二個分頁不會覆蓋第一個的草稿', { skip }, async () => {
    const where = await site();
    const page = await start(where);
    await setBook(page, '第一個分頁');
    const second = await chrome.open(where.page);
    await second.wait("document.body.textContent.includes('已在另一個分頁開啟')");
    await second.click('button');
    await ready(second);
    assert.equal(await second.eval("document.querySelector('#book-a').value"), '第一個分頁');
    await page.wait("document.body.textContent.includes('已在另一個分頁開啟')");
    await page.close();
    await second.close();
});

test('目錄、標籤、發布頁', { skip }, async () => {
    const where = await site();
    where.overlay.set('/qa2/build_manifest.json', JSON.stringify({ source_commit: where.github.first }));
    const page = await start(where);
    await page.wait("document.querySelector('#state').textContent.includes('已全部發布')");
    await page.click('[data-view=toc]');
    await page.click('[data-twist=t-xiaoye]');
    await page.click('[data-node=t-xiaoye-01]');
    await page.click('.segments input');
    await page.click('#segments-down');
    await page.wait(`document.querySelector('.segments .row-text').textContent.includes('测试者5')`);
    await page.click('.segments input');
    assert.equal(await page.text('#picked'), '已選 2 段');
    await page.click('#segments-move');
    await page.wait("document.querySelector('dialog')");
    await page.insert('双盘');
    await page.key('Enter');
    await page.wait("document.querySelector('#node-count').textContent.includes('：0 段')");
    await page.click('#node-rename');
    await page.wait("document.querySelector('dialog input')");
    await page.eval("document.querySelector('dialog input').select()");
    await page.insert('疾病與調理');
    await page.key('Enter');
    await page.wait("document.querySelector('[data-node=t-xiaoye-01]').textContent.includes('疾病與調理')");

    await page.click('[data-view=tags]');
    await page.click('#tag-new');
    await page.wait("document.querySelector('dialog input')");
    await page.insert('念佛');
    await page.key('Enter');
    await page.wait("document.querySelector('#tag-synonyms')");
    await page.click('#tag-synonyms');
    await page.insert('持名 佛号');
    await page.click('dialog .primary');
    await page.wait("document.querySelector('#view-tags').textContent.includes('同義：持名、佛号')");

    await page.key('s', CTRL);
    await saved(page);
    assert.equal(where.github.history().length, 2);
    await page.wait("document.querySelector('#state').textContent.includes('2 段尚未發布，目錄或標籤有變動')");
    await page.click('[data-view=publish]');
    await page.wait("document.querySelector('#view-publish').textContent.includes('有變動的檔案：tags.json、toc/new.json')");
    await page.click('#view-publish .plain button');
    await page.wait("!document.querySelector('#view-review').hidden");
    await page.close();
});

const toasted = (page, text) => page.wait(`document.querySelector('#toast').textContent.includes(${JSON.stringify(text)})`);
const noDialog = (page) => page.wait("!document.querySelector('dialog')");
const nodes = (page) => page.eval("JSON.stringify([...document.querySelectorAll('.node > span')].map((n) => n.textContent.replace(' ●', '')))").then(JSON.parse);

test('目錄頁：單列改位置、刪除時搬移、最上層增刪、復原、記住展開', { skip }, async () => {
    const where = await site();
    const page = await start(where);
    await page.click('[data-view=toc]');
    assert.deepEqual(await nodes(page), ['义理', '修心', '消业', '生活', '其他']);
    // 篩選：繁體也找得到，連同上層一起顯示。
    await page.click('#toc-find');
    await page.insert('雙盤');
    await page.wait("document.querySelectorAll('.node').length === 2");
    assert.deepEqual(await nodes(page), ['修心', '双盘']);
    await page.eval("(() => { const s = document.querySelector('#toc-find'); s.value = ''; s.dispatchEvent(new Event('input')); s.focus(); })()");
    // 鍵盤：↓ 到第三個，→ 展開並進入。
    for (const k of ['ArrowDown', 'ArrowDown', 'ArrowDown', 'ArrowRight', 'ArrowRight', 'Enter']) await page.key(k);
    await page.wait("document.querySelector('#node-path').textContent.includes('消业 › 疾病')");

    // 不勾選，直接改一段的位置。
    await page.click(`[data-move=${segmentId(4)}]`);
    await page.wait("document.querySelector('dialog')?.textContent.includes('目前位置：消业 › 疾病，第 1 段（共 2 段）')");
    await page.insert('冤親');
    await page.wait("document.querySelectorAll('.pick [role=option]').length === 2");    // 節點與「新增」
    assert.match(await page.text('.pick li small'), /消业 › 冤亲债主/);
    await page.key('Enter');
    await toasted(page, '已移到「消业 › 冤亲债主」，儲存後生效');
    await page.wait("document.querySelector('#node-count').textContent.includes('：1 段')");
    await page.wait(`document.activeElement.dataset.move === '${segmentId(5)}'`);

    // 有內容的節點：同一個對話框選好去處才能刪。
    await page.click('[data-node=t-xiaoye]');
    await page.click('#node-delete');
    await page.wait("document.querySelector('dialog')?.textContent.includes('有 2 個子節點（連同底下共 3 段）')");
    assert.equal(await page.eval("document.querySelector('dialog .go').disabled"), true);
    assert.equal(await page.eval("[...document.querySelectorAll('.pick li small')].some((s) => s.textContent.includes('消业'))"), false);
    await page.insert('修心');
    await page.key('Enter');
    await page.wait("document.querySelector('dialog .chosen').textContent === '已選：修心' && document.activeElement.matches('.go')");
    await page.key('Enter');
    await toasted(page, '並刪除「消业」');
    await noDialog(page);
    assert.deepEqual(await nodes(page), ['义理', '修心', '生活', '其他']);
    await page.click('[data-twist=t-xiuxin]');
    assert.deepEqual(await nodes(page), ['义理', '修心', '双盘', '疾病', '冤亲债主', '生活', '其他']);
    await page.click('#toast button');
    await toasted(page, '已復原');
    await page.wait("document.querySelector('#node-path').textContent.includes('消业')");
    assert.ok((await nodes(page)).includes('消业'));

    // 空的最上層：確認後直接刪；再從前面新增一個最上層。
    await page.click('[data-node=t-shenghuo]');
    await page.click('#node-delete');
    await page.wait("document.querySelector('dialog')?.textContent.includes('是空的')");
    await page.click('dialog .danger');
    await toasted(page, '已刪除「生活」');
    await page.click('[data-node=t-qita]');
    await page.click('#node-more');
    await page.click('#node-before');
    await page.wait("document.querySelector('dialog input')");
    await page.insert('法会');
    await page.key('Enter');
    await toasted(page, '已新增「法会」');
    // 一般節點升為最上層。
    await page.click('[data-node=t-xiaoye-02]');
    await page.click('#node-reparent');
    await page.insert('最上層');
    await page.key('Enter');
    await toasted(page, '已移到「冤亲债主」');
    await page.click('#toc-collapse');
    assert.deepEqual(await nodes(page), ['义理', '修心', '消业', '法会', '其他', '冤亲债主']);
    await page.click('[data-twist=t-xiaoye]');

    // 篇別選單跟著變；審稿畫面當場新增節點並放進去。
    await page.click('[data-view=review]');
    assert.equal(await page.eval("[...document.querySelector('#part').options].map((o) => o.text).join()"), '全部,义理,修心,消业,法会,其他,冤亲债主,未歸類');
    await page.key('c');
    await page.wait("document.querySelector('dialog')?.textContent.includes('目前位置：還沒有位置')");
    await page.insert('水陆');
    await page.key('Enter');
    await page.wait("document.querySelectorAll('dialog').length === 2");
    await page.insert('法会');
    await page.key('Enter');
    await toasted(page, '已移到「法会 › 水陆」，儲存後生效');
    await noDialog(page);
    assert.equal(await page.text('#toc-path'), '法会 › 水陆');
    assert.match(await page.text('#toc-moved'), /原本在：沒有位置，儲存後生效/);

    await page.key('s', CTRL);
    await saved(page);
    assert.equal(where.github.history().length, 2);
    const toc = JSON.parse(where.github.read(TOC)).nodes;
    const at = (title) => toc.find((n) => n.title === title);
    assert.equal(toc.some((n) => n.id === 't-shenghuo'), false);
    assert.deepEqual([at('冤亲债主').id, at('冤亲债主').parent, at('水陆').parent], ['t-xiaoye-02', null, at('法会').id]);
    assert.deepEqual([1, 4].map((n) => segment(where.github, n).toc.new), [at('水陆').id, 't-xiaoye-02']);
    assert.equal(await page.eval("document.querySelector('#toc-moved')"), null);
    await page.close();
    await sleep(300);
    const again = await chrome.open(where.page);
    await ready(again);
    await again.click('[data-view=toc]');
    assert.deepEqual(await nodes(again), ['义理', '修心', '消业', '疾病', '法会', '其他', '冤亲债主']);
    await again.close();
});

test('目錄頁拖曳：段落換節點與順序、節點換上層與順序；選節點時列出最近用過', { skip }, async () => {
    const where = await site();
    const page = await start(where);
    await page.click('[data-view=toc]');
    await page.click('#toc-expand');
    await page.click('[data-node=t-xiaoye-01]');
    // y 是放開時在目標列內的高度比例。
    const drag = (from, to, y) => page.eval(`(() => {
        const row = (s) => document.querySelector(s).closest('.row, .node-row');
        const data = new DataTransfer();
        const fire = (el, type, clientY = 0) => el.dispatchEvent(new DragEvent(type, { bubbles: true, cancelable: true, dataTransfer: data, clientY }));
        const a = row('${from}'), b = row('${to}'), r = b.getBoundingClientRect(), at = r.top + r.height * ${y};
        fire(a, 'dragstart');
        const taken = !fire(b, 'dragover', at);
        const mark = b.dataset.drop || '';
        fire(b, 'drop', at);
        if (a.isConnected) fire(a, 'dragend');
        return [taken, mark, document.querySelectorAll('[data-drop], .dragging').length].join();
    })()`);
    const seg = (n) => `[data-row=${segmentId(n)}]`;
    const order = () => page.eval("[...document.querySelectorAll('.segments .row')].map((r) => r.dataset.row).join()");

    assert.equal(await order(), [4, 5].map(segmentId).join());
    assert.equal(await drag(seg(4), seg(5), 0.9), 'true,after,0');
    await toasted(page, '已調整段落順序');
    assert.equal(await order(), [5, 4].map(segmentId).join());
    assert.equal(await drag(seg(4), '[data-node=t-xiuxin-01]', 0.5), 'true,in,0');
    await toasted(page, '已移到「修心 › 双盘」');
    assert.equal(await order(), segmentId(5));

    // 節點不能放進自己底下；可以排到別層，也可以放進別的節點。
    assert.equal(await drag('[data-node=t-xiaoye]', '[data-node=t-xiaoye-02]', 0.5), 'false,,0');
    assert.equal(await drag('[data-node=t-xiaoye-02]', '[data-node=t-yili]', 0.1), 'true,before,0');
    assert.equal((await nodes(page))[0], '冤亲债主');
    assert.equal(await drag('[data-node=t-shenghuo]', '[data-node=t-qita]', 0.5), 'true,in,0');
    await toasted(page, '現在在「其他 › 生活」');

    // 對話框列出最近用過的節點，按一下就完成。
    await page.click('[data-node=t-xiaoye-01]');
    await page.click(`[data-move=${segmentId(5)}]`);
    await page.wait("document.querySelector('dialog .pick li')");
    await page.insert('双盘');
    await page.key('Enter');
    await toasted(page, '已移到「修心 › 双盘」');
    await page.click('[data-node=t-xiuxin-01]');
    await page.click('[data-node=t-yili]');
    await page.click('[data-view=review]');
    await page.key('c');
    await page.wait("document.querySelector('dialog [data-recent=t-xiuxin-01]')");
    await page.click('dialog [data-recent=t-xiuxin-01]');
    await noDialog(page);
    assert.equal(await page.text('#toc-path'), '修心 › 双盘');

    await page.key('s', CTRL);
    await saved(page);
    const toc = JSON.parse(where.github.read(TOC)).nodes;
    const parent = (id) => toc.find((n) => n.id === id).parent;
    assert.deepEqual(['t-xiaoye-02', 't-shenghuo'].map(parent), [null, 't-qita']);
    assert.deepEqual([1, 4, 5].map((n) => segment(where.github, n).toc.new), Array(3).fill('t-xiuxin-01'));
    await page.close();
});

test('標籤頁：篩選、列出段落、刪除與合併後可復原', { skip }, async () => {
    const where = await site();
    const page = await start(where);
    const add = async (name) => {
        await page.click('#tag-new');
        await page.wait("document.querySelector('dialog input')");
        await page.insert(name);
        await page.key('Enter');
        await page.wait("document.querySelector('#tag-synonyms')");
        await page.click('dialog .primary');
        await noDialog(page);
    };
    const names = () => page.eval("[...document.querySelectorAll('.tag-row strong')].map((x) => x.textContent).join()");
    const act = (name, what) => page.eval(`[...document.querySelectorAll('.tag-row')].find((r) => r.querySelector('strong').textContent === '${name}').querySelector('[data-act=${what}]').click()`);
    await page.click('[data-view=tags]');
    await add('双盘');
    await add('念佛');
    await page.click('[data-view=review]');
    await page.key('j');
    await at(page, 2);
    await page.key('g');
    await page.wait("document.querySelector('dialog .pick li')");
    await page.insert('双盘');
    await page.key('Enter');
    await page.wait("document.querySelector('.pick li')?.textContent.includes('✓ 双盘')");
    await page.key('Escape');
    await noDialog(page);

    // 繁體也找得到；重畫後焦點仍在篩選欄。
    await page.click('[data-view=tags]');
    await page.click('#tag-find');
    await page.insert('雙盤');
    await page.wait("document.querySelectorAll('.tag-row').length === 1");
    assert.equal(await names(), '双盘');
    assert.equal(await page.eval('document.activeElement.id'), 'tag-find');
    // 刪除後復原，段落上的標籤也回來。
    await act('双盘', 'remove');
    await page.wait("document.querySelector('dialog .danger')");
    await page.click('dialog .danger');
    await toasted(page, '已刪除「双盘」');
    assert.equal(await names(), '');
    await page.click('#toast button');
    await page.wait("document.querySelector('.tag-row [data-act=show]')?.textContent === '1 段'");
    // 合併後復原。
    await act('双盘', 'merge');
    await page.wait("document.querySelector('dialog .pick li')");
    await page.insert('念佛');
    await page.key('Enter');
    await page.wait("document.querySelector('dialog')?.textContent.includes('原名稱留作同義詞')");
    await page.click('dialog .primary');
    await toasted(page, '「双盘」已併入「念佛」');
    await page.click('#toast button');
    await page.wait("document.querySelector('.tag-row strong')?.textContent === '双盘'");
    // 從段數跳到這些段落。
    await act('双盘', 'show');
    await page.wait("!document.querySelector('#view-review').hidden && document.querySelectorAll('#list .row').length === 1");
    assert.equal(await page.eval("document.querySelector('#find').value"), '#双盘');
    assert.equal(await current(page), segmentId(2));
    await page.close();
});

test('桌面：警告出現時，通過按鈕與目錄清單仍在畫面內', { skip }, async () => {
    const where = await site();
    const page = await chrome.open(where.page);        // 沒有權杖，頁首有警告
    await ready(page);
    const inside = (id) => page.eval(`(() => { const r = document.querySelector('${id}').getBoundingClientRect(); return r.height > 0 && r.bottom <= innerHeight + 1 && document.documentElement.scrollHeight <= innerHeight + 1; })()`);
    assert.ok(await inside('#approve'));
    await page.click('[data-view=toc]');
    assert.ok(await inside('#view-toc'));
    await page.close();
});

test('目錄兩邊同時改到存不進去：頁首說明並能當場修好', { skip }, async () => {
    const where = await site();
    const page = await start(where);
    await page.click('[data-view=toc]');
    await page.click('[data-node=t-yili]');
    await page.click('#node-delete');
    await page.click('dialog .danger');
    await noDialog(page);
    const doc = JSON.parse(where.github.read(TOC));
    doc.nodes.push({ id: 't-child', title: '新來的', parent: 't-yili', order: 1 });
    where.github.push({ [TOC]: write('toc', doc) });
    await page.key('s', CTRL);
    await page.wait("document.querySelector('[data-key=problem]')?.textContent.includes('沒有儲存')");
    await page.click('[data-key=problem] button');
    await page.wait("document.querySelector('[data-key=toc]')?.textContent.includes('你刪除的「义理」')");
    await page.click('[data-key=toc] button');
    await page.wait("!document.querySelector('[data-key=toc]')");
    assert.equal(await page.text('#save'), '儲存');
    assert.ok((await nodes(page)).includes('义理'));
    await page.close();
});

test('按住清單時重畫，不會吃掉這次點擊', { skip }, async () => {
    const where = await site();
    const page = await start(where);
    const spot = await page.eval("(() => { const r = document.querySelectorAll('#list .row')[2].getBoundingClientRect(); return { x: r.x + 40, y: r.y + 20 }; })()");
    const mouse = (type) => page.send('Input.dispatchMouseEvent', { type, ...spot, button: 'left', clickCount: 1 });
    await mouse('mousePressed');
    await page.eval("document.querySelector('#list').style.maxHeight = '300px'");
    await sleep(200);
    await mouse('mouseReleased');
    await at(page, 3);
    await page.wait("document.querySelector('#list .row.on')?.dataset.id === location.hash.slice(1)");
    await page.close();
});

test('375 px：各畫面與對話框都不會橫向溢出', { skip }, async () => {
    const where = await site();
    const page = await start(where, { width: 375, height: 740, mobile: true });
    const check = async (name) => assert.equal(await page.eval(overflow), JSON.stringify({ scroll: 0, bad: [] }), name);
    await check('書稿');
    assert.ok(await page.eval("document.querySelector('#book-q').getBoundingClientRect().top < innerHeight * 0.7"), '手機一打開就看得到書稿');
    await page.click('#pane-tabs [data-pane=verbatim]');
    await page.wait("document.querySelector('#verbatim-q-text').offsetParent");
    await check('口語稿');
    await page.click('#pane-tabs [data-pane=compare]');
    await check('對照');
    await page.click('#skip');
    await at(page, 2);
    await check('含長字串的段落');
    await page.click('#skip');
    await at(page, 3);
    await check('結尾建議');
    assert.ok(await page.eval("(() => { const r = document.querySelector('#approve').getBoundingClientRect(); return r.bottom <= innerHeight && r.height >= 44; })()"), '通過按鈕固定在畫面下方');
    await page.click('#queue-toggle');
    await page.wait("document.querySelector('#list .row')");
    await check('佇列');
    await page.click('#list .row');
    await at(page, 1);
    for (const [open, name] of [['#help', '說明'], ['#settings', '設定'], ['#toc-change', '選目錄'], ['#tag-add', '選標籤']]) {
        await page.click(open);
        await page.wait("document.querySelector('dialog')");
        await check(name);
        await page.key('Escape');
        await page.wait("!document.querySelector('dialog')");
    }
    for (const name of ['toc', 'tags', 'publish']) {
        await page.click(`[data-view=${name}]`);
        await page.wait(`document.querySelector('#view-${name}').children.length`);
        if (name === 'toc') {
            await page.click('#toc-expand');
            await page.click('[data-node=t-xiaoye-01]');
            for (const open of [`[data-move=${segmentId(4)}]`, '#node-delete', '#node-reparent']) {
                await page.click(open);
                await page.wait("document.querySelector('dialog .pick li')");
                await check(open);
                assert.equal(await page.eval(small('dialog')), '[]', open);
                await page.key('Escape');
                await page.wait("!document.querySelector('dialog')");
            }
            await page.click('#node-more');
            await page.wait("document.querySelector('#node-merge')");
            assert.equal(await page.eval(small('#view-toc')), '[]');
        }
        await check(name);
    }
    await page.close();
});

test('正式資料的速度', { skip }, async (t) => {
    const where = await site(readData());
    const times = {};
    const begin = performance.now();
    const page = await chrome.open(where.page);
    await page.wait("!document.querySelector('#segment').hidden", 120_000);
    times.首次可校對 = performance.now() - begin;
    await page.wait("document.querySelector('[data-key=index]')", 5000).catch(() => {});
    await page.wait("!document.querySelector('[data-key=index]')", 240_000);
    times.首次索引完成 = performance.now() - begin;
    await signIn(page);
    await page.wait("!document.querySelector('dialog')");
    const measure = (key) => page.eval(`(async () => {
        const out = [];
        for (let i = 0; i < 30; i++) {
            const was = location.hash;
            const begin = performance.now();
            document.dispatchEvent(new KeyboardEvent('keydown', { code: '${key}', key: 'j', bubbles: true }));
            while (location.hash === was) await new Promise((r) => setTimeout(r));
            await new Promise((r) => requestAnimationFrame(() => setTimeout(r)));
            out.push(performance.now() - begin);
            await new Promise((r) => setTimeout(r, 30));
        }
        return out.sort((a, b) => a - b);
    })()`);
    const moves = await measure('KeyJ');
    times.換段中位 = moves[15];
    times.換段最慢 = moves[29];
    await page.key('b');
    // 已有書稿的段落會先問是否取代。
    await page.wait("document.activeElement.id === 'book-a' || document.querySelector('dialog')");
    if (await page.eval("!!document.querySelector('dialog')")) await page.click('dialog .primary');
    await page.wait("document.activeElement.id === 'book-a'");
    const typing = await page.eval(`(() => {
        const box = document.querySelector('#book-a'); const out = [];
        for (let i = 0; i < 30; i++) { const begin = performance.now(); box.value += '字'; box.dispatchEvent(new Event('input')); out.push(performance.now() - begin); }
        return out.sort((a, b) => a - b);
    })()`);
    times.每次輸入中位 = typing[15];
    await page.close();
    await sleep(300);
    const second = performance.now();
    const again = await chrome.open(where.page);
    await ready(again);
    times.再次開啟 = performance.now() - second;
    await again.close();
    t.diagnostic(Object.entries(times).map(([k, v]) => `${k} ${v.toFixed(v < 20 ? 1 : 0)} ms`).join('，'));
    assert.ok(times.換段中位 < 300);
    assert.ok(times.每次輸入中位 < 50);
});
