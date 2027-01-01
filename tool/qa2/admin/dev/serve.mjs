// 本機試用伺服器，只聽 127.0.0.1。
//
//   node tool/qa2/admin/dev/serve.mjs [--port 8010]
//
// 一律接假 GitHub（mock_github.mjs），以工作樹的 qa2_data/ 為初始內容；儲存只改記憶體。
// 權杖輸入 test-token。
import { createReadStream, existsSync, readFileSync, readdirSync, statSync } from 'node:fs';
import { createServer } from 'node:http';
import { extname, join, normalize, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { MockGitHub } from './mock_github.mjs';

export const REPO = resolve(fileURLToPath(new URL('../../../../', import.meta.url)));
const TYPES = {
    '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.css': 'text/css; charset=utf-8',
    '.json': 'application/json; charset=utf-8', '.webp': 'image/webp', '.opus': 'audio/ogg',
};
const PAGES = ['/tool/qa2/admin/', '/qa2_admin/'];

export function readData(root = REPO) {
    const files = new Map([['index.html', '<!doctype html>\n']]);
    for (const name of readdirSync(join(root, 'qa2_data'), { recursive: true })) {
        if (name.endsWith('.json')) files.set('qa2_data/' + name, readFileSync(join(root, 'qa2_data', name), 'utf8'));
    }
    return files;
}

// 8 kHz 8-bit 靜音 WAV，測試時代替音檔。
export function silence(seconds) {
    const size = seconds * 8000;
    const out = Buffer.alloc(44 + size, 128);
    out.write('RIFF', 0); out.writeUInt32LE(36 + size, 4); out.write('WAVEfmt ', 8); out.writeUInt32LE(16, 16);
    out.writeUInt16LE(1, 20); out.writeUInt16LE(1, 22); out.writeUInt32LE(8000, 24); out.writeUInt32LE(8000, 28);
    out.writeUInt16LE(1, 32); out.writeUInt16LE(8, 34); out.write('data', 36); out.writeUInt32LE(size, 40);
    return out;
}

function sendRange(request, response, size, type, open) {
    const range = /^bytes=(\d*)-(\d*)$/.exec(request.headers.range || '');
    let from = 0;
    let to = size - 1;
    if (range) {
        from = range[1] ? Number(range[1]) : size - Number(range[2]);
        to = range[1] && range[2] ? Math.min(Number(range[2]), to) : to;
    }
    if (from > to && size) { response.writeHead(416, { 'Content-Range': `bytes */${size}` }).end(); return; }
    response.writeHead(range ? 206 : 200, {
        'Content-Type': type, 'Content-Length': size ? to - from + 1 : 0, 'Accept-Ranges': 'bytes', 'Cache-Control': 'no-cache',
        ...(range ? { 'Content-Range': `bytes ${from}-${to}/${size}` } : {}),
    });
    if (!size || request.method === 'HEAD') response.end();
    else open(from, to, response);
}

// overlay：網址路徑 → 文字或 Buffer，優先於磁碟上的檔案；值為 null 代表明確 404、
// 不回退磁碟（讓測試不受工作樹中是否已有發布產物影響）。audio：代替所有 .opus 的 Buffer。
export async function serve({ port = 0, github, overlay = new Map(), audio = null, log = [] }) {
    const server = createServer(async (request, response) => {
        const url = new URL(request.url, 'http://local');
        const path = decodeURIComponent(url.pathname);
        log.push(request.url);
        if (path.startsWith('/__api/')) {
            const chunks = [];
            for await (const chunk of request) chunks.push(chunk);
            const result = github.handle({
                method: request.method, path: url.pathname.slice('/__api'.length) + url.search,
                headers: request.headers, body: chunks.length ? Buffer.concat(chunks).toString('utf8') : '',
            });
            if (result.drop) { request.socket.destroy(); return; }
            response.writeHead(result.status, { 'Content-Type': 'application/json; charset=utf-8', ...result.headers }).end(JSON.stringify(result.body));
            return;
        }
        if (PAGES.some((p) => path === p + 'js/api_root.js')) {
            response.writeHead(200, { 'Content-Type': TYPES['.js'], 'Cache-Control': 'no-cache' }).end("export const API_ROOT = location.origin + '/__api';\nexport const MOCK = true;\n");
            return;
        }
        const type = TYPES[extname(path)] || 'application/octet-stream';
        if (overlay.has(path) && overlay.get(path) === null) { response.writeHead(404).end(); return; }
        const given = overlay.get(path) ?? (audio && path.endsWith('.opus') ? audio : null);
        if (given !== null) {
            const data = Buffer.from(given);
            sendRange(request, response, data.length, audio && given === audio ? 'audio/wav' : type, (a, b, r) => r.end(data.subarray(a, b + 1)));
            return;
        }
        // /qa2_admin/ 上線前不存在，這裡直接對應到原始位置，用來確認兩處的路徑都能用。
        let file = normalize(join(REPO, path.replace(/^\/qa2_admin\//, '/tool/qa2/admin/')));
        if (!file.startsWith(REPO)) { response.writeHead(403).end(); return; }
        if (path.endsWith('/')) file = join(file, 'index.html');
        if (!existsSync(file) || !statSync(file).isFile()) { response.writeHead(404).end(); return; }
        sendRange(request, response, statSync(file).size, TYPES[extname(file)] || type, (start, end, r) => createReadStream(file, { start, end }).pipe(r));
    });
    await new Promise((done) => server.listen(port, '127.0.0.1', done));
    return { server, origin: `http://127.0.0.1:${server.address().port}`, close: () => { server.closeAllConnections(); server.close(); } };
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
    const at = process.argv.indexOf('--port');
    const { origin } = await serve({ port: at > 0 ? Number(process.argv[at + 1]) : 8010, github: new MockGitHub(readData()) });
    console.log(`${origin}/tool/qa2/admin/　（權杖：test-token；儲存只寫進記憶體）`);
}
