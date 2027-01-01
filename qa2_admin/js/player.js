// 播放一段（可能分成多個區間、跨檔）。時間一律是該檔案內的秒數。
//
// 用兩個 <audio>：一個播放，另一個先把下一段的檔案與位置準備好，換段時直接對調。

const AHEAD = 0.03;     // 提早這麼多停止，避免下一個字的開頭漏出來

export class Player {
    #active = new Audio();
    #spare = new Audio();
    #url;
    #run = [];              // 這次要播的 { part, file, start, end }
    #at = 0;
    #real = false;          // 這次播的是目前的起訖（不是試聽建議值或前後延伸）
    #frame = 0;
    #seeking = 0;

    parts = [];
    playing = false;
    played = false;         // 這一段播過
    heardEnd = false;       // 目前的結尾聽完了
    rate = 1;

    constructor({ url, onChange = () => {}, onTime = () => {}, onError = () => {} }) {
        this.#url = url;
        Object.assign(this, { onChange, onTime, onError });
        for (const audio of [this.#active, this.#spare]) {
            audio.preload = 'auto';
            audio.preservesPitch = true;
            audio.addEventListener('ended', () => audio === this.#active && this.playing && this.#next());
            audio.addEventListener('timeupdate', () => audio === this.#active && this.#tick());
            audio.addEventListener('error', () => audio === this.#active && this.#failed());
            // 耳機拔除、來電等外部暫停。
            audio.addEventListener('pause', () => audio === this.#active && this.playing && !this.#seeking && !audio.ended && this.pause());
        }
    }

    load(parts) {
        this.pause();
        this.parts = parts;
        this.played = this.heardEnd = false;
        this.#run = this.#range();
        this.#at = 0;
        const first = parts[0];
        if (first) {
            if (this.#spare.dataset.file === first.file) [this.#active, this.#spare] = [this.#spare, this.#active];
            this.#aim(this.#active, first.file, first.start);
        }
        this.onChange();
        this.onTime();
    }

    // 起訖微調後更新，不打斷播放。
    update(parts) {
        const last = (list) => list.at(-1)?.end;
        if (last(parts) !== last(this.parts)) this.heardEnd = false;
        const here = this.position;
        this.parts = parts;
        if (this.#real || !this.playing) {
            this.#run = this.#range();
            this.#at = Math.min(here.part, Math.max(0, parts.length - 1));
        }
        this.onTime();
    }

    prepare(part) {
        if (part) this.#aim(this.#spare, part.file, part.start);
    }

    #aim(audio, file, time) {
        if (audio.dataset.file !== file) {
            audio.dataset.file = file;
            audio.src = this.#url(file);
        }
        if (Math.abs(audio.currentTime - time) > 0.005) audio.currentTime = time;
        audio.playbackRate = audio.defaultPlaybackRate = this.rate;
    }

    #range() { return this.parts.map((p, part) => ({ part, ...p })); }

    get position() {
        const step = this.#run[this.#at];
        return { part: step?.part ?? 0, time: this.#active.currentTime };
    }
    get total() { return this.parts.reduce((sum, p) => sum + p.end - p.start, 0); }
    get elapsed() {
        const { part, time } = this.position;
        const before = this.parts.slice(0, part).reduce((sum, p) => sum + p.end - p.start, 0);
        const p = this.parts[part];
        return p ? before + Math.min(Math.max(time - p.start, 0), p.end - p.start) : 0;
    }

    toggle() { return this.playing ? this.pause() : this.play(); }

    play() {
        const { part, time } = this.position;
        const p = this.parts[part];
        if (!p) return undefined;
        const done = part === this.parts.length - 1 && time >= p.end - 0.1;
        const inside = time >= p.start - 0.01 && time < p.end;
        this.#run = this.#range();
        this.#real = true;
        return done || !inside ? this.#go(0, this.#run[0].start) : this.#go(part, time);
    }

    restart() {
        if (!this.parts.length) return undefined;
        this.#run = this.#range();
        this.#real = true;
        return this.#go(0, this.#run[0].start);
    }

    // 最後幾秒；最後一個區間不夠長時，往前一個區間補。
    last(seconds = 3) {
        if (!this.parts.length) return undefined;
        const run = this.#range();
        let need = seconds;
        let at = run.length - 1;
        while (at > 0 && run[at].end - run[at].start < need) need -= run[at].end - run[at--].start;
        this.#run = run;
        this.#real = true;
        return this.#go(at, Math.max(run[at].start, run[at].end - need));
    }

    // 試聽目前起訖以外的範圍，例如建議結尾、結尾之後。
    extra(part, start, end) {
        const p = this.parts[part];
        if (!p) return undefined;
        this.#run = [{ part, file: p.file, start: Math.max(0, start), end }];
        this.#real = false;
        return this.#go(0, this.#run[0].start);
    }

    async #go(at, time) {
        this.#at = at;
        const step = this.#run[at];
        const audio = this.#active;
        this.#seeking++;
        try {
            if (!audio.paused && audio.dataset.file !== step.file) audio.pause();
            this.#aim(audio, step.file, time);
            this.playing = this.played = true;
            this.onChange();
            await audio.play();
        } catch (error) {
            // 換段時舊的 play() 會以 AbortError 結束，不是錯誤。
            if (error.name === 'NotAllowedError') this.pause();
            else if (error.name !== 'AbortError') this.#failed();
        } finally {
            this.#seeking--;
        }
        if (this.playing) this.#watch();
    }

    pause() {
        const was = this.playing;
        this.playing = false;
        cancelAnimationFrame(this.#frame);
        this.#active.pause();
        if (was) this.onChange();
    }

    seek(seconds) {
        let target = Math.min(Math.max(seconds, 0), this.total);
        let part = 0;
        while (part < this.parts.length - 1 && target > this.parts[part].end - this.parts[part].start) {
            target -= this.parts[part].end - this.parts[part].start;
            part++;
        }
        const p = this.parts[part];
        if (!p) return;
        this.#run = this.#range();
        this.#real = true;
        if (this.playing) this.#go(part, p.start + target);
        else {
            this.#at = part;
            this.#aim(this.#active, p.file, p.start + target);
        }
        this.onTime();
    }

    setRate(rate) {
        this.rate = rate;
        for (const audio of [this.#active, this.#spare]) audio.playbackRate = audio.defaultPlaybackRate = rate;
        this.onChange();
    }

    // timeupdate 每 250 ms 才一次，結尾要準，所以播放時逐格檢查；背景分頁則靠 timeupdate。
    #watch() {
        cancelAnimationFrame(this.#frame);
        this.#frame = requestAnimationFrame(() => {
            this.#tick();
            if (this.playing) this.#watch();
        });
    }

    #tick() {
        const step = this.#run[this.#at];
        if (this.playing && step && !this.#seeking && this.#active.currentTime >= step.end - AHEAD * this.rate) this.#next();
        this.onTime();
    }

    #next() {
        if (this.#at < this.#run.length - 1) {
            this.#go(this.#at + 1, this.#run[this.#at + 1].start);
            return;
        }
        if (this.#real) this.heardEnd = true;
        this.pause();
        this.onChange();
    }

    #failed() {
        const file = this.#active.dataset.file;
        this.pause();
        if (file) {
            this.#active.dataset.file = '';     // 下次播放時重新載入
            this.onError(file);
        }
    }
}
