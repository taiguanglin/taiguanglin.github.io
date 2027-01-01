// 以本機 Chrome（headless）實際開啟網站並操作一遍，量測版面、記錄主控台錯誤。
//   node tool/qa2/site/browser_check.mjs [網站目錄] [測試資料建出的網站目錄]
// 第二個目錄有 AI 稿、標籤與匿名段落，用來檢查正式資料還沒有的畫面。任何一項不符即結束碼 1。
//   SHOTS=目錄 node tool/qa2/site/browser_check.mjs …　　只截圖供人看，不檢查
import { spawn } from 'node:child_process';
import { createReadStream, existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, statSync, writeFileSync } from 'node:fs';
import { createServer } from 'node:http';
import { tmpdir } from 'node:os';
import { extname, join, normalize, resolve } from 'node:path';

const REPO = resolve(import.meta.dirname, '../../..');
const site = resolve(process.argv[2] || join(REPO, 'tool/qa2/build/site'));
const sample = process.argv[3] && resolve(process.argv[3]);
const CHROME = process.env.CHROME || ['/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', '/usr/bin/google-chrome', '/usr/bin/chromium'].find(existsSync);
const SIZES = { 手機: [375, 812, true], 桌面: [1280, 900, false] };
const TYPES = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json',
    '.txt': 'text/plain; charset=utf-8', '.webp': 'image/webp', '.opus': 'audio/ogg', '.woff2': 'font/woff2', '.ico': 'image/x-icon' };

let failed = 0, passed = 0;
function check(ok, name, detail = '') {
    ok ? passed++ : failed++;
    if (!ok || detail) console.log(`${ok ? '通過' : '未過'}　${name}${detail === '' ? '' : '　' + (typeof detail === 'string' ? detail : JSON.stringify(detail))}`);
}

// ---- 網站：/qa2/ 是建置結果，其餘（音檔、字型）取自 repo ----

function locate(path) {
    for (const [mount, root] of [['/qa2/', site], ['/sample/', sample]]) {
        if (root && path.startsWith(mount)) return join(root, path.slice(mount.length) || 'index.html');
    }
    return join(REPO, path === '/' ? 'index.html' : path);
}
const server = createServer((request, reply) => {
    const file = locate(normalize(decodeURIComponent(new URL(request.url, 'http://x').pathname)));
    if (!existsSync(file) || !statSync(file).isFile()) { reply.writeHead(404); return reply.end(); }
    const size = statSync(file).size, range = /bytes=(\d+)-(\d*)/.exec(request.headers.range || '');
    const from = range ? Number(range[1]) : 0, to = range?.[2] ? Number(range[2]) : size - 1;
    reply.writeHead(range ? 206 : 200, { 'content-type': TYPES[extname(file)] || 'application/octet-stream', 'content-length': to - from + 1,
        'accept-ranges': 'bytes', ...(range && { 'content-range': `bytes ${from}-${to}/${size}` }) });
    if (!size) return reply.end();
    createReadStream(file, { start: from, end: to }).on('error', () => reply.destroy()).pipe(reply);
});
await new Promise((r) => server.listen(0, '127.0.0.1', r));
const origin = `http://127.0.0.1:${server.address().port}`;

// ---- Chrome DevTools Protocol ----

const profile = mkdtempSync(join(tmpdir(), 'qa2-chrome-'));
const chrome = spawn(CHROME, ['--headless=new', '--remote-debugging-port=0', `--user-data-dir=${profile}`, '--mute-audio', '--no-first-run',
    '--autoplay-policy=no-user-gesture-required', 'about:blank'], { stdio: ['ignore', 'ignore', 'pipe'] });
const address = await new Promise((done, fail) => {
    let text = '';
    chrome.stderr.on('data', (d) => { text += d; const m = /ws:\/\/\S+/.exec(text); if (m) done(m[0]); });
    chrome.on('exit', () => fail(new Error('Chrome 沒有啟動：' + text)));
});
const socket = new WebSocket(address);
await new Promise((r) => { socket.onopen = r; });
let serial = 0;
const waiting = new Map(), listeners = new Map();
socket.onmessage = ({ data }) => {
    const m = JSON.parse(data);
    if (m.id) { const [ok, no] = waiting.get(m.id); waiting.delete(m.id); m.error ? no(new Error(m.error.message)) : ok(m.result); }
    else listeners.get(m.sessionId)?.(m.method, m.params);
};
const send = (method, params = {}, sessionId) => new Promise((ok, no) => {
    waiting.set(++serial, [ok, no]);
    socket.send(JSON.stringify({ id: serial, method, params, sessionId }));
});
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

class Tab {
    static async open([width, height, mobile], { script = true, dark = false } = {}) {
        const tab = new Tab();
        tab.problems = [];
        tab.bytes = 0;
        tab.context = (await send('Target.createBrowserContext')).browserContextId;
        const { targetId } = await send('Target.createTarget', { url: 'about:blank', browserContextId: tab.context });
        tab.session = (await send('Target.attachToTarget', { targetId, flatten: true })).sessionId;
        listeners.set(tab.session, (method, p) => {
            if (method === 'Runtime.exceptionThrown') tab.problems.push(p.exceptionDetails.exception?.description || p.exceptionDetails.text);
            if (method === 'Runtime.consoleAPICalled' && ['error', 'warning'].includes(p.type)) tab.problems.push(p.args.map((a) => a.value ?? a.description).join(' '));
            if (method === 'Log.entryAdded' && p.entry.level === 'error') tab.problems.push(`${p.entry.text} ${p.entry.url || ''}`);
        });
        const run = (m, p) => send(m, p, tab.session);
        tab.run = run;
        for (const domain of ['Page', 'Runtime', 'Log', 'Network']) await run(domain + '.enable');
        await run('Emulation.setDeviceMetricsOverride', { width, height, deviceScaleFactor: 1, mobile });
        await run('Emulation.setTouchEmulationEnabled', { enabled: mobile });
        await run('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-color-scheme', value: dark ? 'dark' : 'light' }] });
        // 非中文語系時不自動換語言，才能指定要看哪一頁
        await run('Network.setUserAgentOverride', { userAgent: 'qa2-check', acceptLanguage: 'en' });
        if (!script) await run('Emulation.setScriptExecutionDisabled', { value: true });
        return tab;
    }
    async eval(expression) {
        const r = await this.run('Runtime.evaluate', { expression: `(async () => (${expression}))()`, awaitPromise: true, returnByValue: true, userGesture: true });
        if (r.exceptionDetails) throw new Error(`${expression}: ${r.exceptionDetails.exception?.description}`);
        return r.result.value;
    }
    async until(expression, name = expression, ms = 20000) {
        for (const end = Date.now() + ms; Date.now() < end; await sleep(60)) {
            const value = await this.eval(expression).catch(() => null);      // 換頁途中會失敗
            if (value) return value;
        }
        check(false, `等不到 ${name}`, await this.eval('location.href').catch(() => ''));
        return null;
    }
    async go(path, ready = 'true') {
        await this.run('Page.navigate', { url: 'about:blank' });
        await this.run('Page.navigate', { url: origin + path });
        return this.until(`location.href !== 'about:blank' && document.readyState === 'complete' && (${ready})`, path);
    }
    // 真的按在畫面上，才分得出按到的是標題還是空白處
    async press(x, y) {
        for (const type of ['mousePressed', 'mouseReleased']) await this.run('Input.dispatchMouseEvent', { type, x, y, button: 'left', clickCount: 1 });
    }
    async key(key, text) {
        await this.run('Input.dispatchKeyEvent', { type: 'keyDown', key, code: key, windowsVirtualKeyCode: { Enter: 13, Escape: 27 }[key], text });
        await this.run('Input.dispatchKeyEvent', { type: 'keyUp', key, code: key });
    }
    click(selector) { return this.eval(`document.querySelector(${JSON.stringify(selector)}).click()`); }
    async close(name) {
        check(!this.problems.length, `${name} 主控台`, this.problems.length ? this.problems.slice(0, 5) : '');
        await send('Target.disposeBrowserContext', { browserContextId: this.context });
    }
}

// 超出畫面右緣的元素；放在可捲動容器裡的不算
const LAYOUT = `(() => {
    const w = innerWidth, out = [];
    for (const el of document.querySelectorAll('body *')) {
        const r = el.getBoundingClientRect();
        if (!r.width || !el.checkVisibility({ visibilityProperty: true }) || (r.right <= w + 0.5 && r.left >= -0.5)) continue;
        let p = el.parentElement;
        while (p && !/auto|scroll|hidden/.test(getComputedStyle(p).overflowX)) p = p.parentElement;
        if (!p) out.push(el.tagName + '.' + el.className);
    }
    const small = [...document.querySelectorAll('button, select, input:not([type=range]):not([type=checkbox])')]
        .filter((b) => { const r = b.getBoundingClientRect(); return b.checkVisibility({ visibilityProperty: true }) && r.height < 32 && !b.matches('.file'); }).map((b) => b.className || b.textContent);
    return { page: document.documentElement.scrollWidth, view: w, out: out.slice(0, 5), small: small.slice(0, 5) };
})()`;
async function layout(tab, name) {
    const r = await tab.eval(LAYOUT);
    check(r.page <= r.view && !r.out.length, `${name} 沒有橫向溢出`, r.page <= r.view && !r.out.length ? '' : r);
    check(!r.small.length, `${name} 按鈕大小`, r.small.length ? r.small : '');
}

const read = (root, path) => JSON.parse(readFileSync(join(root, path), 'utf8'));
const manifest = read(site, 'build_manifest.json');
const sections = manifest.pages.filter((p) => /^t-/.test(p) && !p.includes('_trad'));
const busy = sections.map((p) => [readFileSync(join(site, p), 'utf8').split('<article').length, p]).sort((a, b) => b[0] - a[0])[0][1];
const legacy = read(site, 'data/legacy.json').filter((x) => x[4].length > 60)[0][0];
const SEGS = `document.querySelectorAll('.seg').length`;
const PAGES = {
    'index.html': `document.querySelector('.toc a')`, 'index_trad.html': `document.querySelector('.toc a')`,
    [busy]: SEGS, [busy.replace('.html', '_trad.html')]: SEGS,
    'view.html#legacy': `document.querySelectorAll('.toc li').length > 12`, [`view.html#legacy=${legacy}`]: SEGS,
    'view_trad.html#date': `document.querySelectorAll('.toc a').length > 200`, 'view_trad.html#date=2024-12-09-wechat': `${SEGS} && document.querySelector('.edge')`,
    'view.html#bookmarks': `document.querySelector('#app .lede')`, 'search.html': `document.querySelector('#app .lede')`,
    'search.html?q=双盘腿痛': `document.querySelectorAll('.hit').length === 10`, 'search_trad.html?q=地臧经': `document.querySelector('.hint a')`,
};

async function pages(size, name) {
    const tab = await Tab.open(size);
    for (const [path, ready] of Object.entries(PAGES)) {
        await tab.go('/qa2/' + path, ready);
        await layout(tab, `${name} ${path}`);
    }
    await tab.eval(`document.querySelector('.settings').open = true`);
    await layout(tab, `${name} 閱讀設定`);
    await tab.eval(`document.querySelector('.settings').open = false`);
    await tab.eval(`document.querySelector('.filters').open = true`);
    await tab.until(`document.querySelector('.filters select')`);
    await layout(tab, `${name} 篩選`);
    // 最大字級、最寬
    await tab.eval(`(QA2.set('fontStep', '4'), QA2.set('contentWidth', '1000'))`);
    await tab.go('/qa2/' + busy, SEGS);
    await layout(tab, `${name} 最大字級`);
    await tab.close(name);
}

async function reading() {
    const tab = await Tab.open(SIZES.手機);
    await tab.go('/qa2/' + busy, SEGS);
    const id = await tab.eval(`[...document.querySelectorAll('.seg')].slice(3).find((x) => x.dataset.shown === 'book').id`);

    // 靜態頁與瀏覽器組出的段落必須相同
    const differ = await tab.eval(`(async () => {
        const v = new URL(document.querySelector('script[type=module]').src).search;
        const m = await import('./assets/render.js' + v);
        const old = [...document.querySelectorAll('.seg')];
        const rows = await m.records(old.map((x) => Number(x.dataset.n))), tags = await m.tagNames();
        return { of: old.length, bad: rows.map((r, i) => [m.segment(r, 'book', tags).outerHTML, old[i].outerHTML.replace(' aria-pressed="false"', '')]).filter(([a, b]) => a !== b).slice(0, 1)
            .map(([a, b]) => { let k = 0; while (a[k] === b[k]) k++; return [a.slice(k - 40, k + 60), b.slice(k - 40, k + 60)]; })[0] };
    })()`.replace("'./assets/", `'${origin}/qa2/assets/`));
    check(differ.of > 5 && !differ.bad, '靜態頁與資料檔組出的段落相同', differ.bad || `${differ.of} 段`);

    await tab.eval(`document.getElementById('${id}').scrollIntoView()`);
    const before = await tab.eval(`[document.getElementById('${id}').getBoundingClientRect().top, document.getElementById('${id}').dataset.shown]`);
    check(before[1] === 'book' && !await tab.eval(`document.querySelector('[data-mode]')`), '預設書稿，沒有總開關');

    // 以前存在裝置裡的設定與整頁的 ?mode= 不再影響顯示
    const others = `[...document.querySelectorAll('.seg')].filter((x) => x.id !== '${id}').map((x) => x.dataset.shown).join()`;
    const rest = await tab.eval(others), shown = `document.getElementById('${id}').dataset.shown`;
    await tab.eval(`QA2.set('qa2-mode', 'verbatim')`);
    for (const query of ['', '?mode=auto', '?mode=verbatim']) {
        await tab.go(`/qa2/${busy}${query}`, SEGS);
        await sleep(200);
        check(await tab.eval(shown) === 'book' && await tab.eval(others) === rest, `舊設定不影響顯示（${query || '存在裝置裡'}）`);
    }
    // 分享口語稿的連結只換指向的那一段；換簡繁時保留
    await tab.go(`/qa2/s.html?mode=verbatim#${id}`, `document.querySelector('.seg.target')`);
    await tab.until(`${shown} === 'verbatim'`, '連結打開口語稿');
    check(await tab.eval(others) === rest, '分享口語稿的連結只換那一段');
    await tab.click('a.lang');
    await tab.until(`location.pathname.endsWith('/${busy}') && document.querySelector('.seg.target') && ${shown} === 'verbatim'`, '換簡繁保留口語稿');
    await tab.eval(`QA2.set('tgl-lang', 'trad')`);

    // 單段切換：只換這一段，按鈕留在原位，焦點不丟
    await tab.go(`/qa2/${busy}`, SEGS);
    const button = `document.getElementById('${id}').querySelector('.flip')`;
    check(await tab.eval(`Math.abs(${button}.getBoundingClientRect().right - ${button}.parentElement.getBoundingClientRect().right) < 1`), '書稿與口語稿的切換靠右');
    check(await tab.eval(`(() => { const b = ${button}, cs = getComputedStyle(b), n = b.querySelector('.now').getBoundingClientRect(); const want = b.getBoundingClientRect().right - parseFloat(cs.paddingRight) - parseFloat(getComputedStyle(b, '::after').width) - parseFloat(getComputedStyle(b, '::before').width); return Math.abs(n.right - want) < 2; })()`), '書稿與口語稿文字靠右貼近⇄');
    check(await tab.eval(`(() => { const b = ${button}, cs = getComputedStyle(b), n = b.querySelector('.now').getBoundingClientRect(); const want = b.getBoundingClientRect().left + parseFloat(cs.borderLeftWidth) + parseFloat(cs.paddingLeft); return Math.abs(n.left - want) < 2; })()`), '文字左邊不預留「口語稿」的空白');
    for (const want of ['verbatim', 'book', 'verbatim', 'book']) {
        const spot = await tab.eval(`(${button}.scrollIntoView({ block: 'center' }), ${button}.getBoundingClientRect().top)`);
        await tab.eval(`${button}.click()`);
        await tab.until(`${shown} === '${want}'`, `單段切到 ${want}`);
        const moved = await tab.eval(`${button}.getBoundingClientRect().top`) - spot;
        check(Math.abs(moved) < 3 && await tab.eval(`document.activeElement === ${button}`), `單段切到 ${want} 時按鈕不動`, `差 ${moved.toFixed(1)} px`);
    }
    check(await tab.eval(others) === rest && !await tab.eval('location.search'), '單段切換不影響其他段落與網址');

    // 日期正序與倒序：會記住，同一天的段落維持原順序
    const read = `[...document.querySelectorAll('.seg')].map((x) => [x.dataset.day.slice(0, 10), x.id])`;
    const turned = (rows) => [...new Set(rows.map((r) => r[0]))].reverse().flatMap((d) => rows.filter((r) => r[0] === d));
    const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
    const oldest = await tab.eval(read);
    check(new Set(oldest.map((r) => r[0])).size > 1 && oldest.every((r, i) => !i || oldest[i - 1][0] <= r[0]), '預設日期正序');
    await tab.run('Emulation.setDeviceMetricsOverride', { width: 1280, height: 900, deviceScaleFactor: 1, mobile: false });
    check(await tab.eval(`(([a, b]) => b.top < a.bottom && b.left > a.right)(['.head h1', '.head .order'].map((x) => document.querySelector(x).getBoundingClientRect()))`), '寬螢幕上標題與日期排序同一行');
    check(await tab.eval(`Math.abs(document.querySelector('.head .order').getBoundingClientRect().right - document.querySelector('.head').getBoundingClientRect().right) < 1`), '寬螢幕上日期排序靠右');
    check(await tab.eval(`document.querySelector('.crumbs').getBoundingClientRect().bottom <= document.querySelector('h1').getBoundingClientRect().top`), '標題沒有蓋住上方路徑');
    await tab.run('Emulation.setDeviceMetricsOverride', { width: SIZES.手機[0], height: SIZES.手機[1], deviceScaleFactor: 1, mobile: true });
    await tab.click('[data-order="desc"]');
    check(same(await tab.eval(read), turned(oldest)), '日期倒序');
    await tab.go(`/qa2/${busy}`, SEGS);
    check(same(await tab.eval(read), turned(oldest)) && await tab.eval(`document.querySelector('[data-order="desc"]').getAttribute('aria-pressed')`) === 'true', '重新開啟後仍是倒序');
    const old = await tab.eval(`fetch('data/legacy.json').then((r) => r.json()).then((rows) => rows.find((r) => r[4].length > 40)[0])`);
    await tab.go(`/qa2/view.html#legacy=${old}`, SEGS);
    const newest = await tab.eval(read);
    check(newest.every((r, i) => !i || newest[i - 1][0] >= r[0]), '原 12 章也是倒序');
    await tab.click('[data-order="asc"]');
    await tab.until(`document.querySelector('.seg') && document.querySelector('.seg').id !== '${newest[0][1]}'`, '原 12 章換回正序');
    const again = await tab.eval(read);
    check(again.every((r, i) => !i || again[i - 1][0] <= r[0]) && again[0][0] < newest[0][0], '原 12 章換回正序');
    await tab.go(`/qa2/${busy}`, SEGS);
    check(same(await tab.eval(read), oldest), '換回正序後順序與原本相同');

    await tab.click(`[id="${id}"] .mark`);
    await tab.go('/qa2/view.html#bookmarks', SEGS);
    check(await tab.eval(`document.querySelector('.seg').id`) === id, '書籤');

    await tab.go(`/qa2/s.html#${id}`, `document.querySelector('.seg.target')`);
    check((await tab.eval('location.pathname')).endsWith(busy.replace('.html', '_trad.html')), '分享連結到目前所在頁面');
    const top = await tab.eval(`document.querySelector('.target').getBoundingClientRect().top - document.querySelector('.top').getBoundingClientRect().bottom`);
    check(top >= 0 && top < 60, '段落停在導覽列下方', `距離 ${top.toFixed(0)} px`);
    await tab.click('a.lang');
    await tab.until(`location.pathname.endsWith('/${busy}') && document.querySelector('.seg.target')`, '切換簡體');
    check(await tab.eval(`document.querySelector('.target').id`) === id, '切換簡繁停在同一段');

    await tab.go('/qa2/s.html#question-000000000000', `document.getElementById('app').textContent.length > 8`);
    check(await tab.eval(`location.pathname`) === '/qa2/s.html', '不存在的段落有說明');
    const [edge] = Object.entries(JSON.parse(readFileSync(join(REPO, 'qa2_data/legacy_redirects.json'), 'utf8')).anchors).find(([, to]) => to.includes('#'));
    await tab.go(`/qa2/s.html#${edge}`, `document.querySelector('.edge.target')`);
    check(await tab.eval(`document.querySelector('.edge.target') !== null`), '舊錨點指向開場或收場');

    await tab.eval(`(QA2.set('darkMode', 'true'), QA2.apply())`);
    const color = () => tab.eval(`getComputedStyle(document.body).backgroundColor`);
    const dark = await color();
    await tab.go('/qa2/index.html');
    check(dark === 'rgb(29, 20, 24)' && await color() === dark, '深色模式會記住');
    await tab.close('閱讀');

    // 滑鼠移到「書稿」文字本身才變成按鈕（左邊預留空白不算）；首頁序言預設收合
    const desk = await Tab.open(SIZES.桌面);
    await desk.go('/qa2/' + busy, SEGS);
    const words = `[...document.querySelectorAll('[id="${id}"] .flip span')].filter((x) => x.checkVisibility({ visibilityProperty: true })).map((x) => x.textContent).join()`;
    const spot = await desk.eval(`(() => { const b = document.querySelector('[id="${id}"] .flip'); b.scrollIntoView({ block: 'center' }); const r = b.getBoundingClientRect(); const t = b.querySelector('.now').getBoundingClientRect(); const gap = parseFloat(getComputedStyle(b, '::before').width); return { blank: [r.x + 4, r.y + r.height / 2], gap: [t.right + gap / 2, t.y + t.height / 2], text: [t.x + t.width / 2, t.y + t.height / 2] }; })()`);
    const idle = await desk.eval(words);
    await desk.run('Input.dispatchMouseEvent', { type: 'mouseMoved', x: spot.blank[0], y: spot.blank[1] });
    await sleep(150);
    check(idle === '书稿' && await desk.eval(words) === '书稿', '滑鼠移到文字前面的空白處不會變成切換按鈕', `${idle} → ${await desk.eval(words)}`);
    await desk.run('Input.dispatchMouseEvent', { type: 'mouseMoved', x: spot.gap[0], y: spot.gap[1] });
    await sleep(150);
    check(idle === '书稿' && await desk.eval(words) === '切换成口语稿', '滑鼠移到文字與 ⇄ 之間的空白處仍維持切換按鈕', `${idle} → ${await desk.eval(words)}`);
    await desk.run('Input.dispatchMouseEvent', { type: 'mouseMoved', x: spot.text[0], y: spot.text[1] });
    await sleep(150);
    check(idle === '书稿' && await desk.eval(words) === '切换成口语稿', '滑鼠移到「書稿」文字上變成切換按鈕', `${idle} → ${await desk.eval(words)}`);
    await desk.press(spot.text[0], spot.text[1]);
    await desk.until(`document.getElementById('${id}').dataset.shown === 'verbatim'`, '滑鼠按下切換');
    await desk.go('/qa2/index.html');
    const folded = await desk.eval(`document.querySelector('.preface p').checkVisibility()`);
    await desk.click('.preface summary');
    check(!folded && await desk.eval(`document.querySelector('.preface p').checkVisibility()`), '首頁序言預設收合，點擊展開');
    await layout(desk, '序言');
    await desk.close('桌面閱讀');
}

async function searching() {
    const tab = await Tab.open(SIZES.手機);
    await tab.go('/qa2/index.html');
    await tab.eval(`(document.querySelector('.find input').value = '雙盤', document.querySelector('.find').requestSubmit())`);
    await tab.until(`document.querySelectorAll('.hit').length === 10`);
    await tab.click('.more');
    await tab.until(`document.querySelectorAll('.hit').length === 20`);
    const marked = await tab.eval(`[...document.querySelectorAll('.hit')].filter((x) => x.querySelector('mark')?.textContent === '双盘').length`);
    check(marked === 20, '搜尋結果標示原文', `${marked}／20`);
    const all = await tab.eval(`parseInt(document.querySelector('[role=status]').textContent.match(/\\d+/)[0])`);
    await tab.eval(`document.querySelector('.filters').open = true`);
    await tab.until(`document.querySelector('.filters select')`);
    await tab.eval(`(() => { const s = document.querySelector('.filters [name=source]'); s.value = 'wechat'; s.dispatchEvent(new Event('change', { bubbles: true })); })()`);
    await tab.until(`location.search.includes('source=wechat') && document.querySelector('.hit')`);
    await sleep(300);
    const some = await tab.eval(`[parseInt(document.querySelector('[role=status]').textContent.match(/\\d+/)[0]), [...document.querySelectorAll('.hit .from')].every((a) => a.href.includes('wechat'))]`);
    check(some[0] > 0 && some[0] < all && some[1], '來源篩選', `${all} → ${some[0]} 段`);
    await tab.eval('history.back()');
    await tab.until(`!location.search.includes('source') && document.querySelector('.hit')`);
    const id = await tab.eval(`document.querySelector('.hit').dataset.id`);
    await tab.click('.hit a.open');
    await tab.until(`document.querySelector('.seg.target')`);
    check(await tab.eval(`document.querySelector('.target').id`) === id, '點結果到該段落');
    await tab.go('/qa2/search.html?q=地臧经', `document.querySelector('.hint a')`);
    await tab.click('.hint a');
    await tab.until(`document.querySelector('#app').dataset.ready === '地藏经' && document.querySelectorAll('.hit').length === 10`);
    check(!await tab.eval(`document.querySelector('.hint')`), '點建議詞重新搜尋');
    await tab.go('/qa2/search.html?q=<img src=x onerror=alert(1)>', `document.querySelector('#app').dataset.ready`);
    check(!await tab.eval(`document.querySelector('main img')`), '查詢文字不會變成 HTML');
    await tab.close('搜尋');
}

async function playing() {
    if (!existsSync(join(REPO, 'audio'))) return console.log('略過　播放（本機沒有 audio/）');
    const tab = await Tab.open(SIZES.手機);
    await tab.go('/qa2/view.html#date=2024-12-09-wechat', SEGS);
    const pick = `[...document.querySelectorAll('.seg .play')].find((b) => new Set(JSON.parse(b.dataset.parts).map((p) => p[0])).size > 1)`;
    await tab.until(`(${pick} || (document.querySelector('.more')?.click(), null))`, '跨檔的段落');
    const parts = await tab.eval(`JSON.parse(${pick}.dataset.parts)`);
    // 攔下頁面建立的 Audio，才看得到播放位置
    await tab.eval(`(() => { const play = HTMLMediaElement.prototype.play; HTMLMediaElement.prototype.play = function () { window.heard = this; return play.call(this); }; })()`);
    await tab.eval(`${pick}.click()`);
    await tab.until(`document.querySelector('.player')?.dataset.state === 'playing'`, '開始播放', 40000);
    await layout(tab, '播放器');
    const at = await tab.eval(`heard.currentTime`);
    check(at >= parts[0][1] - .1 && at < parts[0][1] + 8, '從起點播放', `${at.toFixed(1)} 秒，起點 ${parts[0][1]}`);
    const jump = (left) => tab.eval(`(() => { const s = document.querySelector('.player input'); s.value = s.max - ${left}; s.dispatchEvent(new Event('change')); })()`);
    const tail = parts.slice(1).reduce((sum, p) => sum + p[2] - p[1], 0);
    await jump(tail + 1);
    await tab.until(`decodeURIComponent(heard.src).endsWith(${JSON.stringify(parts[1][0])}) && document.querySelector('.player').dataset.state === 'playing'`, '接到第二個音檔', 40000);
    const next = await tab.eval(`heard.currentTime`);
    check(next >= parts[1][1] - .1 && next < parts[1][1] + 8, '第一段結束後接第二個音檔', `${next.toFixed(1)} 秒，起點 ${parts[1][1]}`);
    await jump(1);
    await tab.until(`document.querySelector('.player').dataset.state === 'ended'`, '播放結束', 40000);
    const end = await tab.eval(`heard.currentTime`);
    check(Math.abs(end - parts.at(-1)[2]) < .35, '停在結束時間', `${end.toFixed(2)} 秒，終點 ${parts.at(-1)[2]}`);
    // 抽屜開著時播放器仍在最上面、可以操作
    await tab.click('.toc-open');
    await tab.until(DRAWER, '播放中打開目錄');
    await sleep(300);
    const covered = await tab.eval(`[...document.querySelectorAll('.player button, .player input')].filter((b) => b.checkVisibility()).map((b) => {
        const r = b.getBoundingClientRect(), hit = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2);
        return hit?.closest('.player') ? '' : (b.className || b.tagName) + ' ← ' + (hit?.className || hit?.tagName); }).filter(Boolean)`);
    check(!covered.length, '目錄抽屜不擋住播放器', covered.length ? covered : '');
    await tab.eval('history.back()');
    await tab.until(`!${DRAWER}`);
    await tab.click('.player .close');
    check(!await tab.eval(`document.querySelector('.player')`), '關閉播放器');
    await tab.close('播放');
}

async function plain() {
    const tab = await Tab.open(SIZES.手機, { script: false });
    await tab.run('Page.navigate', { url: `${origin}/qa2/${busy}` });
    await sleep(1500);
    const { root } = await tab.run('DOM.getDocument', { depth: 0 });
    const ids = (await tab.run('DOM.querySelectorAll', { nodeId: root.nodeId, selector: '.seg .a' })).nodeIds;
    const boxes = await Promise.all(ids.slice(0, 5).map((nodeId) => tab.run('DOM.getBoxModel', { nodeId })));
    check(ids.length > 5 && boxes.every((b) => b.model.height > 20), '停用 JavaScript 仍可閱讀', `${ids.length} 段`);
    const hidden = await tab.run('DOM.querySelector', { nodeId: root.nodeId, selector: '.flip' });
    check(await tab.run('DOM.getBoxModel', { nodeId: hidden.nodeId }).then(() => false, () => true), '停用 JavaScript 時不顯示無作用的按鈕');

    await tab.run('Page.navigate', { url: `${origin}/qa2/index.html` });
    await sleep(1000);
    const page = (await tab.run('DOM.getDocument', { depth: 0 })).root.nodeId;
    const first = (await tab.run('DOM.querySelector', { nodeId: page, selector: '.toc details' })).nodeId;
    const summary = (await tab.run('DOM.querySelector', { nodeId: first, selector: 'summary' })).nodeId;
    const isOpen = async () => (await tab.run('DOM.getAttributes', { nodeId: first })).attributes.includes('open');
    const quad = (await tab.run('DOM.getBoxModel', { nodeId: summary })).model.content, seen = [await isOpen()];
    for (let i = 0; i < 2; i++) { await tab.press(quad[0] + 6, quad[1] + 20); await sleep(200); seen.push(await isOpen()); }
    check(seen.join() === 'false,true,false', '停用 JavaScript 仍可展開與收合目錄');
    await tab.close('停用 JavaScript');
}

// ---- 目錄 ----

const DRAWER = `document.documentElement.classList.contains('drawer')`;
const fresh = read(site, 'data/new.json');
const inner = new Set(fresh.map((x) => x[1]));
const up = (key) => { const x = fresh.find((y) => y[0] === key); return x[1] ? [...up(x[1]), x[1]] : []; };
// 最深、有段落、簡繁不同的一節
const deep = fresh.filter((x) => !inner.has(x[0]) && x[4].length > 2 && x[2] !== x[3]).sort((a, b) => up(b[0]).length - up(a[0]).length)[0];
const opened = `[...document.querySelectorAll('.toc details[open]')].map((d) => d.dataset.key)`;
// 某一列：標題中央、標題與段數之間的空白處、是否看得到
const spot = (key) => `(() => {
    const el = document.querySelector('.toc [data-key="${key}"]'), row = el.querySelector(':scope > summary') || el, t = row.querySelector('.t');
    const r = row.getBoundingClientRect(), a = t.getBoundingClientRect(), s = row.querySelector('small').getBoundingClientRect();
    return { title: [a.x + a.width / 2, a.y + a.height / 2], blank: [(a.right + s.x) / 2, a.y + a.height / 2], arrow: [r.x + 10, a.y + a.height / 2] };
})()`;
const SHIFT = `new Promise((done) => { let sum = 0; new PerformanceObserver((l) => l.getEntries().forEach((e) => { sum += e.value; })).observe({ type: 'layout-shift', buffered: true }); setTimeout(() => done(sum), 400); })`;

async function directory(size, name) {
    const tab = await Tab.open(size), top = fresh.filter((x) => !x[1]).map((x) => x[0]);
    await tab.go('/qa2/index.html', `document.querySelector('.toc a')`);
    check(!(await tab.eval(opened)).length, `${name} 目錄預設只列大篇`);
    const same = await tab.eval(`(async () => {
        const v = new URL(document.querySelector('script[type=module]').src).search, m = await import('${origin}/qa2/assets/toc.js' + v);
        const [tools, tree] = await m.build('new');
        return [tree.innerHTML === document.querySelector('.toc').innerHTML, tools.innerHTML === document.querySelector('.toc-tools').innerHTML];
    })()`);
    check(same.every(Boolean), `${name} 首頁目錄與資料檔組出的相同`, same.every(Boolean) ? '' : same);

    // 按空白處與箭頭是展開收合，不換頁
    for (const [where, want] of [['blank', 1], ['arrow', 0], ['blank', 1]]) {
        await tab.press(...(await tab.eval(spot(top[0])))[where]);
        await sleep(120);
        check((await tab.eval(opened)).length === want && (await tab.eval('location.pathname')).endsWith('/index.html'), `${name} 按${where === 'blank' ? '空白處' : '箭頭'}${want ? '展開' : '收合'}`);
    }
    await tab.eval(`document.querySelector('.toc summary').focus()`);
    await tab.key('Enter', '\r');
    check(!(await tab.eval(opened)).length, `${name} 鍵盤 Enter 收合`);

    await tab.click('[data-all=open]');
    check((await tab.eval(opened)).length === inner.size - 1, `${name} 全部展開`, `${inner.size - 1} 個`);
    const small = await tab.eval(`[...document.querySelectorAll('.toc .row, .toc summary, .toc-tools input, .toc-tools button')].map((x) => [x.getBoundingClientRect().height, x.textContent]).filter(([y]) => y < 44)`);
    check(!small.length, `${name} 目錄每一列至少 44 px`, small.length ? small.slice(0, 3) : '');
    const thin = await tab.eval(`[...document.querySelectorAll('.toc .t')].filter((t) => t.getClientRects().length && t.getBoundingClientRect().height > 100).map((t) => t.textContent)`);
    check(!thin.length, `${name} 目錄標題沒有被擠成窄欄`, thin.length ? thin.slice(0, 3) : '');
    await layout(tab, `${name} 目錄全部展開`);
    const gap = await tab.eval(`(async () => {
        const s = document.querySelector('.toc summary');
        scrollTo(0, s.getBoundingClientRect().top + scrollY + 600);
        await new Promise((r) => setTimeout(r, 100));
        return s.getBoundingClientRect().top - document.querySelector('.top').getBoundingClientRect().bottom;
    })()`);
    check(Math.abs(gap) <= 1, `${name} 黏住的篇名貼齊導覽列`, `差 ${gap.toFixed(1)} px`);
    await tab.click('[data-all=""]');
    check(!(await tab.eval(opened)).length, `${name} 全部收合`);

    // 記住展開狀態；首繪就是展開的，畫面不跳
    const chain = up(deep[0]);
    for (const key of chain) await tab.eval(`document.querySelector('.toc [data-key="${key}"] > summary').click()`);
    await tab.go('/qa2/index.html', `document.querySelector('.toc a')`);
    check((await tab.eval(opened)).join() === chain.join(), `${name} 記住展開狀態`);
    const shift = await tab.eval(SHIFT);
    check(shift < .01, `${name} 首頁首繪不跳動`, shift.toFixed(4));

    // 進入某一節，返回時還在原來的位置
    await tab.eval(`document.querySelector('.toc [data-key="${deep[0]}"]').scrollIntoView({ block: 'center' })`);
    const y = await tab.eval('scrollY');
    await tab.press(...(await tab.eval(spot(deep[0]))).title);
    await tab.until(`location.pathname.endsWith('/${deep[0]}.html') && ${SEGS}`, '按標題進入該節');
    await tab.eval('history.back()');
    await tab.until(`location.pathname.endsWith('/index.html') && document.readyState === 'complete'`);
    await sleep(300);
    const back = await tab.eval('scrollY');
    check(Math.abs(back - y) < 3 && (await tab.eval(opened)).join() === chain.join(), `${name} 返回時在原位`, `${y} → ${back}`);

    // 篩選：簡繁都找得到，清空後還原
    const type = (q) => tab.eval(`(() => { const i = document.querySelector('.toc-tools input'); i.value = ${JSON.stringify(q)}; i.dispatchEvent(new Event('input')); })()`);
    const found = `[...document.querySelectorAll('.toc mark')].map((m) => m.closest('[data-key]').dataset.key)`;
    for (const q of [deep[2], deep[3]]) {
        await type(q);
        await tab.until(`${found}.includes('${deep[0]}')`, `篩選 ${q}`);
        check(await tab.eval(`document.querySelector('.toc [data-key="${deep[0]}"]').checkVisibility() && document.querySelectorAll('.toc li:not([hidden])').length < 40`), `${name} 篩選「${q}」`, await tab.eval(`document.querySelector('.toc-tools [role=status]').textContent`));
    }
    await type('沒有這個東西');
    await tab.until(`document.querySelector('.toc-tools [role=status] a')`, '篩選不到');
    await type('');
    await tab.until(`!document.querySelector('.toc li[hidden], .toc mark')`, '清空篩選');
    check((await tab.eval(opened)).join() === chain.join(), `${name} 清空篩選後還原`);
    for (const [page, q] of [['view.html#legacy', '禪定'], ['view.html#date', '2024年12月']]) {
        await tab.go('/qa2/' + page, `document.querySelector('.toc a')`);
        check(!(await tab.eval(opened)).length, `${name} ${page} 預設收合`);
        await type(q);
        await tab.until(`document.querySelector('.toc [data-key]').checkVisibility && document.querySelector('.toc li[hidden]')`, `${page} 篩選`);
        check(/\d/.test(await tab.eval(`document.querySelector('.toc-tools [role=status]').textContent`)), `${name} ${page} 篩選「${q}」`);
        await layout(tab, `${name} ${page} 篩選`);
    }

    // 閱讀頁：自動展開到目前這一節並捲到看得見的地方
    const here = `(() => {
        const a = document.querySelector('#toc [aria-current]'), box = document.querySelector('#toc .toc')?.getBoundingClientRect(), r = a?.getBoundingClientRect();
        return !!a && a.closest('[data-key]').dataset.key === '${deep[0]}' && a.checkVisibility({ visibilityProperty: true }) && r.top >= box.top && r.bottom <= box.bottom && r.left >= 0;
    })()`;
    const path = `/qa2/${deep[0]}.html`;
    await tab.go(path, SEGS);
    if (!size[2]) {
        await tab.until(here, `${name} 側欄標示目前這一節`);
        const moved = await tab.eval(SHIFT);
        check(moved < .01, `${name} 閱讀頁首繪不跳動`, moved.toFixed(4));
        await layout(tab, `${name} 側欄`);
        await tab.click('.side-close');
        check(!await tab.eval(`document.getElementById('toc').checkVisibility()`), `${name} 側欄可關閉`);
        await tab.go(path, SEGS);
        check(!await tab.eval(`document.getElementById('toc').checkVisibility()`), `${name} 側欄記住已關閉`);
        await tab.click('.toc-open');
        await tab.until(here, `${name} 側欄重新打開`);
    } else {
        const length = await tab.eval('history.length'), read = () => tab.eval('scrollY');
        await tab.eval('scrollTo(0, 500)');
        const at = await read();
        const shut = { 'Esc': () => tab.key('Escape'), '點外面': () => tab.press(size[0] - 15, 400), '返回鍵': () => tab.eval('history.back()'), '關閉鈕': () => tab.click('.side-close') };
        for (const [how, close] of Object.entries(shut)) {
            await tab.click('.toc-open');
            await tab.until(`${DRAWER} && ${here}`, `打開抽屜（${how}）`);
            await sleep(260);
            if (how === 'Esc') await layout(tab, `${name} 抽屜`);
            await close();
            await tab.until(`!${DRAWER}`, `${how}關閉抽屜`);
            check(await tab.eval('location.pathname') === path && await read() === at && await tab.eval(`document.activeElement.className.includes('toc-open') && !document.querySelector('main').inert`), `${name} ${how}關閉抽屜，內文位置不動`);
        }
        check(await tab.eval('history.length') <= length + 1, `${name} 開關抽屜不堆積紀錄`);
        // 從抽屜換到別節，返回時回到原本那一節
        await tab.click('.toc-open');
        await tab.until(`${DRAWER} && ${here}`);
        const other = await tab.eval(`(() => { const a = [...document.querySelectorAll('#toc a.row')].find((x) => x.checkVisibility() && !x.ariaCurrent); a.click(); return a.dataset.key; })()`);
        await tab.until(`location.pathname.endsWith('/${other}.html') && document.readyState === 'complete' && !${DRAWER}`, '從抽屜換節');
        await tab.eval('history.back()');
        await tab.until(`location.pathname === '${path}' && document.readyState === 'complete'`, '返回原本那一節');
        await sleep(200);
        check(!await tab.eval(DRAWER), `${name} 從抽屜換節後返回，抽屜是關的`);
    }
    await tab.go(`/qa2/view.html#legacy=${legacy}`, SEGS);
    if (size[2]) await tab.click('.toc-open');
    await tab.until(`document.querySelector('#toc [data-toc=legacy] [aria-current]')?.checkVisibility({ visibilityProperty: true })`, `${name} 原 12 章也有側欄或抽屜`);
    await tab.close(`${name} 目錄`);
}

// ---- 截圖 ----

async function shots(dir) {
    mkdirSync(dir, { recursive: true });
    for (const [name, size] of Object.entries({ mobile: SIZES.手機, desktop: SIZES.桌面 })) for (const dark of [false, true]) {
        const tab = await Tab.open(size, { dark });
        const save = async (what) => {
            await sleep(350);
            const { data } = await tab.run('Page.captureScreenshot', { format: 'png' });
            writeFileSync(join(dir, `${name}-${dark ? 'dark' : 'light'}-${what}.png`), Buffer.from(data, 'base64'));
        };
        const type = (q) => tab.eval(`(() => { const i = document.querySelector('.toc-tools input'); i.value = '${q}'; i.dispatchEvent(new Event('input')); })()`);
        await tab.go('/qa2/index_trad.html', `document.querySelector('.toc a')`);
        await save('1-index');
        await tab.eval(`(document.querySelectorAll('.toc details').forEach((d, i) => { d.open = i < 3; }), document.querySelector('.toc').scrollIntoView())`);
        await save('2-index-open');
        await type('消业');
        await tab.until(`document.querySelector('.toc mark')`);
        await save('3-index-filter');
        await tab.go(`/qa2/${deep[0]}_trad.html`, SEGS);
        await save('4-section');
        if (size[2]) await tab.click('.toc-open');
        await tab.until(`document.querySelector('#toc [aria-current]')`);
        await save('5-section-toc');
        await tab.go('/qa2/view_trad.html#date', `document.querySelector('.toc a')`);
        await tab.eval(`document.querySelectorAll('.toc details').forEach((d, i) => { d.open = i < 2; })`);
        await save('6-date');
        await tab.go('/qa2/view_trad.html#legacy', `document.querySelector('.toc a')`);
        await save('7-legacy');
        await tab.close(name);
    }
}

async function samples() {
    if (!sample) return console.log('略過　AI 稿、標籤、匿名（沒有給第二個目錄）');
    const tab = await Tab.open(SIZES.手機), q = (n) => 'question-' + n.toString(16).padStart(12, '0');
    const badge = (n) => tab.eval(`(() => { const el = document.getElementById('${q(n)}'); return [el.dataset.shown, el.querySelector('.badge').className.replace(' flip', '')]; })()`);
    await tab.go('/sample/t-one-a.html?mode=book', `document.getElementById('${q(2)}')?.dataset.shown === 'book'`);
    check(await tab.eval(`document.getElementById('${q(2)}').querySelector('.badge .now').textContent`) === '书稿', 'AI 稿只標「書稿」');
    await layout(tab, 'AI 稿');
    await tab.go('/sample/t-one-b.html?mode=book', `document.querySelector('.badge-wait')`);
    check((await badge(3)).join() === 'verbatim,badge badge-wait', '檢查未通過的 AI 稿顯示口語稿');
    check(!await tab.eval(`document.getElementById('${q(3)}').querySelector('.flip')`), '只有口語稿的段落沒有切換鈕');
    await tab.go('/sample/t-one-a.html', `document.getElementById('${q(2)}')`);
    check((await badge(2)).join() === 'book,badge badge-ai', 'AI 稿預設顯示');
    await tab.click(`[id="${q(2)}"] .flip`);
    await tab.until(`document.getElementById('${q(2)}').dataset.shown === 'verbatim'`, '單段切到口語稿');
    check((await badge(2))[1].includes('badge-verbatim'), '單段切到口語稿時標示跟著換');
    await layout(tab, '單段切換');
    await tab.go('/sample/search.html?q=内心清净为止', `document.querySelector('.hit')`);
    check(await tab.eval(`document.querySelector('.hit .badge-ai') !== null && !document.querySelector('.hit a.open').href.includes('mode=')`), '搜尋結果顯示 AI 稿');
    await tab.go('/sample/search.html?q=念到心里面清净', `document.querySelector('.hit')`);
    check(await tab.eval(`document.querySelector('.hit a.open').href.includes('mode=verbatim')`), '只在口語稿找到的結果，連結會打開口語稿');
    await tab.go('/sample/search.html?q=未通过检查的整理稿', `document.querySelector('#app').dataset.ready`);
    check(!await tab.eval(`[...document.querySelectorAll('.hit, .hint')].some((x) => x.textContent.includes('未通过检查的整理稿'))`), '搜不到檢查未通過的 AI 稿');
    await tab.go('/sample/view.html#tags', `document.querySelectorAll('a.tag').length === 2`);
    await tab.click('a.tag');
    await tab.until(`${SEGS} === 2`, '一個標籤');
    await tab.eval(`document.querySelectorAll('.tags a.tag')[1].click()`);
    await tab.until(`${SEGS} === 1`, '兩個標籤的交集');
    check(await tab.eval(`document.querySelector('.seg').id`) === q(1), '標籤取交集');
    check(!await tab.eval(`document.querySelector('main script, main img')`), '內文的 HTML 只當文字');
    await layout(tab, '標籤');
    await tab.go(`/sample/s.html#${q(4)}`, `document.querySelector('.seg.target')`);
    check((await tab.eval(`document.querySelector('.target .q').textContent`)).startsWith('匿名：'), '匿名段落');
    await tab.go(`/sample/s.html#${q(6)}`, `document.querySelector('.seg.target')`);
    check((await tab.eval('location.hash')).startsWith('#date='), '沒有目錄位置的段落可由分享連結開啟');
    await tab.close('測試資料');
}

try {
    if (process.env.SHOTS) await shots(resolve(process.env.SHOTS));
    else {
        for (const [name, size] of Object.entries(SIZES)) { await pages(size, name); await directory(size, name); }
        for (const step of [reading, searching, playing, plain, samples]) await step();
    }
} catch (error) {
    check(false, '執行中斷', error.stack);
} finally {
    socket.close();
    chrome.removeAllListeners('exit');
    const gone = new Promise((r) => chrome.on('exit', r));
    chrome.kill();
    await gone;
    server.closeAllConnections();
    server.close();
    rmSync(profile, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 });
}
console.log(failed ? `未過 ${failed} 項` : `全部通過（${passed} 項）`);
process.exit(failed ? 1 : 0);
