// 分段播放。一段問答可能由多個區間組成，也可能跨兩個音檔；每個區間播到結束時間就停，再接下一個。
// Playlist 不碰 DOM，測試時換成假的 audio。
const NEAR = 0.6;       // 剩不到這麼多秒時改用計時器，timeupdate 的間隔（約 0.25 秒）會播過頭

export class Playlist {
    constructor(audio, changed = () => {}) {
        Object.assign(this, { audio, changed, parts: [], i: 0, state: 'idle', timer: null, run: 0, src: null });
        audio.addEventListener('timeupdate', () => this.watch());
        audio.addEventListener('playing', () => this.set('playing'));
        audio.addEventListener('waiting', () => { if (this.state === 'playing') this.set('loading'); });
        audio.addEventListener('pause', () => { if (this.state === 'playing') this.set('paused'); });
        audio.addEventListener('ended', () => { if (this.state !== 'idle') this.next(); });
        audio.addEventListener('error', () => { if (this.src) this.set('error'); });
    }

    set(state) {
        this.state = state;
        this.changed(this);
        if (state === 'playing') this.watch();
    }

    get length() { return this.parts.reduce((sum, p) => sum + p.end - p.start, 0); }

    get elapsed() {
        const before = this.parts.slice(0, this.i).reduce((sum, p) => sum + p.end - p.start, 0);
        const p = this.parts[this.i];
        if (!p) return 0;
        return before + (this.ready ? Math.max(0, Math.min(this.audio.currentTime, p.end) - p.start) : this.pending - p.start);
    }

    play(parts) {
        this.parts = parts;
        this.open(0, parts[0].start, true);
    }

    open(i, at, go) {
        clearTimeout(this.timer);
        const run = ++this.run, part = this.parts[i], { audio } = this;
        Object.assign(this, { i, pending: at, ready: false });
        const start = () => {
            if (run !== this.run) return;
            audio.currentTime = at;
            this.ready = true;
            if (!go) return this.set('paused');
            Promise.resolve(audio.play()).catch(() => { if (run === this.run && this.state === 'loading') this.set('paused'); });
        };
        audio.pause();
        this.set('loading');
        if (this.src !== part.url) {
            this.src = part.url;
            audio.src = part.url;
            audio.load();
        }
        if (audio.readyState >= 1) start();
        else audio.addEventListener('loadedmetadata', start, { once: true });
    }

    watch() {
        clearTimeout(this.timer);
        const part = this.parts[this.i];
        if (!part || !this.ready) return;
        const left = part.end - this.audio.currentTime;
        if (left <= 0.02) return this.next();
        if (left < NEAR && !this.audio.paused) this.timer = setTimeout(() => this.watch(), left * 1000 / (this.audio.playbackRate || 1));
        this.changed(this);
    }

    next() {
        if (this.i + 1 < this.parts.length) return this.open(this.i + 1, this.parts[this.i + 1].start, true);
        this.audio.pause();
        this.set('ended');
    }

    toggle() {
        if (this.state === 'playing' || this.state === 'loading') {
            if (!this.ready) this.run++;
            this.audio.pause();
            this.set('paused');
        } else if (this.state === 'paused' && this.ready) {
            this.set('loading');
            Promise.resolve(this.audio.play()).catch(() => this.set('paused'));
        } else if (this.parts.length) {
            this.open(this.state === 'paused' ? this.i : 0, this.state === 'paused' ? this.pending : this.parts[0].start, true);
        }
    }

    seek(seconds) {
        let left = Math.max(0, Math.min(seconds, this.length - 0.05));
        const go = this.state === 'playing' || this.state === 'loading' || this.state === 'ended';
        for (let i = 0; i < this.parts.length; i++) {
            const p = this.parts[i], size = p.end - p.start;
            if (left >= size && i + 1 < this.parts.length) { left -= size; continue; }
            if (i === this.i && this.ready && this.state !== 'ended') {
                this.audio.currentTime = p.start + left;
                return this.watch();
            }
            return this.open(i, p.start + left, go);
        }
    }

    stop() {
        this.run++;
        clearTimeout(this.timer);
        this.audio.pause();
        this.parts = [];
        this.set('idle');
    }
}

const clock = (s) => {
    const t = Math.max(0, Math.floor(s)), pad = (n) => String(n).padStart(2, '0');
    return (t >= 3600 ? `${Math.floor(t / 3600)}:${pad(Math.floor(t / 60) % 60)}` : Math.floor(t / 60)) + ':' + pad(t % 60);
};

// 以事件代理處理所有 .play，後來才載入的段落也適用
export function mountPlayer(ui, h) {
    const audio = new Audio();
    audio.preload = 'none';
    const saved = parseFloat(QA2.get('qa-volume'));
    audio.volume = saved >= 0 && saved <= 1 ? saved : 1;
    let active = null, bar = null, view = null, dragging = false;

    const list = new Playlist(audio, () => {
        if (!bar) return;
        const playing = list.state === 'playing' || list.state === 'loading';
        document.querySelectorAll('.play.on').forEach((b) => { if (b !== active || !playing) mark(b, false); });
        if (active && playing) mark(active, true);
        bar.dataset.state = list.state;
        view.toggle.setAttribute('aria-label', playing ? ui.pause : ui.play);
        const part = list.parts[list.i];
        if (!part) return;
        view.file.textContent = part.file;
        view.note.textContent = list.state === 'loading' ? ui.loading_audio : list.state === 'error' ? ui.audio_error
            : list.parts.length > 1 ? ui.part_of.replace('{i}', list.i + 1).replace('{n}', list.parts.length) : '';
        view.time.textContent = `${clock(list.elapsed)} / ${clock(list.length)}`;
        view.seek.max = list.length;
        if (!dragging) view.seek.value = list.elapsed;
    });

    function mark(button, on) {
        button.classList.toggle('on', on);
        const label = button.querySelector('.lbl');
        if (label) label.textContent = on ? ui.pause : ui.play;
    }

    function build() {
        const button = (cls, label, click, text = '') => h('button', { type: 'button', class: cls, 'aria-label': label, onclick: click }, text);
        view = {
            toggle: button('toggle', ui.pause, () => list.toggle()),
            file: h('button', { type: 'button', class: 'file', title: ui.goto_playing, onclick: () => active?.closest('.seg, .edge, .hit')?.scrollIntoView({ block: 'start' }) }),
            note: h('span', { class: 'state', role: 'status' }),
            time: h('span', { class: 'time' }),
            seek: h('input', { type: 'range', min: 0, step: 0.1, value: 0, 'aria-label': ui.seek }),
            volume: h('input', { type: 'range', class: 'volume', min: 0, max: 1, step: 0.05, value: audio.volume, 'aria-label': ui.volume }),
        };
        view.seek.addEventListener('input', () => { dragging = true; view.time.textContent = `${clock(view.seek.value)} / ${clock(list.length)}`; });
        view.seek.addEventListener('change', () => { dragging = false; list.seek(Number(view.seek.value)); });
        const mute = button('mute', ui.mute, () => { audio.muted = !audio.muted; mute.setAttribute('aria-pressed', audio.muted); });
        view.volume.addEventListener('input', () => {
            audio.volume = Number(view.volume.value);
            audio.muted = false;
            mute.setAttribute('aria-pressed', false);
            QA2.set('qa-volume', String(audio.volume));
        });
        bar = h('div', { class: 'player', role: 'region', 'aria-label': ui.play }, view.toggle,
            h('div', { class: 'info' }, h('div', { class: 'line' }, view.file, view.note, view.time), view.seek),
            button('skip', ui.back, () => list.seek(list.elapsed - 5), '−5'), button('skip', ui.forward, () => list.seek(list.elapsed + 5), '+5'),
            h('span', { class: 'sound' }, mute, view.volume),
            button('close', ui.stop, () => { list.stop(); active = null; bar.remove(); bar = null; document.body.classList.remove('playing'); }, '×'));
        document.body.append(bar);
        document.body.classList.add('playing');
    }

    document.addEventListener('click', (e) => {
        const button = e.target.closest?.('.play');
        if (!button) return;
        if (!bar) build();
        if (button === active && list.parts.length && list.state !== 'ended' && list.state !== 'error') return list.toggle();
        active = button;
        list.play(JSON.parse(button.dataset.parts).map(([file, start, end]) => ({ file, start, end, url: '../audio/' + encodeURIComponent(file) })));
    });
    return { list, reattach: (from, to) => { if (active === from) { active = to; list.changed(list); } } };
}
