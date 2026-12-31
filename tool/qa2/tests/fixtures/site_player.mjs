// 以假的 audio 驗證 assets/player.js 的 Playlist：每 0.1 秒前進一格，記錄真正播出的區間。
import { pathToFileURL } from 'node:url';

const { Playlist } = await import(pathToFileURL(`${process.argv[2]}/player.js`).href);

class FakeAudio extends EventTarget {
    constructor() {
        super();
        Object.assign(this, { currentTime: 0, paused: true, readyState: 0, playbackRate: 1, duration: 1000 });
    }
    load() {
        this.readyState = 0;
        this.currentTime = 0;
        queueMicrotask(() => { this.readyState = 1; this.emit('loadedmetadata'); });
    }
    async play() { this.paused = false; this.emit('playing'); }
    pause() { if (!this.paused) { this.paused = true; this.emit('pause'); } }
    emit(name) { this.dispatchEvent(new Event(name)); }
}

const settle = () => new Promise((r) => setTimeout(r));

async function heard(parts, act = () => {}) {
    const audio = new FakeAudio(), list = new Playlist(audio), out = [];
    list.play(parts);
    await settle();
    for (let step = 0; step < 400 && list.state !== 'ended' && list.state !== 'idle'; step++) {
        if (!audio.paused) {
            const at = audio.currentTime, last = out.at(-1);
            if (last && last[0] === audio.src && Math.abs(last[2] - at) < 0.001) last[2] = at + 0.1;
            else out.push([audio.src, at, at + 0.1]);
            audio.currentTime = at + 0.1;
            audio.emit('timeupdate');
        }
        act(list, step, audio);
        await settle();
    }
    clearTimeout(list.timer);
    return { state: list.state, elapsed: Math.round(list.elapsed * 10) / 10, heard: out.map(([src, a, b]) => [src, Math.round(a * 10) / 10, Math.round(b * 10) / 10]) };
}

const part = (url, start, end) => ({ url, file: url, start, end });
console.log(JSON.stringify({
    one: await heard([part('a', 10, 12)]),
    same_file: await heard([part('a', 10, 12), part('a', 20, 21)]),
    two_files: await heard([part('a', 30, 31), part('b', 0, 2)]),
    seek_over: await heard([part('a', 10, 12), part('b', 5, 7)], (list, step) => { if (step === 2) list.seek(3); }),
    seek_back: await heard([part('a', 10, 12), part('b', 5, 7)], (list, step) => { if (step === 25) list.seek(1); }),
    stopped: await heard([part('a', 10, 12)], (list, step) => { if (step === 4) list.stop(); }),
    paused: await heard([part('a', 10, 12)], (list, step) => { if (step === 4 || step === 9) list.toggle(); }),
}));
