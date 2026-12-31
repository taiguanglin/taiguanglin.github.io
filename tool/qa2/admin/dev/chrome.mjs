// 以 DevTools 協定操作本機 Chrome，只供測試使用，不需要任何套件。
import { spawn } from 'node:child_process';
import { existsSync, mkdtempSync, readFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

export const CHROME = process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const SHIFT = 8;
const CODES = {
    ' ': ['Space', 32], Enter: ['Enter', 13], Escape: ['Escape', 27], ArrowDown: ['ArrowDown', 40], ArrowUp: ['ArrowUp', 38], ArrowLeft: ['ArrowLeft', 37], ArrowRight: ['ArrowRight', 39],
    '[': ['BracketLeft', 219], ']': ['BracketRight', 221], ',': ['Comma', 188], '.': ['Period', 190], '-': ['Minus', 189], '=': ['Equal', 187], '?': ['Slash', 191, SHIFT],
};

export async function launch() {
    const folder = mkdtempSync(join(tmpdir(), 'qa2-admin-chrome-'));
    const child = spawn(CHROME, [
        '--headless=new', '--remote-debugging-port=0', `--user-data-dir=${folder}`, '--no-first-run', '--no-default-browser-check', '--mute-audio',
        '--disable-extensions', '--disable-background-networking', '--disable-gpu', '--autoplay-policy=user-gesture-required', 'about:blank',
    ], { stdio: 'ignore' });
    const file = join(folder, 'DevToolsActivePort');
    for (let i = 0; !existsSync(file) || !readFileSync(file, 'utf8').includes('\n'); i++) {
        if (i > 600) { child.kill(); throw new Error('Chrome 沒有啟動'); }
        await sleep(100);
    }
    const [port, path] = readFileSync(file, 'utf8').trim().split('\n');
    const socket = new WebSocket(`ws://127.0.0.1:${port}${path}`);
    await new Promise((done, fail) => { socket.onopen = done; socket.onerror = fail; });
    let last = 0;
    const waiting = new Map();
    const pages = new Map();
    socket.onmessage = ({ data }) => {
        const m = JSON.parse(data);
        if (m.id) {
            const { done, fail } = waiting.get(m.id);
            waiting.delete(m.id);
            if (m.error) fail(new Error(m.error.message)); else done(m.result);
        } else pages.get(m.sessionId)?.event(m);
    };
    const send = (method, params = {}, sessionId) => new Promise((done, fail) => {
        waiting.set(++last, { done, fail });
        socket.send(JSON.stringify({ id: last, method, params, sessionId }));
    });

    async function open(url, { width = 1400, height = 900, mobile = false, before = '' } = {}) {
        const { targetId } = await send('Target.createTarget', { url: 'about:blank' });
        const { sessionId } = await send('Target.attachToTarget', { targetId, flatten: true });
        const page = new Page((method, params) => send(method, params, sessionId), () => send('Target.closeTarget', { targetId }));
        pages.set(sessionId, page);
        for (const domain of ['Page', 'Runtime', 'Log', 'Network']) await page.send(domain + '.enable');
        await page.size(width, height, mobile);
        if (before) await page.send('Page.addScriptToEvaluateOnNewDocument', { source: before });
        await page.go(url);
        return page;
    }

    return {
        open,
        async close() {
            const gone = new Promise((done) => child.once('exit', done));
            await send('Browser.close').catch(() => {});
            await gone;
            rmSync(folder, { recursive: true, force: true, maxRetries: 10, retryDelay: 200 });
        },
    };
}

class Page {
    logs = [];
    urls = [];

    constructor(send, close) { Object.assign(this, { send, close }); }

    event({ method, params }) {
        if (method === 'Runtime.exceptionThrown') this.logs.push(params.exceptionDetails.exception?.description || params.exceptionDetails.text);
        if (method === 'Runtime.consoleAPICalled') this.logs.push(params.args.map((a) => a.value ?? a.description).join(' '));
        if (method === 'Log.entryAdded') this.logs.push(`${params.entry.text} ${params.entry.url || ''}`);
        if (method === 'Network.requestWillBeSent') this.urls.push(params.request.url);
    }

    size(width, height, mobile = false) { return this.send('Emulation.setDeviceMetricsOverride', { width, height, deviceScaleFactor: 1, mobile }); }
    go(url) { return this.send('Page.navigate', { url }); }

    async eval(expression) {
        const { result, exceptionDetails } = await this.send('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true, userGesture: true });
        if (exceptionDetails) throw new Error(exceptionDetails.exception?.description || exceptionDetails.text);
        return result.value;
    }

    async wait(expression, limit = 30_000) {
        const start = Date.now();
        for (;;) {
            const value = await this.eval(expression).catch(() => null);
            if (value) return value;
            if (Date.now() - start > limit) throw new Error(`等不到：${expression}\n${await this.eval('document.body.innerText.slice(0, 600)').catch(() => '')}\n${this.logs.join('\n')}`);
            await sleep(20);
        }
    }

    async key(key, modifiers = 0) {
        const [code, number, extra = 0] = CODES[key] || ['Key' + key.toUpperCase(), key.toUpperCase().charCodeAt(0)];
        const all = modifiers | extra | (/^[A-Z]$/.test(key) ? SHIFT : 0);
        const text = all & ~SHIFT || key.length > 1 ? (key === 'Enter' && !(all & ~SHIFT) ? '\r' : undefined) : key;
        const common = { key, code, windowsVirtualKeyCode: number, modifiers: all };
        await this.send('Input.dispatchKeyEvent', { type: text ? 'keyDown' : 'rawKeyDown', text, ...common });
        await this.send('Input.dispatchKeyEvent', { type: 'keyUp', ...common });
    }

    insert(text) { return this.send('Input.insertText', { text }); }

    async click(selector) {
        const at = await this.wait(`(() => { const e = document.querySelector(${JSON.stringify(selector)}); if (!e) return null; e.scrollIntoView({ block: 'center' }); const r = e.getBoundingClientRect(); return r.width && { x: r.x + r.width / 2, y: r.y + r.height / 2 }; })()`);
        for (const type of ['mousePressed', 'mouseReleased']) await this.send('Input.dispatchMouseEvent', { type, ...at, button: 'left', clickCount: 1 });
    }

    text(selector) { return this.eval(`document.querySelector(${JSON.stringify(selector)})?.innerText ?? null`); }
}
