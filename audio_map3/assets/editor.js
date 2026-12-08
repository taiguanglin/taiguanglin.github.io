import { createAudioController } from './audio.js';
import { getFile, getLastCommit, isConflict, putFile, testToken } from './github.js';
import { parseRanges, secondsToTimecode, timecodeToSeconds } from './parser.js';
import { areAllItemsConfirmed, recordReviewTimestamp } from './review_status.js';
import {
    clearDraft,
    clearPat,
    clearPendingSave,
    getDraft,
    getPat,
    getPendingSave,
    getPrefs,
    hasDraft,
    initDraftStore,
    listDraftPaths,
    setDraft,
    setPat,
    setPendingSave,
    setPrefs,
} from './storage.js';

const MAP_BASE = './';
// 講經系列（audio_map3）：對外檔案名 = 系列 key，貼在王「系列」下拉。
const SERIES = [
    { key: 'ganen',        label: '感恩與講經' },
    { key: 'sishierzhang', label: '四十二章經' },
    { key: 'lengqie',      label: '楞伽經' },
    { key: 'liuzutanjing', label: '六祖壇經' },
    { key: 'lengyanjing',  label: '楞嚴經' },
];
const MONTHS = SERIES.map((s) => s.key);
const SERIES_LABEL = Object.fromEntries(SERIES.map((s) => [s.key, s.label]));

const HISTORY_LIMIT = 50;
/** Local-draft write timing: quiet period, and a hard ceiling on it. */
const DRAFT_DEBOUNCE_MS = 800;
const DRAFT_MAX_DELAY_MS = 2500;
const history = {
    undo: [],
    redo: [],
    committed: null,
    timer: null,
};

const state = {
    month: MONTHS[0],
    map: null,
    originalMap: null,
    currentSha: '',
    sessionId: null,
    dirty: false,
    prefs: getPrefs(),
    draftPaths: listDraftPaths(),
    draftTimer: null,
    draftFirstAt: null,
    saving: false,
    dataSource: null,
    activeSegmentIndex: null,
    usingDraft: false,
};

/** Merge rapid start-nudge clicks into one undo step + one auto-replay. */
const nudgeBurst = {
    timer: null,
    segmentIndex: null,
    started: false,
    /** When true, settle-replay plays only ~3s from the new start. */
    previewShort: false,
};

/** 目前播放音檔在其合併時間軸上的起點偏移（split session 用，單檔為 0）。 */
let activePartBase = 0;

/** 跳瀏游標：連續點擊可逐段前進，但不影響編輯焦點／播放狀態。 */
let jumpCursor = null;

const els = {
    app: document.querySelector('#app'),
    sidebar: document.querySelector('#sidebar'),
    sidebarToggle: document.querySelector('#sidebarToggle'),
    sidebarToggleIcon: document.querySelector('#sidebarToggle .sidebar-toggle-icon'),
    sidebarResizer: document.querySelector('#sidebarResizer'),
    sidebarBackdrop: document.querySelector('#sidebarBackdrop'),
    monthSelect: document.querySelector('#monthSelect'),
    fileList: document.querySelector('#fileList'),
    welcomePanel: document.querySelector('#welcomePanel'),
    documentPanel: document.querySelector('#documentPanel'),
    documentPath: document.querySelector('#documentPath'),
    documentTitle: document.querySelector('#documentTitle'),
    segmentCount: document.querySelector('#segmentCount'),
    draftBadge: document.querySelector('#draftBadge'),
    metaTotalCount: document.querySelector('#metaTotalCount'),
    metaBothCount: document.querySelector('#metaBothCount'),
    metaPlayedOnlyCount: document.querySelector('#metaPlayedOnlyCount'),
    metaEditedOnlyCount: document.querySelector('#metaEditedOnlyCount'),
    metaNoneCount: document.querySelector('#metaNoneCount'),
    workspace: document.querySelector('.workspace'),
    editorRoot: document.querySelector('#editorRoot'),
    saveButton: document.querySelector('#saveButton'),
    savePlayedButton: document.querySelector('#savePlayedButton'),
    saveStatus: document.querySelector('#saveStatus'),
    dataSourceBadge: document.querySelector('#dataSourceBadge'),
    settingsButton: document.querySelector('#settingsButton'),
    settingsDialog: document.querySelector('#settingsDialog'),
    patInput: document.querySelector('#patInput'),
    settingsMessage: document.querySelector('#settingsMessage'),
    clearPatButton: document.querySelector('#clearPatButton'),
    testPatButton: document.querySelector('#testPatButton'),
    saveSettingsButton: document.querySelector('#saveSettingsButton'),
    contentFillWidthInput: document.querySelector('#contentFillWidthInput'),
    contentMaxWidthRange: document.querySelector('#contentMaxWidthRange'),
    contentMaxWidthValue: document.querySelector('#contentMaxWidthValue'),
    contentAlignSelect: document.querySelector('#contentAlignSelect'),
    contentRightGutterRange: document.querySelector('#contentRightGutterRange'),
    contentRightGutterValue: document.querySelector('#contentRightGutterValue'),
    autoShowMiniPlayerInput: document.querySelector('#autoShowMiniPlayerInput'),
    resetMiniPlayerPositionButton: document.querySelector('#resetMiniPlayerPositionButton'),
    linkNeighborTimesInput: document.querySelector('#linkNeighborTimesInput'),
    draftDialog: document.querySelector('#draftDialog'),
    draftMessage: document.querySelector('#draftMessage'),
    conflictDialog: document.querySelector('#conflictDialog'),
    conflictPreview: document.querySelector('#conflictPreview'),
    reloadRemoteButton: document.querySelector('#reloadRemoteButton'),
    forceSaveButton: document.querySelector('#forceSaveButton'),
    jumpNav: document.querySelector('#jumpNav'),
    jumpUnconfirmedButton: document.querySelector('#jumpUnconfirmedButton'),
    jumpConfirmedButton: document.querySelector('#jumpConfirmedButton'),
    jumpConfirmCount: document.querySelector('#jumpConfirmCount'),
    opusWarning: document.querySelector('#opusWarning'),
    conflictBanner: document.querySelector('#conflictBanner'),
    audioPlayer: document.querySelector('#audioPlayer'),
    audioTitle: document.querySelector('#audioTitle'),
    audioRange: document.querySelector('#audioRange'),
    playbackRate: document.querySelector('#playbackRate'),
    stopAtRangeEnd: document.querySelector('#stopAtRangeEnd'),
    segmentTemplate: document.querySelector('#segmentTemplate'),
    miniPlayer: document.querySelector('#miniPlayer'),
    miniPlayerHandle: document.querySelector('#miniPlayerHandle'),
    miniPlayerHide: document.querySelector('#miniPlayerHide'),
    miniPlayerExpand: document.querySelector('#miniPlayerExpand'),
    miniPlayerToggle: document.querySelector('#miniPlayerToggle'),
    miniPlayerCurrent: document.querySelector('#miniPlayerCurrent'),
    miniPlayerDuration: document.querySelector('#miniPlayerDuration'),
    playerToggle: document.querySelector('#playerToggle'),
    seekBar: document.querySelector('#seekBar'),
    setStartButton: document.querySelector('#setStartButton'),
    setEndButton: document.querySelector('#setEndButton'),
    nudgeStartButtons: document.querySelectorAll('[data-nudge-start]'),
    undoButton: document.querySelector('#undoButton'),
    redoButton: document.querySelector('#redoButton'),
    discardDraftButton: document.querySelector('#discardDraftButton'),
    loadRemoteButton: document.querySelector('#loadRemoteButton'),
    loadDraftButton: document.querySelector('#loadDraftButton'),
};

const audio = createAudioController({
    audio: els.audioPlayer,
    titleEl: els.audioTitle,
    rangeEl: els.audioRange,
    rateSelect: els.playbackRate,
    stopCheckbox: els.stopAtRangeEnd,
});

const mobileDockQuery = window.matchMedia('(max-width: 900px)');
const MINI_PLAYER_EDGE_GAP = 8;

bootstrap();

async function bootstrap() {
    els.monthSelect.innerHTML = MONTHS.map((m) => `<option value="${m}">${SERIES_LABEL[m] || m}</option>`).join('');
    // 開 IndexedDB 並把舊版 localStorage 草稿搬過去（順便把塞爆的額度還回來）；
    // 必須在第一次 getDraft／setDraft 之前完成。
    await initDraftStore();
    bindEvents();
    setupMiniPlayer();
    setupSidebarControls();
    applyPrefs();
    const savedMonth = MONTHS.includes(state.prefs.lastMonth) ? state.prefs.lastMonth : MONTHS[0];
    const savedSessionId = state.prefs.lastSessionId;
    await loadMonth(savedMonth);
    if (
        savedSessionId
        && state.map?.sessions?.some((session) => session.session_id === savedSessionId)
    ) {
        selectSession(savedSessionId);
    }
}

function bindEvents() {
    bindJumpNav();
    els.monthSelect.addEventListener('change', () => {
        state.prefs.lastSessionId = null;
        setPrefs({ lastSessionId: null });
        loadMonth(els.monthSelect.value);
    });
    els.saveButton.addEventListener('click', () => saveCurrentMap());
    els.savePlayedButton?.addEventListener('click', () => saveCurrentMap({ reason: 'played' }));
    els.settingsButton.addEventListener('click', () => openSettings());
    els.saveSettingsButton.addEventListener('click', () => {
        setPat(els.patInput.value);
        saveLayoutSettingsFromForm();
        els.settingsMessage.textContent = '設定已儲存。';
    });
    els.clearPatButton.addEventListener('click', () => {
        clearPat();
        els.patInput.value = '';
        els.settingsMessage.textContent = 'PAT 已移除。';
    });
    els.testPatButton.addEventListener('click', async () => {
        setPat(els.patInput.value);
        els.settingsMessage.textContent = '正在測試...';
        try {
            const user = await testToken();
            els.settingsMessage.textContent = `PAT 可用：${user.login}`;
        } catch (error) {
            els.settingsMessage.textContent = `PAT 測試失敗：${error.message}`;
        }
    });
    els.contentFillWidthInput?.addEventListener('change', () => {
        saveLayoutSettingsFromForm({ live: true });
    });
    els.contentMaxWidthRange?.addEventListener('input', () => {
        if (els.contentFillWidthInput?.checked) return;
        if (els.contentMaxWidthValue) els.contentMaxWidthValue.textContent = els.contentMaxWidthRange.value;
        saveLayoutSettingsFromForm({ live: true });
    });
    els.contentAlignSelect?.addEventListener('change', () => {
        saveLayoutSettingsFromForm({ live: true });
    });
    els.contentRightGutterRange?.addEventListener('input', () => {
        if (els.contentRightGutterValue) {
            els.contentRightGutterValue.textContent = els.contentRightGutterRange.value;
        }
        saveLayoutSettingsFromForm({ live: true });
    });
    els.autoShowMiniPlayerInput?.addEventListener('change', () => {
        const autoShow = Boolean(els.autoShowMiniPlayerInput.checked);
        state.prefs.autoShowMiniPlayer = autoShow;
        setPrefs({ autoShowMiniPlayer: autoShow });
    });
    els.linkNeighborTimesInput?.addEventListener('change', () => {
        const link = Boolean(els.linkNeighborTimesInput.checked);
        state.prefs.linkNeighborTimes = link;
        setPrefs({ linkNeighborTimes: link });
        setStatus(link ? '已開啟：改起訖時間自動同步相鄰段落' : '已關閉：改起訖時間不影響前後段', 'ok');
    });
    els.playbackRate.addEventListener('change', () => {
        setPrefs({ playbackRate: Number(els.playbackRate.value) });
    });
    els.stopAtRangeEnd.addEventListener('change', () => {
        setPrefs({ stopAtRangeEnd: els.stopAtRangeEnd.checked });
    });
    els.playerToggle?.addEventListener('click', () => {
        setMiniPlayerHidden(!state.prefs.miniPlayerHidden);
    });
    els.miniPlayerHide?.addEventListener('click', () => {
        setMiniPlayerHidden(true);
    });
    els.miniPlayerExpand?.addEventListener('click', () => {
        setMiniPlayerExpanded(!state.prefs.miniPlayerExpanded);
    });
    els.resetMiniPlayerPositionButton?.addEventListener('click', resetMiniPlayerPosition);
    els.undoButton?.addEventListener('click', () => undoEdit());
    els.redoButton?.addEventListener('click', () => redoEdit());
    els.reloadRemoteButton?.addEventListener('click', async (event) => {
        event.preventDefault();
        els.conflictDialog.close();
        await loadMonth(state.month, { forceRemote: true });
    });
    els.forceSaveButton?.addEventListener('click', async (event) => {
        event.preventDefault();
        els.conflictDialog.close();
        await saveCurrentMap({ force: true });
    });
    window.addEventListener('beforeunload', (event) => {
        // Never lose the local copy because the page went away mid-save. The
        // IndexedDB write cannot be awaited here, so this only starts it —
        // `visibilitychange` is the hook with enough lead time to land.
        if (state.dirty) flushDraft();
        // An upload in flight is the dangerous case: the remote copy may still
        // be the pre-save version, so warn even if the map looks clean.
        if (!state.dirty && !state.saving) return;
        event.preventDefault();
        event.returnValue = '';
    });
    // `pagehide` is the reliable teardown hook (bfcache, tab close, Safari);
    // `visibilitychange` covers mobile app-switch and pull-to-refresh.
    window.addEventListener('pagehide', () => {
        if (state.dirty) flushDraft();
    });
    document.addEventListener('visibilitychange', () => {
        if (document.visibilityState === 'hidden' && state.dirty) flushDraft();
    });
}

function applyPrefs() {
    audio.setPlaybackRate(state.prefs.playbackRate);
    audio.setStopAtRangeEnd(state.prefs.stopAtRangeEnd);
    els.opusWarning.classList.toggle('hidden', audio.supportsOpus);
    applyMiniPlayerVisibility();
    applySidebarPrefs();
    applyContentLayoutPrefs();
    if (isMobileDock() && !state.sessionId) {
        setSidebarOpen(true);
    }
}

function applyContentLayoutPrefs() {
    if (!els.app) return;
    const rawWidth = Number(state.prefs.contentMaxWidth);
    const fill = !Number.isFinite(rawWidth) || rawWidth <= 0;
    const width = fill ? 0 : clamp(rawWidth, 720, 2400);
    const align = state.prefs.contentAlign === 'left' ? 'left' : 'center';
    const gutter = clamp(Number(state.prefs.contentRightGutter) || 0, 0, 480);

    els.app.style.setProperty('--content-max-width', fill ? 'none' : `${width}px`);
    if (align === 'left') {
        els.app.style.setProperty('--content-margin-left', '0');
        els.app.style.setProperty('--content-margin-right', 'auto');
    } else {
        els.app.style.setProperty('--content-margin-left', 'auto');
        els.app.style.setProperty('--content-margin-right', 'auto');
    }
    els.app.style.setProperty('--content-right-gutter', `${gutter}px`);
}

function syncLayoutSettingsForm() {
    const rawWidth = Number(state.prefs.contentMaxWidth);
    const fill = !Number.isFinite(rawWidth) || rawWidth <= 0;
    const width = fill ? 1100 : clamp(rawWidth, 720, 2000);
    const gutter = clamp(Number(state.prefs.contentRightGutter) || 0, 0, 480);
    if (els.contentFillWidthInput) els.contentFillWidthInput.checked = fill;
    if (els.contentMaxWidthRange) {
        els.contentMaxWidthRange.value = String(width);
        els.contentMaxWidthRange.disabled = fill;
    }
    if (els.contentMaxWidthValue) els.contentMaxWidthValue.textContent = fill ? '填滿' : String(width);
    if (els.contentAlignSelect) {
        els.contentAlignSelect.value = state.prefs.contentAlign === 'left' ? 'left' : 'center';
    }
    if (els.contentRightGutterRange) els.contentRightGutterRange.value = String(gutter);
    if (els.contentRightGutterValue) els.contentRightGutterValue.textContent = String(gutter);
    if (els.autoShowMiniPlayerInput) {
        els.autoShowMiniPlayerInput.checked = state.prefs.autoShowMiniPlayer !== false;
    }
    if (els.linkNeighborTimesInput) {
        els.linkNeighborTimesInput.checked = state.prefs.linkNeighborTimes !== false;
    }
}

function saveLayoutSettingsFromForm({ live = false } = {}) {
    const fill = Boolean(els.contentFillWidthInput?.checked);
    const width = fill
        ? 0
        : clamp(Number(els.contentMaxWidthRange?.value) || 1100, 720, 2000);
    const align = els.contentAlignSelect?.value === 'left' ? 'left' : 'center';
    const gutter = clamp(Number(els.contentRightGutterRange?.value) || 0, 0, 480);
    const autoShow = els.autoShowMiniPlayerInput
        ? Boolean(els.autoShowMiniPlayerInput.checked)
        : state.prefs.autoShowMiniPlayer !== false;

    if (els.contentMaxWidthRange) els.contentMaxWidthRange.disabled = fill;
    if (els.contentMaxWidthValue) {
        els.contentMaxWidthValue.textContent = fill ? '填滿' : String(width);
    }
    if (els.contentRightGutterValue) {
        els.contentRightGutterValue.textContent = String(gutter);
    }

    state.prefs.contentMaxWidth = width;
    state.prefs.contentAlign = align;
    state.prefs.contentRightGutter = gutter;
    state.prefs.autoShowMiniPlayer = autoShow;
    setPrefs({
        contentMaxWidth: width,
        contentAlign: align,
        contentRightGutter: gutter,
        autoShowMiniPlayer: autoShow,
    });
    applyContentLayoutPrefs();
    if (!live && els.settingsMessage) {
        els.settingsMessage.textContent = '版面設定已套用。';
    }
}

function applySidebarPrefs() {
    const width = clamp(Number(state.prefs.sidebarWidth) || 320, 200, sidebarMaxWidth());
    els.app.style.setProperty('--sidebar-width', `${width}px`);
    els.app.classList.toggle('sidebar-collapsed', state.prefs.sidebarCollapsed === true);
    updateSidebarToggleLabel();
}

function sidebarMaxWidth() {
    return Math.min(600, Math.max(280, Math.floor(window.innerWidth * 0.6)));
}

function updateSidebarToggleLabel() {
    if (!els.sidebarToggle) return;
    const mobile = isMobileDock();
    const open = mobile
        ? els.app.classList.contains('sidebar-open')
        : !els.app.classList.contains('sidebar-collapsed');
    els.sidebarToggle.setAttribute('aria-expanded', String(open));
    if (els.sidebarToggleIcon) {
        els.sidebarToggleIcon.textContent = mobile ? '☰' : (open ? '⟨' : '☰');
    }
    els.sidebarToggle.title = open ? '隱藏檔案列表' : '顯示檔案列表';
}

function setSidebarOpen(open) {
    const next = Boolean(open);
    els.app.classList.toggle('sidebar-open', next);
    if (els.sidebarBackdrop) els.sidebarBackdrop.hidden = !next;
    updateSidebarToggleLabel();
}

function applyMiniPlayerVisibility() {
    const hidden = state.prefs.miniPlayerHidden === true;
    els.miniPlayer?.classList.toggle('hidden', hidden);
    if (els.playerToggle) {
        const text = hidden ? '顯示播放器' : '隱藏播放器';
        const label = els.playerToggle.querySelector('.btn-label');
        if (label) label.textContent = text; else els.playerToggle.textContent = text;
        els.playerToggle.setAttribute('aria-pressed', String(!hidden));
        els.playerToggle.setAttribute('aria-label', text);
        els.playerToggle.title = text;
    }
    applyMiniPlayerExpanded();
    if (!hidden) restoreMiniPlayerPosition();
    updateMiniPlayerHeight();
}

function setMiniPlayerHidden(hidden) {
    const next = Boolean(hidden);
    if (state.prefs.miniPlayerHidden === next) return;
    state.prefs.miniPlayerHidden = next;
    setPrefs({ miniPlayerHidden: next });
    applyMiniPlayerVisibility();
}

/** Show the floating player on play, unless the user opted out. */
function revealMiniPlayerIfAllowed() {
    if (state.prefs.autoShowMiniPlayer === false) return;
    setMiniPlayerHidden(false);
}

function isMobileDock() {
    return mobileDockQuery.matches;
}

function applyMiniPlayerExpanded() {
    if (!els.miniPlayer) return;
    const expanded = state.prefs.miniPlayerExpanded === true;
    els.miniPlayer.classList.toggle('mini-player--expanded', expanded);
    if (els.miniPlayerExpand) {
        els.miniPlayerExpand.textContent = expanded ? '▾' : '▴';
        els.miniPlayerExpand.setAttribute('aria-expanded', String(expanded));
        els.miniPlayerExpand.setAttribute('aria-label', expanded ? '收合播放器' : '展開播放器');
    }
}

function setMiniPlayerExpanded(expanded) {
    const next = Boolean(expanded);
    state.prefs.miniPlayerExpanded = next;
    setPrefs({ miniPlayerExpanded: next });
    applyMiniPlayerExpanded();
    updateMiniPlayerHeight();
}

function resetMiniPlayerPosition() {
    state.prefs.miniPlayerPos = null;
    setPrefs({ miniPlayerPos: null });
    clearMiniPlayerInlinePosition();
    if (els.settingsMessage) {
        els.settingsMessage.textContent = '播放器位置已重設。';
    }
}

function updateMiniPlayerHeight() {
    if (!els.app || !els.miniPlayer) return;
    const docked = isMobileDock()
        && state.prefs.miniPlayerHidden !== true
        && !els.miniPlayer.classList.contains('hidden');
    const height = docked ? els.miniPlayer.offsetHeight : 0;
    els.app.style.setProperty('--mini-player-height', `${height}px`);
}

function setupSidebarControls() {
    els.sidebarToggle.addEventListener('click', () => {
        if (isMobileDock()) {
            setSidebarOpen(!els.app.classList.contains('sidebar-open'));
            return;
        }
        const collapsed = !els.app.classList.contains('sidebar-collapsed');
        els.app.classList.toggle('sidebar-collapsed', collapsed);
        state.prefs.sidebarCollapsed = collapsed;
        setPrefs({ sidebarCollapsed: collapsed });
        updateSidebarToggleLabel();
    });

    els.sidebarBackdrop?.addEventListener('click', () => setSidebarOpen(false));

    let resizing = false;
    let startX = 0;
    let startWidth = 0;

    els.sidebarResizer.addEventListener('pointerdown', (event) => {
        if (els.app.classList.contains('sidebar-collapsed')) return;
        resizing = true;
        startX = event.clientX;
        startWidth = els.sidebar.getBoundingClientRect().width;
        els.sidebarResizer.setPointerCapture(event.pointerId);
        els.sidebarResizer.classList.add('dragging');
        document.body.classList.add('resizing-sidebar');
        event.preventDefault();
    });

    els.sidebarResizer.addEventListener('pointermove', (event) => {
        if (!resizing) return;
        const next = clamp(startWidth + (event.clientX - startX), 200, sidebarMaxWidth());
        els.app.style.setProperty('--sidebar-width', `${next}px`);
    });

    const stopResize = (event) => {
        if (!resizing) return;
        resizing = false;
        els.sidebarResizer.classList.remove('dragging');
        document.body.classList.remove('resizing-sidebar');
        try { els.sidebarResizer.releasePointerCapture(event.pointerId); } catch { /* ignore */ }
        const raw = els.app.style.getPropertyValue('--sidebar-width');
        const width = parseInt(raw, 10);
        if (Number.isFinite(width)) {
            state.prefs.sidebarWidth = width;
            setPrefs({ sidebarWidth: width });
        }
    };

    els.sidebarResizer.addEventListener('pointerup', stopResize);
    els.sidebarResizer.addEventListener('pointercancel', stopResize);

    window.addEventListener('resize', () => {
        const current = parseInt(els.app.style.getPropertyValue('--sidebar-width'), 10) || 320;
        const max = sidebarMaxWidth();
        if (current > max) {
            els.app.style.setProperty('--sidebar-width', `${max}px`);
        }
        handleDockModeChange();
    });
}

function mapPath(month) {
    return `audio_map3/${month}.json`;
}

/** "剛剛 / 12 分鐘前 / 3 小時前" — how trustworthy "this is fresh" feels. */
function relativeAge(date) {
    const mins = Math.round((Date.now() - date.getTime()) / 60000);
    if (mins < 1) return '剛剛';
    if (mins < 60) return `${mins} 分鐘前`;
    const hours = Math.round(mins / 60);
    if (hours < 24) return `${hours} 小時前`;
    return `${Math.round(hours / 24)} 天前`;
}

/** Compact stamp for the badge, full stamp + age for the tooltip. */
function formatCommitTime(iso) {
    const date = iso ? new Date(iso) : null;
    if (!date || Number.isNaN(date.getTime())) {
        return { short: '時間未知', full: '最後異動時間：讀不到（離線或 API 額度用完）' };
    }
    const pad = (n) => String(n).padStart(2, '0');
    return {
        short: `${date.getMonth() + 1}/${date.getDate()} ${pad(date.getHours())}:${pad(date.getMinutes())}`,
        full: `最後異動時間：${date.toLocaleString('zh-TW')}（${relativeAge(date)}）`,
    };
}

/**
 * Persistent "which copy of the JSON is on screen, and how old is it?"
 * indicator. The status pill cannot carry it: every play, time tweak and save
 * overwrites that line, so the answer would be gone seconds after loading.
 * Hover for the exact URL fetched and how to read the timestamp.
 */
function renderDataSource(url, commitDate) {
    const badge = els.dataSourceBadge;
    if (!badge) return;
    state.dataSource = { url, commitDate: commitDate || null };
    const when = formatCommitTime(state.dataSource.commitDate);
    // The commit time is the only freshness signal; when it cannot be read the
    // badge says so instead of quietly implying the file is current.
    badge.dataset.unknown = String(!state.dataSource.commitDate);
    badge.textContent = `來源 本站檔案 · ${when.short}`;
    badge.title = [
        '來源：本站檔案（與 /audio_map/ 相同：只讀這個網址伺服的檔案）',
        `網址：${url}`,
        when.full,
        '讀的是這個網址伺服的檔案（localhost＝本機工作樹；線上＝Pages 部署副本）。'
            + '上面是 main 最後 commit 的時間：內容可能比它新（本機未 commit 的修改）'
            + '或舊（Pages 建置未完成）。',
        '判斷新舊：剛存完就重新整理，這裡的時間應該接近你按儲存的時間；'
            + '若仍是舊時間，代表遠端還是存檔前的版本。',
    ].join('\n');
    badge.classList.remove('hidden');
}

function hideDataSource() {
    els.dataSourceBadge?.classList.add('hidden');
}

function serializeMap(map) {
    return `${JSON.stringify(map, null, 2)}\n`;
}

/** 存檔前把內部 sessions 模型轉回 audio_map3 的 系列/講次/段落 格式。 */
function serializeMapForSave(map) {
    return `${JSON.stringify(map2ToMap3(map), null, 2)}\n`;
}

function cloneMap(map) {
    return JSON.parse(JSON.stringify(map));
}

/** Round to millisecond precision used by labels / inject. */
function roundSeconds(value) {
    if (value == null || !Number.isFinite(value)) return null;
    return Math.round(Math.max(0, value) * 1000) / 1000;
}

/**
 * Parse a time marker line. Accepts fullwidth/halfwidth colon and optional spaces
 * (qa parser only matches fullwidth `：`).
 */
function parseTimeMarkerValue(text) {
    const fromQa = parseRanges(text || '')[0];
    if (fromQa) return fromQa;
    const match = String(text || '').match(
        /(?:開場時間|收場時間|時間)\s*[:：]\s*(\d{2}:\d{2}:\d{2}[.,]\d{3})\s*-\s*(\d{2}:\d{2}:\d{2}[.,]\d{3})/,
    );
    if (!match) return null;
    const startLabel = match[1].replace(',', '.');
    const endLabel = match[2].replace(',', '.');
    return {
        label: `${startLabel} - ${endLabel}`,
        startLabel,
        endLabel,
        start: timecodeToSeconds(startLabel),
        end: timecodeToSeconds(endLabel),
    };
}

/** Write start/end + labels onto a map item from a parsed range. */
function applyRangeToItem(item, range, { markManual = true } = {}) {
    const start = roundSeconds(range.start);
    const end = roundSeconds(range.end);
    item.start = start;
    item.end = end;
    item.start_label = start != null ? secondsToTimecode(start) : null;
    item.end_label = end != null ? secondsToTimecode(end) : null;
    if (markManual || item.status === 'missing') item.status = 'manual';
}

/** Keep numeric seconds and label strings in sync for one item. */
function normalizeItemTimes(item) {
    if (!item || typeof item !== 'object') return;
    let start = item.start;
    let end = item.end;
    if ((start == null || end == null) && item.start_label && item.end_label) {
        start = timecodeToSeconds(String(item.start_label).replace(',', '.'));
        end = timecodeToSeconds(String(item.end_label).replace(',', '.'));
    }
    if (start == null || end == null || !Number.isFinite(start) || !Number.isFinite(end)) {
        return;
    }
    start = roundSeconds(start);
    end = roundSeconds(end);
    if (end < start) end = start;
    item.start = start;
    item.end = end;
    item.start_label = secondsToTimecode(start);
    item.end_label = secondsToTimecode(end);
    if (item.status === 'missing') item.status = 'manual';
}

function normalizeMapTimes(map) {
    for (const session of map?.sessions || []) {
        if (session.opening) normalizeItemTimes(session.opening);
        for (const seg of session.segments || []) normalizeItemTimes(seg);
        if (session.closing) normalizeItemTimes(session.closing);
    }
    return map;
}

/**
 * Pull times from visible marker inputs into state.map (so Save works even if
 * the input was edited but not blurred / change-committed yet).
 * @returns {{ ok: true } | { ok: false, message: string }}
 */
function flushEditorTimesIntoMap() {
    const items = sessionItems();
    for (const card of els.editorRoot.querySelectorAll('.segment-card')) {
        const idx = Number(card.dataset.segmentIndex);
        const entry = items[idx];
        const input = card.querySelector('.marker-input');
        if (!entry || !input) continue;
        const range = parseTimeMarkerValue(input.value);
        if (!range || !Number.isFinite(range.start) || !Number.isFinite(range.end)) {
            const label = entry.kind === 'opening' ? '開場'
                : entry.kind === 'closing' ? '收場'
                : `第 ${entry.number} 段`;
            return {
                ok: false,
                message: `${label} 時間格式無效，請使用 00:00:00.000 - 00:00:00.000`,
            };
        }
        const hadTimes = entry.item.start != null && entry.item.end != null;
        const nextStart = roundSeconds(range.start);
        const nextEnd = roundSeconds(range.end);
        // Placeholder "00:00:00.000 - 00:00:00.000" for unset items must not be written.
        if (!hadTimes && nextStart === 0 && nextEnd === 0) {
            continue;
        }
        const prevStart = roundSeconds(entry.item.start);
        const prevEnd = roundSeconds(entry.item.end);
        const changed = prevStart !== nextStart || prevEnd !== nextEnd;
        const linkNeighbors = state.prefs.linkNeighborTimes !== false;
        const zeroLocked = isZeroItem(entry.item);
        if (zeroLocked) {
            // 零長度段：起訖強制相等（以輸入的結束值為準）。
            applyRangeToItem(entry.item, { ...range, start: range.end }, { markManual: changed || entry.item.status === 'manual' });
            collapseToZero(entry.item);
        } else {
            applyRangeToItem(entry.item, range, { markManual: changed || entry.item.status === 'manual' });
        }
        if (linkNeighbors && !zeroLocked) {
            if (changed && nextStart !== prevStart) {
                propagateEdgeThroughZero(idx, 'start', roundSeconds(range.start));
            }
            if (changed && nextEnd !== prevEnd) {
                propagateEdgeThroughZero(idx, 'end', roundSeconds(range.end));
            }
        }
        input.value = formatTimeMarker(entry.item, entry.kind);
        input.dataset.startTc = entry.item.start_label;
        input.dataset.endTc = entry.item.end_label;
        const playButton = input.closest('.marker-line')?.querySelector('.play-range');
        if (playButton) updatePlayButton(playButton, input.value, idx, entry.title, zeroLocked);
    }
    normalizeMapTimes(state.map);
    return { ok: true };
}

function prepareMapForSave() {
    const flush = flushEditorTimesIntoMap();
    if (!flush.ok) return flush;
    normalizeMapTimes(state.map);
    return { ok: true };
}

// ---- 「零長度」段落（師父沒念）--------------------------------------
// 勾選卡片右上角「零長度」＝這一段完全沒有對應音檔（長度為零）。行為：
//   * 起訖永遠相等（零寬），手動輸入會被壓回同一點；
//   * 調整前／後段落時，本段邊界自動吸附（不會被拉開，可穿越連續多個零段）；
//   * 不可點播（無音可播）；電子書注入時跳過（等同零寬段）。
// ⚠️ 與 audio_map2 的「無音訊」不同：講經只提供零長度，絕不可把 start/end 清成 null。
function isZeroItem(item) {
    return item?.zero === true;
}

/** 把段落壓成零寬 [t, t]；尚無任何時間時落在 0（錨點恆以起始為優先）。 */
function collapseToZero(item) {
    if (!item) return;
    const t = Number.isFinite(item.start) ? item.start
        : Number.isFinite(item.end) ? item.end : 0;
    item.start = t;
    item.end = t;
    item.start_label = secondsToTimecode(t);
    item.end_label = secondsToTimecode(t);
}

/** 從 idx 出發往 dir 方向找第一個「非零長度」段落的 index；找不到回 null。 */
function resolveZeroChain(items, idx, dir) {
    for (let i = idx + dir; i >= 0 && i < items.length; i += dir) {
        if (!isZeroItem(items[i].item)) return i;
    }
    return null;
}

/**
 * 把 segmentIndex 一側的時間同步給相鄰段落（可穿越中間的零長度段）：
 * 改 start → 上一個非零段的 end；改 end → 下一個非零段的 start；
 * 夾在中間的零長度段兩邊一起吸到同一點。沒有零長度段時，行為與
 * 「同步緊鄰段落」完全相同。
 */
function propagateEdgeThroughZero(segmentIndex, edge, seconds) {
    const items = sessionItems();
    if (edge === 'start') {
        const target = resolveZeroChain(items, segmentIndex, -1);
        if (target == null) return;
        for (let k = segmentIndex - 1; k > target; k -= 1) {
            setSegmentEdge(k, 'start', seconds, { markEdited: false });
            setSegmentEdge(k, 'end', seconds, { markEdited: false });
        }
        setSegmentEdge(target, 'end', seconds, { markEdited: false });
    } else {
        const target = resolveZeroChain(items, segmentIndex, +1);
        if (target == null) return;
        for (let k = segmentIndex + 1; k < target; k += 1) {
            setSegmentEdge(k, 'start', seconds, { markEdited: false });
            setSegmentEdge(k, 'end', seconds, { markEdited: false });
        }
        setSegmentEdge(target, 'start', seconds, { markEdited: false });
    }
}

function currentSession() {
    return state.map?.sessions?.find((s) => s.session_id === state.sessionId) || null;
}

/** 把「合併時間軸」上的絕對秒數，對應到實際音檔與該檔內局部秒數。
   audio_map2 的 split session（media_kind=split）把多個音檔串成一條時間軸：
   part[0] 佔 [0, dur0)，part[1] 佔 [dur0, dur0+dur1)… 。單檔則直接回該檔。 */
function resolvePlayback(session, start, end) {
    const parts = session?.media_parts || [];
    if (!parts.length) {
        activePartBase = 0;
        return { file: session?.audio_file || '', start, end };
    }
    if (parts.length === 1) {
        activePartBase = 0;
        return { file: parts[0].audio_file || session?.audio_file || '', start, end };
    }
    let base = 0;
    let hit = parts[0];
    for (const p of parts) {
        const dur = p.duration_est || 0;
        if (start == null || start < base + dur || p === parts[parts.length - 1]) {
            hit = p;
            break;
        }
        base += dur;
    }
    const localStart = start == null ? 0 : Math.max(0, start - base);
    const localEnd = end == null ? undefined : end - base;
    activePartBase = base;
    return { file: hit.audio_file || session?.audio_file || '', start: localStart, end: localEnd };
}

function originalSession() {
    return state.originalMap?.sessions?.find((s) => s.session_id === state.sessionId) || null;
}

function sessionItems() {
    const session = currentSession();
    if (!session) return [];
    const items = [];
    if (session.opening) {
        items.push({ kind: 'opening', item: session.opening, number: '開場', title: '開場' });
    }
    for (const seg of session.segments || []) {
        const q = seg.q_text || '';
        // 講經段落：無「提問/回答」之分，整段即內容。標題顯示序號＋pid，
        // 正文（answer_body）顯示完整文字。
        items.push({
            kind: 'segment',
            item: seg,
            number: String(seg.index),
            title: `第 ${seg.index} 段 · ${seg.stable_key || ''}`,
        });
    }
    if (session.closing) {
        items.push({ kind: 'closing', item: session.closing, number: '收場', title: '收場' });
    }
    return items;
}

/** Items that must be listened to before the session counts as complete. */
function mustCalibrateItems(session) {
    const items = [...(session.segments || [])];
    if (session.closing) items.push(session.closing);
    return items;
}

/**
 * 本講是否已把所有需要校對的項目確認完畢。
 * 判定與右側「確認」統計同源：正文段落＋收場；開場不計；
 * zero 段因沒有音檔可聽，直接視為已確認。
 */
function isSessionFullyConfirmed(session) {
    return areAllItemsConfirmed(mustCalibrateItems(session));
}

function itemKindLabel(kind, number) {
    if (kind === 'opening') return '開場';
    if (kind === 'closing') return '收場';
    return `第 ${number} 段`;
}

// ---- audio_map3（系列/講次/段落）↔ audio_map2 內部（month/session/segment）轉換 ----
// 內部沿用 audio_map2 的 model（sessions[].segments[]），僅在載入／存檔時互轉：
//   段落 paragraph → segment（q_text = answer_text = text、stable_key = pid、
//   confidence = conf、status = confirmed? 'reviewed' : 'auto'、meta.lastPlayed = confirmed 以沿用「已聽=完成」機制）
function map3ToMap2(data) {
    const sessions = [];
    const lectures = data?.lectures || {};
    for (const n of Object.keys(lectures).sort((a, b) => Number(a) - Number(b))) {
        const lec = lectures[n];
        const segments = (lec.paragraphs || []).map((p, i) => {
            const seg = {
                index: i + 1,
                stable_key: p.pid,
                q_text: p.text || '',
                answer_text: p.text || '',
                questioner: null,
                start: p.start ?? null,
                end: p.end ?? null,
                start_label: p.start != null ? secondsToTimecode(p.start) : null,
                end_label: p.end != null ? secondsToTimecode(p.end) : null,
                status: p.confirmed ? 'reviewed' : (p.method === 'miss' ? 'missing' : 'auto'),
                confidence: Number.isFinite(p.conf) ? p.conf : 1,
                notes: p.method === 'miss' || p.conf < 0.5 ? '待人工確認' : '',
                // 「音檔長度為零」：師父沒念這段（經文不念誦），行為等同零寬段。
                zero: p.zero === true,
                meta: p.confirmed ? { lastPlayed: p.confirmed } : {},
            };
            return seg;
        });
        sessions.push({
            session_id: `${data.series}:${n}`,
            session_label: lec.title || `第 ${n} 講`,
            audio_file: lec.audio || '',
            reviewed: !!lec.reviewed,
            duration: lec.duration ?? null,
            segments,
        });
    }
    return { version: 1, series: data.series, book_number: data.book_number, sessions };
}

function map2ToMap3(map) {
    const lectures = {};
    for (const s of map?.sessions || []) {
        const [, n] = String(s.session_id || ':').split(':');
        lectures[n || s.session_id] = {
            audio: s.audio_file || '',
            title: s.session_label || '',
            duration: s.duration ?? null,
            reviewed: !!s.reviewed,
            paragraphs: (s.segments || []).map((seg) => {
                const para = {
                    pid: seg.stable_key,
                    text: seg.q_text || seg.answer_text || '',
                    start: seg.start ?? null,
                    end: seg.end ?? null,
                    conf: Number.isFinite(seg.confidence) ? seg.confidence : 1,
                    method: seg.notes?.includes('待人工') ? 'miss' : 'ngram',
                    // 勾了「零長度」（zero）的段即使沒有最後播放／最後編輯，也寫回 confirmed。
                    confirmed: Boolean(seg.meta?.lastPlayed) || seg.zero === true,
                };
                // 只在勾選時寫入，避免整份 JSON 每段多出一個 "zero": false 欄位。
                if (seg.zero === true) para.zero = true;
                return para;
            }),
        };
    }
    return {
        series: map?.series || '',
        book_number: map?.book_number ?? null,
        generated_at: new Date().toISOString(),
        lectures,
    };
}

async function loadMonth(month, { forceRemote = false } = {}) {
    if (state.dirty && !forceRemote) {
        const ok = window.confirm('目前有未儲存變更，確定要切換月份並丟棄嗎？');
        if (!ok) {
            els.monthSelect.value = state.month;
            return;
        }
    }

    clearNudgeBurst();
    setStatus('正在載入…', 'loading');
    hideDataSource();
    state.month = month;
    els.monthSelect.value = month;
    state.sessionId = null;
    state.activeSegmentIndex = null;
    jumpCursor = null;
    state.usingDraft = false;

    const path = mapPath(month);
    const draft = forceRemote ? null : await getDraft(path);

    try {
        // Same-origin only (same as /audio_map/): a localhost preview reads the
        // working tree, the deployed site reads the Pages copy. `no-store` so a
        // fresh deploy shows up on the next reload. GitHub is used only for the
        // save SHA, the optional force-remote pull and the last-commit time.
        let text;
        let sha = '';
        let commitInfo = null;

        const mapUrl = new URL(`${MAP_BASE}${month}.json`, window.location.href).href;
        const localRes = await fetch(mapUrl, { cache: 'no-store' });
        if (!localRes.ok) throw new Error(`無法載入 ${month}.json (${localRes.status})`);
        text = await localRes.text();

        try {
            // Run both in parallel: sha for the save, last-commit time for the
            // source badge. Neither is required to render the map.
            const [remote, lastCommit] = await Promise.allSettled([
                getFile(path),
                getLastCommit(path),
            ]);
            if (remote.status === 'fulfilled') {
                sha = remote.value.sha;
                if (forceRemote) {
                    text = remote.value.text;
                }
            }
            if (lastCommit.status === 'fulfilled') {
                commitInfo = lastCommit.value;
            }
        } catch {
            // Public fetch / no PAT: save will re-fetch sha later.
        }

        if (draft && draft.text && draft.text !== text) {
            const choice = await askDraftChoice(path, draft);
            if (choice === 'draft') {
                text = draft.text;
                sha = draft.sha || sha;
                state.usingDraft = true;
            } else if (choice === 'discard') {
                await clearDraft(path);
            }
        }

        let map = JSON.parse(text);
        // 講經段落：把 audio_map3 的 系列/講次/段落 轉成內部 sessions 模型。
        // 草稿存的是內部 sessions 模型（serializeMap），不能再轉一次，否則會變成 0 講。
        map = Array.isArray(map?.sessions) ? map : map3ToMap2(map);
        state.map = map;
        state.originalMap = cloneMap(map);
        state.currentSha = sha;
        state.dirty = false;
        state.draftPaths = listDraftPaths();
        resetHistory();
        state.prefs.lastMonth = month;
        setPrefs({ lastMonth: month });
        renderSessionList();
        els.welcomePanel.classList.remove('hidden');
        els.documentPanel.classList.add('hidden');
        els.editorRoot.innerHTML = '';
        els.saveButton.disabled = true;
        els.draftBadge.classList.toggle('hidden', !state.usingDraft);
        setStatus(`已載入 ${month}（${state.map.sessions?.length || 0} 講）`, 'ok');
        renderDataSource(mapUrl, commitInfo?.date);
    } catch (error) {
        hideDataSource();
        els.fileList.innerHTML = `<div class="empty-state error">載入失敗：${escapeHtml(error.message)}</div>`;
        setStatus(`載入失敗：${error.message}`, 'error');
    }
}

/** Copy PDF question/answer fields from `source` onto `target` (by session/stable_key). */
function mergePdfTextFrom(target, source) {
    if (!target || !source) return target;
    const srcById = new Map((source.sessions || []).map((s) => [s.session_id, s]));
    const out = cloneMap(target);
    for (const session of out.sessions || []) {
        const src = srcById.get(session.session_id);
        if (!src) continue;
        if (src.opening) {
            session.opening = session.opening || {};
            for (const k of ['text', 'text_preview']) {
                if (src.opening[k]) session.opening[k] = src.opening[k];
            }
        }
        if (src.closing) {
            session.closing = session.closing || {};
            for (const k of ['text', 'text_preview']) {
                if (src.closing[k]) session.closing[k] = src.closing[k];
            }
        }
        const srcSegs = new Map(
            (src.segments || []).map((seg) => [seg.stable_key || `#${seg.index}`, seg]),
        );
        for (const seg of session.segments || []) {
            const ss = srcSegs.get(seg.stable_key || `#${seg.index}`);
            if (!ss) continue;
            for (const k of ['q_text', 'q_preview', 'answer_text', 'answer_preview', 'questioner', 'question_time']) {
                if (ss[k] != null && ss[k] !== '') seg[k] = ss[k];
            }
        }
    }
    return out;
}

function askDraftChoice(path, draft) {
    return new Promise((resolve) => {
        const date = draft.savedAt ? new Date(draft.savedAt).toLocaleString('zh-TW') : '未知時間';
        const pending = getPendingSave();
        const interrupted = pending?.path === path
            ? '（上次按「儲存到 GitHub」後就離開了頁面，那次上傳沒有完成，'
              + '所以遠端還是存檔前的版本。）'
            : '';
        els.draftMessage.textContent = `${path} 有本機草稿，最後暫存時間：${date}。${interrupted}`;
        const onClose = () => {
            els.draftDialog.removeEventListener('close', onClose);
            resolve(els.draftDialog.returnValue || 'remote');
        };
        els.draftDialog.addEventListener('close', onClose);
        els.draftDialog.showModal();
    });
}

/** 側邊欄／標題共用的 session 顯示名稱：`date` + 來源；但單音檔日
    的 `source` 是佔位值 `main`（主頻道，無貼吧／微信之分），只顯示日期。 */
function sessionLabel(session) {
    return session?.session_label || session?.session_id || '';
}

function renderSessionList() {
    els.fileList.innerHTML = '';
    const sessions = state.map?.sessions || [];
    let shown = 0;
    for (const session of sessions) {
        const label = sessionLabel(session);
        shown += 1;
        const stats = countSessionMeta(session);
        const row = document.createElement('div');
        row.className = 'file-row';
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'file-item' + (session.session_id === state.sessionId ? ' active' : '');
        btn.dataset.status = sessionListenStatus(stats);
        btn.innerHTML = `
            <span class="draft-dot hidden"></span>
            <div class="file-item-body">
                <span class="file-name">${escapeHtml(label)}</span>
                <span class="file-stats">✓${stats.matched} · ✗${stats.missing} · ${stats.total} 段 · 確認 ${stats.completed}</span>
            </div>
        `;
        btn.addEventListener('click', () => selectSession(session.session_id));
        row.append(btn);
        els.fileList.append(row);
    }
    if (!shown) {
        els.fileList.innerHTML = '<div class="empty-state">沒有講次資料</div>';
    }
}

/**
 * Session complete only when every must-calibrate item (all Q&A + 收場) was listened.
 * 開場 is optional and does not gate completion.
 */
function sessionListenStatus(stats) {
    const must = stats.mustTotal || 0;
    const completed = stats.completed || 0;
    if (must === 0) return 'empty';
    if (completed >= must) return 'all';
    if (completed > 0) return 'partial';
    return 'none';
}

function countSessionMeta(session) {
    const rangeItems = [];
    if (session.opening) rangeItems.push(session.opening);
    rangeItems.push(...(session.segments || []));
    if (session.closing) rangeItems.push(session.closing);

    let matched = 0;
    let missing = 0;
    for (const item of rangeItems) {
        if (item.start != null && item.status !== 'missing') matched += 1;
        else missing += 1;
    }

    const mustItems = mustCalibrateItems(session);
    let completed = 0;
    let both = 0;
    let played = 0;
    let edited = 0;
    let none = 0;
    for (const item of mustItems) {
        const hasPlayed = Boolean(item?.meta?.lastPlayed) || isZeroItem(item);
        const hasEdited = Boolean(item?.meta?.lastEdited);
        // 「完成」= 必須項已聽過（含收場；不含開場）；零長度段無音可聽，直接算已確認。
        if (hasPlayed) completed += 1;
        if (hasPlayed && hasEdited) both += 1;
        else if (hasPlayed) played += 1;
        else if (hasEdited) edited += 1;
        else none += 1;
    }
    return {
        matched,
        missing,
        total: session.segments?.length || 0,
        completed,
        both,
        played,
        edited,
        none,
        all: rangeItems.length,
        mustTotal: mustItems.length,
        hasClosing: Boolean(session.closing),
    };
}

function selectSession(sessionId) {
    clearNudgeBurst({ commit: true });
    state.sessionId = sessionId;
    state.activeSegmentIndex = null;
    jumpCursor = null;
    state.prefs.lastMonth = state.month;
    state.prefs.lastSessionId = sessionId;
    setPrefs({ lastMonth: state.month, lastSessionId: sessionId });
    setActiveSegment(null);
    renderSessionList();
    els.fileList.querySelector('.file-item.active')?.scrollIntoView({ block: 'nearest' });
    renderEditor();
    if (autoMarkSessionReviewed()) {
        commitHistory();
        setStatus('全部段落已確認，已自動勾選「本講已完成校對（reviewed）」', 'ok');
    }
    scrollEditorToProgress();
    if (isMobileDock()) setSidebarOpen(false);
}

/** 「完成」= 聽過（有 lastPlayed）。捲到最後一段完成處；都沒完成則捲到頂。 */
function scrollEditorToProgress() {
    const workspace = els.workspace;
    if (!workspace) return;
    const items = sessionItems();
    let lastCompleted = -1;
    for (let i = 0; i < items.length; i += 1) {
        if (isItemConfirmed(items[i].item)) lastCompleted = i;
    }
    const apply = () => {
        if (lastCompleted < 0) {
            workspace.scrollTop = 0;
            return;
        }
        const card = els.editorRoot.querySelector(
            `.segment-card[data-segment-index="${lastCompleted}"]`,
        );
        if (!card) {
            workspace.scrollTop = 0;
            return;
        }
        const top = card.getBoundingClientRect().top
            - workspace.getBoundingClientRect().top
            + workspace.scrollTop;
        workspace.scrollTop = Math.max(0, top - 8);
    };
    // Wait past title autoGrow microtasks + layout.
    requestAnimationFrame(() => requestAnimationFrame(apply));
}

// ---- 段落跳瀏（下一個未確認／已確認）--------------------------------------
// 「確認」＝ 聽過（meta.lastPlayed 有值）或勾了「零長度」（zero: true，無音可聽），
//   與側邊欄「確認 N」／完成判定同源；零長度段不會被當成未確認跳到。
// 跳瀏＝只定位（不播放、不寫 lastPlayed，避免誤標已確認）；右鍵／長按才播放並記錄。
function isItemConfirmed(item) {
    return Boolean(item?.meta?.lastPlayed) || isZeroItem(item);
}

/**
 * 從 currentIndex 出發找下一段符合 wanted（true=已確認、false=未確認）的段落。
 * 依序前進、循環整份清單，最多掃一輪（items.length 步）。
 * @returns {number|null} 目標 index；整份都沒有符合時回 null
 */
function findSegmentByConfirmed(items, currentIndex, wanted) {
    if (!items.length) return null;
    for (let step = 1; step <= items.length; step += 1) {
        const i = (currentIndex + step) % items.length;
        // 開場不列入跳瀏掃描（與側邊欄統計一致：只計正文段落＋收場）。
        if (items[i].kind === 'opening') continue;
        if (isItemConfirmed(items[i].item) === wanted) return i;
    }
    return null;
}

function jumpToSegmentByConfirmed(wanted, { play = false } = {}) {
    const items = sessionItems();
    if (!items.length) return;
    const current = play ? state.activeSegmentIndex : jumpCursor;
    const startIdx = current == null ? items.length - 1 : current;
    const target = findSegmentByConfirmed(items, startIdx, wanted);
    if (target == null) {
        const curLabel = itemKindLabel(items[startIdx]?.kind, items[startIdx]?.number);
        setStatus(wanted
            ? `「${curLabel}」之後（含循環）沒有已確認的段落`
            : `「${curLabel}」之後（含循環）沒有未確認的段落`, 'ok');
        return;
    }
    jumpCursor = target; // 這次定位的段落，下一次定位從它之後找。
    if (play) setActiveSegment(target);
    const card = els.editorRoot.querySelector(`.segment-card[data-segment-index="${target}"]`);
    card?.scrollIntoView({ block: 'start', behavior: 'smooth' });
    if (card) {
        card.classList.remove('jump-target');
        void card.offsetWidth;
        card.classList.add('jump-target');
        card.addEventListener('animationend', () => card.classList.remove('jump-target'), { once: true });
    }
    const label = itemKindLabel(items[target].kind, items[target].number);
    if (!play) {
        // 只定位：不播放、不寫入「最後播放」，也不改變作用中段落（避免跳瀏誤標已確認）。
        setStatus(`已定位${label}（${wanted ? '已確認' : '未確認'}）`, 'ok');
        return;
    }
    playSegmentByIndex(target);
    setStatus(`已跳到${label}（${wanted ? '已確認' : '未確認'}）並播放`, 'ok');
}

function updateJumpCount() {
    if (!els.jumpConfirmCount) return;
    // 與側邊欄統計一致：只計正文段落＋收場，開場（kind:'opening'）不計，避免數字差 1。
    const unconfirmed = sessionItems()
        .filter((e) => e.kind !== 'opening' && !isItemConfirmed(e.item)).length;
    els.jumpConfirmCount.textContent = String(unconfirmed);
}

/** 綁定常駐跳瀏工具列（index.html 靜態 #jumpNav；確認數由 updateJumpCount 更新）。
 *  左鍵／快捷鍵：只捲動定位（不播放、不寫「最後播放」）；右鍵／長按：定位並播放。 */
function bindJumpNav() {
    const bind = (btn, wanted) => {
        if (!btn) return;
        btn.addEventListener('click', () => jumpToSegmentByConfirmed(wanted));
        btn.addEventListener('contextmenu', (event) => {
            event.preventDefault();
            jumpToSegmentByConfirmed(wanted, { play: true });
        });
        bindLongPressMenu(btn, (event) => {
            event.preventDefault();
            jumpToSegmentByConfirmed(wanted, { play: true });
        });
    };
    bind(els.jumpUnconfirmedButton, false);
    bind(els.jumpConfirmedButton, true);
}

function renderEditor() {
    const session = currentSession();
    if (!session) return;
    els.welcomePanel.classList.add('hidden');
    els.documentPanel.classList.remove('hidden');
    els.documentPath.textContent = mapPath(state.month);
    els.documentTitle.textContent = sessionLabel(session);
    els.segmentCount.textContent = session.audio_file || '';
    els.conflictBanner.classList.add('hidden');

    const items = sessionItems();
    updateMetaStrip(items);
    els.editorRoot.innerHTML = '';
    // 常駐跳瀏工具列（#jumpNav，在 topbar 左側）。
    els.jumpNav?.classList.remove('hidden');
    items.forEach((entry, index) => {
        els.editorRoot.append(renderSegmentCard(entry, index));
    });
    // 最下面一段之下：講次層級「已校對（reviewed）」checkbox，
    // 對應 JSON `lectures.{N}.reviewed`，勾選後 gen html 才會注入本講跟播。
    els.editorRoot.append(renderSessionReview(session));
    recomputeDirty();
    updateHistoryButtons();
    updateJumpCount();
}

/**
 * 當本講所有需要校對的段落都已確認時，自動勾選講次 reviewed。
 * 只做 false → true；不會反向取消人工已標記的 reviewed。
 */
function autoMarkSessionReviewed(session = currentSession()) {
    if (!session || session.reviewed || !isSessionFullyConfirmed(session)) return false;
    session.reviewed = true;

    const wrap = els.editorRoot?.querySelector('.session-review');
    if (wrap) {
        wrap.classList.add('is-reviewed');
        const checkbox = wrap.querySelector('input[type="checkbox"]');
        if (checkbox) checkbox.checked = true;
    }
    return true;
}

/** 講次層級「reviewed」控制列：切換 `session.reviewed` → 存檔寫回 `lectures.{N}.reviewed`。 */
function renderSessionReview(session) {
    const wrap = document.createElement('div');
    wrap.className = 'session-review' + (session.reviewed ? ' is-reviewed' : '');

    const label = document.createElement('label');
    label.className = 'checkbox-row';
    const checkbox = document.createElement('input');
    checkbox.type = 'checkbox';
    checkbox.checked = Boolean(session.reviewed);
    checkbox.setAttribute('aria-label', '本講已完成校對（reviewed）');
    const labelText = document.createElement('span');
    labelText.textContent = '本講已完成校對（reviewed）';
    label.append(checkbox, labelText);

    const hint = document.createElement('div');
    hint.className = 'session-review-hint';
    hint.textContent = '全部段落確認後會自動勾選（仍可手動取消）。勾選即把此講標為 reviewed=true'
        + '（寫回 JSON「lectures」數字鍵的 "reviewed" 欄位）。只有 reviewed 的講次，生成 HTML'
        + '（gen html）時才會注入隨段跟播時間；儲存後需重跑 books2ebook gen_all.py。';

    checkbox.addEventListener('change', () => {
        const current = currentSession();
        if (!current) return;
        commitHistory();
        current.reviewed = checkbox.checked;
        wrap.classList.toggle('is-reviewed', checkbox.checked);
        renderSessionList();
        commitHistory();
        setStatus(checkbox.checked ? '已標記本講為已校對（reviewed）' : '已取消本講 reviewed 標記', 'ok');
    });

    wrap.append(label, hint);
    return wrap;
}

function updateMetaStrip(items) {
    // Meta strip tracks must-calibrate items only (segments + 收場).
    const must = items.filter((e) => e.kind === 'segment' || e.kind === 'closing');
    let completed = 0;
    let played = 0;
    let edited = 0;
    let none = 0;
    for (const { item } of must) {
        // 零長度段（zero: true）沒有最後播放／最後編輯，也一律視為已確認。
        const hasPlayed = Boolean(item?.meta?.lastPlayed) || isZeroItem(item);
        const hasEdited = Boolean(item?.meta?.lastEdited);
        if (hasPlayed) completed += 1;
        if (hasPlayed && !hasEdited) played += 1;
        else if (!hasPlayed && hasEdited) edited += 1;
        else if (!hasPlayed && !hasEdited) none += 1;
    }
    els.metaTotalCount.textContent = String(must.length);
    els.metaBothCount.textContent = String(completed);
    els.metaPlayedOnlyCount.textContent = String(played);
    els.metaEditedOnlyCount.textContent = String(edited);
    els.metaNoneCount.textContent = String(none);
    updateJumpCount();
}

function renderSegmentCard(entry, segmentIndex) {
    const { item, number, title, kind } = entry;
    const node = els.segmentTemplate.content.firstElementChild.cloneNode(true);
    node.dataset.segmentIndex = String(segmentIndex);
    node.dataset.kind = kind;
    node.querySelector('.segment-number').textContent = itemKindLabel(kind, number);

    const titleField = node.querySelector('.segment-title');
    titleField.value = title;
    titleField.readOnly = true;
    titleField.dataset.locked = '1';
    queueMicrotask(() => autoGrow(titleField, { allowShrink: true }));

    updateSegmentMetaChips(node, item);
    node.querySelector('.segment-edit-toggle')?.addEventListener('click', () => toggleSegmentEditing(node));
    node.querySelector('.reset-segment').addEventListener('click', () => resetSegment(segmentIndex));
    for (const button of node.querySelectorAll('.seg-meta-clear')) {
        button.addEventListener('click', () => clearSegmentMeta(segmentIndex, button.dataset.field));
    }
    node.querySelector('.copy-segment')?.addEventListener('click', (event) => {
        copySegmentAnswer(segmentIndex, event.currentTarget);
    });

    const body = node.querySelector('.segment-body');

    // Time marker line (qa style)
    const timeLine = document.createElement('div');
    timeLine.className = 'marker-line';
    const timeInput = document.createElement('input');
    timeInput.type = 'text';
    timeInput.className = 'marker-input';
    timeInput.spellcheck = false;
    timeInput.value = formatTimeMarker(item, kind);
    timeInput.setAttribute('aria-label', '段落時間（格式：時間：HH:MM:SS.mmm - HH:MM:SS.mmm）');
    timeInput.title = '格式：時間：HH:MM:SS.mmm - HH:MM:SS.mmm';
    const initRange = parseTimeMarkerValue(timeInput.value);
    if (initRange) {
        timeInput.dataset.startTc = initRange.startLabel;
        timeInput.dataset.endTc = initRange.endLabel;
    }
    const playButton = document.createElement('button');
    playButton.type = 'button';
    playButton.className = 'button button-secondary play-range';
    updatePlayButton(playButton, timeInput.value, segmentIndex, title, isZeroItem(item));
    timeInput.addEventListener('change', () => {
        const range = parseTimeMarkerValue(timeInput.value);
        if (!range) {
            setStatus('時間格式無效，請使用 時間：00:00:00.000 - 00:00:00.000', 'error');
            timeInput.value = formatTimeMarker(item, kind);
            return;
        }
        const startChanged = range.startLabel !== timeInput.dataset.startTc;
        const endChanged = range.endLabel !== timeInput.dataset.endTc;
        commitHistory();
        applyRangeToItem(item, range);
        if (isZeroItem(item)) {
            // 零長度段：起訖強制相等（以手動輸入的結束值為準）。
            collapseToZero(item);
            timeInput.value = formatTimeMarker(item, kind);
            timeInput.dataset.startTc = item.start_label;
            timeInput.dataset.endTc = item.end_label;
            updatePlayButton(playButton, timeInput.value, segmentIndex, title, true);
            onSegmentEdit(segmentIndex);
            commitHistory();
            return;
        }
        timeInput.value = formatTimeMarker(item, kind);
        timeInput.dataset.startTc = item.start_label;
        timeInput.dataset.endTc = item.end_label;
        if (startChanged) {
            if (state.prefs.linkNeighborTimes !== false) {
                propagateEdgeThroughZero(segmentIndex, 'start', range.start);
            }
        }
        if (endChanged) {
            if (state.prefs.linkNeighborTimes !== false) {
                propagateEdgeThroughZero(segmentIndex, 'end', range.end);
            }
        }
        updatePlayButton(playButton, timeInput.value, segmentIndex, title, isZeroItem(item));
        onSegmentEdit(segmentIndex);
        commitHistory();
        renderSessionList();
    });
    timeInput.addEventListener('input', () => {
        updatePlayButton(playButton, timeInput.value, segmentIndex, title, isZeroItem(item));
    });
    // ←→ 只移動游標，不要冒泡到微調快捷鍵；↑↓／P／R／S 仍可冒泡生效。
    timeInput.addEventListener('keydown', (event) => {
        if (isArrowLeftRight(event)) event.stopPropagation();
    });
    timeLine.append(timeInput, playButton);
    body.append(timeLine);

    // 「零長度」checkbox：卡片右上角。勾選＝這一段完全沒有對應音檔（師父沒念），
    // 起訖壓成相等，前後段落調整時自動吸附此段邊界，且不可點播。
    if (kind === 'segment') {
        const zeroLabel = document.createElement('label');
        zeroLabel.className = 'checkbox-row compact segment-zero-toggle';
        zeroLabel.title = '勾選表示此段音檔長度為零（師父未念）：起訖永遠相等、'
            + '調整前後段落時自動吸附此段、不可點播，電子書注入時也會跳過此段。';
        const zeroBox = document.createElement('input');
        zeroBox.type = 'checkbox';
        zeroBox.checked = isZeroItem(item);
        zeroLabel.classList.toggle('on', zeroBox.checked);
        zeroBox.addEventListener('change', () => {
            commitHistory();
            item.zero = zeroBox.checked;
            zeroLabel.classList.toggle('on', zeroBox.checked);
            if (zeroBox.checked) {
                collapseToZero(item);
                timeInput.value = formatTimeMarker(item, kind);
                timeInput.dataset.startTc = item.start_label;
                timeInput.dataset.endTc = item.end_label;
            }
            updatePlayButton(playButton, timeInput.value, segmentIndex, title, zeroBox.checked);
            node.classList.toggle('zero-seg', zeroBox.checked);
            applySegmentEditability(node);
            // 先完成 zero／lastPlayed 的最終狀態，再由共用的編輯流程判斷全講是否完成，
            // 避免取消 zero 時被先前的 lastPlayed 誤判為仍已確認。
            const meta = ensureMeta(item);
            if (zeroBox.checked) {
                // zero 段視為已確認，但不需要 lastPlayed 時間戳：確認判定已含 zero。
                meta.lastPlayed = meta.lastPlayed || nowStamp();
            } else {
                meta.lastPlayed = '';
            }
            const autoReviewed = onSegmentEdit(segmentIndex);
            commitHistory();
            const zeroStatus = zeroBox.checked
                ? '已標記本段「零長度」（師父未念）：起訖相等、不可點播，並確認此段'
                : '已取消「零長度」標記（此段須重新確認）';
            setStatus(autoReviewed
                ? `${zeroStatus}；全部段落已確認，已自動勾選「本講已完成校對（reviewed）」`
                : zeroStatus, 'ok');
        });
        const zeroText = document.createElement('span');
        zeroText.textContent = '零長度';
        zeroLabel.append(zeroBox, zeroText);
        const actions = node.querySelector('.segment-actions');
        if (actions) actions.insertBefore(zeroLabel, actions.firstChild);
        node.classList.toggle('zero-seg', isZeroItem(item));
        applySegmentEditability(node);
    }

    // PDF answer (or opening text) — read-only block (div, not textarea) so
    // mouse wheel scrolls the page instead of an inner scrollbar.
    const answer = (kind === 'opening' || kind === 'closing')
        ? (item.text || item.text_preview || '')
        : (item.answer_text || item.answer_preview || '');
    const answerEl = document.createElement('div');
    answerEl.className = 'editor-textarea answer-body';
    answerEl.setAttribute('role', 'region');
    answerEl.setAttribute(
        'aria-label',
        kind === 'opening' ? '開場文字'
            : kind === 'closing' ? '收場文字'
            : '段落文字',
    );
    if (answer) {
        answerEl.textContent = answer;
    } else {
        answerEl.classList.add('answer-body--empty');
        answerEl.textContent = kind === 'opening'
            ? '（此段開場文字缺失）'
            : kind === 'closing'
                ? '（此段收場文字缺失）'
                : '（此段尚無回答文字）';
    }
    body.append(answerEl);

    // audio_map2 特有欄位（純顯示，不含 review 按鈕）：信心度 / 狀態 / notes / SRT / 章節對應
    applyAm2CardExtras(node, item, kind);

    // Click question / answer to play (same as ▶); keep text selection for copy.
    const playHint = isZeroItem(item) ? '此段為零長度（師父未念），無音可播' : '點擊播放這一段';
    bindPlayOnTextClick(titleField, playButton, playHint);
    bindPlayOnTextClick(answerEl, playButton, playHint);
    // Ensure Q/A surfaces never keep form focus that would swallow P / ← / →.
    for (const surface of [titleField, answerEl]) {
        surface.addEventListener('pointerdown', () => {
            blurIfBlocksShortcuts(document.activeElement);
        });
    }

    applySegmentEditability(node);
    return node;
}

/* ── audio_map2 卡片附加欄位（純顯示） ── */
function applyAm2CardExtras(node, item, kind) {
    if (kind !== 'segment') return; // 開場／收場不需信心度等
    const conf = item.confidence ?? 1;
    const lv = conf >= 0.8 ? 'high' : conf >= 0.5 ? 'mid' : 'low';

    node.classList.toggle('low-conf', lv === 'low' && !isZeroItem(item));

    const metaRow = node.querySelector('.segment-meta');
    if (metaRow) {
        const confChip = document.createElement('span');
        confChip.className = `seg-conf ${lv}`;
        confChip.title = '自動對齊信心分數（低者請仔細聽檔）';
        confChip.textContent = (lv === 'low' ? '⚠ 低信心 ' : '') + conf.toFixed(2);
        metaRow.insertBefore(confChip, metaRow.children[1] || null);

        if (item.chapter_indexes?.length) {
            const idx = [...new Set(item.chapter_indexes)].sort((a, b) => a - b).join('、');
            const chChip = document.createElement('span');
            chChip.className = 'seg-meta-chip';
            chChip.title = '對應電子書前 12 章（已固化在 JSON）';
            chChip.textContent = `對應第 ${idx} 章`;
            metaRow.appendChild(chChip);
        }
    }

    const body = node.querySelector('.segment-body');

    if (item.notes) {
        const notesEl = document.createElement('div');
        notesEl.className = 'am2-notes';
        if (/待人工|no-anchor:clamped/.test(item.notes)) notesEl.classList.add('am2-notes--pending');
        notesEl.textContent = `notes：${item.notes}`;
        body.appendChild(notesEl);
    }

    if (item.srt_preview) {
        const det = document.createElement('details');
        det.className = 'am2-srt';
        const sum = document.createElement('summary');
        sum.textContent = 'SRT 對照（僅供時間參考，非校對稿）';
        const pre = document.createElement('div');
        pre.className = 'am2-srt-body';
        pre.textContent = item.srt_preview;
        det.append(sum, pre);
        body.appendChild(det);
    }

    if (lv === 'low') {
        const banner = document.createElement('div');
        banner.className = 'lowconf-banner';
        banner.textContent = '⚠ 低信心配對：請特別仔細聽檔，必要時微調起訖時間。';
        body.appendChild(banner);
    }
}

/** Click-to-play on read-only Q/A text; skip if the user was selecting text. */
function bindPlayOnTextClick(el, playButton, hint) {
    if (!el || !playButton) return;
    el.classList.add('play-on-click');
    const prevTitle = el.getAttribute('title') || '';
    el.title = prevTitle ? `${prevTitle} · ${hint}` : hint;
    el.addEventListener('click', () => {
        if (playButton.disabled) return;
        const sel = window.getSelection();
        if (sel && !sel.isCollapsed) {
            // Only suppress when the selection is inside this field.
            if (el.contains(sel.anchorNode) || el.contains(sel.focusNode)) return;
        }
        // Drop form focus so P / ← / → keep working after click-to-play.
        blurIfBlocksShortcuts(document.activeElement);
        playButton.click();
    });
}

/**
 * True when the user is typing in a real editable control.
 * Read-only 問題、回答區不擋全域音檔快捷鍵。
 * 時間標記列：僅 ←→ 不觸發快捷鍵（留給游標）；P／R／S／↑↓ 仍有效。
 */
function isMarkerTimeInput(el) {
    if (!(el instanceof Element)) return false;
    if (el.classList.contains('marker-input')) return true;
    if (el.closest('.marker-input')) return true;
    return Boolean(el.closest('.marker-line') && el.matches('input'));
}

function isMarkerTimeFocused() {
    return isMarkerTimeInput(document.activeElement);
}

function isArrowLeftRight(event) {
    return event.code === 'ArrowLeft' || event.code === 'ArrowRight'
        || event.key === 'ArrowLeft' || event.key === 'ArrowRight';
}

function isTypingInEditableField(el) {
    if (!(el instanceof HTMLElement)) return false;
    if (el.closest('.answer-body')) return false;
    if (el.closest('textarea.segment-title[readonly]')) return false;
    if (isMarkerTimeInput(el)) return false;
    if (el.isContentEditable) return true;
    const tag = el.tagName;
    if (tag === 'SELECT') return true;
    if (tag === 'TEXTAREA') return !el.readOnly && !el.disabled;
    if (tag === 'INPUT') {
        if (el.readOnly || el.disabled) return false;
        const type = (el.type || 'text').toLowerCase();
        return !['button', 'checkbox', 'radio', 'submit', 'reset', 'file', 'range', 'color', 'hidden'].includes(type);
    }
    return false;
}

function blurIfBlocksShortcuts(el) {
    if (!(el instanceof HTMLElement)) return;
    if (el.matches('input, textarea, select') || el.isContentEditable) {
        try { el.blur(); } catch { /* noop */ }
    }
}

function formatTimeMarker(item, kind) {
    const prefix = kind === 'opening' ? '開場時間'
        : kind === 'closing' ? '收場時間'
        : '時間';
    const start = item.start != null ? secondsToTimecode(roundSeconds(item.start)) : '00:00:00.000';
    const end = item.end != null ? secondsToTimecode(roundSeconds(item.end)) : '00:00:00.000';
    return `${prefix}：${start} - ${end}`;
}

function updatePlayButton(button, markerText, segmentIndex, title, zeroLocked = false) {
    if (zeroLocked) {
        button.textContent = '☐ 零長度（師父未念，無音可播）';
        button.disabled = true;
        button.onclick = null;
        return;
    }
    const range = parseTimeMarkerValue(markerText);
    if (!range) {
        button.textContent = '▶ 時間格式無效';
        button.disabled = true;
        button.onclick = null;
        return;
    }
    button.disabled = false;
    button.textContent = `▶ ${range.label}`;
    button.onclick = async () => {
        const session = currentSession();
        if (!session?.audio_file && !session?.media_parts?.length) {
            setStatus('此 session 沒有音檔', 'error');
            return;
        }
        try {
            revealMiniPlayerIfAllowed();
            const rp = resolvePlayback(session, range.start, range.end);
            await audio.playRange(rp.file, { ...range, start: rp.start, end: rp.end }, title);
            // 聽過即算進度／完成；手機「聽」模式也要記，不可被 editing 閘門擋住。
            onSegmentPlayed(segmentIndex);
            setActiveSegment(segmentIndex);
        } catch (error) {
            setStatus(`播放失敗：${error.message}`, 'error');
        }
    };
}

/** Play a segment from its ▶ button (same as clicking Q/A text). */
function playSegmentByIndex(segmentIndex) {
    const items = sessionItems();
    if (segmentIndex == null || !items[segmentIndex]) return false;
    // 零長度段（師父未念）不可播：改播下一個非零段。
    const target = isZeroItem(items[segmentIndex].item)
        ? resolveZeroChain(items, segmentIndex, +1)
        : segmentIndex;
    if (target == null) {
        setStatus('此段標記為零長度（師父未念），且後面已無可播放的段落', 'ok');
        return true;
    }
    const card = els.editorRoot.querySelector(`.segment-card[data-segment-index="${target}"]`);
    const playBtn = card?.querySelector('.play-range');
    blurIfBlocksShortcuts(document.activeElement);
    if (playBtn && !playBtn.disabled) {
        playBtn.click();
    } else {
        replaySegment(target);
    }
    card?.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
    return true;
}

function setActiveSegment(index) {
    state.activeSegmentIndex = index == null ? null : index;
    const disabled = state.activeSegmentIndex == null;
    if (els.setStartButton) els.setStartButton.disabled = disabled;
    if (els.setEndButton) els.setEndButton.disabled = disabled;
    for (const button of els.nudgeStartButtons || []) {
        button.disabled = disabled;
    }
}

function playerCurrentTime() {
    const player = els.audioPlayer;
    if (!player || !player.src) return null;
    const t = player.currentTime;
    // 換回合併時間軸上的絕對秒數（split session 時加上目前音檔區段的起點偏移）
    return Number.isFinite(t) ? t + activePartBase : null;
}

/**
 * Nudge the active segment's start by `delta` seconds.
 * Chains previous segment end; rapid clicks are merged into one undo + one replay.
 * @param {number} delta
 * @param {{ previewShort?: boolean, button?: HTMLElement }} [opts]
 */
function nudgeSegmentStart(delta, opts = {}) {
    const idx = state.activeSegmentIndex;
    if (idx == null) {
        setStatus('請先播放某一段的音檔，才知道要微調哪一段的起始', 'error');
        return;
    }
    const items = sessionItems();
    const entry = items[idx];
    if (!entry) return;
    const item = entry.item;
    if (item.start == null || !Number.isFinite(item.start)) {
        setStatus('請先用「設起始」設定起始時間', 'error');
        return;
    }
    if (!Number.isFinite(delta) || delta === 0) return;

    const prev = items[idx - 1]?.item;
    // 起始下限：跳過上一側的零長度段，取「上一個非零段」的起始（零長度段被前一段壓成零寬，不能當下限）。
    let limitItem = prev;
    for (let k = idx - 1; k >= 0 && limitItem && isZeroItem(limitItem); k -= 1) {
        limitItem = items[k - 1]?.item;
    }
    const minStart = limitItem?.start != null && Number.isFinite(limitItem.start) ? limitItem.start : 0;
    const maxStart = item.end != null && Number.isFinite(item.end) ? item.end : Infinity;
    const next = roundSeconds(clamp(item.start + delta, minStart, maxStart));
    if (next === roundSeconds(item.start)) {
        setStatus(delta < 0 ? '已到起始下限，無法再提早' : '已到起始上限（本段結束），無法再延後', 'error');
        return;
    }

    // First click in a burst (or after switching segment): snapshot undo baseline.
    if (!nudgeBurst.started || nudgeBurst.segmentIndex !== idx) {
        clearTimeout(nudgeBurst.timer);
        commitHistory();
        nudgeBurst.started = true;
        nudgeBurst.segmentIndex = idx;
        nudgeBurst.previewShort = false;
    }
    if (opts.previewShort) nudgeBurst.previewShort = true;

    const signed = next >= item.start ? `+${(next - item.start).toFixed(3)}` : (next - item.start).toFixed(3);
    setSegmentEdge(idx, 'start', next);
    // 上一側是零長度段時，穿越它把「上一個非零段」的結束一併同步（連續多段零長度也一次穿過）。
    propagateEdgeThroughZero(idx, 'start', next);
    const label = itemKindLabel(entry.kind, entry.number);
    const previewNote = opts.previewShort ? ' · 將試播 3 秒' : '';
    setStatus(`已將${label}起始調至 ${secondsToTimecode(next)}（${signed}s）${previewNote}`, 'ok');
    if (els.audioRange && item.start_label && item.end_label) {
        els.audioRange.textContent = ` ${item.start_label} - ${item.end_label}`;
    }

    spawnNudgeFloat(opts.button, delta);

    clearTimeout(nudgeBurst.timer);
    nudgeBurst.timer = setTimeout(() => finishNudgeBurst(), 450);
}

/** Damage-number style float for nudge button feedback. */
function spawnNudgeFloat(button, delta) {
    if (!button || !Number.isFinite(delta)) return;
    const text = delta > 0 ? `+${delta}s` : `−${Math.abs(delta)}s`;
    const floater = document.createElement('span');
    floater.className = 'nudge-float' + (delta < 0 ? ' nudge-float--neg' : ' nudge-float--pos');
    floater.textContent = text;
    floater.setAttribute('aria-hidden', 'true');
    button.append(floater);
    floater.addEventListener('animationend', () => floater.remove(), { once: true });
}

async function finishNudgeBurst() {
    const idx = nudgeBurst.segmentIndex;
    const previewShort = nudgeBurst.previewShort;
    nudgeBurst.timer = null;
    nudgeBurst.started = false;
    nudgeBurst.segmentIndex = null;
    nudgeBurst.previewShort = false;
    commitHistory();
    renderSessionList();
    await replaySegment(idx, previewShort ? { maxDuration: 3 } : undefined);
}

/** Play the segment from its current start→end (same as ▶ / nudge settle). */
async function replaySegment(segmentIndex, { maxDuration } = {}) {
    const entry = sessionItems()[segmentIndex];
    const session = currentSession();
    if (!entry || (!session?.audio_file && !session?.media_parts?.length)) return;
    // 零長度段（師父未念）：無音可播，直接略過。
    if (isZeroItem(entry.item)) return;
    const start = entry.item.start;
    const end = entry.item.end;
    if (start == null || end == null || !Number.isFinite(start) || !Number.isFinite(end)) return;
    let playEnd = end;
    if (maxDuration != null && Number.isFinite(maxDuration) && maxDuration > 0) {
        playEnd = Math.min(end, roundSeconds(start + maxDuration));
    }
    const range = {
        start,
        end: playEnd,
        startLabel: entry.item.start_label,
        endLabel: entry.item.end_label,
        label: `${entry.item.start_label} - ${entry.item.end_label}`,
    };
    try {
        revealMiniPlayerIfAllowed();
        const rp = resolvePlayback(session, start, playEnd);
        await audio.playRange(
            rp.file,
            { ...range, start: rp.start, end: rp.end },
            entry.title,
            maxDuration != null ? { forceStopAtEnd: true } : undefined,
        );
        setActiveSegment(segmentIndex);
        // 完整重播也算聽過；短試播（maxDuration）不記，避免微調時誤標完成。
        if (maxDuration == null) onSegmentPlayed(segmentIndex);
    } catch (error) {
        setStatus(`重播失敗：${error.message}`, 'error');
    }
}

function clearNudgeBurst({ commit = false } = {}) {
    if (!nudgeBurst.started && !nudgeBurst.timer) return;
    clearTimeout(nudgeBurst.timer);
    nudgeBurst.timer = null;
    const wasStarted = nudgeBurst.started;
    nudgeBurst.started = false;
    nudgeBurst.segmentIndex = null;
    nudgeBurst.previewShort = false;
    if (commit && wasStarted) {
        commitHistory();
        renderSessionList();
    }
}

function setSegmentEdge(segmentIndex, edge, seconds, { markEdited = true } = {}) {
    const items = sessionItems();
    const entry = items[segmentIndex];
    if (!entry || seconds == null || !Number.isFinite(seconds)) return false;
    const item = entry.item;
    const value = roundSeconds(seconds);
    // 零長度段（師父沒念）：起訖永遠相等，不可被拉開。
    const zero = isZeroItem(item);
    if (edge === 'start') {
        item.start = value;
        item.start_label = secondsToTimecode(value);
        if (zero || item.end == null || item.end < value) {
            item.end = value;
            item.end_label = secondsToTimecode(value);
        }
    } else {
        item.end = value;
        item.end_label = secondsToTimecode(value);
        if (zero || item.start == null || item.start > value) {
            item.start = value;
            item.start_label = secondsToTimecode(value);
        }
    }
    item.status = 'manual';
    normalizeItemTimes(item);
    const card = els.editorRoot.querySelector(`.segment-card[data-segment-index="${segmentIndex}"]`);
    const input = card?.querySelector('.marker-input');
    if (input) {
        input.value = formatTimeMarker(item, entry.kind);
        input.dataset.startTc = item.start_label;
        input.dataset.endTc = item.end_label;
        const playButton = input.closest('.marker-line')?.querySelector('.play-range');
        if (playButton) updatePlayButton(playButton, input.value, segmentIndex, entry.title);
    }
    if (markEdited) onSegmentEdit(segmentIndex);
    else recomputeDirty();
    return true;
}

function applyPlayerTime(segmentIndex, edge, seconds) {
    commitHistory();
    if (!setSegmentEdge(segmentIndex, edge, seconds)) return;
    // 連動相鄰段（可穿越中間的零長度段）；遇零長度段即穿越，設到下一個非零段。
    propagateEdgeThroughZero(segmentIndex, edge, seconds);
    const entry = sessionItems()[segmentIndex];
    const label = edge === 'start' ? '起始' : '結束';
    const items = sessionItems();
    const hit = resolveZeroChain(items, segmentIndex, edge === 'start' ? -1 : +1);
    const note = hit != null ? `（連動至第 ${items[hit].number} 段，穿越零長度段）` : '';
    setStatus(`已將第 ${entry?.number || segmentIndex + 1} 段${label}時間設為 ${secondsToTimecode(seconds)}${note}`, 'ok');
    commitHistory();
    renderSessionList();
    if (edge === 'start') replaySegment(segmentIndex);
}

function applyPlayerTimeSingle(segmentIndex, edge, seconds) {
    commitHistory();
    if (!setSegmentEdge(segmentIndex, edge, seconds)) return;
    const entry = sessionItems()[segmentIndex];
    const label = edge === 'start' ? '起始' : '結束';
    const note = edge === 'start' ? '（未連動上一段結束）' : '（未連動下一段起始）';
    setStatus(`已將第 ${entry?.number || segmentIndex + 1} 段${label}時間設為 ${secondsToTimecode(seconds)}${note}`, 'ok');
    commitHistory();
    renderSessionList();
    if (edge === 'start') replaySegment(segmentIndex);
}

function toggleSegmentEditing(card) {
    if (!card) return;
    const editing = !card.classList.contains('editing');
    card.classList.toggle('editing', editing);
    const toggle = card.querySelector('.segment-edit-toggle');
    if (toggle) {
        toggle.setAttribute('aria-expanded', String(editing));
        toggle.textContent = editing ? '✓' : '✎';
        toggle.setAttribute('aria-label', editing ? '完成編輯這一段' : '編輯這一段');
        toggle.title = editing ? '完成編輯（收合控制項）' : '編輯這一段';
    }
    applySegmentEditability(card);
}

function applySegmentEditability(card) {
    if (!card) return;
    const editable = !isMobileDock() || card.classList.contains('editing');
    for (const field of card.querySelectorAll('.segment-title, .marker-input')) {
        if (field.dataset.locked === '1' || (field.classList.contains('marker-input') && card.classList.contains('zero-seg'))) {
            // 零長度段：時間輸入框鎖定唯讀（起訖恆等，無意義可編）。
            field.readOnly = true;
        } else {
            field.readOnly = !editable;
        }
    }
}

function ensureMeta(item) {
    if (!item.meta || typeof item.meta !== 'object') item.meta = {};
    return item.meta;
}

function nowStamp() {
    const d = new Date();
    const pad = (n) => String(n).padStart(2, '0');
    return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

function onSegmentPlayed(segmentIndex) {
    return onSegmentReview(segmentIndex, 'lastPlayed');
}

function onSegmentEdit(segmentIndex) {
    return onSegmentReview(segmentIndex, 'lastEdited');
}

/** 播放或編輯都算是 review；更新時間戳後一律重新判斷是否可自動標記 reviewed。 */
function onSegmentReview(segmentIndex, field) {
    const entry = sessionItems()[segmentIndex];
    if (!entry) return false;
    recordReviewTimestamp(entry.item, field, nowStamp());
    const autoReviewed = autoMarkSessionReviewed();
    refreshSegmentMetaChips(segmentIndex);
    updateMetaStrip(sessionItems());
    scheduleDraft();
    recomputeDirty();
    renderSessionList();
    if (autoReviewed) {
        setStatus('全部段落已確認，已自動勾選「本講已完成校對（reviewed）」', 'ok');
    }
    return autoReviewed;
}

function clearSegmentMeta(segmentIndex, field) {
    const entry = sessionItems()[segmentIndex];
    if (!entry) return;
    commitHistory();
    recordReviewTimestamp(entry.item, field === 'played' ? 'lastPlayed' : 'lastEdited', '');
    const autoReviewed = autoMarkSessionReviewed();
    refreshSegmentMetaChips(segmentIndex);
    updateMetaStrip(sessionItems());
    const clearStatus = field === 'played' ? '已清除最後播放時間' : '已清除最後編輯時間';
    setStatus(autoReviewed
        ? `${clearStatus}；全部段落已確認，已自動勾選「本講已完成校對（reviewed）」`
        : clearStatus, 'ok');
    commitHistory();
    renderSessionList();
}

function updateSegmentMetaChips(card, item) {
    const played = card.querySelector('.seg-meta-played');
    const edited = card.querySelector('.seg-meta-edited');
    const hasPlayed = Boolean(item?.meta?.lastPlayed);
    const hasEdited = Boolean(item?.meta?.lastEdited);
    if (played) played.textContent = item?.meta?.lastPlayed || '—';
    if (edited) edited.textContent = item?.meta?.lastEdited || '—';
    const clearPlayed = card.querySelector('.seg-meta-clear[data-field="played"]');
    const clearEdited = card.querySelector('.seg-meta-clear[data-field="edited"]');
    if (clearPlayed) clearPlayed.classList.toggle('hidden', !hasPlayed);
    if (clearEdited) clearEdited.classList.toggle('hidden', !hasEdited);
    let status = 'none';
    if (hasPlayed && hasEdited) status = 'both';
    else if (hasPlayed) status = 'played';
    else if (hasEdited) status = 'edited';
    // 零長度段（師父未念）即使最後播放／最後編輯都沒有值，也算已確認（both）。
    else if (isZeroItem(item)) status = 'both';
    card.dataset.status = status;
}

function refreshSegmentMetaChips(segmentIndex) {
    const card = els.editorRoot.querySelector(`.segment-card[data-segment-index="${segmentIndex}"]`);
    const entry = sessionItems()[segmentIndex];
    if (!card || !entry) return;
    updateSegmentMetaChips(card, entry.item);
}

function resetSegment(segmentIndex) {
    const session = currentSession();
    const orig = originalSession();
    if (!session || !orig) return;
    const items = sessionItems();
    const entry = items[segmentIndex];
    if (!entry) return;
    commitHistory();
    if (entry.kind === 'opening') {
        session.opening = cloneMap(orig.opening);
    } else if (entry.kind === 'closing') {
        session.closing = cloneMap(orig.closing);
    } else {
        const idx = entry.item.index;
        const o = (orig.segments || []).find((s) => s.index === idx);
        if (!o) return;
        const pos = (session.segments || []).findIndex((s) => s.index === idx);
        if (pos >= 0) session.segments[pos] = cloneMap(o);
    }
    renderEditor();
    setStatus('已還原這一段', 'ok');
    commitHistory();
}

async function copySegmentAnswer(segmentIndex, button) {
    const entry = sessionItems()[segmentIndex];
    if (!entry) return;
    const text = (entry.kind === 'opening' || entry.kind === 'closing')
        ? (entry.item.text || entry.item.text_preview || '')
        : (entry.item.answer_text || entry.item.answer_preview || '');
    try {
        await navigator.clipboard.writeText(text);
        const prev = button.textContent;
        button.textContent = '✓';
        setTimeout(() => { button.textContent = prev; }, 1200);
        setStatus('已複製回答', 'ok');
    } catch (error) {
        setStatus(`複製失敗：${error.message}`, 'error');
    }
}

function recomputeDirty() {
    const dirty = serializeMap(state.map) !== serializeMap(state.originalMap);
    state.dirty = dirty;
    // While an upload is in flight the button must stay disabled, even if
    // recomputeDirty() runs again (renderEditor etc.). Otherwise a second
    // click would fire another PUT against the same sha.
    els.saveButton.disabled = state.saving || (!dirty && !state.usingDraft);
    els.savePlayedButton?.classList.toggle('hidden', !dirty);
    if (els.savePlayedButton) els.savePlayedButton.disabled = state.saving;
    els.draftBadge.classList.toggle('hidden', !state.usingDraft && !hasDraft(mapPath(state.month)));
    for (const card of els.editorRoot.querySelectorAll('.segment-card')) {
        const dirtyMark = card.querySelector('.segment-dirty');
        if (!dirtyMark) continue;
        const idx = Number(card.dataset.segmentIndex);
        const cur = sessionItems()[idx]?.item;
        const origItems = (() => {
            const session = originalSession();
            if (!session) return [];
            const list = [];
            if (session.opening) list.push(session.opening);
            list.push(...(session.segments || []));
            if (session.closing) list.push(session.closing);
            return list;
        })();
        const orig = origItems[idx];
        const changed = JSON.stringify(cur) !== JSON.stringify(orig);
        dirtyMark.classList.toggle('hidden', !changed);
    }
    if (!dirty) setStatus(state.usingDraft ? '已載入本機草稿' : '沒有未存變更', 'ok');
    else setStatus('有未儲存變更', 'ok');
}

/**
 * Write the local draft now, cancelling any pending debounce.
 *
 * The debounce below is the only thing standing between an edit and a durable
 * local copy, so every moment where the page could go away — starting a save,
 * unloading, backgrounding the tab — must flush instead of waiting for a timer
 * that an unload will silently cancel.
 *
 * The write itself is async (IndexedDB, see `draft_store.js` — a 1–3 MB series
 * JSON does not fit localStorage), so callers that must not start an upload
 * before the copy landed `await` this; the unload hooks just fire it. It never
 * rejects: a draft that cannot be written is a warning, never a reason to abort
 * a GitHub save.
 */
function flushDraft() {
    clearTimeout(state.draftTimer);
    state.draftTimer = null;
    state.draftFirstAt = null;
    if (!state.map) return Promise.resolve();
    flushEditorTimesIntoMap();
    const path = mapPath(state.month);
    els.draftBadge.classList.remove('hidden');
    return setDraft(path, serializeMap(state.map), state.currentSha)
        .then(() => {
            state.draftPaths = listDraftPaths();
        })
        .catch((error) => {
            console.error('[draft] 本機草稿寫入失敗', error);
            setStatus('⚠ 本機草稿寫入失敗：離開頁面會遺失未儲存變更，請直接存到 GitHub', 'error');
        });
}

function scheduleDraft() {
    clearTimeout(state.draftTimer);
    // Trailing debounce, but bounded: continuous editing must not be able to
    // postpone the local copy forever.
    const now = Date.now();
    if (state.draftFirstAt == null) state.draftFirstAt = now;
    const delay = Math.max(0, Math.min(
        DRAFT_DEBOUNCE_MS,
        state.draftFirstAt + DRAFT_MAX_DELAY_MS - now,
    ));
    state.draftTimer = setTimeout(() => {
        state.draftFirstAt = null;
        flushDraft();
    }, delay);
}

function resetHistory() {
    history.undo = [];
    history.redo = [];
    history.committed = serializeMap(state.map);
    updateHistoryButtons();
}

function commitHistory() {
    clearTimeout(history.timer);
    if (!state.map) return;
    const snap = serializeMap(state.map);
    if (snap === history.committed) return;
    history.undo.push(history.committed);
    if (history.undo.length > HISTORY_LIMIT) history.undo.shift();
    history.committed = snap;
    history.redo = [];
    updateHistoryButtons();
    recomputeDirty();
    scheduleDraft();
}

function undoEdit() {
    if (!history.undo.length) return;
    clearNudgeBurst();
    history.redo.push(serializeMap(state.map));
    const prev = history.undo.pop();
    state.map = JSON.parse(prev);
    history.committed = prev;
    renderSessionList();
    if (state.sessionId) renderEditor();
    updateHistoryButtons();
    recomputeDirty();
}

function redoEdit() {
    if (!history.redo.length) return;
    clearNudgeBurst();
    history.undo.push(serializeMap(state.map));
    const next = history.redo.pop();
    state.map = JSON.parse(next);
    history.committed = next;
    renderSessionList();
    if (state.sessionId) renderEditor();
    updateHistoryButtons();
    recomputeDirty();
}

function updateHistoryButtons() {
    if (els.undoButton) els.undoButton.disabled = history.undo.length === 0;
    if (els.redoButton) els.redoButton.disabled = history.redo.length === 0;
}

async function saveCurrentMap({ force = false, reason = 'edit' } = {}) {
    if (!state.map || state.saving) return;
    if (!getPat()) {
        openSettings();
        setStatus('請先設定 PAT', 'error');
        return;
    }
    const prepared = prepareMapForSave();
    if (!prepared.ok) {
        setStatus(prepared.message, 'error');
        return;
    }
    const path = mapPath(state.month);
    // Land the local copy *before* the upload starts: a reload during the PUT
    // must find a recoverable draft, and a leftover marker tells the next load
    // why. Draft failures are swallowed here on purpose — the remote save is
    // the thing the user asked for.
    await flushDraft();
    setPendingSave(path);
    state.saving = true;
    // Grey out both save buttons for the whole upload so a double click
    // cannot fire a second PUT against the same sha.
    els.saveButton.disabled = true;
    if (els.savePlayedButton) els.savePlayedButton.disabled = true;
    setStatus('上傳中…（請勿重新整理；本機草稿已暫存）', 'loading');
    try {
        if (!state.currentSha) {
            try {
                const remote = await getFile(path);
                state.currentSha = remote.sha;
            } catch {
                // new file path unlikely
            }
        }
        // Clone + normalize again so the uploaded payload is self-consistent.
        const payload = normalizeMapTimes(cloneMap(state.map));
        const text = serializeMapForSave(payload);
        const message = reason === 'played'
            ? `Update audio_map3 confirm progress ${state.month}`
            : `Update audio_map3 ${state.month}`;
        const result = await putFile(path, text, state.currentSha, message, { force });
        state.currentSha = result.content?.sha || state.currentSha;
        state.map = payload;
        state.originalMap = cloneMap(payload);
        state.dirty = false;
        state.usingDraft = false;
        await clearDraft(path);
        clearPendingSave();
        state.draftFirstAt = null;
        els.draftBadge.classList.add('hidden');
        resetHistory();
        if (state.sessionId) renderEditor();
        recomputeDirty();
        setStatus(`已存到 GitHub：${path}`, 'ok');
        // The PUT response carries the new commit's own timestamp — show it now
        // so a reload can be checked against it ("did my save really land?").
        if (state.dataSource) {
            renderDataSource(
                state.dataSource.url,
                result.commit?.committer?.date || new Date().toISOString(),
            );
        }
    } catch (error) {
        if (isConflict(error) && !force) {
            els.conflictPreview.textContent = error.message || '遠端版本衝突';
            els.conflictDialog.showModal();
            setStatus('遠端已更新，請選擇處理方式', 'error');
            return;
        }
        setStatus(error.message || String(error), 'error');
    } finally {
        state.saving = false;
        // Re-enable the buttons only if there is still something to save.
        recomputeDirty();
    }
}

function openSettings() {
    els.patInput.value = getPat();
    els.settingsMessage.textContent = '';
    syncLayoutSettingsForm();
    els.settingsDialog.showModal();
}

function setStatus(message, kind = 'ok') {
    els.saveStatus.textContent = message || '';
    els.saveStatus.dataset.kind = kind;
}

function escapeHtml(text) {
    return String(text)
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;');
}

function clamp(value, min, max) {
    return Math.min(Math.max(value, min), max);
}

function autoGrow(field, { allowShrink = false } = {}) {
    if (!field) return;
    if (allowShrink) field.style.height = 'auto';
    field.style.height = `${field.scrollHeight}px`;
}

function formatClock(seconds) {
    if (!Number.isFinite(seconds)) return '00:00:00.000';
    return secondsToTimecode(Math.max(0, seconds));
}

function showContextMenu(x, y, items) {
    closeContextMenu();
    const menu = document.createElement('div');
    menu.className = 'context-menu';
    menu.style.left = `${x}px`;
    menu.style.top = `${y}px`;
    for (const item of items) {
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.textContent = item.label;
        btn.addEventListener('click', () => {
            closeContextMenu();
            item.onSelect?.();
        });
        menu.append(btn);
    }
    menu.id = 'audioMapContextMenu';
    document.body.append(menu);
    const closer = (event) => {
        if (!menu.contains(event.target)) closeContextMenu();
    };
    setTimeout(() => {
        document.addEventListener('pointerdown', closer, { once: true });
        window.addEventListener('resize', closeContextMenu, { once: true });
    }, 0);
}

function closeContextMenu() {
    document.querySelector('#audioMapContextMenu')?.remove();
}

/** Long-press ≈ right-click menu (for touch / mobile). */
function bindLongPressMenu(el, onLongPress) {
    if (!el || typeof onLongPress !== 'function') return;
    let timer = null;
    let startX = 0;
    let startY = 0;
    let fired = false;
    const clear = () => {
        if (timer != null) {
            clearTimeout(timer);
            timer = null;
        }
    };
    el.addEventListener('pointerdown', (event) => {
        if (event.pointerType === 'mouse' && event.button !== 0) return;
        fired = false;
        startX = event.clientX;
        startY = event.clientY;
        clear();
        timer = setTimeout(() => {
            timer = null;
            fired = true;
            onLongPress(event);
        }, 550);
    });
    el.addEventListener('pointermove', (event) => {
        if (timer == null) return;
        if (Math.hypot(event.clientX - startX, event.clientY - startY) > 10) clear();
    });
    el.addEventListener('pointerup', clear);
    el.addEventListener('pointercancel', clear);
    el.addEventListener('pointerleave', clear);
    el.addEventListener('click', (event) => {
        if (!fired) return;
        fired = false;
        event.preventDefault();
        event.stopImmediatePropagation();
    }, true);
}

function setupMiniPlayer() {
    const player = els.audioPlayer;
    const mini = els.miniPlayer;
    const handle = els.miniPlayerHandle;
    const toggle = els.miniPlayerToggle;
    const currentEl = els.miniPlayerCurrent;
    const durationEl = els.miniPlayerDuration;
    const seekBar = els.seekBar;

    let dragging = false;
    let dragOffset = { x: 0, y: 0 };
    let seeking = false;

    restoreMiniPlayerPosition();
    applyMiniPlayerExpanded();

    if (typeof mobileDockQuery.addEventListener === 'function') {
        mobileDockQuery.addEventListener('change', handleDockModeChange);
    } else if (typeof mobileDockQuery.addListener === 'function') {
        mobileDockQuery.addListener(handleDockModeChange);
    }

    if (typeof ResizeObserver === 'function') {
        const observer = new ResizeObserver(() => updateMiniPlayerHeight());
        observer.observe(mini);
    }
    window.addEventListener('resize', updateMiniPlayerHeight);

    const togglePlay = async () => {
        if (!player.src) return;
        if (player.paused) {
            try {
                await player.play();
            } catch (error) {
                setStatus(`播放失敗：${error.message}`, 'error');
            }
        } else {
            player.pause();
        }
    };

    const seekBy = async (delta) => {
        if (!Number.isFinite(delta) || !player.src) return;
        const duration = Number.isFinite(player.duration) ? player.duration : Infinity;
        player.currentTime = Math.min(Math.max(player.currentTime + delta, 0), duration);
        // Seek alone does not touch start/end; if paused, resume so the jump is audible.
        if (player.paused) {
            try {
                await player.play();
            } catch (error) {
                setStatus(`播放失敗：${error.message}`, 'error');
            }
        }
    };

    toggle.addEventListener('click', togglePlay);

    for (const button of mini.querySelectorAll('[data-seek]')) {
        button.addEventListener('click', () => {
            seekBy(Number(button.dataset.seek));
        });
    }

    for (const button of els.nudgeStartButtons || []) {
        button.addEventListener('click', (event) => {
            // 桌機：Alt／⌘／Ctrl = 試播 3 秒。手機無修飾鍵，微調後預設試播 3 秒。
            const previewShort = isMobileDock()
                || Boolean(event.altKey || event.metaKey || event.ctrlKey);
            nudgeSegmentStart(Number(button.dataset.nudgeStart), {
                previewShort,
                button,
            });
        });
    }

    const applySetTime = (edge, { single = false } = {}) => {
        const now = playerCurrentTime();
        if (now === null) {
            setStatus('請先播放音檔，才有可套用的時間', 'error');
            return;
        }
        const idx = state.activeSegmentIndex;
        if (idx == null || !sessionItems()[idx]) {
            setStatus('請先播放某一段的音檔，才知道要設定哪一段的時間', 'error');
            return;
        }
        if (single) applyPlayerTimeSingle(idx, edge, now);
        else applyPlayerTime(idx, edge, now);
    };
    els.setStartButton?.addEventListener('click', () => applySetTime('start'));
    els.setEndButton?.addEventListener('click', () => applySetTime('end'));

    const openSetTimeMenu = (event, edge) => {
        event.preventDefault();
        const label = edge === 'start'
            ? '只設這一段的起始（不連動上一段結束）'
            : '只設這一段的結束（不連動下一段起始）';
        showContextMenu(event.clientX, event.clientY, [
            { label, onSelect: () => applySetTime(edge, { single: true }) },
        ]);
    };
    els.setStartButton?.addEventListener('contextmenu', (event) => openSetTimeMenu(event, 'start'));
    els.setEndButton?.addEventListener('contextmenu', (event) => openSetTimeMenu(event, 'end'));
    // 手機無右鍵：長按「設起始／設結束」等同桌機右鍵選單。
    bindLongPressMenu(els.setStartButton, (event) => openSetTimeMenu(event, 'start'));
    bindLongPressMenu(els.setEndButton, (event) => openSetTimeMenu(event, 'end'));

    // Bubble phase：時間框只擋 ←→；↑↓／P／R／S 在時間框內仍生效。
    document.addEventListener('keydown', (event) => {
        const inMarker = isMarkerTimeFocused() || isMarkerTimeInput(event.target);
        // 時間輸入框：僅 ←→ 留給游標，其餘快捷鍵照常。
        if (inMarker && isArrowLeftRight(event)) return;
        if (!inMarker && isTypingInEditableField(event.target)) return;
        // Shift+N：定位到下一個「已確認」段（只捲動不播放；在 modifier guard 之前攔；無 shift 的 N 在 switch 內）。
        if (event.code === 'KeyN' && event.shiftKey) {
            event.preventDefault();
            jumpToSegmentByConfirmed(true);
            return;
        }
        if (event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return;

        switch (event.code) {
            case 'KeyP': {
                if (!player.src) return;
                event.preventDefault();
                togglePlay();
                break;
            }
            case 'KeyR': {
                // 重頭播放：等同點擊該段問題／回答（觸發 ▶ 從段首播起）。
                event.preventDefault();
                const idx = state.activeSegmentIndex;
                if (idx == null || !sessionItems()[idx]) {
                    setStatus('請先播放某一段的音檔，才知道要重頭播放哪一段', 'error');
                    break;
                }
                playSegmentByIndex(idx);
                break;
            }
            case 'KeyS': {
                if (!player.src) return;
                event.preventDefault();
                if (!player.paused) player.pause();
                break;
            }
            case 'KeyN': {
                // N：定位到下一個「未確認」段（只捲動不播放；Shift+N 定位已確認段）。
                event.preventDefault();
                jumpToSegmentByConfirmed(false);
                break;
            }
            case 'ArrowLeft': {
                event.preventDefault();
                const btn = document.querySelector('[data-nudge-start="-0.1"]');
                nudgeSegmentStart(-0.1, { previewShort: true, button: btn || undefined });
                break;
            }
            case 'ArrowRight': {
                event.preventDefault();
                const btn = document.querySelector('[data-nudge-start="0.1"]');
                nudgeSegmentStart(0.1, { previewShort: true, button: btn || undefined });
                break;
            }
            case 'ArrowDown': {
                event.preventDefault();
                {
                    const items = sessionItems();
                    if (!items.length) break;
                    const cur = state.activeSegmentIndex;
                    if (cur == null) {
                        playSegmentByIndex(0);
                        break;
                    }
                    if (cur >= items.length - 1) {
                        setStatus('已是最後一段', 'ok');
                        break;
                    }
                    playSegmentByIndex(cur + 1);
                }
                break;
            }
            case 'ArrowUp': {
                event.preventDefault();
                {
                    const items = sessionItems();
                    if (!items.length) break;
                    const cur = state.activeSegmentIndex;
                    if (cur == null) {
                        playSegmentByIndex(0);
                        break;
                    }
                    if (cur <= 0) {
                        setStatus('已是第一段', 'ok');
                        break;
                    }
                    playSegmentByIndex(cur - 1);
                }
                break;
            }
            default:
                break;
        }
    });

    seekBar.addEventListener('pointerdown', () => { seeking = true; });
    seekBar.addEventListener('pointerup', () => { seeking = false; });
    seekBar.addEventListener('input', () => {
        if (!player.src) return;
        const next = Number(seekBar.value);
        if (Number.isFinite(next)) player.currentTime = next;
    });

    mini.addEventListener('pointerdown', (event) => {
        if (isMobileDock()) return;
        if (event.button !== undefined && event.button !== 0) return;
        if (event.target.closest('button, input, select, textarea, label, a')) return;
        dragging = true;
        dragOffset = {
            x: event.clientX - mini.offsetLeft,
            y: event.clientY - mini.offsetTop,
        };
        mini.classList.add('dragging');
        handle.classList.add('dragging');
        try { mini.setPointerCapture(event.pointerId); } catch { /* noop */ }
        event.preventDefault();
    });

    mini.addEventListener('pointermove', (event) => {
        if (!dragging) return;
        const nextLeft = clamp(event.clientX - dragOffset.x, 8, window.innerWidth - mini.offsetWidth - 8);
        const nextTop = clamp(event.clientY - dragOffset.y, 8, window.innerHeight - mini.offsetHeight - 8);
        mini.style.left = `${nextLeft}px`;
        mini.style.top = `${nextTop}px`;
        mini.style.right = 'auto';
        mini.style.bottom = 'auto';
    });

    const stopDrag = (event) => {
        if (!dragging) return;
        dragging = false;
        mini.classList.remove('dragging');
        handle.classList.remove('dragging');
        try { mini.releasePointerCapture(event.pointerId); } catch { /* noop */ }
        const position = {
            left: parseFloat(mini.style.left) || 0,
            top: parseFloat(mini.style.top) || 0,
        };
        state.prefs.miniPlayerPos = position;
        setPrefs({ miniPlayerPos: position });
    };
    mini.addEventListener('pointerup', stopDrag);
    mini.addEventListener('pointercancel', stopDrag);

    player.addEventListener('play', () => { toggle.textContent = '⏸'; });
    player.addEventListener('pause', () => { toggle.textContent = '▶'; });
    player.addEventListener('ended', () => { toggle.textContent = '▶'; });
    player.addEventListener('loadedmetadata', () => {
        durationEl.textContent = formatClock(player.duration);
        if (Number.isFinite(player.duration)) seekBar.max = String(player.duration);
    });
    player.addEventListener('durationchange', () => {
        durationEl.textContent = formatClock(player.duration);
        if (Number.isFinite(player.duration)) seekBar.max = String(player.duration);
    });
    player.addEventListener('timeupdate', () => {
        currentEl.textContent = formatClock(player.currentTime);
        if (!seeking) seekBar.value = String(player.currentTime);
    });
    player.addEventListener('emptied', () => {
        currentEl.textContent = '00:00:00.000';
        durationEl.textContent = '00:00:00.000';
        seekBar.value = '0';
        seekBar.max = '0';
    });
}

function clampMiniPlayerPosition(left, top) {
    const mini = els.miniPlayer;
    if (!mini) return { left, top };
    const rect = mini.getBoundingClientRect();
    const width = mini.offsetWidth || rect.width;
    const height = mini.offsetHeight || rect.height;
    const maxLeft = Math.max(
        MINI_PLAYER_EDGE_GAP,
        window.innerWidth - width - MINI_PLAYER_EDGE_GAP,
    );
    const maxTop = Math.max(
        MINI_PLAYER_EDGE_GAP,
        window.innerHeight - height - MINI_PLAYER_EDGE_GAP,
    );
    return {
        left: clamp(left, MINI_PLAYER_EDGE_GAP, maxLeft),
        top: clamp(top, MINI_PLAYER_EDGE_GAP, maxTop),
    };
}

function restoreMiniPlayerPosition() {
    const mini = els.miniPlayer;
    if (!mini) return;
    if (isMobileDock()) {
        clearMiniPlayerInlinePosition();
        return;
    }
    const pos = state.prefs.miniPlayerPos;
    if (!pos || typeof pos !== 'object') {
        clearMiniPlayerInlinePosition();
        return;
    }
    const rect = mini.getBoundingClientRect();
    const left = Number.isFinite(pos.left) ? pos.left : rect.left;
    const top = Number.isFinite(pos.top) ? pos.top : rect.top;
    // A saved pixel position can be outside a smaller viewport after a display
    // resolution change. Clamp it on every restore/resize so the player stays
    // visible without discarding the user's preferred position.
    const next = clampMiniPlayerPosition(left, top);
    mini.style.left = `${next.left}px`;
    mini.style.top = `${next.top}px`;
    mini.style.right = 'auto';
    mini.style.bottom = 'auto';
}

function clearMiniPlayerInlinePosition() {
    const mini = els.miniPlayer;
    if (!mini) return;
    mini.style.left = '';
    mini.style.top = '';
    mini.style.right = '';
    mini.style.bottom = '';
}

function handleDockModeChange() {
    const mobile = isMobileDock();
    if (mobile) clearMiniPlayerInlinePosition();
    else restoreMiniPlayerPosition();
    updateMiniPlayerHeight();
    updateSidebarToggleLabel();
    for (const card of els.editorRoot.querySelectorAll('.segment-card')) {
        applySegmentEditability(card);
    }
}
