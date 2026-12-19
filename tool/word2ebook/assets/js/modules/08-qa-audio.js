  // ============================================================
  // 08-qa-audio.js — QA 答疑章節的逐段音檔播放（含底部浮動播放器）
  //
  // 僅 qa/ 資料夾轉出的章節含 .qa-play 按鈕（data-audio/-start/-end/-label）。
  // 點擊後從指定時間播放對應 .opus 音檔，到段落結束自動停止，並在畫面底部
  // 顯示一個浮動迷你播放器（音檔名稱 + 起訖時間 + 可拖拉進度條 + ±5s + 暫停 +
  // 音量控制：b站風格，滑鼠移上喇叭鈕即彈出垂直音量滑桿
  // （頂部 0–100 數字 + 已達到的音量以主色填滿軌道），移走即收起；
  // 點一下喇叭鈕靜音、再點一下取消靜音（取消時還原靜音前音量）。
  // 音量值存於 localStorage 以便跨頁保留。
  // 點擊播放框本體（進度條與按鈕以外的區域）可捲回目前播放段落對應的
  // 答疑／講經段落，方便捲到別處後一鍵返回。
  //
  // 首次載入（或跳到尚未緩衝的時間點）時，播放鈕與迷你播放器會顯示載入中
  // 狀態與緩衝進度，避免使用者以為沒反應。
  //
  // data-audio 為 percent-encoded 的相對路徑（../audio/<檔名>.opus），可避免
  // OpenCC 簡繁轉換破壞中文檔名；顯示時再以 decodeURIComponent 還原。
  //
  // 以具名 IIFE 隔離作用域（本檔被串接進共用的 DOMContentLoaded 函式中）。
  // ============================================================
  ;(function () {
    var buttons = Array.prototype.slice.call(
      document.querySelectorAll('button.qa-play')
    );
    if (!buttons.length) return;

    var SKIP_SECONDS = 5;
    var LOADING_DELAY_MS = 120; // 避免已快取音檔時載入 UI 閃爍
    var VOLUME_STORAGE_KEY = 'qa-volume';

    var audio = new Audio();
    audio.preload = 'none';

    var segEnd = null;       // 目前段落的結束秒數（到此自動停止）
    var segStart = 0;        // 目前段落的起始秒數
    var segParts = null;     // 多段播放：[[start,end],...]，依序播放（兩段式跳過中段）
    var segPartIndex = 0;    // 目前播到第幾段
    var activeButton = null; // 目前播放中的按鈕
    var isDragging = false;  // 拖拉進度條中
    var isLoading = false;   // 正在等待音檔可播放
    var loadGen = 0;         // 載入世代，用於取消過期回呼
    var loadingDelayTimer = null;
    var savedRangeLabel = '';
    var volumeBeforeMute = null; // 點擊喇叭鈕靜音前的音量，取消靜音時還原

    // ---- 底部浮動播放器 ------------------------------------------------
    var bar = document.createElement('div');
    bar.className = 'qa-player';
    bar.setAttribute('aria-hidden', 'true');
    bar.innerHTML =
      '<button class="qa-player-toggle" type="button" aria-label="播放/暫停">▶</button>' +
      '<div class="qa-player-info">' +
        '<div class="qa-player-file"></div>' +
        '<div class="qa-player-range"></div>' +
        '<div class="qa-player-seek-row">' +
          '<button class="qa-player-skip qa-player-skip--back" type="button" aria-label="後退 5 秒">−5s</button>' +
          '<div class="qa-player-progress" role="slider" aria-valuemin="0" aria-valuemax="100" aria-valuenow="0" tabindex="0">' +
            '<span class="qa-player-progress-fill"></span>' +
            '<span class="qa-player-progress-thumb"></span>' +
          '</div>' +
          '<button class="qa-player-skip qa-player-skip--fwd" type="button" aria-label="前進 5 秒">+5s</button>' +
          '<div class="qa-player-volume-group">' +
            '<button class="qa-player-volume-btn" type="button" aria-label="音量" aria-expanded="false">' +
              '<svg class="qa-player-volume-icon" viewBox="0 0 24 24" aria-hidden="true" focusable="false">' +
                '<path class="qa-volume-symbol qa-volume-speaker" d="M3 9v6h4l5 4V5L7 9H3z"/>' +
                '<path class="qa-volume-symbol qa-volume-waves" d="M15 8.5a3.5 3.5 0 0 1 0 7M18 6a7 7 0 0 1 0 12" fill="none" stroke-linecap="round" opacity="0"/>' +
                '<path class="qa-volume-symbol qa-volume-muted" d="M5 5l14 14" fill="none" stroke-linecap="round" opacity="0"/>' +
              '</svg>' +
            '</button>' +
            '<div class="qa-player-volume-popup" role="group" aria-label="音量">' +
              '<div class="qa-player-volume-value">100</div>' +
              '<div class="qa-player-volume-track-wrap">' +
                '<input class="qa-player-volume" type="range" min="0" max="100" step="1" value="100" aria-label="音量">' +
              '</div>' +
            '</div>' +
          '</div>' +
        '</div>' +
      '</div>' +
      '<button class="qa-player-close" type="button" aria-label="關閉">✕</button>';
    document.body.appendChild(bar);

    var toggleBtn = bar.querySelector('.qa-player-toggle');
    var fileEl = bar.querySelector('.qa-player-file');
    var rangeEl = bar.querySelector('.qa-player-range');
    var progressEl = bar.querySelector('.qa-player-progress');
    var fillEl = bar.querySelector('.qa-player-progress-fill');
    var thumbEl = bar.querySelector('.qa-player-progress-thumb');
    var skipBackBtn = bar.querySelector('.qa-player-skip--back');
    var skipFwdBtn = bar.querySelector('.qa-player-skip--fwd');
    var volumeGroup = bar.querySelector('.qa-player-volume-group');
    var volumeBtn = bar.querySelector('.qa-player-volume-btn');
    var volumeBtnWaves = bar.querySelector('.qa-player-volume-icon .qa-volume-waves');
    var volumeBtnMuted = bar.querySelector('.qa-player-volume-icon .qa-volume-muted');
    var volumeValue = bar.querySelector('.qa-player-volume-value');
    var volumeInput = bar.querySelector('.qa-player-volume');
    var closeBtn = bar.querySelector('.qa-player-close');

    function isTrad() {
      return typeof isTraditionalChinesePage === 'function' && isTraditionalChinesePage();
    }

    function qaText(key, fallback, params) {
      if (typeof getI18nText === 'function') {
        return getI18nText(key, isTrad(), fallback, params || {});
      }
      return fallback;
    }

    function decodeName(url) {
      var base = (url || '').split('/').pop();
      try { base = decodeURIComponent(base); } catch (e) {}
      return base;
    }

    function fmtHMS(seconds) {
      var s = Math.max(0, Math.floor(seconds || 0));
      var h = Math.floor(s / 3600);
      var m = Math.floor((s % 3600) / 60);
      var sec = s % 60;
      function pad(n) { return (n < 10 ? '0' : '') + n; }
      return pad(h) + ':' + pad(m) + ':' + pad(sec);
    }

    function absoluteUrl(url) {
      try { return new URL(url, window.location.href).href; } catch (e) { return url; }
    }

    // ---- 音量控制（b站風格：滑鼠移上喇叭鈕彈出垂直音量滑桿，點擊切換靜音） ----
    function clampVolume(v) {
      if (!isFinite(v)) return 1;
      return Math.max(0, Math.min(1, v));
    }

    function loadSavedVolume() {
      try {
        var saved = localStorage.getItem(VOLUME_STORAGE_KEY);
        if (saved == null) return 1;
        return clampVolume(parseFloat(saved));
      } catch (e) {
        return 1;
      }
    }

    function saveVolume(v) {
      try { localStorage.setItem(VOLUME_STORAGE_KEY, String(v)); } catch (e) {}
    }

    function updateVolumeUI() {
      var pct = Math.round(clampVolume(audio.volume) * 100);
      var muted = audio.muted || pct === 0;
      // 靜音時隱藏波紋、顯示斜線；取消靜音則反之
      if (volumeBtnWaves) {
        volumeBtnWaves.setAttribute('opacity', muted ? '0' : '1');
      }
      if (volumeBtnMuted) {
        volumeBtnMuted.setAttribute('opacity', muted ? '1' : '0');
      }
      // 頂部 0–100 數字 + 軌道填色比例（b站風格），並同步滑桿數值
      volumeValue.textContent = String(pct);
      volumeInput.value = String(pct);
      volumeInput.style.setProperty('--qa-volume-pct', pct + '%');
    }

    function setVolumeOpen(open) {
      volumeGroup.classList.toggle('is-open', open);
      volumeBtn.setAttribute('aria-expanded', open ? 'true' : 'false');
    }

    // 點擊喇叭鈕：靜音 / 取消靜音（b站風格；取消時還原靜音前的音量）
    function toggleMute() {
      if (audio.muted || audio.volume === 0) {
        audio.muted = false;
        if (volumeBeforeMute != null && volumeBeforeMute > 0) {
          audio.volume = clampVolume(volumeBeforeMute);
        } else if (audio.volume === 0) {
          audio.volume = 1; // 從 0 取消靜音：回到預設音量
        }
        volumeBeforeMute = null;
      } else {
        volumeBeforeMute = audio.volume;
        audio.muted = true;
      }
      saveVolume(audio.volume);
      updateVolumeUI();
    }

    // 初始化音量（預設 1，若有上次儲存值則還原）
    audio.volume = loadSavedVolume();
    volumeInput.value = String(Math.round(audio.volume * 100));
    volumeInput.setAttribute('aria-label', qaText('qaAudio.volume', '音量'));
    updateVolumeUI();

    function segmentEndLimit() {
      if (segEnd != null) return segEnd;
      return isFinite(audio.duration) ? audio.duration : segStart;
    }

    function clampToSegment(t) {
      return Math.max(segStart, Math.min(t, segmentEndLimit()));
    }

    function updateProgressUI(currentTime) {
      if (isLoading) return;
      var end = segmentEndLimit();
      var span = end - segStart;
      var pct = 0;
      if (span > 0) {
        pct = ((currentTime - segStart) / span) * 100;
        pct = Math.max(0, Math.min(100, pct));
      }
      fillEl.style.width = pct + '%';
      thumbEl.style.left = pct + '%';
      progressEl.setAttribute('aria-valuenow', String(Math.round(pct)));
      // 動態顯示「目前播放進度時間 - 段落結束時間」，取代靜態起訖 label
      if (activeButton) {
        var endLabel = (segEnd != null) ? segEnd
          : (isFinite(audio.duration) ? audio.duration : end);
        rangeEl.textContent = fmtHMS(currentTime) + ' - ' + fmtHMS(endLabel);
      }
    }

    function showBar() {
      bar.classList.add('visible');
      bar.setAttribute('aria-hidden', 'false');
    }

    function getBufferPercent() {
      try {
        if (!audio.buffered || audio.buffered.length === 0) return 0;
        var i;
        for (i = 0; i < audio.buffered.length; i++) {
          if (audio.buffered.start(i) <= segStart && audio.buffered.end(i) >= segStart) {
            return 100;
          }
        }
        var farthest = 0;
        var covered = 0;
        for (i = 0; i < audio.buffered.length; i++) {
          farthest = Math.max(farthest, audio.buffered.end(i));
          covered += audio.buffered.end(i) - audio.buffered.start(i);
        }
        if (audio.duration && isFinite(audio.duration) && audio.duration > 0) {
          return Math.min(99, Math.round((covered / audio.duration) * 100));
        }
        if (segStart > 0) {
          return Math.min(99, Math.round((farthest / segStart) * 100));
        }
        return farthest > 0 ? 50 : 0;
      } catch (e) {
        return -1;
      }
    }

    function setPlayIconLoading(btn, loading) {
      if (!btn) return;
      var icon = btn.querySelector('.qa-play-icon');
      if (!icon) return;
      if (loading) {
        if (!icon.getAttribute('data-play-icon-html')) {
          icon.setAttribute('data-play-icon-html', icon.innerHTML);
        }
        icon.innerHTML = '';
        icon.classList.add('qa-play-icon--spinner');
      } else {
        icon.classList.remove('qa-play-icon--spinner');
        var saved = icon.getAttribute('data-play-icon-html');
        if (saved != null) {
          icon.innerHTML = saved;
          icon.removeAttribute('data-play-icon-html');
        }
        btn.style.removeProperty('--qa-load-pct');
      }
    }

    function applyLoadingVisual(pct) {
      bar.classList.add('is-loading');
      var known = pct > 0;
      progressEl.classList.toggle('is-indeterminate', !known);
      if (known) {
        fillEl.style.width = pct + '%';
        thumbEl.style.left = pct + '%';
        progressEl.setAttribute('aria-valuenow', String(pct));
        rangeEl.textContent = qaText(
          'qaAudio.loadingProgress',
          '正在載入音檔… ' + pct + '%',
          { pct: pct }
        );
        if (activeButton) {
          activeButton.style.setProperty('--qa-load-pct', pct + '%');
        }
      } else {
        rangeEl.textContent = qaText('qaAudio.loading', '正在載入音檔…');
        if (activeButton) {
          activeButton.style.setProperty('--qa-load-pct', '0%');
        }
      }
      toggleBtn.classList.add('is-loading');
      toggleBtn.setAttribute('aria-label', qaText('qaAudio.loading', '正在載入音檔…'));
      toggleBtn.setAttribute('aria-busy', 'true');
      if (activeButton) {
        activeButton.classList.add('loading');
        activeButton.setAttribute('aria-busy', 'true');
        setPlayIconLoading(activeButton, true);
      }
    }

    function clearLoadingVisual() {
      bar.classList.remove('is-loading');
      progressEl.classList.remove('is-indeterminate');
      toggleBtn.classList.remove('is-loading');
      toggleBtn.removeAttribute('aria-busy');
      buttons.forEach(function (b) {
        b.classList.remove('loading');
        b.removeAttribute('aria-busy');
        setPlayIconLoading(b, false);
      });
      if (savedRangeLabel) {
        rangeEl.textContent = savedRangeLabel;
      }
    }

    function updateLoadProgress() {
      if (!isLoading) return;
      var pct = getBufferPercent();
      applyLoadingVisual(pct);
    }

    function beginLoading() {
      if (loadingDelayTimer) {
        clearTimeout(loadingDelayTimer);
        loadingDelayTimer = null;
      }
      isLoading = true;
      // 短延遲後再顯示，避免本機快取命中時閃一下
      loadingDelayTimer = setTimeout(function () {
        loadingDelayTimer = null;
        if (!isLoading) return;
        updateLoadProgress();
      }, LOADING_DELAY_MS);
    }

    function endLoading() {
      if (loadingDelayTimer) {
        clearTimeout(loadingDelayTimer);
        loadingDelayTimer = null;
      }
      if (!isLoading && !bar.classList.contains('is-loading')) return;
      isLoading = false;
      clearLoadingVisual();
      updateProgressUI(audio.currentTime || segStart);
    }

    function setPlayingUI(isPlaying) {
      if (!toggleBtn.classList.contains('is-loading')) {
        toggleBtn.textContent = isPlaying ? '⏸' : '▶';
        toggleBtn.setAttribute('aria-label', isPlaying ? '暫停' : '播放');
      }
      buttons.forEach(function (b) { b.classList.remove('playing'); });
      if (activeButton && isPlaying) activeButton.classList.add('playing');
    }

    function stopPlayback() {
      audio.pause();
      endLoading();
      setPlayingUI(false);
    }

    function seekTo(time, updateUi) {
      var t = clampToSegment(time);
      try { audio.currentTime = t; } catch (e) {}
      if (updateUi !== false) updateProgressUI(t);
      return t;
    }

    function seekFromClientX(clientX) {
      var rect = progressEl.getBoundingClientRect();
      if (!rect.width) return segStart;
      var ratio = (clientX - rect.left) / rect.width;
      ratio = Math.max(0, Math.min(1, ratio));
      var end = segmentEndLimit();
      return seekTo(segStart + ratio * (end - segStart));
    }

    function skipBy(delta) {
      if (!activeButton || isLoading) return;
      seekTo(audio.currentTime + delta);
      if (audio.paused) {
        var p = audio.play();
        if (p && p.catch) p.catch(function () {});
      }
    }

    function playSegment(btn) {
      var url = btn.getAttribute('data-audio');
      if (!url) return;
      var myGen = ++loadGen;
      segStart = parseFloat(btn.getAttribute('data-start')) || 0;
      var end = parseFloat(btn.getAttribute('data-end'));
      segEnd = isNaN(end) ? null : end;
      segPartIndex = 0;
      segParts = null;
      var rawParts = btn.getAttribute('data-segments');
      if (rawParts) {
        try {
          var parsed = JSON.parse(rawParts);
          if (Array.isArray(parsed) && parsed.length) {
            segParts = parsed.map(function (p) { return [parseFloat(p[0]), parseFloat(p[1])]; });
            // first segment becomes the active [segStart, segEnd]
            segStart = segParts[0][0];
            segEnd = segParts[0][1];
          }
        } catch (e) { segParts = null; }
      }
      activeButton = btn;

      savedRangeLabel = btn.getAttribute('data-label') || '';
      fileEl.textContent = decodeName(url);
      rangeEl.textContent = savedRangeLabel;
      updateProgressUI(segStart);
      showBar();
      beginLoading();

      var seekAndPlay = function () {
        if (myGen !== loadGen) return;
        seekTo(segStart);
        var p = audio.play();
        if (p && p.catch) {
          p.catch(function () {
            if (myGen === loadGen) endLoading();
          });
        }
      };

      if (absoluteUrl(url) !== audio.src) {
        audio.src = url;
        audio.addEventListener('loadedmetadata', seekAndPlay, { once: true });
        audio.load();
      } else if (audio.readyState >= 1) {
        seekAndPlay();
      } else {
        audio.addEventListener('loadedmetadata', seekAndPlay, { once: true });
        audio.load();
      }
    }

    buttons.forEach(function (btn) {
      btn.addEventListener('click', function () {
        // 點擊正在播放的同一段 → 暫停
        if (activeButton === btn && !audio.paused) {
          stopPlayback();
          return;
        }
        // 點擊正在載入的同一段 → 取消載入
        if (activeButton === btn && isLoading) {
          loadGen += 1;
          stopPlayback();
          return;
        }
        playSegment(btn);
      });
    });

    audio.addEventListener('timeupdate', function () {
      if (isDragging || isLoading) return;
      if (segEnd != null && audio.currentTime >= segEnd) {
        // 多段播放：跳到下一段（跳過中段），直到最末段才停止
        if (segParts && segPartIndex + 1 < segParts.length) {
          segPartIndex += 1;
          segStart = segParts[segPartIndex][0];
          segEnd = segParts[segPartIndex][1];
          seekTo(segStart);
          updateProgressUI(segStart);
          return;
        }
        stopPlayback();
        updateProgressUI(segEnd);
        return;
      }
      updateProgressUI(audio.currentTime);
    });

    audio.addEventListener('progress', function () {
      if (isLoading) updateLoadProgress();
    });

    audio.addEventListener('waiting', function () {
      if (!activeButton || audio.paused) return;
      beginLoading();
      updateLoadProgress();
    });

    audio.addEventListener('playing', function () {
      endLoading();
      setPlayingUI(true);
    });

    audio.addEventListener('play', function () { setPlayingUI(true); });
    audio.addEventListener('pause', function () {
      if (!isLoading) setPlayingUI(false);
    });
    audio.addEventListener('ended', function () { stopPlayback(); });
    audio.addEventListener('error', function () {
      endLoading();
      rangeEl.textContent = qaText('qaAudio.loadError', '音檔載入失敗');
      setPlayingUI(false);
    });

    toggleBtn.addEventListener('click', function () {
      if (!activeButton || isLoading) return;
      if (audio.paused) {
        // 若已播到段落結束，重頭播該段
        if (segEnd != null && audio.currentTime >= segEnd) {
          seekTo(segStart);
        }
        beginLoading();
        var p = audio.play();
        if (p && p.catch) p.catch(function () { endLoading(); });
      } else {
        audio.pause();
      }
    });

    skipBackBtn.addEventListener('click', function () { skipBy(-SKIP_SECONDS); });
    skipFwdBtn.addEventListener('click', function () { skipBy(SKIP_SECONDS); });

    volumeBtn.addEventListener('click', toggleMute);

    // b站風格：滑鼠移上喇叭鈕（含彈出層）顯示音量滑桿，移走即收起
    var volumeHoverTimer = null;
    volumeGroup.addEventListener('mouseenter', function () {
      if (volumeHoverTimer) {
        clearTimeout(volumeHoverTimer);
        volumeHoverTimer = null;
      }
      setVolumeOpen(true);
    });
    volumeGroup.addEventListener('mouseleave', function () {
      if (volumeHoverTimer) {
        clearTimeout(volumeHoverTimer);
        volumeHoverTimer = null;
      }
      // 小延遲避免在按鈕與彈出層之間移動時閃爍
      volumeHoverTimer = setTimeout(function () {
        volumeHoverTimer = null;
        setVolumeOpen(false);
      }, 180);
    });

    // 點擊控制區外或按 Esc 時關閉音量彈出層
    document.addEventListener('pointerdown', function (e) {
      if (!volumeGroup.classList.contains('is-open')) return;
      if (!volumeGroup.contains(e.target)) {
        setVolumeOpen(false);
      }
    });
    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape' && volumeGroup.classList.contains('is-open')) {
        setVolumeOpen(false);
        volumeBtn.focus();
      }
    });

    volumeInput.addEventListener('input', function () {
      var v = clampVolume((parseFloat(volumeInput.value) || 0) / 100);
      volumeBeforeMute = null; // 手動調整後，舊的「靜音前音量」不再適用
      audio.volume = v;
      if (v === 0) {
        audio.muted = true;
      } else if (audio.muted) {
        audio.muted = false;
      }
      updateVolumeUI();
      saveVolume(v);
    });

    progressEl.addEventListener('pointerdown', function (e) {
      if (!activeButton || isLoading) return;
      isDragging = true;
      fillEl.style.transition = 'none';
      thumbEl.style.transition = 'none';
      progressEl.setPointerCapture(e.pointerId);
      seekFromClientX(e.clientX);
      e.preventDefault();
    });

    progressEl.addEventListener('pointermove', function (e) {
      if (!isDragging) return;
      seekFromClientX(e.clientX);
    });

    function endDrag(e) {
      if (!isDragging) return;
      isDragging = false;
      fillEl.style.transition = '';
      thumbEl.style.transition = '';
      if (e && progressEl.hasPointerCapture(e.pointerId)) {
        progressEl.releasePointerCapture(e.pointerId);
      }
    }

    progressEl.addEventListener('pointerup', endDrag);
    progressEl.addEventListener('pointercancel', endDrag);

    progressEl.addEventListener('keydown', function (e) {
      if (!activeButton || isLoading) return;
      if (e.key === 'ArrowLeft') {
        e.preventDefault();
        skipBy(-SKIP_SECONDS);
      } else if (e.key === 'ArrowRight') {
        e.preventDefault();
        skipBy(SKIP_SECONDS);
      } else if (e.key === ' ' || e.key === 'Enter') {
        e.preventDefault();
        toggleBtn.click();
      }
    });

    // ---- 點擊播放框回到播放中的段落 ------------------------------------
    // 從目前播放按鈕找回它所在的問答／段落容器：答疑段落（.qa-pair）、
    // 講經段落（.para-block）、開場／收場播放列（.qa-meta-bar）各有不同結構。
    function resolveSegmentTarget(btn) {
      if (!btn) return null;
      var para = btn.closest('.para-block');
      if (para) return para;
      var pair = btn.closest('article.qa-pair') || btn.closest('.qa-pair');
      if (pair) return pair;
      var meta = btn.closest('.qa-meta-bar');
      if (meta) {
        // 開場播放列在章節標題之後：捲回該章節標題比停在播放列本身有用
        if (meta.classList.contains('qa-meta-bar--opening')) {
          var prev = meta.previousElementSibling;
          while (prev && !/^H[1-6]$/.test(prev.tagName)) {
            prev = prev.previousElementSibling;
          }
          if (prev) return prev;
        }
        return meta;
      }
      return btn.closest('.answer') || btn.closest('.question') || null;
    }

    // 選取播放框內文字（檔名、時間）時放開滑鼠也會觸發 click：不可誤跳回段落
    function hasTextSelectionInBar() {
      if (!window.getSelection) return false;
      var sel = window.getSelection();
      if (!sel || sel.isCollapsed || sel.rangeCount === 0) return false;
      if (!String(sel.toString() || '').trim()) return false;
      if (typeof sel.containsNode === 'function' && sel.containsNode(bar, true)) {
        return true;
      }
      var node = sel.anchorNode;
      if (!node) return false;
      var el = node.nodeType === 1 ? node : node.parentNode;
      return !!(el && bar.contains(el));
    }

    // 點擊前在播放框內拖曳（選取檔名、時間等文字）→ 放開滑鼠的 click 不可跳轉。
    // 時間文字每秒被 timeupdate 改寫，選取可能在 click 前就失效，故以拖曳距離把關。
    var pressOrigin = null;
    var lastPressWasDrag = false;
    function onPressDown(e) {
      pressOrigin = (typeof e.clientX === 'number')
        ? { x: e.clientX, y: e.clientY } : null;
      lastPressWasDrag = false;
    }
    function onPressUp(e) {
      if (!pressOrigin) return;
      lastPressWasDrag =
        Math.abs(e.clientX - pressOrigin.x) > 4 ||
        Math.abs(e.clientY - pressOrigin.y) > 4;
      pressOrigin = null;
    }
    bar.addEventListener('pointerdown', onPressDown, true);
    bar.addEventListener('mousedown', onPressDown, true);
    bar.addEventListener('pointerup', onPressUp, true);
    bar.addEventListener('mouseup', onPressUp, true);
    bar.addEventListener('pointercancel', function () { pressOrigin = null; }, true);

    // 段落是否仍在視野內（問題或答案任一可見即算仍在）：長問答本來就需要
    // 捲動閱讀，若使用者正在看該問答就不要把畫面拉走。
    function isElementInViewport(el) {
      if (!el) return false;
      var r = el.getBoundingClientRect();
      if (r.width === 0 && r.height === 0) return false;
      var vh = window.innerHeight || document.documentElement.clientHeight;
      var vw = window.innerWidth || document.documentElement.clientWidth;
      return r.bottom > 0 && r.top < vh && r.right > 0 && r.left < vw;
    }

    function isSegmentInViewport(btn) {
      if (!btn) return false;
      var pair = btn.closest('article.qa-pair') || btn.closest('.qa-pair');
      if (pair) {
        var q = pair.querySelector('.question');
        var a = pair.querySelector('.answer');
        if (q || a) {
          return (q && isElementInViewport(q)) || (a && isElementInViewport(a));
        }
        return isElementInViewport(pair);
      }
      var para = btn.closest('.para-block');
      if (para) return isElementInViewport(para);
      var meta = btn.closest('.qa-meta-bar');
      if (meta) return isElementInViewport(meta);
      var ans = btn.closest('.answer');
      if (ans) return isElementInViewport(ans);
      return false;
    }

    // 點播放框本體（不含進度條與任何按鈕／音量滑桿）→ 捲回播放中的段落。
    bar.addEventListener('click', function (e) {
      if (e.target.closest &&
          e.target.closest('button, input, .qa-player-progress, .qa-player-volume-group')) {
        return;
      }
      if (lastPressWasDrag) {
        lastPressWasDrag = false;
        return;
      }
      if (hasTextSelectionInBar()) return;
      if (isSegmentInViewport(activeButton)) return;
      var target = resolveSegmentTarget(activeButton);
      if (!target) return;
      target.scrollIntoView({ behavior: 'smooth', block: 'start' });
      // 遠跳時 content-visibility 的估算高度會在捲動途中換成真實高度，
      // 一次性捲動必然落偏——共用 05 的收斂迴圈（本模組是隔離 IIFE，經 W2E 呼叫）
      if (window.W2E && typeof window.W2E.settleInPageAnchor === 'function') {
        window.W2E.settleInPageAnchor(target);
      }
    });

    closeBtn.addEventListener('click', function () {
      loadGen += 1;
      stopPlayback();
      setVolumeOpen(false);
      bar.classList.remove('visible');
      bar.setAttribute('aria-hidden', 'true');
    });

    // ---- 對外介面：供 09b-para-track.js（講經段落跟播）掛接 ----
    // play(btn) 觸發與點擊章節喇叭相同的播放流程（含載入、進度條）；
    // seekAbs(t) 直接 seek 到音檔絕對秒數（不做段落 clamp）。
    W2E.qaAudio = {
      audio: audio,
      play: playSegment,
      seekAbs: function (t) {
        try { audio.currentTime = Math.max(0, t); } catch (e) {}
      },
      getActiveButton: function () { return activeButton; }
    };
  })();
