document.addEventListener('DOMContentLoaded', function() {
// ============================================================
// 00-base.js — 全局命名空间、页面类型检测、暗色模式初始化
//
// 规则：所有跨模块共享的工具函数都应在此定义。
// 其他模块通过 W2E.* 命名空间或直接调用这里定义的全局函数。
// ============================================================

// 全局命名空间：用于模块间显式通信（减少裸全局变量）
const W2E = window.W2E = {};

// ------------------------------------------------------------------ //
// 页面类型检测（在所有模块中共享）                                    //
// ------------------------------------------------------------------ //

function _getPageFilename() {
  return window.location.pathname.split('/').pop() || 'index.html';
}

function isIndexPage() {
  const f = _getPageFilename();
  return f === 'index.html' || f === 'index_trad.html';
}

function isTraditionalChinesePage() {
  return _getPageFilename().includes('_trad.html');
}

// 简体/繁体文本选择（当 I18N_TEXT 不可用时的降级）
function getText(simplifiedText, traditionalText) {
  return isTraditionalChinesePage() ? traditionalText : simplifiedText;
}

// 開發日誌開關（預設關閉、零輸出）：localStorage 設 'w2e:debug'='1' 時，
// 各模組的開發診斷日誌（搜尋索引建立、目錄層級選擇、浮動按鈕、書籤遷移、
// IndexedDB 快取…）才會輸出。一般使用者的 console 保持乾淨；真正的
// 錯誤路徑仍照常 console.warn/error。reading-prepaint.js 與
// search-cache.js 是獨立載入的檔案，各自持有同鍵的本份判斷。
function debugOn() {
  try { return localStorage.getItem('w2e:debug') === '1'; } catch (e) { return false; }
}

// 捲動行為偵錯開關（預設關閉、零輸出）：localStorage 設 'w2e:scrollDebug'='1'
// 時，03d 面板同步與 05／03d 的收斂迴圈會輸出定位過程與「外部捲動介入」
// 警示，供回報畫面閃跳問題時直接提供 console 記錄。
function scrollDebugOn() {
  try { return localStorage.getItem('w2e:scrollDebug') === '1'; } catch (e) { return false; }
}

// 收斂迴圈「單飛」守門（03d settleAnchorTo 與 05 settleInPageAnchor 共用）：
// 每次啟動收斂先 ++w2eSettleRunId 取得自己的回合編號，迴圈每步（含等動畫
// 階段）檢查編號是否仍最新。使用者在前一回合結束前（最短 1.8s）又點了
// 另一個目錄項時，舊目標的迴圈必須立即讓位給新回合——否則兩個 want 不同的
// 迴圈同時對視窗 scrollTo 互搶，畫面就在兩個目標之間來回閃跳
// （2026-10 實測：連點兩個目錄項即重現，stable 不斷歸零）。
let w2eSettleRunId = 0;

// ------------------------------------------------------------------ //
// 暗色模式初始化                                                       //
// 1. 已有偏好（localStorage 'darkMode'）→ 照偏好。                      //
// 2. 首次造訪未設偏好 → 跟隨作業系統 prefers-color-scheme（未寫回偏好， //
//    使用者明確切換後才凍結）。                                        //
// 「防閃爍」由模板 <head> 內聯腳本在首繪前於 <html> 掛 dark-mode；      //
// 這裡在 DOM 就緒後把狀態移到 <body>（版面著色主體），並移除 <html> 上  //
// 的暫時類別（避免內容不足整頁時底部露出深色底）。                      //
// ------------------------------------------------------------------ //

function shouldUseDarkMode() {
  try {
    var pref = localStorage.getItem('darkMode');
    if (pref === 'true') return true;
    if (pref === 'false') return false;
    return !!(window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches);
  } catch (e) {
    return false;
  }
}

if (shouldUseDarkMode()) {
  document.body.classList.add('dark-mode');
}
document.documentElement.classList.remove('dark-mode');
  // ============ 搜索功能（延迟加载） ============
  // isIndexPage / isTraditionalChinesePage / getText 由 00-base.js 提供

  let searchIndex = null;
  let miniSearch = null;
  let searchInitialized = false;
  let currentSearchResults = [];
  let displayedResultsCount = 0;
  let searchScope = 'both'; // 'question' | 'answer' | 'both'
  const RESULTS_PER_PAGE = 20;

  // 获取搜索索引文件名
  function getSearchIndexFile() {
    const pathname = window.location.pathname;
    const filename = pathname.split('/').pop() || 'index.html';
    return filename === 'index_trad.html' ? 'search_index_trad.json' : 'search_index.json';
  }
  
  // 激活搜索功能
  async function activateSearch() {
    const searchContainer = document.getElementById('search-container');
    const searchActivation = document.querySelector('.search-activation');
    const searchInput = document.getElementById('search-input');
    const searchActivateBtn = document.getElementById('search-activate-btn');
    
    // 立即禁用激活按钮防止重复点击
    if (searchActivateBtn) {
      searchActivateBtn.disabled = true;
    }
    
    if (searchInitialized) {
      // 如果已经初始化，直接显示搜索容器
      if (searchContainer && searchActivation) {
        searchActivation.style.display = 'none';
        searchContainer.style.display = 'block';
        
        // 恢復搜索準備就緒狀態信息
        const searchStatus = document.getElementById('search-status');
        if (searchStatus && searchIndex && searchIndex.length > 0) {
          const isSegmenterEnabled = chineseSegmenter && chineseSegmenter.cut;
          const segmenterStatus = isSegmenterEnabled ? 
            (isTraditionalChinesePage() ? '智能中文分詞已啟用' : '智能中文分词已启用') : 
            (isTraditionalChinesePage() ? '使用傳統搜尋模式' : '使用传统搜索模式');
          
          searchStatus.innerHTML = `
            <div class="search-status-success">
              ✅ ${getI18nText('search.indexReady', isTraditionalChinesePage(), '搜尋準備就緒 (共{count}條記錄)', { count: searchIndex.length })}
              <br><small>🔧 ${segmenterStatus}</small>
            </div>
          `;
        }
        
        // 聚焦搜索框
        if (searchInput) {
          setTimeout(() => searchInput.focus(), 100);
        }
      }
      // 重新启用激活按钮
      if (searchActivateBtn) {
        searchActivateBtn.disabled = false;
      }
      return;
    }
    
    // 立即禁用搜索输入框并显示加载状态
    if (searchInput) {
      searchInput.disabled = true;
      searchInput.placeholder = getI18nText('search.loading', isTraditionalChinesePage(), '正在載入搜尋功能，請稍候...');
    }
    
    await initSearch();
  }
  
  // 創建載入UI（spinner；下載進度改由 createProgressUI 負責）
  function createLoadingUI(container) {
    const loadingDiv = document.createElement('div');
    loadingDiv.className = 'search-loading';
    loadingDiv.innerHTML = `
      <div class="search-loading-spinner"></div>
      <div class="search-loading-text" id="search-loading-text"></div>
    `;
    
    container.appendChild(loadingDiv);
    
    return {
      loadingDiv,
      textElement: loadingDiv.querySelector('#search-loading-text')
    };
  }
  
  // 創建錯誤UI
  function createErrorUI(container, message, onRetry) {
    const errorDiv = document.createElement('div');
    errorDiv.className = 'search-error';
    errorDiv.innerHTML = `
      <span>⚠️ ${message}</span>
      <button class="search-retry-btn" id="search-retry-btn">${getI18nText('search.retry', isTraditionalChinesePage(), '重試')}</button>
    `;
    
    container.appendChild(errorDiv);
    
    const retryBtn = errorDiv.querySelector('#search-retry-btn');
    retryBtn.addEventListener('click', () => {
      container.removeChild(errorDiv);
      onRetry();
    });
    
    return errorDiv;
  }

  function formatDownloadMb(bytes) {
    return (bytes / (1024 * 1024)).toFixed(1);
  }

  /**
   * 載入搜索索引並顯示下載進度條。
   * @param {number|null|undefined} expectedTotalBytes 未壓縮 JSON 位元組數（來自 .hash 的 size）；
   *   勿使用 HTTP Content-Length（gzip 時為壓縮大小，與 body stream 單位不一致）。
   * @param {HTMLElement} searchStatus 狀態容器
   */
  async function loadSearchIndexWithProgress(expectedTotalBytes, searchStatus) {
    const indexFile = getSearchIndexFile();
    const isTrad = isTraditionalChinesePage();
    const total = (typeof expectedTotalBytes === 'number' && expectedTotalBytes > 0)
      ? expectedTotalBytes
      : null;

    try {
      const initialText = getI18nText('search.loadingIndex', isTrad, '正在載入搜尋索引...');
      const progress = createProgressUI(searchStatus, initialText);
      const progressBar = progress.fill.parentElement;
      if (total === null && progressBar) {
        progressBar.classList.add('is-indeterminate');
      }

      const response = await fetch(indexFile);

      if (!response.ok) {
        throw new Error(getI18nText('search.networkError', isTrad, '網路連接失敗，請檢查網路後重試'));
      }

      let loaded = 0;
      const reader = response.body.getReader();
      const chunks = [];
      let lastUiAt = 0;
      let lastPct = -1;

      const renderDownloadProgress = (force) => {
        const now = Date.now();
        const loadedMb = formatDownloadMb(loaded);
        let pct = null;
        if (total !== null) {
          pct = Math.min(100, Math.round((loaded / total) * 100));
        }
        if (!force) {
          const pctUnchanged = pct === null || pct === lastPct;
          if (now - lastUiAt < 100 && pctUnchanged) return;
        }
        lastUiAt = now;
        if (pct !== null) lastPct = pct;

        if (pct !== null) {
          const totalMb = formatDownloadMb(total);
          progress.text.textContent = getI18nText(
            'search.downloadingProgress',
            isTrad,
            '正在下載搜尋資料… ' + loadedMb + ' / ' + totalMb + ' MB（' + pct + '%）',
            { loaded: loadedMb, total: totalMb, pct: pct }
          );
          progress.fill.style.width = pct + '%';
        } else {
          progress.text.textContent = getI18nText(
            'search.downloadingBytes',
            isTrad,
            '正在下載搜尋資料… ' + loadedMb + ' MB',
            { loaded: loadedMb }
          );
        }
      };

      renderDownloadProgress(true);

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        chunks.push(value);
        loaded += value.length;
        renderDownloadProgress(false);
      }

      if (progressBar) progressBar.classList.remove('is-indeterminate');
      progress.fill.style.width = '100%';
      progress.text.textContent = getI18nText(
        'search.processingIndex',
        isTrad,
        '正在處理搜尋索引...'
      );

      const allChunks = new Uint8Array(loaded);
      let position = 0;
      for (let i = 0; i < chunks.length; i++) {
        allChunks.set(chunks[i], position);
        position += chunks[i].length;
      }

      const text = new TextDecoder().decode(allChunks);
      const parsedIndex = JSON.parse(text);

      progress.text.textContent = getI18nText(
        'search.preparingIndex',
        isTrad,
        '準備智能搜尋索引... 即將完成'
      );

      return parsedIndex;

    } catch (error) {
      console.error('載入搜索索引失敗:', error);
      throw error;
    }
  }
  
  // 中文分词器（使用 jieba-wasm）
  let chineseSegmenter = null;
  
  // 初始化中文分词器 (jieba-wasm)
  async function initChineseSegmenter() {
    try {
      // 檢查是否已經初始化
      if (chineseSegmenter) {
        if (debugOn()) console.log(isTraditionalChinesePage() ? 
          '✅ jieba-wasm 已初始化，跳過重複初始化' : 
          '✅ jieba-wasm 已初始化，跳过重复初始化');
        return true;
      }

      // 引入 jieba_rs_wasm.js 模塊
      if (debugOn()) console.log(isTraditionalChinesePage() ? 
        '⏳ 正在載入 jieba_rs_wasm.js...' : 
        '⏳ 正在载入 jieba_rs_wasm.js...');
      
      const { default: jiebaInit, cut } = await import('./jieba_rs_wasm.js');
      await jiebaInit();
      
      chineseSegmenter = {
        cut: function(text) {
          try {
            return cut(text, true);
          } catch (error) {
            console.error('jieba-wasm 分詞錯誤:', error);
            return [];
          }
        }
      };
      
      if (debugOn()) console.log(isTraditionalChinesePage() ? 
        '✅ jieba-wasm 已啟用，支持高性能中文分詞' : 
        '✅ jieba-wasm 已启用，支持高性能中文分词');
      return true;
      
    } catch (error) {
      console.error(isTraditionalChinesePage() ? 
        '❌ jieba-wasm 初始化失敗:' : 
        '❌ jieba-wasm 初始化失败:', error);
      return false;
    }
  }
  
  // jieba-wasm 統一分詞功能
  // 分詞統計變數（調試用）
  let segmentationStats = { calls: 0, totalTime: 0 };
  
  /**
   * 使用 jieba-wasm 進行文本分詞
   * @param {string} text - 要分詞的文本
   * @param {boolean} returnArray - 是否返回數組格式（默認返回空格分隔的字符串）
   * @returns {string|Array} 分詞結果
   */
  function segmentWithJieba(text, returnArray = false) {
    if (!text || typeof text !== 'string') {
      return returnArray ? [] : '';
    }
    
    // 統計調用次數和性能
    segmentationStats.calls++;
    const startTime = performance.now();
    
    if (chineseSegmenter && chineseSegmenter.cut) {
      try {
        // 使用 jieba-wasm 分詞
        const words = chineseSegmenter.cut(text);
        
        // 記錄處理時間
        const endTime = performance.now();
        segmentationStats.totalTime += (endTime - startTime);
        
        // 每2000次調用輸出一次統計（避免日誌過多）
        if (segmentationStats.calls % 2000 === 0) {
          if (debugOn()) console.log(isTraditionalChinesePage() ? 
            `🔤 jieba-wasm 統計: ${segmentationStats.calls} 次調用, 平均耗時: ${(segmentationStats.totalTime / segmentationStats.calls).toFixed(2)}ms` :
            `🔤 jieba-wasm 统计: ${segmentationStats.calls} 次调用, 平均耗时: ${(segmentationStats.totalTime / segmentationStats.calls).toFixed(2)}ms`);
        }
        
        return returnArray ? words : words.join(' ');
      } catch (error) {
        console.error(isTraditionalChinesePage() ? 
          '❌ jieba-wasm 分詞失敗:' : 
          '❌ jieba-wasm 分词失败:', error);
        return returnArray ? [] : '';
      }
    }
    
    // jieba-wasm 不可用時的降級處理
    console.warn(isTraditionalChinesePage() ? 
      '⚠️ jieba-wasm 不可用，返回原文本' : 
      '⚠️ jieba-wasm 不可用，返回原文本');
    return returnArray ? [text] : text;
  }
// ============================================================
// 01b-search-index.js — 搜索索引构建（分批分词、缓存集成）
// ============================================================

// 創建搜索配置
// （storeFields 不含 context：索引 JSON 已不再輸出該欄位——與 content 重複、
//   佔索引約 30% 體積；顯示摘要改由 01c 的 getBestContextForHighlight 現場截取）
function createSearchConfig(segmenterEnabled) {
  if (segmenterEnabled) {
    return {
      fields: ['processedContent'],
      storeFields: ['id', 'title', 'type', 'content', 'processedContent', 'url'],
      searchOptions: {
        boost: { processedContent: 1 },
        combineWith: 'AND'
      },
    };
  } else {
    return {
      fields: ['content'],
      storeFields: ['id', 'title', 'type', 'content', 'url'],
      searchOptions: {
        boost: { content: 1 },
        combineWith: 'AND'
      }
    };
  }
}

// 创建统一的进度条 UI（返回 { container, fill, text }）
function createProgressUI(searchStatus, initialText) {
  const container = document.createElement('div');
  container.className = 'search-progress-container';
  container.innerHTML = `
    <div class="search-loading-text">${initialText}</div>
    <div class="search-progress-bar">
      <div class="search-progress-fill" style="width: 0%"></div>
    </div>
  `;
  searchStatus.innerHTML = '';
  searchStatus.appendChild(container);
  return {
    container,
    fill: container.querySelector('.search-progress-fill'),
    text: container.querySelector('.search-loading-text'),
  };
}

// 分批建立搜索索引（含即時分詞）
async function buildSearchIndexInBatches(miniSearch, searchIndex, searchStatus, segmenterEnabled) {
  console.time('📇 分詞+索引建立時間 (分批處理)');
  const isTrad = isTraditionalChinesePage();
  if (debugOn()) console.log(isTrad
    ? `🔄 開始分批分詞並建立索引 ${searchIndex.length} 條記錄...`
    : `🔄 开始分批分词并建立索引 ${searchIndex.length} 条记录...`);

  const BATCH_SIZE = 300;
  const totalBatches = Math.ceil(searchIndex.length / BATCH_SIZE);
  const initialText = isTrad
    ? `📊 正在分詞並建立搜尋索引...0/${searchIndex.length}`
    : `📊 正在分词并建立搜索索引...0/${searchIndex.length}`;
  const progress = createProgressUI(searchStatus, initialText);

  for (let i = 0; i < totalBatches; i++) {
    const startIdx = i * BATCH_SIZE;
    const endIdx = Math.min(startIdx + BATCH_SIZE, searchIndex.length);
    const batch = searchIndex.slice(startIdx, endIdx).map(doc => {
      const processed = { ...doc };
      if (segmenterEnabled && doc.content) {
        processed.processedContent = segmentWithJieba(doc.content);
      } else {
        processed.processedContent = doc.content;
      }
      return processed;
    });

    miniSearch.addAll(batch);

    const pct = Math.round((endIdx / searchIndex.length) * 100);
    progress.fill.style.width = `${pct}%`;
    progress.text.textContent = isTrad
      ? `📊 正在分詞並建立搜尋索引...${endIdx}/${searchIndex.length}`
      : `📊 正在分词并建立搜索索引...${endIdx}/${searchIndex.length}`;

    await new Promise(resolve => setTimeout(resolve, 15));
  }

  searchStatus.removeChild(progress.container);
  console.timeEnd('📇 分詞+索引建立時間 (分批處理)');
  if (debugOn()) console.log('✅ 索引建立完成！');
}

// 分批建立索引並收集處理後數據（供緩存使用）
async function buildSearchIndexInBatchesAndCache(miniSearch, searchIndex, searchStatus, segmenterEnabled, processedItems) {
  console.time('📇 分詞+索引建立時間 (分批處理)');
  const isTrad = isTraditionalChinesePage();
  if (debugOn()) console.log(isTrad
    ? `🔄 開始分批分詞並建立索引 ${searchIndex.length} 條記錄...`
    : `🔄 开始分批分词并建立索引 ${searchIndex.length} 条记录...`);

  const BATCH_SIZE = 300;
  const totalItems = searchIndex.length;
  const initialText = isTrad
    ? `📊 正在分詞並建立搜尋索引...0/${totalItems}`
    : `📊 正在分词并建立搜索索引...0/${totalItems}`;
  const progress = createProgressUI(searchStatus, initialText);

  for (let i = 0; i < totalItems; i += BATCH_SIZE) {
    const batch = searchIndex.slice(i, i + BATCH_SIZE);
    const processedBatch = [];

    for (const doc of batch) {
      const processed = { ...doc };
      if (segmenterEnabled && doc.content) {
        processed.processedContent = segmentWithJieba(doc.content);
      }
      processedBatch.push(processed);
      processedItems.push(processed);
    }

    miniSearch.addAll(processedBatch);

    const prog = Math.min(i + BATCH_SIZE, totalItems);
    const pct = Math.round((prog / totalItems) * 100);
    progress.fill.style.width = `${pct}%`;
    progress.text.textContent = isTrad
      ? `📊 正在分詞並建立搜尋索引...${prog}/${totalItems}`
      : `📊 正在分词并建立搜索索引...${prog}/${totalItems}`;

    await new Promise(resolve => setTimeout(resolve, 15));
  }

  console.timeEnd('📇 分詞+索引建立時間 (分批處理)');
  if (debugOn()) console.log('✅ 索引建立完成！');
}

// 支持緩存的索引建立（優先嘗試從緩存恢復）
async function buildSearchIndexInBatchesWithCache(miniSearch, searchIndex, searchStatus, segmenterEnabled, cacheManager, isTraditional) {
  const isTrad = isTraditionalChinesePage();

  let currentHash = null;
  if (cacheManager) {
    const hashKey = `hash_${isTraditional ? 'trad' : 'simp'}`;
    const hashData = await cacheManager.getMetadata(hashKey);
    currentHash = hashData ? hashData.hash : null;
  }

  let processedData = null;
  if (cacheManager && currentHash) {
    processedData = await cacheManager.getCachedProcessedIndex(isTraditional, segmenterEnabled, currentHash);
  }

  if (processedData) {
    console.time('📇 從緩存恢復索引');
    if (debugOn()) console.log('⚡ 從緩存恢復處理後的搜索索引...');
    try {
      const BATCH_SIZE = 1000;
      const totalItems = processedData.length;
      const initialText = isTrad
        ? `⚡ 從緩存恢復處理後的搜索索引...0/${totalItems}`
        : `⚡ 从缓存恢复处理后的搜索索引...0/${totalItems}`;
      const progress = createProgressUI(searchStatus, initialText);

      for (let i = 0; i < totalItems; i += BATCH_SIZE) {
        miniSearch.addAll(processedData.slice(i, i + BATCH_SIZE));
        const prog = Math.min(i + BATCH_SIZE, totalItems);
        const pct = Math.round((prog / totalItems) * 100);
        progress.fill.style.width = `${pct}%`;
        progress.text.textContent = isTrad
          ? `⚡ 從緩存恢復處理後的搜索索引...${prog}/${totalItems}`
          : `⚡ 从缓存恢复处理后的搜索索引...${prog}/${totalItems}`;
        await new Promise(resolve => setTimeout(resolve, 10));
      }

      console.timeEnd('📇 從緩存恢復索引');
      if (debugOn()) console.log(isTrad ? '⚡ 從緩存快速恢復索引完成！' : '⚡ 从缓存快速恢复索引完成！');
    } catch (error) {
      console.warn('從緩存恢復失敗，將重新建立索引:', error);
      await buildSearchIndexInBatches(miniSearch, searchIndex, searchStatus, segmenterEnabled);
    }
  } else {
    if (debugOn()) console.log('🔄 執行完整的分詞和索引建立流程...');
    const processedItems = [];
    await buildSearchIndexInBatchesAndCache(miniSearch, searchIndex, searchStatus, segmenterEnabled, processedItems);
    if (cacheManager && processedItems.length > 0) {
      if (debugOn()) console.log('💾 保存處理後的索引到緩存...');
      await cacheManager.cacheProcessedIndex(processedItems, isTraditional, segmenterEnabled, currentHash);
    }
  }
}
// ============================================================
// 01c-search-highlight.js — 搜索结果高亮 & 上下文提取
// ============================================================

// 转义 HTML 特殊字符
function escapeHtml(str) {
  if (!str || typeof str !== 'string') return '';
  try {
    const div = document.createElement('div');
    div.textContent = str;
    return div.innerHTML;
  } catch (e) {
    return str.replace(/&/g, '&amp;')
              .replace(/</g, '&lt;')
              .replace(/>/g, '&gt;')
              .replace(/"/g, '&quot;')
              .replace(/'/g, '&#39;');
  }
}

// 转义正则表达式特殊字符
function escapeRegex(str) {
  if (!str || typeof str !== 'string') return '';
  const chars = {
    '\\': '\\\\', '.': '\\.', '*': '\\*', '+': '\\+', '?': '\\?',
    '^': '\\^', '$': '\\$', '{': '\\{', '}': '\\}', '(': '\\(',
    ')': '\\)', '|': '\\|', '[': '\\[', ']': '\\]', '/': '\\/'
  };
  let result = str;
  Object.keys(chars).forEach(c => { result = result.split(c).join(chars[c]); });
  return result;
}

// 摘要截斷：搜尋索引已不再內建 context 欄位（與 content 重複、佔 30% 體積），
// 改由 content 現場截取；此函數保證無查詢詞時的顯示也有固定長度上限。
function trimSnippet(text, maxLength) {
  if (!text) return '';
  const max = maxLength || 160;
  if (text.length <= max) return text;
  return text.slice(0, max - 1) + '…';
}

// 智能获取最佳 context 用于高亮显示
// （優先順序：命中詞前後的窗口 > 多關鍵詞合併窗口 > 開頭截斷。
//   相容仍帶 context 欄位的舊快取索引。）
function getBestContextForHighlight(result, query) {
  const content = result.content || result.context || '';
  if (!query || !content) return trimSnippet(result.context || content);

  const term = query.trim();
  const lowerContent = content.toLowerCase();
  const lowerTerm = term.toLowerCase();

  const exactIndex = lowerContent.indexOf(lowerTerm);
  if (exactIndex !== -1) return extractContextAroundPosition(content, exactIndex, 160);

  const keywords = extractKeywords(term);
  if (keywords.length > 1) return generateMultiKeywordContext(content, buildKeywordPositions(content, keywords), 150);

  return result.context || extractContextAroundPosition(content, 0, 160);
}

function buildKeywordPositions(content, keywords) {
  const lowerContent = content.toLowerCase();
  const positions = [];
  keywords.forEach(kw => {
    const lw = kw.toLowerCase();
    let idx = lowerContent.indexOf(lw);
    while (idx !== -1) {
      positions.push({ keyword: kw, position: idx, length: kw.length });
      idx = lowerContent.indexOf(lw, idx + 1);
    }
  });
  return positions;
}

// 提取关键词（支持空格分割和中文简单分词）
function extractKeywords(searchTerm) {
  const cleaned = searchTerm.trim().replace(/\s+/g, ' ');
  const spaceWords = cleaned.split(' ').filter(w => w.length > 0);
  if (spaceWords.length > 1) return spaceWords;

  const keywords = [];
  const text = cleaned;
  if (text.length <= 4) {
    for (let i = 0; i < text.length; i += 2) {
      const w = text.substr(i, 2);
      if (w.length >= 2) keywords.push(w);
    }
  } else {
    for (let i = 0; i < text.length - 1; i++) {
      const w3 = text.substr(i, 3);
      const w2 = text.substr(i, 2);
      if (i < text.length - 2 && isLikelyWord(w3)) {
        keywords.push(w3); i += 2;
      } else if (isLikelyWord(w2)) {
        keywords.push(w2); i += 1;
      }
    }
  }
  return keywords.length > 0 ? keywords : [text];
}

function isLikelyWord(word) {
  return /^[\u4e00-\u9fff]+$/.test(word) && word.length >= 2;
}

// 生成包含多个关键词的 context 段落
function generateMultiKeywordContext(content, keywordPositions, maxLength) {
  if (!keywordPositions.length) return content.substring(0, maxLength);

  keywordPositions.sort((a, b) => a.position - b.position);
  const firstPos = keywordPositions[0].position;
  const last = keywordPositions[keywordPositions.length - 1];
  const totalSpan = last.position + last.length - firstPos;

  if (totalSpan <= maxLength * 0.8) {
    const start = Math.max(0, firstPos - Math.floor((maxLength - totalSpan) / 2));
    const end = Math.min(content.length, start + maxLength);
    let ctx = content.substring(start, end);
    if (start > 0) ctx = '...' + ctx;
    if (end < content.length) ctx += '...';
    return ctx;
  }

  const important = selectImportantPositions(keywordPositions, maxLength);
  return important.map(pos => {
    const partLen = Math.floor(maxLength / important.length);
    const s = Math.max(0, pos.position - Math.floor(partLen / 2));
    const e = Math.min(content.length, s + partLen);
    let part = content.substring(s, e);
    if (s > 0) part = '...' + part;
    if (e < content.length) part += '...';
    return part;
  }).join(' ');
}

function selectImportantPositions(positions, maxLength) {
  const selected = [];
  for (const pos of positions) {
    if (!selected.some(s => Math.abs(s.position - pos.position) < 20)) {
      selected.push(pos);
    }
    if (selected.length >= 3) break;
  }
  return selected.length > 0 ? selected : [positions[0]];
}

// 从指定位置提取上下文（智能裁剪到词边界）
function extractContextAroundPosition(text, position, maxLength) {
  const half = Math.floor(maxLength / 2);
  let start = Math.max(0, position - half);
  let end = Math.min(text.length, position + half);

  if (start > 0) {
    const before = text.substring(start - 10, start);
    const si = before.lastIndexOf(' ');
    const pi = Math.max(before.lastIndexOf('。'), before.lastIndexOf('，'), before.lastIndexOf('！'), before.lastIndexOf('？'));
    if (si !== -1 || pi !== -1) start = start - 10 + Math.max(si, pi) + 1;
  }
  if (end < text.length) {
    const after = text.substring(end, end + 10);
    const si = after.indexOf(' ');
    const pi = Math.min(
      after.indexOf('。') !== -1 ? after.indexOf('。') : Infinity,
      after.indexOf('，') !== -1 ? after.indexOf('，') : Infinity,
      after.indexOf('！') !== -1 ? after.indexOf('！') : Infinity,
      after.indexOf('？') !== -1 ? after.indexOf('？') : Infinity
    );
    if (si !== -1 || pi !== Infinity) end += Math.min(si !== -1 ? si : Infinity, pi);
  }

  let ctx = text.substring(start, end);
  if (start > 0) ctx = '...' + ctx;
  if (end < text.length) ctx += '...';
  return ctx;
}

// 智能高亮搜索词（支持精确 / 多关键词 / 模糊降级）
function highlightSearchTerm(text, searchTerm) {
  if (!text || !searchTerm || typeof text !== 'string' || typeof searchTerm !== 'string') return text;
  const term = searchTerm.trim();
  if (!term) return text;

  try {
    const exactRegex = new RegExp(`(${escapeRegex(term)})`, 'gi');
    const exact = text.replace(exactRegex, '<span class="search-result-highlight">$1</span>');
    if (exact !== text) return exact;

    const keywords = extractKeywords(term);
    if (keywords.length > 1) {
      const multi = highlightMultipleKeywords(text, keywords);
      if (multi !== text) return multi;
    }

    return highlightWithFuzzyMatching(text, term);
  } catch (e) {
    console.warn('智能高亮处理失败:', e);
    return highlightWithFuzzyMatching(text, term);
  }
}

function highlightMultipleKeywords(text, keywords) {
  let result = text;
  let hasMatch = false;
  const sorted = keywords.slice().sort((a, b) => b.length - a.length);
  sorted.forEach(kw => {
    const r = new RegExp(`(${escapeRegex(kw)})`, 'gi');
    const before = result;
    result = result.replace(r, '<span class="search-result-highlight">$1</span>');
    if (result !== before) hasMatch = true;
  });
  return hasMatch ? result : text;
}

function highlightWithFuzzyMatching(text, term) {
  try {
    const punct = '[\\s\\u3000-\\u303F\\uFF00-\\uFFEF\\u2000-\\u206F\\u0020-\\u002F\\u003A-\\u0040\\u005B-\\u0060\\u007B-\\u007E\\u2010-\\u2027\\u2030-\\u205F\\u3001-\\u3003\\u3008-\\u3011\\u3014-\\u301F\\uFE10-\\uFE19\\uFE30-\\uFE6F]';
    const flexPattern = term.split('').map(c => escapeRegex(c)).join(`${punct}*`);
    const flex = text.replace(new RegExp(`(${flexPattern})`, 'gi'), '<span class="search-result-highlight">$1</span>');
    if (flex !== text) return flex;

    const chars = term.split('');
    if (chars.length > 1) {
      const charPat = chars.map(c => escapeRegex(c)).join(`${punct}*`);
      const charResult = text.replace(new RegExp(`(${charPat})`, 'gi'), '<span class="search-result-highlight">$1</span>');
      if (charResult !== text) return charResult;
    }

    let result = text;
    chars.forEach(c => {
      if (c.trim()) result = result.replace(new RegExp(`(${escapeRegex(c)})`, 'gi'), '<span class="search-result-highlight">$1</span>');
    });
    return result;
  } catch (e) {
    console.warn('模糊高亮处理失败:', e);
    try {
      return text.replace(new RegExp(term.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'), 'gi'), '<span class="search-result-highlight">$&</span>');
    } catch (e2) {
      return text;
    }
  }
}
// ============================================================
// 01d-search-perform.js — 搜索执行、结果展示、分页
// ============================================================

// 生成单个搜索结果 item 的 HTML
function generateSearchResultItem(result, index, indexOffset, query) {
  const typeText = {
    heading:  getI18nText('search.resultTypes.heading',  isTraditionalChinesePage(), '標題'),
    question: getI18nText('search.resultTypes.question', isTraditionalChinesePage(), '問題'),
    answer:   getI18nText('search.resultTypes.answer',   isTraditionalChinesePage(), '回答'),
    content:  getI18nText('search.resultTypes.content',  isTraditionalChinesePage(), '內容'),
  }[result.type] || getText('内容', '內容');

  const bestContext = query
    ? getBestContextForHighlight(result, query)
    : (result.context || result.content || '');
  const highlightedContext = query ? highlightSearchTerm(bestContext, query) : bestContext;
  const globalIndex = (indexOffset || 0) + index + 1;
  const total = currentSearchResults.length;

  return `
    <li class="search-result-item" data-url="${result.url}">
      <div class="search-result-header">
        <span class="search-result-number">${globalIndex}/${total}</span>
        <span class="search-result-type">${typeText}</span>
        <div class="search-result-title">${escapeHtml(result.title)}</div>
      </div>
      <div class="search-result-content">${highlightedContext}</div>
    </li>
  `;
}

// ============================================================
// 搜尋狀態 ↔ URL hash（#q=…&scope=…）：返回本頁時可由 hash 還原查詢
// （replaceState 不產生新瀏覽記錄；配對 01e 的自動還原流程）
// ============================================================

// 從 URL hash 讀取搜尋狀態（無則回傳空字串的查詢）
function readSearchStateFromHash() {
  const hash = window.location.hash.replace(/^#/, '');
  const qMatch = /(?:^|&)q=([^&]*)/.exec(hash);
  let q = '';
  if (qMatch) {
    try {
      q = decodeURIComponent(qMatch[1]);
    } catch (e) {
      q = qMatch[1];
    }
  }
  const scopeMatch = /(?:^|&)scope=([^&]*)/.exec(hash);
  let scope = '';
  if (scopeMatch) {
    try {
      scope = decodeURIComponent(scopeMatch[1]);
    } catch (e) {
      scope = scopeMatch[1];
    }
  }
  return { q: q, scope: scope };
}

// 把目前查詢／範圍寫入 URL hash（replaceState：不產生新瀏覽記錄）
function updateSearchQueryHash(query) {
  const q = (query || '').trim();
  // 與 performSearch 相同的門檻：空查詢或 ≥2 字元才寫入，避免打字中途污染 hash
  if (q && q.length < 2) return;
  let parts = [];
  if (q) parts.push('q=' + encodeURIComponent(q));
  if (q && searchScope && searchScope !== 'both') {
    parts.push('scope=' + encodeURIComponent(searchScope));
  }
  const newHash = parts.length ? '#' + parts.join('&') : '';
  const current = window.location.hash;
  if (current === newHash) return;
  try {
    history.replaceState(null, '', window.location.pathname + window.location.search + newHash);
  } catch (e) { /* 部分環境不允許 history 操作，忽略 */ }
}

// 對外（01e / 模組載入順序在後者）提供 hash 讀取
W2E.search = W2E.search || {};
W2E.search.readStateFromHash = readSearchStateFromHash;

// 执行搜索
// targetDisplayedCount：還原情境下欲重現的「已顯示筆數」（一般搜尋傳 undefined → 第一頁）
function performSearch(query, targetDisplayedCount) {
  // 同步查詢到 URL hash：返回本頁時可據此還原結果
  updateSearchQueryHash(query);

  const elements = getSearchElements();
  resetSearchResultsHeight();

  if (!miniSearch || !query || query.trim().length < 2) {
    elements.searchResults.style.display = 'none';
    elements.tocHeader.style.display = 'block';
    currentSearchResults = [];
    displayedResultsCount = 0;
    hideLoadMoreButtons();
    setSearchScopeVisible(false);
    if (query && query.trim().length > 0 && query.trim().length < 2) {
      elements.searchStatus.textContent = getI18nText('search.minCharWarning', isTraditionalChinesePage(), '請輸入至少2個字元進行搜尋');
    } else {
      const count = searchIndex ? searchIndex.length : 0;
      elements.searchStatus.innerHTML = getText(`搜索准备就绪 (共${count}条记录)`, `搜尋準備就緒 (共${count}條記錄)`);
    }
    return;
  }

  const trimmedQuery = query.trim();
  try {
    let searchQuery = trimmedQuery;
    // 「兩者」範圍可由頁面設定擴充（books2ebook 用 w2e-config.js 把 content/heading
    // 一併納入全書搜尋；wenda2_ebook 未設定時維持 question/answer）
    const bothTypes = window.W2E_SEARCH_SCOPE_TYPES || ['question', 'answer'];
    const allowedTypes = searchScope === 'question' ? ['question']
      : searchScope === 'answer' ? ['answer']
      : bothTypes;
    const searchOptions = {
      boost: { processedContent: 1 },
      filter: function (result) {
        return allowedTypes.indexOf(result.type) !== -1;
      }
    };

    if (chineseSegmenter && trimmedQuery.length > 1) {
      const words = segmentWithJieba(trimmedQuery, true);
      if (words.length > 0) searchQuery = words.join(' ');
    }

    const results = miniSearch.search(searchQuery, searchOptions);
    results.sort((a, b) => b.score - a.score);

    currentSearchResults = results;
    displayedResultsCount = 0;

    if (results.length > 0) {
      resetSearchResultsHeight();
      displayPagedResults(trimmedQuery, targetDisplayedCount);
      setSearchScopeVisible(true);
      if (typeof captureSearchSnapshot === 'function') captureSearchSnapshot();
    } else {
      displayNoResults(trimmedQuery, elements);
      elements.searchStatus.textContent = getText('未找到匹配结果', '未找到匹配結果');
      // 若使用者已透過有結果的搜尋打開過範圍選項，保留可見以免切換後無法切回
      const scopeEl = document.querySelector('.search-scope');
      if (!(scopeEl && scopeEl.classList.contains('is-visible'))) {
        setSearchScopeVisible(false);
      }
    }

    elements.searchResults.style.display = 'block';
    elements.tocHeader.style.display = 'none';
    if (typeof captureSearchSnapshot === 'function') captureSearchSnapshot();
    setTimeout(updateFloatingControlsState, 10);
    setTimeout(updateBottomSearchButtonsVisibility, 10);

  } catch (error) {
    console.error('搜索出错:', error);
    elements.searchStatus.textContent = getText('搜索出现错误，请重试', '搜尋出現錯誤，請重試');
    elements.searchResults.style.display = 'none';
    elements.tocHeader.style.display = 'block';
    setSearchScopeVisible(false);
    setTimeout(updateFloatingControlsState, 10);
  }
}

// 展示第一页结果（分页）
// targetDisplayedCount：傳入時一次顯示到該筆數（搜尋狀態還原用）
function displayPagedResults(query, targetDisplayedCount) {
  const elements = getSearchElements();
  const firstPageCount = Math.min(RESULTS_PER_PAGE, currentSearchResults.length);
  displayedResultsCount = (typeof targetDisplayedCount === 'number' && targetDisplayedCount > firstPageCount)
    ? Math.min(targetDisplayedCount, currentSearchResults.length)
    : firstPageCount;
  const resultsToShow = currentSearchResults.slice(0, displayedResultsCount);
  elements.searchResultsList.innerHTML = resultsToShow.map((r, i) =>
    generateSearchResultItem(r, i, 0, query)
  ).join('');
  updateResultsCounter();
  updateLoadMoreButtons();
  const total = currentSearchResults.length;
  const el = document.getElementById('search-status');
  if (el) el.textContent = getText(`找到 ${total} 条匹配结果`, `找到 ${total} 條匹配結果`);
}

// 加载更多结果（每次追加 RESULTS_PER_PAGE 条）
function loadMoreResults() {
  const elements = getSearchElements();
  const startIndex = displayedResultsCount;
  const endIndex = Math.min(startIndex + RESULTS_PER_PAGE, currentSearchResults.length);
  const batch = currentSearchResults.slice(startIndex, endIndex);
  if (!batch.length) return;

  displayedResultsCount = endIndex;
  const query = document.getElementById('search-input').value.trim();
  const additionalHTML = batch.map((r, i) =>
    generateSearchResultItem(r, i, startIndex, query)
  ).join('');
  elements.searchResultsList.insertAdjacentHTML('beforeend', additionalHTML);

  expandSearchResultsHeight();
  updateResultsCounter();
  updateLoadMoreButtons();
  if (typeof captureSearchSnapshot === 'function') captureSearchSnapshot();
  const el = document.getElementById('search-status');
  if (el) el.textContent = getText(`找到 ${currentSearchResults.length} 条匹配结果`, `找到 ${currentSearchResults.length} 條匹配結果`);
}

// 加载所有剩余结果
function loadAllResults() {
  const elements = getSearchElements();
  const remaining = currentSearchResults.slice(displayedResultsCount);
  if (!remaining.length) return;

  const startIndex = displayedResultsCount;
  displayedResultsCount = currentSearchResults.length;
  const query = document.getElementById('search-input').value.trim();
  const additionalHTML = remaining.map((r, i) =>
    generateSearchResultItem(r, i, startIndex, query)
  ).join('');
  elements.searchResultsList.insertAdjacentHTML('beforeend', additionalHTML);

  expandSearchResultsHeight();
  updateResultsCounter();
  updateLoadMoreButtons();
  if (typeof captureSearchSnapshot === 'function') captureSearchSnapshot();
  const el = document.getElementById('search-status');
  if (el) el.textContent = getText(`找到 ${currentSearchResults.length} 条匹配结果`, `找到 ${currentSearchResults.length} 條匹配結果`);
}

// 显示无结果占位符
function displayNoResults(query, elements) {
  const el = elements || getSearchElements();
  el.searchResultsCount.textContent = getText('未找到结果', '未找到結果');
  el.searchResultsList.innerHTML = `
    <li class="search-result-item" style="text-align: center; color: #999;">
      <div>${getText(`未找到包含"${escapeHtml(query)}"的内容`, `未找到包含"${escapeHtml(query)}"的內容`)}</div>
      <div style="font-size: 12px; margin-top: 8px;">${getText('尝试使用不同的关键词', '嘗試使用不同的關鍵詞')}</div>
    </li>
  `;
}

// 更新结果计数器文本
function updateResultsCounter() {
  const elements = getSearchElements();
  if (elements.searchResultsCount) {
    elements.searchResultsCount.textContent = getText(
      `显示 ${displayedResultsCount} / ${currentSearchResults.length} 条结果`,
      `顯示 ${displayedResultsCount} / ${currentSearchResults.length} 條結果`
    );
  }
}
// ============================================================
// 01e-search-ui.js — 搜索 UI 状态管理、initSearch、事件绑定
// ============================================================

// 获取搜索相关的 DOM 元素
function getSearchElements() {
  return {
    searchContainer:    document.getElementById('search-container'),
    searchActivation:   document.querySelector('.search-activation'),
    searchInput:        document.getElementById('search-input'),
    searchStatus:       document.getElementById('search-status'),
    searchResults:      document.getElementById('search-results'),
    searchResultsList:  document.getElementById('search-results-list'),
    searchResultsCount: document.getElementById('search-results-count'),
    searchClear:        document.getElementById('search-clear'),
    searchCollapse:     document.getElementById('search-collapse'),
    tocHeader:          document.getElementById('toc-header'),
  };
}

// 初始化搜索 UI（显示容器；进度条由下载／建索引阶段自行挂载）
function initializeSearchUI(elements) {
  if (elements.searchActivation) elements.searchActivation.style.display = 'none';
  elements.searchContainer.style.display = 'block';
  elements.searchStatus.innerHTML = '';
  const loadingUI = createLoadingUI(elements.searchStatus);
  if (loadingUI.textElement) {
    loadingUI.textElement.textContent = getI18nText(
      'search.loading',
      isTraditionalChinesePage(),
      '正在載入搜尋功能，請稍候...'
    );
  }
  return loadingUI;
}

// 更新「显示更多」按钮的显示状态
function updateLoadMoreButtons() {
  if (typeof displayedResultsCount === 'undefined' || typeof currentSearchResults === 'undefined') return;
  const shouldShow = displayedResultsCount < currentSearchResults.length;
  ['search-load-more', 'search-load-all', 'search-load-more-bottom', 'search-load-all-bottom'].forEach(id => {
    const btn = document.getElementById(id);
    if (btn) btn.style.display = shouldShow ? 'inline-block' : 'none';
  });
}

// 隐藏所有「显示更多」按钮
function hideLoadMoreButtons() {
  ['search-load-more', 'search-load-all', 'search-load-more-bottom', 'search-load-all-bottom'].forEach(id => {
    const btn = document.getElementById(id);
    if (btn) btn.style.display = 'none';
  });
}

// 搜索结果列表高度工具函数（预设无限制，保留兼容性）
function initializeSearchResultsHeight() {
  const list = document.querySelector('.search-results-list');
  if (list) { list.style.maxHeight = 'none'; list.style.overflowY = 'visible'; }
}
function expandSearchResultsHeight() {
  const list = document.querySelector('.search-results-list');
  if (list) { list.style.maxHeight = 'none'; list.style.overflowY = 'visible'; list.setAttribute('data-expanded', 'true'); }
}
function resetSearchResultsHeight() {
  const list = document.querySelector('.search-results-list');
  if (list) { list.style.maxHeight = 'none'; list.style.overflowY = 'visible'; list.removeAttribute('data-expanded'); }
}

// 完成搜索初始化设置（更新状态、启用输入框）
function finalizeSearchSetup(elements, segmenterEnabled, indexLength) {
  const isTrad = isTraditionalChinesePage();
  const segStatus = segmenterEnabled
    ? (isTrad ? '智能中文分詞已啟用' : '智能中文分词已启用')
    : (isTrad ? '使用傳統搜尋模式' : '使用传统搜索模式');

  console.timeEnd('🚀 搜索初始化總時間');
  if (debugOn()) console.log(isTrad ? '🎉 搜尋初始化流程完成！' : '🎉 搜索初始化流程完成！');

  elements.searchStatus.innerHTML = `
    <div class="search-status-success">
      ✅ ${getI18nText('search.indexReady', isTrad, '搜尋準備就緒 (共{count}條記錄)', { count: indexLength })}
      <br><small>🔧 ${segStatus}</small>
    </div>
  `;
  searchInitialized = true;
  initializeSearchResultsHeight();
  elements.searchInput.disabled = false;
  elements.searchInput.placeholder = getI18nText('search.search_placeholder', isTrad, '搜尋全文內容...');
  const activateBtn = document.getElementById('search-activate-btn');
  if (activateBtn) activateBtn.disabled = false;
  setTimeout(() => elements.searchInput.focus(), 100);
}

// 处理搜索初始化错误
function handleSearchInitError(elements, error) {
  const isTrad = isTraditionalChinesePage();
  console.error('搜索初始化失败:', error);
  elements.searchStatus.innerHTML = '';
  createErrorUI(elements.searchStatus, error.message || getI18nText('search.loadingFailed', isTrad, '搜尋索引載入失敗'), async () => {
    await initSearch();
  });
  elements.searchInput.disabled = false;
  elements.searchInput.placeholder = getI18nText('search.searchUnavailable', isTrad, '搜尋功能暫不可用');
  const activateBtn = document.getElementById('search-activate-btn');
  if (activateBtn) activateBtn.disabled = false;
}

// 搜尋範圍選項：僅在有結果時顯示，保持載入／空輸入時介面乾淨
function setSearchScopeVisible(visible) {
  const scopeEl = document.querySelector('.search-scope');
  if (!scopeEl) return;
  scopeEl.classList.toggle('is-visible', !!visible);
}

// ============================================================
// 從 URL hash / 快照還原搜尋狀態（返回本頁時：#q=…&scope=…）
// 配對 01d 的 updateSearchQueryHash（performSearch 寫入、replaceState 不產生記錄）
// 以及 10-search-return 的 sessionStorage 快照（還原筆數＋捲動位置）
// ============================================================
function restoreSearchFromHash() {
  const state = readSearchStateFromHash();
  const snap = (typeof readSearchSnapshot === 'function') ? readSearchSnapshot() : null;
  // hash 沒有時，以快照（同分頁返回）兒底
  const q = ((state.q || '') || (snap && snap.q) || '').trim();
  if (!q || q.length < 2) return;

  const input = document.getElementById('search-input');
  if (input) input.value = q;

  const scopeCandidate = state.scope || (snap && snap.scope) || '';
  const validScopes = ['question', 'answer', 'both'];
  if (scopeCandidate && validScopes.indexOf(scopeCandidate) !== -1) {
    searchScope = scopeCandidate;
    document.querySelectorAll('.search-scope-btn').forEach((b) => {
      const active = b.getAttribute('data-scope') === searchScope;
      b.classList.toggle('is-active', active);
      b.setAttribute('aria-pressed', active ? 'true' : 'false');
    });
  }

  // 還原「已顯示筆數」與「捲動位置」（搜尋完成後套用）
  const targetDisplayed = (snap && typeof snap.displayed === 'number' && snap.displayed > 0) ? snap.displayed : undefined;
  const wantScroll = !!(snap && typeof snap.scrollY === 'number' && snap.scrollY > 0);
  window.__w2eRestoreScrollY = wantScroll ? snap.scrollY : 0;

  performSearch(q, targetDisplayed);
}

// 清除搜索状态（重置输入框、结果、计数）
function clearSearch() {
  // 明確清除時同步清掉 URL hash 與 sessionStorage 快照，返回本頁才不會又自動還原已刪除的查詢
  updateSearchQueryHash('');
  if (typeof writeSearchSnapshot === 'function') writeSearchSnapshot(null);
  const elements = getSearchElements();
  if (elements.searchInput) elements.searchInput.value = '';
  if (elements.searchResults) elements.searchResults.style.display = 'none';
  if (elements.tocHeader) elements.tocHeader.style.display = 'block';
  currentSearchResults = [];
  displayedResultsCount = 0;
  hideLoadMoreButtons();
  resetSearchResultsHeight();
  setSearchScopeVisible(false);
  if (elements.searchStatus) {
    const count = searchIndex ? searchIndex.length : 0;
    elements.searchStatus.innerHTML = getText(`搜索准备就绪 (共${count}条记录)`, `搜尋準備就緒 (共${count}條記錄)`);
  }
}

// 收起搜索面板
function collapseSearch() {
  // 收起視同離開搜尋：同步清掉 URL hash 與 sessionStorage 快照
  updateSearchQueryHash('');
  if (typeof writeSearchSnapshot === 'function') writeSearchSnapshot(null);
  const searchContainer  = document.getElementById('search-container');
  const searchActivation = document.querySelector('.search-activation');
  if (!searchContainer || !searchActivation) return;

  const searchInput        = document.getElementById('search-input');
  const searchResults      = document.getElementById('search-results');
  const tocHeader          = document.getElementById('toc-header');
  const searchStatus       = document.getElementById('search-status');
  const searchResultsList  = document.getElementById('search-results-list');
  const searchResultsCount = document.getElementById('search-results-count');

  if (searchInput) searchInput.value = '';
  if (searchResults) searchResults.style.display = 'none';
  if (tocHeader) tocHeader.style.display = 'block';
  currentSearchResults = [];
  displayedResultsCount = 0;
  hideLoadMoreButtons();
  setSearchScopeVisible(false);

  if (searchStatus) searchStatus.innerHTML = '';
  if (searchResultsList) { searchResultsList.innerHTML = ''; searchResultsList.style.maxHeight = ''; searchResultsList.style.overflowY = ''; }
  if (searchResultsCount) searchResultsCount.textContent = '';
  if (searchResults) searchResults.style.maxHeight = '';

  searchContainer.style.display = 'none';
  searchActivation.style.display = 'block';
  setTimeout(updateFloatingControlsState, 10);
}

// ============================================================
// initSearch — 搜索功能主入口（async）
// ============================================================

// MiniSearch 兜底載入：頁面以本地自架的 assets/js/minisearch.min.js 為主
// （defer，跟著站點一起上線、中國大陸可連）；本地缺失時才依序退到 CDN。
async function ensureMiniSearchLoaded() {
  if (typeof MiniSearch !== 'undefined') return true;
  const cdns = [
    'https://cdn.jsdelivr.net/npm/minisearch@6.3.0/dist/umd/index.min.js',
    'https://unpkg.com/minisearch@6.3.0/dist/umd/index.min.js'
  ];
  for (const src of cdns) {
    try {
      await new Promise((resolve, reject) => {
        const script = document.createElement('script');
        script.src = src;
        script.onload = resolve;
        script.onerror = reject;
        document.head.appendChild(script);
      });
      if (typeof MiniSearch !== 'undefined') return true;
    } catch (e) {
      console.warn('MiniSearch CDN 載入失敗：', src);
    }
  }
  return false;
}

async function initSearch() {
  if (!isIndexPage()) return;

  console.time('🚀 搜索初始化總時間');
  if (debugOn()) console.log('📊 開始搜索初始化流程...');

  const elements = getSearchElements();
  if (!elements.searchInput || !elements.searchContainer) return;

  // 初始化缓存管理器
  let cacheManager = null;
  try {
    if (window.searchCacheManager) {
      await window.searchCacheManager.init();
      cacheManager = window.searchCacheManager;
      if (debugOn()) console.log('💾 緩存管理器初始化成功');
    }
  } catch (err) {
    console.warn('緩存管理器初始化失敗，將使用標準流程:', err);
  }

  try {
    initializeSearchUI(elements);

    if (!(await ensureMiniSearchLoaded())) {
      throw new Error('MiniSearch库未加载');
    }

    // jieba WASM（約 6.5MB）與索引下載互不依賴：先平行啟動分詞器，
    // 索引檢查/下載完成後再 await，縮短首次搜尋的關鍵路徑。
    const segmenterPromise = initChineseSegmenter();

    const isTraditional = isTraditionalChinesePage();
    const isTrad = isTraditionalChinesePage();

    let needsUpdate = true;
    let hashData = null;
    if (cacheManager) {
      const updateInfo = await cacheManager.checkUpdate(isTraditional);
      needsUpdate = updateInfo.needsUpdate;
      hashData = updateInfo.hashData;
    }

    if (!needsUpdate) {
      elements.searchStatus.innerHTML = '';
      const cacheMsg = document.createElement('div');
      cacheMsg.className = 'search-loading-text';
      cacheMsg.textContent = getI18nText(
        'search.loadingFromCache',
        isTrad,
        '正在從快取載入搜尋索引…'
      );
      elements.searchStatus.appendChild(cacheMsg);
      searchIndex = await cacheManager.getCachedSearchIndex(isTraditional);
      if (!searchIndex) {
        if (debugOn()) console.log('📡 緩存數據丟失，重新下載...');
        needsUpdate = true;
      } else {
        if (debugOn()) console.log('⚡ 從緩存加載搜索索引（哈希驗證通過）');
      }
    }

    if (needsUpdate) {
      if (debugOn()) console.log('📡 從網絡加載搜索索引...');
      if (!hashData && cacheManager) {
        const indexFileName = isTraditional ? 'search_index_trad.json' : 'search_index.json';
        hashData = await cacheManager.fetchHashFile(`${indexFileName}.hash`);
      } else if (!hashData) {
        try {
          const indexFileName = isTraditional ? 'search_index_trad.json' : 'search_index.json';
          const hashResp = await fetch(`${indexFileName}.hash`);
          if (hashResp.ok) hashData = await hashResp.json();
        } catch (e) { /* 無 hash 時改顯示位元組進度 */ }
      }
      const expectedSize = hashData && typeof hashData.size === 'number' ? hashData.size : null;
      searchIndex = await loadSearchIndexWithProgress(expectedSize, elements.searchStatus);
      if (cacheManager && searchIndex) {
        await cacheManager.cacheSearchIndex(searchIndex, isTraditional);
        if (hashData) {
          await cacheManager.saveHashMetadata(hashData, isTraditional);
          if (debugOn()) console.log('🗑️ 清除舊的處理後索引緩存...');
          await cacheManager.clearOldProcessedIndexes(isTraditional, hashData.hash);
        }
      }
    }

    if (debugOn()) console.log(`📋 索引記錄數: ${searchIndex.length}`);

    const segmenterEnabled = await segmenterPromise;
    if (debugOn()) console.log(isTraditionalChinesePage()
      ? `📝 分詞器狀態: ${segmenterEnabled ? '已啟用' : '未啟用'}`
      : `📝 分词器状态: ${segmenterEnabled ? '已启用' : '未启用'}`);

    const searchConfig = createSearchConfig(segmenterEnabled);
    miniSearch = new MiniSearch(searchConfig);

    await buildSearchIndexInBatchesWithCache(miniSearch, searchIndex, elements.searchStatus, segmenterEnabled, cacheManager, isTraditional);
    finalizeSearchSetup(elements, segmenterEnabled, searchIndex.length);

  } catch (error) {
    handleSearchInitError(elements, error);
    return;
  }

  // 搜索输入防抖
  let searchTimeout;
  elements.searchInput.addEventListener('input', (e) => {
    clearTimeout(searchTimeout);
    const query = e.target.value.trim();
    searchTimeout = setTimeout(() => performSearch(query), 300);
  });

  // 搜尋範圍：問題 / 回答 / 兩者
  document.querySelectorAll('.search-scope-btn').forEach((btn) => {
    btn.addEventListener('click', () => {
      const scope = btn.getAttribute('data-scope');
      if (!scope || scope === searchScope) return;
      searchScope = scope;
      document.querySelectorAll('.search-scope-btn').forEach((b) => {
        const active = b.getAttribute('data-scope') === searchScope;
        b.classList.toggle('is-active', active);
        b.setAttribute('aria-pressed', active ? 'true' : 'false');
      });
      const query = elements.searchInput.value.trim();
      if (query.length >= 2) performSearch(query);
    });
  });

  // 清除 / 收起按钮
  if (elements.searchClear) elements.searchClear.addEventListener('click', clearSearch);
  if (elements.searchCollapse) elements.searchCollapse.addEventListener('click', collapseSearch);

  // 显示更多 / 全部按钮（顶部 + 底部）
  [['search-load-more', loadMoreResults], ['search-load-all', loadAllResults],
   ['search-load-more-bottom', loadMoreResults], ['search-load-all-bottom', loadAllResults],
   ['search-clear-bottom', clearSearch], ['search-collapse-bottom', collapseSearch]
  ].forEach(([id, fn]) => {
    const btn = document.getElementById(id);
    if (btn) btn.addEventListener('click', fn);
  });

  // 结果列表点击：一律開新分頁，本頁搜尋結果完整保留（返回免重載索引）。
  // 先把手動展開的 TOC 狀態存進 sessionStorage，防範瀏覽器對 _blank 一律同頁開啟的設定。
  elements.searchResultsList.addEventListener('click', (e) => {
    const item = e.target.closest('.search-result-item');
    if (item && item.dataset.url) {
      if (typeof saveTocExpandSnapshot === 'function') {
        try { saveTocExpandSnapshot(); } catch (err) { /* 非致命 */ }
      }
      // 帶上 ?q=（14-search-plus.js 在章節頁據此高亮命中詞，
      // 10-search-return.js 亦據此顯示「回到搜尋結果」）。
      var openUrl = item.dataset.url;
      var inputEl = document.getElementById('search-input');
      var openQ = inputEl ? (inputEl.value || '').trim() : '';
      if (openQ) {
        var hashPos = openUrl.indexOf('#');
        var qParam = '?q=' + encodeURIComponent(openQ);
        openUrl = hashPos === -1 ? openUrl + qParam
          : openUrl.slice(0, hashPos) + qParam + openUrl.slice(hashPos);
      }
      window.open(openUrl, '_blank', 'noopener');
    }
  });

  // 從其他分頁返回本頁時，若有 #q= hash（或先前查詢）即自動還原搜尋狀態
  restoreSearchFromHash();

  // 還原情境：查詢/筆數重現後，把捲動位置也帶回來。
  // 先關掉瀏覽器原生的 scroll restoration（它會在內容長高後把位置拉回重載前的
  // 舊位，覆蓋我們要還原的位置），改由下面的快照還原接手。
  if (window.__w2eRestoreScrollY > 0) {
    try { history.scrollRestoration = 'manual'; } catch (e) { /* 忽略 */ }
    const targetY = window.__w2eRestoreScrollY;
    window.__w2eRestoreScrollY = 0;
    requestAnimationFrame(() => {
      window.scrollTo(0, targetY);
      // 版面（字型/圖片）就緒後再校一次（帶入固定目標值，不重讀快照）
      setTimeout(() => {
        if (typeof restoreSearchScroll === 'function') restoreSearchScroll(targetY);
      }, 200);
    });
  }
}

// ============================================================
// 首页搜索激活按钮监听（模块加载后绑定）
// ============================================================
if (isIndexPage()) {
  const searchActivateBtn = document.getElementById('search-activate-btn');
  if (searchActivateBtn) {
    searchActivateBtn.addEventListener('click', activateSearch);

    // 帶 #q= hash 或 ?q= 查詢參數（章節頁「回到搜尋結果」按鈕）載入時，
    // 自動啟用搜索並還原上次查詢，免去手動點按鈕＋重打關鍵字
    const hashState = readSearchStateFromHash();
    let urlQ = hashState.q || '';
    if (!urlQ) {
      const urlScopeMatch = /(?:^|&)scope=([^&]*)/.exec(window.location.search.replace(/^\?/, ''));
      const urlQMatch = /(?:^|&)q=([^&]*)/.exec(window.location.search.replace(/^\?/, ''));
      if (urlQMatch) {
        try { urlQ = decodeURIComponent(urlQMatch[1]); } catch (e) { urlQ = urlQMatch[1]; }
      }
      // ?q= 同時可能帶 ?scope=（回 URL 時沒有 hash 也能正確設範圍）；
      // restoreSearchFromHash 只讀 hash，這裡先把 scope 參數寫進 hash（不觸發記錄）
      if (urlQ && urlScopeMatch && !window.location.hash) {
        let scopeParam = '';
        try { scopeParam = decodeURIComponent(urlScopeMatch[1]); } catch (e) { scopeParam = urlScopeMatch[1]; }
        if (['question', 'answer', 'both'].indexOf(scopeParam) !== -1) {
          try {
            history.replaceState(null, '', window.location.pathname + window.location.search +
              '#q=' + encodeURIComponent(urlQ) + (scopeParam !== 'both' ? '&scope=' + encodeURIComponent(scopeParam) : ''));
          } catch (e) { /* 忽略 */ }
        }
      }
    }
    if ((urlQ || '').trim().length >= 2) {
      setTimeout(() => { activateSearch(); }, 0);
    }
  }
}
  // ============ 功能實現 ============
  
  // 標準 MD5（UTF-8）——與 Python 端 hashlib.md5(x.encode('utf-8')) 完全一致。
  // 書籤/分享用的 stable ID 依賴兩端 hash 相同；舊版此處是 32 位滾動 hash 的
  // 「模擬」，與 Python 產生的元素 id 對不上，已改為真實實作。
  function md5Hex(input) {
    const bytes = new TextEncoder().encode(input);
    const n = bytes.length;
    const padded = new Uint8Array((((n + 8) >> 6) + 1) << 6);
    padded.set(bytes);
    padded[n] = 0x80;
    const dv = new DataView(padded.buffer);
    dv.setUint32(padded.length - 8, (n << 3) >>> 0, true);
    dv.setUint32(padded.length - 4, Math.floor(n / 536870912), true);

    const S = [7, 12, 17, 22, 5, 9, 14, 20, 4, 11, 16, 23, 6, 10, 15, 21];
    const K = new Int32Array(64);
    for (let i = 0; i < 64; i++) K[i] = Math.floor(Math.abs(Math.sin(i + 1)) * 4294967296);

    let a0 = 0x67452301, b0 = 0xefcdab89, c0 = 0x98badcfe, d0 = 0x10325476;
    const M = new Int32Array(16);
    for (let off = 0; off < padded.length; off += 64) {
      for (let i = 0; i < 16; i++) M[i] = dv.getUint32(off + i * 4, true);
      let A = a0, B = b0, C = c0, D = d0;
      for (let i = 0; i < 64; i++) {
        let F, g;
        if (i < 16)      { F = (B & C) | (~B & D); g = i; }
        else if (i < 32) { F = (D & B) | (~D & C); g = (5 * i + 1) % 16; }
        else if (i < 48) { F = B ^ C ^ D;          g = (3 * i + 5) % 16; }
        else             { F = C ^ (B | ~D);       g = (7 * i) % 16; }
        F = (F + A + K[i] + M[g]) | 0;
        const s = S[(i >> 4) * 4 + (i % 4)];
        A = D; D = C; C = B;
        B = (B + ((F << s) | (F >>> (32 - s)))) | 0;
      }
      a0 = (a0 + A) | 0; b0 = (b0 + B) | 0; c0 = (c0 + C) | 0; d0 = (d0 + D) | 0;
    }

    const out = new Uint8Array(16);
    const odv = new DataView(out.buffer);
    odv.setUint32(0, a0, true); odv.setUint32(4, b0, true);
    odv.setUint32(8, c0, true); odv.setUint32(12, d0, true);
    let hex = '';
    for (let i = 0; i < 16; i++) hex += out[i].toString(16).padStart(2, '0');
    return hex;
  }

  // 生成內容的簡單hash（與Python端 text_utils.simple_hash 一致：MD5前12位）
  function simpleHash(str) {
    return md5Hex(str).substring(0, 12);
  }
  
  // 標準化文本內容，提高ID生成的穩定性
  function normalizeTextForId(text) {
    if (!text) return '';
    
    return text
      .trim()                                    // 移除首尾空白
      .replace(/[\r\n\t]/g, ' ')              // 替換換行符和制表符為空格
      .replace(/&nbsp;/g, ' ').replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&amp;/g, '&');  // 處理HTML實體，與Python端保持一致
  }
  
  // 生成穩定的內容ID
  function generateStableContentId(questioner, content, time) {
    // 標準化各個組件
    const normalizedQuestioner = normalizeTextForId(questioner);
    const normalizedContent = normalizeTextForId(content);
    
    // 標準化時間：只保留數字部分
    const normalizedTime = time ? time.replace(/[^\d]/g, '').substring(0, 8) : '';
    
    // 組合穩定的標識內容：人名 + 時間 + 前50個字（與Python端保持一致）
    const stableContent = normalizedQuestioner + 
                         normalizedTime +
                         normalizedContent.substring(0, 50); // 改為50字符，與用戶要求一致
    
    return simpleHash(stableContent);
  }
  
  // 確保元素有唯一且穩定的ID
  function ensureElementId(element, prefix = 'qa') {
    if (!element.id) {
      let questioner = '', content = '', time = '';
      
      if (element.classList.contains('question')) {
        questioner = element.querySelector('.questioner')?.textContent || '';
        content = element.querySelector('.question-text')?.textContent || '';
        time = element.querySelector('.question-time')?.textContent || '';
      } else if (element.classList.contains('answer')) {
        questioner = element.querySelector('.answerer')?.textContent || '';
        content = element.querySelector('.answer-text')?.textContent || '';
        // 答案通常沒有時間，使用空字符串
        time = '';
      }
      
      // 使用新的穩定ID生成邏輯
      const stableHash = generateStableContentId(questioner, content, time);
      element.id = prefix + '-' + stableHash;
    }
    return element.id;
  }
  
  // 生成分享URL
  function generateShareUrl(targetElement) {
    let prefix;
    if (targetElement.classList.contains('question')) {
      prefix = 'question';
    } else if (targetElement.classList.contains('answer')) {
      prefix = 'answer';
    } else if (targetElement.classList.contains('para-block')) {
      prefix = 'paragraph';
    } else {
      prefix = 'element';
    }
    const elementId = ensureElementId(targetElement, prefix);
    const baseUrl = window.location.origin + window.location.pathname;
    return baseUrl + '#' + elementId;
  }

  // 取得段落純文字（ebook 的 para-block 沒有問答結構）
  function getParagraphText(element) {
    return (element.textContent || '').trim();
  }

  // 向上找最近的前一個章節標題，作為段落書籤的歸屬標題
  function findHeadingForParagraph(element) {
    let cur = element.previousElementSibling;
    while (cur) {
      if (/^H[2-6]$/.test(cur.tagName)) {
        return cur.textContent.trim();
      }
      cur = cur.previousElementSibling;
    }
    return '';
  }

  // 找到問答配對
  function findQuestionForAnswer(answerElement) {
    let currentElement = answerElement.previousElementSibling;
    
    // 向上查找最近的問題元素
    while (currentElement) {
      if (currentElement.classList.contains('question')) {
        return currentElement;
      }
      currentElement = currentElement.previousElementSibling;
    }
    
    return null;
  }
  
  function findAnswerForQuestion(questionElement) {
    let currentElement = questionElement.nextElementSibling;
    
    // 向下查找最近的回答元素
    while (currentElement) {
      if (currentElement.classList.contains('answer')) {
        return currentElement;
      }
      currentElement = currentElement.nextElementSibling;
    }
    
    return null;
  }
  
  // 獲取問答的完整文本
  function getQAPairText(element) {
    let questionElement, answerElement;
    let text = '';
    
    // 判断传入的是问题还是答案元素
    if (element.classList.contains('question')) {
      questionElement = element;
      answerElement = findAnswerForQuestion(element);
    } else if (element.classList.contains('answer')) {
      answerElement = element;
      questionElement = findQuestionForAnswer(element);
    }
    
    // 提取問題內容
    if (questionElement) {
      const questioner = questionElement.querySelector('.questioner')?.textContent || '匿名';
      const questionTime = questionElement.querySelector('.question-time')?.textContent || '';
      const questionText = questionElement.querySelector('.question-text')?.textContent || '';
      
      text += `問：${questioner}`;
      if (questionTime) text += ` (${questionTime})`;
      text += `\n${questionText}\n\n`;
    }
    
    // 提取回答內容
    if (answerElement) {
      const answerer = answerElement.querySelector('.answerer')?.textContent || 'Taiguanglin';
      const answerText = answerElement.querySelector('.answer-text')?.textContent || '';
      
      text += `答：${answerer}\n${answerText}`;
    }
    
    return text;
  }
  
  // 創建閱讀工具欄
  function createReadingToolbar() {
    const toolbar = document.createElement('div');
    toolbar.className = 'reading-toolbar hidden';
    toolbar.innerHTML = 
      '<div class="toolbar-header">' +
        '<span>⚙️ ' + getI18nText('readingSettings.title', isTraditionalChinesePage(), '閱讀設置') + '</span>' +
        '<button class="ctrl-btn" data-action="close-toolbar">✕</button>' +
      '</div>' +
      '<div class="toolbar-section">' +
        '<div class="toolbar-label">' + 
          getI18nText('readingSettings.fontSize', isTraditionalChinesePage(), '字體大小') + 
        '</div>' +
        '<div class="toolbar-controls" role="group" aria-label="' + getI18nText('readingSettings.fontSize', isTraditionalChinesePage(), '字體大小') + '">' +
          '<button class="ctrl-btn font-adjust" data-action="font-decrease" title="縮小字體">' + getI18nText('readingSettings.fontDecrease', isTraditionalChinesePage(), 'A-') + '</button>' +
          '<button class="ctrl-btn font-option active" data-action="font-normal" aria-pressed="true" title="重置為默認字體">' + getI18nText('readingSettings.fontNormal', isTraditionalChinesePage(), 'A') + '</button>' +
          '<button class="ctrl-btn font-adjust" data-action="font-increase" title="放大字體">' + getI18nText('readingSettings.fontIncrease', isTraditionalChinesePage(), 'A+') + '</button>' +
        '</div>' +
      '</div>' +
      '<div class="toolbar-section">' +
        '<div class="toolbar-label">' + getI18nText('readingSettings.lineHeight', isTraditionalChinesePage(), '行距') + '</div>' +
        '<div class="toolbar-controls" role="group" aria-label="' + getI18nText('readingSettings.lineHeight', isTraditionalChinesePage(), '行距') + '">' +
          '<button class="ctrl-btn" data-action="line-tight" aria-pressed="false">' + getI18nText('readingSettings.lineTight', isTraditionalChinesePage(), '緊密') + '</button>' +
          '<button class="ctrl-btn active" data-action="line-normal" aria-pressed="true">' + getI18nText('readingSettings.lineNormal', isTraditionalChinesePage(), '正常') + '</button>' +
          '<button class="ctrl-btn" data-action="line-loose" aria-pressed="false">' + getI18nText('readingSettings.lineLoose', isTraditionalChinesePage(), '寬鬆') + '</button>' +
        '</div>' +
      '</div>' +
      '<div class="toolbar-section">' +
        '<div class="toolbar-label">' + getI18nText('readingSettings.width', isTraditionalChinesePage(), '寬度') + '</div>' +
        '<div class="toolbar-controls" role="group" aria-label="' + getI18nText('readingSettings.width', isTraditionalChinesePage(), '寬度') + '">' +
          '<button class="ctrl-btn" data-action="width-narrow" aria-pressed="false">' + getI18nText('readingSettings.widthNarrow', isTraditionalChinesePage(), '窄') + '</button>' +
          '<button class="ctrl-btn active" data-action="width-normal" aria-pressed="true">' + getI18nText('readingSettings.widthNormal', isTraditionalChinesePage(), '中') + '</button>' +
          '<button class="ctrl-btn" data-action="width-wide" aria-pressed="false">' + getI18nText('readingSettings.widthWide', isTraditionalChinesePage(), '寬') + '</button>' +
        '</div>' +
      '</div>' +
      '<div class="toolbar-section">' +
        '<div class="toolbar-label">' + getI18nText('readingSettings.theme', isTraditionalChinesePage(), '主題') + '</div>' +
        '<div class="toolbar-controls" role="group" aria-label="' + getI18nText('readingSettings.theme', isTraditionalChinesePage(), '主題') + '">' +
          '<button class="ctrl-btn" data-action="theme-light" aria-pressed="false">' + getI18nText('readingSettings.themeLight', isTraditionalChinesePage(), '☀️ 日間') + '</button>' +
          '<button class="ctrl-btn" data-action="theme-dark" aria-pressed="false">' + getI18nText('readingSettings.themeDark', isTraditionalChinesePage(), '🌙 夜間') + '</button>' +
          '<button class="ctrl-btn" data-action="theme-dark-neutral" aria-pressed="false" title="' + getI18nText('readingSettings.themeDarkNeutral', isTraditionalChinesePage(), '墨夜（中性深色，適合長時間夜讀）') + '">' + getI18nText('readingSettings.themeDarkNeutral', isTraditionalChinesePage(), '🌌 墨夜') + '</button>' +
        '</div>' +
      '</div>';
    document.body.appendChild(toolbar);
    return toolbar;
  }
  
  // 更新主題按鈕狀態
  // 日間／夜間（粉）／墨夜 三鈕互斥：同一時間只有一顆 .active。
  function updateThemeButtons() {
    const isDark = document.body.classList.contains('dark-mode');
    let isNeutral = false;
    if (isDark) {
      try { isNeutral = localStorage.getItem('w2e:darkPalette') === 'neutral'; } catch (e) {}
    }
    const lightBtn = document.querySelector('[data-action="theme-light"]');
    const darkBtn = document.querySelector('[data-action="theme-dark"]');
    const neutralBtn = document.querySelector('[data-action="theme-dark-neutral"]');
    
    if (lightBtn) lightBtn.classList.toggle('active', !isDark);
    if (darkBtn) darkBtn.classList.toggle('active', isDark && !isNeutral);
    if (neutralBtn) neutralBtn.classList.toggle('active', isDark && isNeutral);
    syncToolbarAriaPressed();
  }

  // 把工具欄切換鈕的 aria-pressed 與 .active 狀態同步
  // （.active 只改樣式；aria-pressed 才對螢幕閱讀器發布選中狀態）
  function syncToolbarAriaPressed() {
    document.querySelectorAll('.reading-toolbar [data-action][aria-pressed]').forEach(btn => {
      btn.setAttribute('aria-pressed', btn.classList.contains('active') ? 'true' : 'false');
    });
  }

  // 更新閱讀設置按鈕狀態
  function updateReadingSettingsButtons() {
    updateFontSizeButtons();
    updateLineHeightButtons();
    updateContentWidthButtons();
    syncToolbarAriaPressed();
  }

  // 更新字體大小按鈕狀態
  function updateFontSizeButtons() {
    // 只更新選項按鈕的狀態，不影響調整按鈕
    const fontOptionBtns = document.querySelectorAll('[data-action^="font-"].font-option');
    fontOptionBtns.forEach(btn => btn.classList.remove('active'));
    
    // 「A（正常）」的判準是「沒有任何自訂級數」，不是某個寫死的 px。
    // 舊版比對寫死的 16px 作為桌面預設的寬容；改存級數後，視窗寬窄變化
    // 不會再讓「使用者的選擇」看起來像「預設」，這個寬容不需要了。
    if (fontStep === 0) {
      const normalBtn = document.querySelector('[data-action="font-normal"]');
      if (normalBtn) normalBtn.classList.add('active');
    }
    
    // A- 和 A+ 按鈕使用 font-adjust 類，不參與 active 狀態管理
  }

  // 更新行距按鈕狀態
  function updateLineHeightButtons() {
    const lineHeightBtns = document.querySelectorAll('[data-action^="line-"]');
    lineHeightBtns.forEach(btn => btn.classList.remove('active'));
    
    let activeLineHeightBtn = null;
    if (lineHeight === 1.2) {
      activeLineHeightBtn = document.querySelector('[data-action="line-tight"]');
    } else if (lineHeight === 1.6) {
      activeLineHeightBtn = document.querySelector('[data-action="line-normal"]');
    } else if (lineHeight === 2.0) {
      activeLineHeightBtn = document.querySelector('[data-action="line-loose"]');
    }
    
    if (activeLineHeightBtn) {
      activeLineHeightBtn.classList.add('active');
    }
  }

  // 更新內容寬度按鈕狀態
  function updateContentWidthButtons() {
    const widthBtns = document.querySelectorAll('[data-action^="width-"]');
    widthBtns.forEach(btn => btn.classList.remove('active'));
    
    let activeWidthBtn = null;
    if (contentWidth === 600) {
      activeWidthBtn = document.querySelector('[data-action="width-narrow"]');
    } else if (contentWidth === 800) {
      activeWidthBtn = document.querySelector('[data-action="width-normal"]');
    } else if (contentWidth === 1000) {
      activeWidthBtn = document.querySelector('[data-action="width-wide"]');
    }
    
    if (activeWidthBtn) {
      activeWidthBtn.classList.add('active');
    }
  }

  // 創建閱讀進度條
  function createReadingProgress() {
    const progress = document.createElement('div');
    progress.className = 'reading-progress';
    progress.innerHTML = '<div class="reading-progress-bar"></div>';
    document.body.appendChild(progress);
    return progress;
  }

  // 創建浮動目錄
  function createFloatingTOC() {
    const toc = document.createElement('div');
    toc.className = 'floating-toc';
    
    let tocItems = '';
    
    if (currentChapter.isHomepage) {
      // 首頁：從TOC連結提取目錄結構
      const tocLinks = document.querySelectorAll('h2 + ul li a, ul li a');
      tocLinks.forEach((link, index) => {
        const text = link.textContent;
        const href = link.getAttribute('href');
        
        // 更準確的層級判斷：計算嵌套深度
        const listItem = link.closest('li');
        let level = 0;
        let currentElement = listItem.parentElement; // 从ul开始计算
        
        // 向上遍歷，計算嵌套的ul層數
        while (currentElement && currentElement.tagName === 'UL') {
          level++;
          // 跳过li，直接到下一个ul
          currentElement = currentElement.parentElement;
          if (currentElement && currentElement.tagName === 'LI') {
            currentElement = currentElement.parentElement;
          }
        }
        
        // 根據層級添加對應的class (level=1是第一层，无缩进)
        // 顯示前四層目錄，跳過第五層及以下
        if (level >= 5) {
          return; // 跳過第五層及以下的項目
        }
        
        let levelClass = '';
        if (level === 2) {
          levelClass = ' level-h3';
        } else if (level === 3) {
          levelClass = ' level-h4';
        } else if (level === 4) {
          levelClass = ' level-h5';  // Note: this maps to what would be level 4 content
        }
        
        // 為首頁TOC項目使用特殊的data屬性
        tocItems += '<div class="floating-toc-item' + levelClass + '" data-href="' + href + '">' + text + '</div>';
      });
    } else {
      // 其他頁面：收集標題
      const headings = document.querySelectorAll('h2, h3, h4');
      headings.forEach((heading, index) => {
        const text = heading.textContent;
        const id = heading.id || ('heading-' + index);
        if (!heading.id) heading.id = id;
        
        const level = heading.tagName.toLowerCase();
        const levelClass = level !== 'h2' ? ' level-' + level : '';
        
        tocItems += '<div class="floating-toc-item' + levelClass + '" data-target="#' + id + '">' + text + '</div>';
      });
    }
    
    // 根據是否為首頁決定標籤頁內容
    let tabsHtml = '';
    let contentHtml = '';
    
    if (currentChapter.isHomepage) {
      // 首頁只顯示書籤，不顯示目錄標籤（因為首頁本身就是目錄）
      tabsHtml = 
        '<button class="floating-toc-tab active" data-tab="bookmarks">📖 ' + getI18nText('bookmark.myBookmarks', isTraditionalChinesePage(), '我的書籤') + ' <span id="bookmark-count">(0)</span></button>';
      contentHtml = 
        '<ul id="bookmarks-list" class="floating-toc-list" style="display: block;">' +
          '<li class="bookmarks-empty">' + getI18nText('bookmark.empty', isTraditionalChinesePage(), '尚無書籤') + '</li>' +
        '</ul>';
    } else {
      // 其他頁面顯示目錄和書籤
      tabsHtml = 
        '<button class="floating-toc-tab active" data-tab="toc">' + getI18nText('navigation.tableOfContents', isTraditionalChinesePage(), '目錄') + '</button>' +
        '<button class="floating-toc-tab" data-tab="bookmarks">' + getI18nText('navigation.bookmarks', isTraditionalChinesePage(), '書籤') + ' <span id="bookmark-count">(0)</span></button>';
      contentHtml = 
        '<ul id="toc-list" class="floating-toc-list">' +
          tocItems +
        '</ul>' +
        '<ul id="bookmarks-list" class="floating-toc-list" style="display: none;">' +
          '<li class="bookmarks-empty">' + getI18nText('bookmark.empty', isTraditionalChinesePage(), '尚無書籤') + '</li>' +
        '</ul>';
    }
    
    // 根據頁面類型設定初始標題
    const initialTitle = currentChapter.isHomepage ? 
      '🔖 ' + getI18nText('bookmark.myBookmarks', isTraditionalChinesePage(), '我的書籤') : 
      '📖 ' + getI18nText('navigation.chapterDirectory', isTraditionalChinesePage(), '章節目錄');
    
    toc.innerHTML = 
      '<div class="floating-toc-header">' +
        '<span id="toc-title">' + initialTitle + '</span>' +
        '<button class="ctrl-btn" data-action="close-toc">✕</button>' +
      '</div>' +
      '<div class="floating-toc-tabs">' +
        tabsHtml +
      '</div>' +
      '<div class="floating-toc-content">' +
        contentHtml +
      '</div>';
    
    // 檢查是否已存在靜態TOC，如果有則替換，否則添加新的
    const existingTOC = document.getElementById('floating-toc');
    if (existingTOC) {
      existingTOC.parentNode.replaceChild(toc, existingTOC);
    } else {
      document.body.appendChild(toc);
    }
    return toc;
  }

  // 創建操作按鈕組
  function createActionButtons() {
    const buttons = document.createElement('div');
    buttons.className = 'action-buttons';
    
    // 根據頁面類型設置第一個按鈕的內容
    const firstBtnIcon = currentChapter.isHomepage ? '🔖' : '📖';
    const firstBtnTitle = currentChapter.isHomepage ? 
      getI18nText('navigation.bookmarks', isTraditionalChinesePage(), '書籤') : 
      getI18nText('ui.tableOfContents', isTraditionalChinesePage(), '目錄');
    
    // 為章節頁面添加回首頁按鈕
    const homeButton = currentChapter.isHomepage ? '' : 
      '<button class="action-btn" data-action="home" title="' + getI18nText('ui.home', isTraditionalChinesePage(), '回首頁') + '">🏠</button>';
    
    buttons.innerHTML = 
      '<div class="action-menu">' +
        '<button class="action-btn menu-btn" data-action="toggle-menu" title="' + getI18nText('ui.functionMenu', isTraditionalChinesePage(), '功能選單') + '">☰</button>' +
        '<div class="action-menu-items">' +
          '<button class="action-btn" data-action="toc" title="' + firstBtnTitle + '">' + firstBtnIcon + '</button>' +
          homeButton +
          '<button class="action-btn" data-action="top" title="' + getI18nText('ui.backToTop', isTraditionalChinesePage(), '回到頂部') + '">↑</button>' +
          '<button class="action-btn" data-action="settings" title="' + getI18nText('ui.settings', isTraditionalChinesePage(), '設置') + '">⚙️</button>' +
        '</div>' +
      '</div>';
    document.body.appendChild(buttons);
    return buttons;
  }

  // 為問答添加互動按鈕
  // 長文啟動效能：overlay（.qa-actions）改為 IntersectionObserver 惰性建立
  // ——區塊接近視窗時才建立（rootMargin 提前 600px，一次一批），啟動不再
  // 一次生成全頁上萬個 DOM 節點（《楞伽经》4265 段 ≈ 1.7 萬節點、
  // 問答錄2 第04章 ≈ 4.8 萬），DOMContentLoaded 主線程時間回復 O(視窗)。
  // 按鈕本來就只在 hover / focus-within 顯示（01a-layout.css、books.css），
  // 鍵盤 Tab 順序對「看得到」的區塊不變；點擊事件由 04-events 以事件代理
  // （closest）處理，與 overlay 建立時機無關。position: relative 的定位
  // 基準改由 01a-layout.css 供給，不再逐塊寫行內 style。
  function addQAActionsToElement(element) {
    // 冪等護欄：同一元素不重複建（IO unobserve 之外的第二道保險）
    if (element.dataset.qaActions === '1') return;
    element.dataset.qaActions = '1';

    // 確保元素有唯一ID（用於分享功能）
    let prefix;
    if (element.classList.contains('question')) {
      prefix = 'question';
    } else if (element.classList.contains('answer')) {
      prefix = 'answer';
    } else {
      prefix = 'paragraph';
    }
    ensureElementId(element, prefix);

    const actions = document.createElement('div');
    actions.className = 'qa-actions';

    const isQuestion = element.classList.contains('question');
    const isAnswer = element.classList.contains('answer');
    const isParagraph = element.classList.contains('para-block');

    // 首頁不顯示書籤按鈕
    // 按鈕順序：分享 → 加入書籤 → 複製（複製在最右邊）
    let actionsHtml = '';

    if (isQuestion) {
      actionsHtml += `<button class="qa-btn" data-action="share" title="${getText('分享问题', '分享問題')}">📤</button>`;
      if (!currentChapter.isHomepage) {
        actionsHtml += `<button class="qa-btn" data-action="bookmark-qa" title="${getText('加入书签', '加入書籤')}">🔖</button>`;
      }
      actionsHtml += `<button class="qa-btn" data-action="copy-qa" title="${getText('复制问答', '複製問答')}">📋</button>`;
    } else if (isAnswer) {
      actionsHtml += `<button class="qa-btn" data-action="share" title="${getText('分享回答', '分享回答')}">📤</button>`;
      if (!currentChapter.isHomepage) {
        actionsHtml += `<button class="qa-btn" data-action="bookmark-qa" title="${getText('加入书签', '加入書籤')}">🔖</button>`;
      }
      actionsHtml += `<button class="qa-btn" data-action="copy-qa" title="${getText('复制问答', '複製問答')}">📋</button>`;
    } else if (isParagraph) {
      // 內文段落（ebook）：分享段落 / 加入書籤 / 複製段落（複製在最右邊）
      actionsHtml += `<button class="qa-btn" data-action="share" title="${getText('分享段落', '分享段落')}">📤</button>`;
      if (!currentChapter.isHomepage) {
        actionsHtml += `<button class="qa-btn" data-action="bookmark-para" title="${getText('加入书签', '加入書籤')}">🔖</button>`;
      }
      actionsHtml += `<button class="qa-btn" data-action="copy-para" title="${getText('复制段落', '複製段落')}">📋</button>`;
    }

    actions.innerHTML = actionsHtml;
    element.appendChild(actions);
  }

  function addQAActions() {
    const qaElements = document.querySelectorAll('.question, .answer, .para-block');
    if (!qaElements.length) return;

    if (!('IntersectionObserver' in window)) {
      // 無 IO 支援時退回舊行為（全量建立），確保功能不缺
      qaElements.forEach((element) => addQAActionsToElement(element));
      return;
    }

    const overlayObserver = new IntersectionObserver((entries) => {
      entries.forEach((entry) => {
        if (!entry.isIntersecting) return;
        overlayObserver.unobserve(entry.target);
        addQAActionsToElement(entry.target);
      });
    }, { rootMargin: '600px 0px' });
    qaElements.forEach((element) => overlayObserver.observe(element));
  }

// ============================================================
// 03a-bookmark-data.js — 书签存储、CRUD、章节检测、视觉标识
// ============================================================

// 当前文件章节信息（在 DOMContentLoaded 后设置）
let currentChapter;

// 获取当前语言版本的 localStorage 键
function getBookmarkStorageKey() {
  return isTraditionalChinesePage() ? 'ebook-bookmarks-traditional' : 'ebook-bookmarks-simplified';
}

// 迁移旧版统一书签到按语言分离的结构（只执行一次）
function migrateOldBookmarks() {
  if (localStorage.getItem('bookmarks-migrated')) return;

  const oldData = localStorage.getItem('ebook-bookmarks');
  if (!oldData) { localStorage.setItem('bookmarks-migrated', 'true'); return; }

  try {
    const all = JSON.parse(oldData);
    const simplified = all.filter(b => !(b.chapterFilename && b.chapterFilename.includes('_trad.html')));
    const traditional = all.filter(b => b.chapterFilename && b.chapterFilename.includes('_trad.html'));
    if (simplified.length) localStorage.setItem('ebook-bookmarks-simplified', JSON.stringify(simplified));
    if (traditional.length) localStorage.setItem('ebook-bookmarks-traditional', JSON.stringify(traditional));
    localStorage.removeItem('ebook-bookmarks');
    localStorage.setItem('bookmarks-migrated', 'true');
    if (debugOn()) console.log(`书签迁移完成: 简体 ${simplified.length} 个, 繁体 ${traditional.length} 个`);
  } catch (e) {
    console.error('书签迁移失败:', e);
    localStorage.setItem('bookmarks-migrated', 'true');
  }
}

// 读取书签列表（可选按章节 ID 过滤）
function getBookmarks(chapterId = null) {
  migrateOldBookmarks();
  const raw = localStorage.getItem(getBookmarkStorageKey());
  const all = raw ? JSON.parse(raw) : [];
  return chapterId ? all.filter(b => b.chapter && b.chapter.id === chapterId) : all;
}

function getCurrentChapterBookmarks() {
  return getBookmarks(currentChapter.id);
}

// 持久化书签列表并更新计数显示
function saveBookmarks(bookmarks) {
  localStorage.setItem(getBookmarkStorageKey(), JSON.stringify(bookmarks));
  updateBookmarkCount();
}

// 根据当前页面 URL 和 h1 构建章节信息对象
function getCurrentChapter() {
  const filename = (window.location.pathname.split('/').pop()) || 'index.html';
  if (filename === 'index.html' || filename === 'index_trad.html') {
    return {
      title: getI18nText('navigation.homepage', isTraditionalChinesePage(), '首頁'),
      id: 'homepage',
      isHomepage: true,
    };
  }
  const h1 = document.querySelector('h1');
  const title = (h1 ? h1.textContent.trim() : document.title) || '未知章節';
  return { title, id: filename.replace('.html', ''), filename, isHomepage: false };
}

// 为元素查找所属章节（直接使用 currentChapter）
function findChapterForElement(_element) {
  return { title: currentChapter.title, id: currentChapter.id, filename: currentChapter.filename };
}

// ------------------------------------------------------------------ //
// 视觉标识                                                            //
// ------------------------------------------------------------------ //

function addBookmarkVisualIndicator(element) {
  if (element.classList.contains('bookmarked')) return;
  element.classList.add('bookmarked');
  if (!element.querySelector('.bookmark-indicator')) {
    const span = document.createElement('span');
    span.className = 'bookmark-indicator';
    span.textContent = '🔖';
    span.title = getI18nText('bookmark.removeBookmark', isTraditionalChinesePage(), '點擊移除書籤');
    element.appendChild(span);
  }
}

function removeBookmarkVisualIndicator(element) {
  element.classList.remove('bookmarked');
  const indicator = element.querySelector('.bookmark-indicator');
  if (indicator) element.removeChild(indicator);
}

function restoreBookmarkVisualStates() {
  getBookmarks().forEach(bookmark => {
    const el = document.getElementById(bookmark.elementId);
    if (!el) return;
    addBookmarkVisualIndicator(el);
    if (bookmark.type === 'qa-pair') {
      if (el.classList.contains('question')) {
        const ans = findAnswerForQuestion(el);
        if (ans) addBookmarkVisualIndicator(ans);
      } else if (el.classList.contains('answer')) {
        const q = findQuestionForAnswer(el);
        if (q) addBookmarkVisualIndicator(q);
      }
    }
  });
}

// ------------------------------------------------------------------ //
// CRUD 操作                                                           //
// ------------------------------------------------------------------ //

function toggleBookmark(element) {
  if (currentChapter.isHomepage) { showToast('首頁不支持書籤功能'); return; }

  const bookmarks = getBookmarks();
  const isQuestion = element.classList.contains('question');
  const isAnswer = element.classList.contains('answer');
  if (!isQuestion && !isAnswer) return;

  element.id = element.id || ('bookmark-' + Date.now());
  const id = element.id;
  const existing = bookmarks.find(b => b.elementId === id);

  if (existing) {
    removeBookmarkVisualIndicator(element);
    saveBookmarks(bookmarks.filter(b => b.elementId !== id));
    renderBookmarks();
    showToast('已從書籤移除');
    return;
  }

  let questioner = '', time = '', preview = '';
  if (isQuestion) {
    questioner = element.querySelector('.questioner')?.textContent || '匿名';
    time = element.querySelector('.question-time')?.textContent || '';
    preview = (element.querySelector('.question-text')?.textContent || '').substring(0, 100) + '...';
  } else {
    questioner = element.querySelector('.answerer')?.textContent || 'Taiguanglin';
    preview = (element.querySelector('.answer-text')?.textContent || '').substring(0, 100) + '...';
  }

  bookmarks.push({
    id: 'bookmark-' + Date.now(),
    elementId: id,
    type: isQuestion ? 'question' : 'answer',
    questioner, time, preview,
    chapter: findChapterForElement(element),
    chapterTitle: currentChapter.title,
    chapterFilename: currentChapter.filename,
    timestamp: new Date().toLocaleString(),
  });
  saveBookmarks(bookmarks);
  addBookmarkVisualIndicator(element);
  renderBookmarks();
  showBookmarkAddedFeedback();
}

function toggleQAPairBookmark(answerElement) {
  if (currentChapter.isHomepage) { showToast('首頁不支持書籤功能'); return; }

  const bookmarks = getBookmarks();
  const questionElement = findQuestionForAnswer(answerElement);

  const targetEl = questionElement || answerElement;
  targetEl.id = targetEl.id || ('qa-question-' + Date.now());
  if (!answerElement.id) answerElement.id = 'qa-answer-' + Date.now();
  const targetId = targetEl.id;

  const existing = bookmarks.find(b => b.elementId === targetId);
  if (existing) {
    removeBookmarkVisualIndicator(answerElement);
    if (questionElement) removeBookmarkVisualIndicator(questionElement);
    saveBookmarks(bookmarks.filter(b => b.elementId !== targetId));
    renderBookmarks();
    showToast('已從書籤移除問答');
    return;
  }

  let questioner = '匿名', time = '', preview = '';
  if (questionElement) {
    questioner = questionElement.querySelector('.questioner')?.textContent || '匿名';
    time = questionElement.querySelector('.question-time')?.textContent || '';
    const qText = questionElement.querySelector('.question-text')?.textContent || '';
    const aText = answerElement.querySelector('.answer-text')?.textContent || '';
    preview = `問：${qText.substring(0, 50)}... 答：${aText.substring(0, 50)}...`;
  } else {
    questioner = answerElement.querySelector('.answerer')?.textContent || 'Taiguanglin';
    const aText = answerElement.querySelector('.answer-text')?.textContent || '';
    preview = `答：${aText.substring(0, 100)}...`;
  }

  bookmarks.push({
    id: 'qa-bookmark-' + Date.now(),
    elementId: targetId,
    type: 'qa-pair',
    questioner, time, preview,
    chapter: findChapterForElement(answerElement),
    chapterTitle: currentChapter.title,
    chapterFilename: currentChapter.filename,
    timestamp: new Date().toLocaleString(),
  });
  saveBookmarks(bookmarks);
  addBookmarkVisualIndicator(answerElement);
  if (questionElement) addBookmarkVisualIndicator(questionElement);
  renderBookmarks();
  showBookmarkAddedFeedback();
}

// 段落書籤（ebook 的 .para-block）：切換某段內文的書籤狀態
function toggleParagraphBookmark(element) {
  if (currentChapter.isHomepage) { showToast('首頁不支持書籤功能'); return; }

  const bookmarks = getBookmarks();
  element.id = element.id || ('bookmark-' + Date.now());
  const id = element.id;
  const existing = bookmarks.find(b => b.elementId === id);

  if (existing) {
    removeBookmarkVisualIndicator(element);
    saveBookmarks(bookmarks.filter(b => b.elementId !== id));
    renderBookmarks();
    showToast('已從書籤移除');
    return;
  }

  const heading = findHeadingForParagraph(element);
  const preview = (getParagraphText(element)).substring(0, 100) + '...';

  bookmarks.push({
    id: 'bookmark-' + Date.now(),
    elementId: id,
    type: 'paragraph',
    questioner: heading || currentChapter.title,
    time: '',
    preview: preview,
    chapter: findChapterForElement(element),
    chapterTitle: currentChapter.title,
    chapterFilename: currentChapter.filename,
    timestamp: new Date().toLocaleString(),
  });
  saveBookmarks(bookmarks);
  addBookmarkVisualIndicator(element);
  renderBookmarks();
  showBookmarkAddedFeedback();
}

function removeBookmark(bookmarkId) {
  const bookmarks = getBookmarks();
  const bookmark = bookmarks.find(b => b.id === bookmarkId);
  if (bookmark) {
    const el = document.getElementById(bookmark.elementId);
    if (el) {
      removeBookmarkVisualIndicator(el);
      if (bookmark.type === 'qa-pair') {
        const other = el.classList.contains('question')
          ? findAnswerForQuestion(el)
          : findQuestionForAnswer(el);
        if (other) removeBookmarkVisualIndicator(other);
      }
    }
  }
  saveBookmarks(bookmarks.filter(b => b.id !== bookmarkId));
  renderBookmarks();
  showToast('已從書籤移除');
}

function removeBookmarkById(bookmarkId) {
  saveBookmarks(getBookmarks().filter(b => b.id !== bookmarkId));
  showToast(getI18nText('bookmark.bookmarkDeleted', isTraditionalChinesePage(), '書籤已刪除'));
}

function clearCurrentChapterBookmarks() {
  if (currentChapter.isHomepage) { showToast('首頁不支持書籤功能'); return; }
  const current = getCurrentChapterBookmarks();
  if (!current.length) { showToast('本文件暫無書籤'); return; }
  if (!confirm(`確定要清空本文件的所有 ${current.length} 個書籤嗎？此操作無法撤銷。`)) return;

  current.forEach(b => {
    const el = document.getElementById(b.elementId);
    if (el) {
      removeBookmarkVisualIndicator(el);
      if (b.type === 'qa-pair' && el.classList.contains('answer')) {
        const q = findQuestionForAnswer(el);
        if (q) removeBookmarkVisualIndicator(q);
      }
    }
  });

  const all = getBookmarks();
  saveBookmarks(all.filter(b => !b.chapter || b.chapter.id !== currentChapter.id));
  renderBookmarks();
  showToast(`已清空本文件的 ${current.length} 個書籤`);
}

// 跳转到指定书签（同标签页——与搜索结果/TOC 一致，避免堆积标签页）
function jumpToBookmark(bookmarkId) {
  const bm = getBookmarks().find(b => b.id === bookmarkId);
  if (bm && bm.chapterFilename) {
    window.location.href = `${bm.chapterFilename}#${bm.elementId}`;
  }
}
// ============================================================
// 03b-bookmark-render.js — 书签渲染、首页书签、Toast 反馈
// ============================================================

// ------------------------------------------------------------------ //
// 书签添加反馈                                                        //
// ------------------------------------------------------------------ //

function showBookmarkAddedFeedback() {
  if (currentChapter.isHomepage) {
    showToast(getI18nText('bookmark.viewInSidebar', isTraditionalChinesePage(), '已添加到書籤，可在側邊欄查看'));
    _highlightBookmarkTab();
  } else {
    showEnhancedBookmarkToast();
  }
}

function _highlightBookmarkTab() {
  const floatingTOC = document.getElementById('floating-toc');
  const bookmarkTab = document.querySelector('.floating-toc-tab[data-tab="bookmarks"]');
  if (!floatingTOC || !bookmarkTab) return;

  const wasHidden = !floatingTOC.classList.contains('visible');
  if (wasHidden) floatingTOC.classList.add('visible');

  Object.assign(bookmarkTab.style, {
    background: '#ff69b4', color: 'white',
    transform: 'scale(1.1)', transition: 'all 0.3s ease',
    boxShadow: '0 2px 8px rgba(255, 105, 180, 0.5)',
  });
  setTimeout(() => {
    Object.assign(bookmarkTab.style, { background: '', color: '', transform: '', boxShadow: '' });
    if (wasHidden) setTimeout(() => floatingTOC.classList.remove('visible'), 1500);
  }, 1200);
}

// 章节页专用的增强 Toast
function showEnhancedBookmarkToast() {
  const toast = document.createElement('div');
  toast.className = 'bookmark-success-toast';
  toast.innerHTML = `
    <div class="toast-icon">🔖</div>
    <div class="toast-content">
      <div class="toast-title">書籤已添加！</div>
      <div class="toast-subtitle">點擊右下角 📖 查看所有書籤</div>
    </div>
  `;
  Object.assign(toast.style, {
    position: 'fixed', top: '20px', right: '20px',
    background: 'linear-gradient(135deg, #ff69b4, #e75480)',
    color: 'white', padding: '16px 20px', borderRadius: '12px',
    boxShadow: '0 8px 25px rgba(231, 84, 128, 0.3)',
    zIndex: '10000', transform: 'translateX(400px)',
    transition: 'all 0.4s cubic-bezier(0.68, -0.55, 0.265, 1.55)',
    display: 'flex', alignItems: 'center', gap: '12px',
    maxWidth: '300px', fontFamily: '-apple-system, BlinkMacSystemFont, sans-serif',
  });

  const style = document.createElement('style');
  style.textContent = `@keyframes bounce { 0% { transform:translateY(0); } 100% { transform:translateY(-6px); } }`;
  document.head.appendChild(style);
  document.body.appendChild(toast);

  setTimeout(() => { toast.style.transform = 'translateX(0)'; }, 100);
  setTimeout(() => {
    toast.style.transform = 'translateX(400px)';
    toast.style.opacity = '0';
    setTimeout(() => {
      if (toast.parentNode) document.body.removeChild(toast);
      if (style.parentNode) document.head.removeChild(style);
    }, 400);
  }, 3500);
}

// ------------------------------------------------------------------ //
// 首页书签渲染                                                        //
// ------------------------------------------------------------------ //

function initializeHomepageTOC() {
  const tocList = document.getElementById('toc-list');
  const mainTOC = document.querySelector('.toc ul');
  if (tocList && mainTOC) {
    tocList.innerHTML = mainTOC.innerHTML;
    tocList.addEventListener('click', (e) => {
      if (e.target.tagName !== 'A') return;
      e.preventDefault();
      const href = e.target.getAttribute('href');
      if (href && href.startsWith('#')) {
        const el = document.querySelector(href);
        if (el) {
          el.scrollIntoView({ behavior: 'smooth', block: 'start' });
          // 與 05 的 # 錨點同套收斂：遠跳到未渲染內容後高度會變，需重測試斂
          settleInPageAnchor(el);
        }
      } else if (href) {
        window.location.href = href;
      }
    });
  }
  refreshHomepageBookmarks();
  updateBookmarkCount();
}

function refreshHomepageBookmarks() {
  if (!currentChapter.isHomepage) return;
  const bookmarksList = document.getElementById('bookmarks-list');
  if (!bookmarksList) return;

  setTimeout(() => {
    const all = getBookmarks();
    if (!all.length) {
      bookmarksList.innerHTML = '<li class="bookmarks-empty">' +
        getI18nText('bookmark.empty', isTraditionalChinesePage(), '尚無書籤') + '</li>';
      return;
    }
    if (all.length > 50) showBookmarkProcessingIndicator(all.length);
    processHomepageBookmarks(all);
  }, 10);
}

function showBookmarkProcessingIndicator(totalCount) {
  const el = document.getElementById('bookmarks-list');
  if (!el) return;
  el.innerHTML = `
    <div class="bookmark-loading-container">
      <div class="bookmark-loading-spinner">
        <div class="loading-text">處理 ${totalCount} 個書籤...</div>
      </div>
    </div>
  `;
}

function processHomepageBookmarks(allBookmarks) {
  const el = document.getElementById('bookmarks-list');
  if (!el) return;
  requestAnimationFrame(() => {
    const byChapter = {};
    allBookmarks.forEach(b => {
      const key = b.chapterTitle || '未知章節';
      (byChapter[key] = byChapter[key] || []).push(b);
    });
    const sorted = Object.keys(byChapter).sort((a, b) => {
      const num = t => { const m = t.match(/^(\d{1,2})/); return m ? parseInt(m[1], 10) : 999; };
      return num(a) - num(b);
    });
    renderBookmarkChaptersBatch(sorted, byChapter, 0);
  });
}

function renderBookmarkChaptersBatch(titles, byChapter, startIndex) {
  const el = document.getElementById('bookmarks-list');
  if (!el) return;

  const BATCH = 3;
  const end = Math.min(startIndex + BATCH, titles.length);
  if (startIndex === 0) el.innerHTML = '';

  for (let i = startIndex; i < end; i++) {
    const title = titles[i];
    const bookmarks = byChapter[title];
    const group = document.createElement('li');
    group.className = 'bookmark-chapter-group';

    let html = `<div class="bookmark-chapter-title">${title}</div><ul class="bookmark-chapter-list">`;
    bookmarks.forEach(b => {
      const isQA = b.type === 'qa-pair';
      const icon = isQA ? '💬' : '📝';
      const cls = isQA ? ' qa-pair-bookmark' : '';
      const link = (b.chapterFilename && b.elementId) ? `${b.chapterFilename}#${b.elementId}` : '#';
      html += `
        <li class="bookmark-item${cls}" data-bookmark-id="${b.id}">
          <div class="bookmark-meta">
            <span class="bookmark-type">${icon}</span>
            <span class="bookmark-questioner">${b.questioner || '匿名'}</span>
            <span class="bookmark-time">${b.time || ''}</span>
          </div>
          <div class="bookmark-preview">
            <a href="${link}" target="_blank" title="點擊跳轉到原問答">${b.preview || ''}</a>
          </div>
          <button class="bookmark-delete" data-bookmark-id="${b.id}" title="刪除書籤">✕</button>
        </li>
      `;
    });
    html += '</ul>';
    group.innerHTML = html;
    el.appendChild(group);
  }

  if (end < titles.length) {
    requestAnimationFrame(() => renderBookmarkChaptersBatch(titles, byChapter, end));
  } else {
    addHomepageBookmarkEventListeners();
  }
}

function addHomepageBookmarkEventListeners() {
  const el = document.getElementById('bookmarks-list');
  if (!el) return;

  if (el.bookmarkClickHandler) el.removeEventListener('click', el.bookmarkClickHandler);

  const handler = (e) => {
    if (e.target.classList.contains('bookmark-delete')) {
      e.stopPropagation();
      removeBookmarkById(e.target.getAttribute('data-bookmark-id'));
      refreshHomepageBookmarks();
      updateBookmarkCount();
    } else if (!e.target.closest('a')) {
      const item = e.target.closest('.bookmark-item');
      if (item) jumpToBookmark(item.getAttribute('data-bookmark-id'));
    }
  };

  el.addEventListener('click', handler);
  el.bookmarkClickHandler = handler;
}
  // 渲染首頁動態TOC內容
  function renderIndexTOC() {
    const tocList = document.getElementById('toc-list');
    const bookmarksList = document.getElementById('bookmarks-list');
    
    if (!tocList) return;
    
    // 獲取首頁的TOC鏈接
    const mainTOC = document.querySelector('.toc');
    if (!mainTOC) return;
    
    const tocLinks = mainTOC.querySelectorAll('a[href]');
    let tocHTML = '';
    
    tocLinks.forEach(link => {
      const href = link.getAttribute('href');
      const text = link.textContent.trim();
      
      // 只顯示主章節（不包含錨點的鏈接）
      if (href && !href.includes('#') && text) {
        tocHTML += `<div class="floating-toc-item" data-href="${href}">${text}</div>`;
      }
    });
    
    tocList.innerHTML = tocHTML;
    
    // 同時更新書籤列表為章節書籤功能說明
    if (bookmarksList) {
      bookmarksList.innerHTML = `
        <div class="bookmarks-empty">
          <p>📖 書籤功能說明</p>
          <p>• 進入任意章節</p>
          <p>• 找到感興趣的問答</p>
          <p>• 點擊右上角書籤圖標</p>
          <p>• 返回此處查看收藏</p>
        </div>
      `;
    }
  }
  
  // 顯示書籤載入指示器
  function showBookmarkLoadingIndicator() {
    const bookmarksList = document.getElementById('bookmarks-list');
    if (!bookmarksList) return;
    
    // 創建載入動畫HTML
    const loadingHTML = `
      <div class="bookmark-loading-container">
        <div class="bookmark-loading-spinner">
          <div class="loading-dots">
            <span class="dot"></span>
            <span class="dot"></span>
            <span class="dot"></span>
          </div>
          <div class="loading-text">載入書籤中...</div>
        </div>
      </div>
    `;
    
    bookmarksList.innerHTML = loadingHTML;
    
    // 動態添加載入動畫CSS（如果尚未添加）
    if (!document.querySelector('#bookmark-loading-styles')) {
      const style = document.createElement('style');
      style.id = 'bookmark-loading-styles';
      style.textContent = `
        .bookmark-loading-container {
          display: flex;
          justify-content: center;
          align-items: center;
          padding: 40px 20px;
          min-height: 120px;
        }
        
        .bookmark-loading-spinner {
          text-align: center;
          color: #666;
        }
        
        .loading-dots {
          display: flex;
          gap: 4px;
          justify-content: center;
          margin-bottom: 12px;
        }
        
        .loading-dots .dot {
          width: 8px;
          height: 8px;
          border-radius: 50%;
          background-color: #ff69b4;
          animation: bookmarkDotPulse 1.4s infinite ease-in-out both;
        }
        
        .loading-dots .dot:nth-child(1) { animation-delay: -0.32s; }
        .loading-dots .dot:nth-child(2) { animation-delay: -0.16s; }
        .loading-dots .dot:nth-child(3) { animation-delay: 0s; }
        
        .loading-text {
          font-size: 14px;
          color: #999;
          font-weight: 500;
        }
        
        @keyframes bookmarkDotPulse {
          0%, 80%, 100% {
            transform: scale(0.6);
            opacity: 0.5;
          }
          40% {
            transform: scale(1);
            opacity: 1;
          }
        }
        
        /* 暗色模式支持 */
        .dark-mode .bookmark-loading-spinner {
          color: #ccc;
        }
        
        .dark-mode .loading-text {
          color: #aaa;
        }
      `;
      document.head.appendChild(style);
    }
  }

  function renderBookmarks() {
    const bookmarksList = document.getElementById('bookmarks-list');
    
    if (!bookmarksList) {
      return;
    }
    
    // 首頁使用專門的書籤顯示函數
    if (currentChapter.isHomepage) {
      refreshHomepageBookmarks();
      return;
    }
    
    // 對於章節頁面，也使用異步處理來改善UX
    setTimeout(() => {
      const chapterBookmarks = getCurrentChapterBookmarks();
      
      if (chapterBookmarks.length === 0) {
        bookmarksList.innerHTML = 
          '<div class="bookmarks-empty">' +
            '<div>本文件暫無書籤</div>' +
            '<div style="font-size: 12px; color: #999; margin-top: 8px;">當前文件：' + currentChapter.title + '</div>' +
          '</div>';
        return;
      }
      
      let bookmarksHTML = '';
      
      // 添加當前文件標題和清空按鈕
      bookmarksHTML += 
        '<div class="current-chapter-info">' +
          '<div class="chapter-header">' +
            '<div class="current-chapter-title">📄 ' + currentChapter.title + '</div>' +
            '<button class="bookmark-clear-icon" data-action="clear-bookmarks" title="清空本文件所有書籤">🗑️</button>' +
          '</div>' +
        '</div>';
      
      // 直接顯示當前文件的書籤，不需要分組
      chapterBookmarks.forEach(bookmark => {
        const isQAPair = bookmark.type === 'qa-pair';
        const typeIcon = isQAPair ? '💬' : '📝';
        const typeClass = isQAPair ? ' qa-pair-bookmark' : '';
        
        bookmarksHTML += 
          '<div class="bookmark-item' + typeClass + '" data-target="#' + bookmark.elementId + '">' +
            '<div class="bookmark-meta">' +
              '<span class="bookmark-type">' + typeIcon + '</span>' +
              '<span class="bookmark-questioner">' + bookmark.questioner + '</span>' +
              '<span class="bookmark-time">' + bookmark.time + '</span>' +
            '</div>' +
            '<div class="bookmark-preview">' + bookmark.preview + '</div>' +
            '<button class="bookmark-delete" data-bookmark-id="' + bookmark.id + '" title="刪除書籤">✕</button>' +
          '</div>';
      });
      
      bookmarksList.innerHTML = bookmarksHTML;
    }, 10); // 短暫延遲讓載入動畫顯示
  }
  
  function updateBookmarkCount() {
    const countEl = document.getElementById('bookmark-count');
    if (!countEl) {
      return;
    }
    
    let count;
    if (currentChapter.isHomepage) {
      // 首頁顯示所有書籤的總數
      const allBookmarks = getBookmarks();
      count = allBookmarks.length;
    } else {
      // 章節頁面顯示當前章節的書籤數
      count = getCurrentChapterBookmarks().length;
    }
    if (countEl) {
      countEl.textContent = '(' + count + ')';
    }
  }

  // 閱讀設置（字級／行距／內容寬度）已搬到 assets/js/reading-prepaint.js：
  // 那裡是唯一真相來源，並在 <head> 內同步執行、首繪前就套用，避免章節頁
  // 先以 16px／800px 畫出來、script.js 到位後再整頁重排（位移 17px）。
  // 本模組只保留「使用者改設定 → 重套」與跨模組共用的狀態變數。
  const R = window.W2EReading;
  const FONT_SIZE_STEP = R.FONT_SIZE_STEP;
  const FONT_STEP_KEY = R.FONT_STEP_KEY;
  const writeStorage = R.writeStorage;

  function getDefaultFontSize() { return R.getDefaultFontSize(); }
  function clampFontSize(size) { return R.clampFontSize(size); }

  // 這三個變數被 02-reader-ux.js（按鈕 active 狀態）與 04-events.js（重設）
  // 直接讀寫，因此維持同名 module-scope 變數，值以 W2EReading 為準。
  let { fontStep, fontSize, lineHeight, contentWidth } = R.getState();

  function applyReadingSettings() {
    R.apply({ fontStep, fontSize, lineHeight, contentWidth });
  }

  function updateFontSize(change) {
    ({ fontSize, fontStep } = R.setFontSize(fontSize + change));
    applyReadingSettings();
    updateFontSizeButtons();
  }

  function updateLineHeight(value) {
    ({ lineHeight } = R.setLineHeight(value));
    applyReadingSettings();
    updateLineHeightButtons();
  }

  function updateContentWidth(value) {
    ({ contentWidth } = R.setContentWidth(value));
    applyReadingSettings();
    updateContentWidthButtons();
  }

  // 閱讀進度功能
  function updateReadingProgress() {
    const scrollTop = window.pageYOffset;
    const docHeight = document.documentElement.scrollHeight - window.innerHeight;
    const progress = (scrollTop / docHeight) * 100;
    
    const progressBar = document.querySelector('.reading-progress-bar');
    if (progressBar) {
      progressBar.style.width = Math.max(0, Math.min(100, progress)) + '%';
    }
  }

  // 章節跟踪功能
  function updateCurrentSection() {
    // 首頁跳過章節跟踪
    if (currentChapter.isHomepage) {
      return;
    }
    
    const headings = document.querySelectorAll('h2[id], h3[id], h4[id]');
    const scrollTop = window.pageYOffset;
    const offset = 100; // 偏移量，調整觸發點
    
    let currentSection = null;
    
    // 找到最接近當前位置的章節
    headings.forEach((heading) => {
      const rect = heading.getBoundingClientRect();
      const elementTop = scrollTop + rect.top;
      
      if (elementTop <= scrollTop + offset) {
        currentSection = heading;
      }
    });
    
    // 更新TOC高亮狀態
    const tocItems = document.querySelectorAll('.floating-toc-item[data-target]');
    let activeItem = null;
    
    tocItems.forEach(item => {
      item.classList.remove('active');
      
      if (currentSection) {
        const targetId = '#' + currentSection.id;
        if (item.dataset.target === targetId) {
          item.classList.add('active');
          activeItem = item;
        }
      }
    });
    
    // 自動滾動sidebar到當前章節
    if (activeItem) {
      const tocContainer = activeItem.closest('.floating-toc');
      if (tocContainer && tocContainer.classList.contains('visible')) {
        // 檢查activeItem是否在可視區域內
        const containerRect = tocContainer.getBoundingClientRect();
        const itemRect = activeItem.getBoundingClientRect();
        
        // 如果item不在容器的可視區域內，則滾動到該位置
        if (itemRect.top < containerRect.top + 60 || itemRect.bottom > containerRect.bottom - 20) {
          // ⚠️ 只能捲動面板自己的內容，絕不可用 activeItem.scrollIntoView()：
          // scrollIntoView 會「連帶捲動所有可捲動祖先」，包括視窗。面板是
          // position: fixed——項目根本不會隨視窗捲動而移動，瀏覽器卻仍會
          // 為了把項目對齊視窗中央而捲動視窗，把文件拉離閱讀位置。這個
          // 「第二個捲動寫入者」與 05 的收斂迴圈互搶捲軸，就是目錄跳轉時
          // 「畫面在原位置與目標之間來回閃跳 3-4 秒」的元兇（平時開著側欄
          // 閱讀、章節切換時也會被小幅度拉扯）。改為直接捲動面板內容。
          const content = tocContainer.querySelector('.floating-toc-content');
          if (content) {
            const contentRect = content.getBoundingClientRect();
            const delta = (itemRect.top + itemRect.height / 2)
                        - (contentRect.top + contentRect.height / 2);
            content.scrollTo({
              top: Math.max(0, content.scrollTop + delta),
              behavior: 'smooth'
            });
            if (scrollDebugOn()) {
              console.log('[w2e] 側欄面板同步：僅捲動 .floating-toc-content，delta=', Math.round(delta));
            }
          }
        }
      }
    }
  }

  // 顯示通知
  function showToast(message) {
    const toast = document.createElement('div');
    toast.className = 'toast';
    toast.textContent = message;
    document.body.appendChild(toast);
    
    setTimeout(() => toast.classList.add('show'), 100);
    setTimeout(() => {
      toast.classList.remove('show');
      setTimeout(() => document.body.removeChild(toast), 300);
    }, 2000);
  }

  // 複製功能
  function copyText(text) {
    if (navigator.clipboard) {
      navigator.clipboard.writeText(text).then(() => {
        showToast('已複製到剪貼板');
      });
    } else {
      // 降級處理
      const textarea = document.createElement('textarea');
      textarea.value = text;
      document.body.appendChild(textarea);
      textarea.select();
      document.execCommand('copy');
      document.body.removeChild(textarea);
      showToast('已複製到剪貼板');
    }
  }
  
  // 目標是否需要為「經文置頂」留白（講經頁的 sticky 群內）
  function anchorNeedsHeadroom(el) {
    return !!(window.W2E && W2E.sutraPin && W2E.sutraPin.reserveFor &&
              W2E.sutraPin.reserveFor(el) > 0);
  }

  // 錨點目標應停在視窗的哪個位置（距離視窗頂端的偏移）
  // - 目標位於「經文置頂」的 sticky 群內（講經頁）：置頂中的經文佔住視窗最上方，
  //   偏移必須 ≥ 停留經文高度，否則目標（尤其長段落的段首）會被經文蓋住。
  //   09c 另外把同一個高度寫成群上的 scroll-margin-top，讓外部連結的原生
  //   片段錨點導覽也自動留白。
  // - 其他頁面沒有這層遮擋，維持原有的置中。
  function anchorTargetOffset(el) {
    if (anchorNeedsHeadroom(el)) {
      return W2E.sutraPin.reserveFor(el);
    }
    return Math.max(0, (window.innerHeight - el.getBoundingClientRect().height) / 2);
  }

  function anchorTargetScrollTop(el) {
    const absTop = el.getBoundingClientRect().top + window.pageYOffset;
    const max = Math.max(0, document.documentElement.scrollHeight - window.innerHeight);
    return Math.max(0, Math.min(absTop - anchorTargetOffset(el), max));
  }

  // 反覆把目標拉回正確位置，直到連續兩次量測都已在位（或逾時／使用者接手）。
  //
  // 為什麼需要：00-base.css 對 .question/.answer/.para-block 設了
  // `content-visibility: auto` + `contain-intrinsic-size: auto 240px`，
  // 視窗外的區塊先以估計高度佔位、捲動經過後才換成真實高度。於是捲動過程中
  // 文件總高持續變動，任何「捲一次算好的位置」必然落偏（實測偏移數百 px，
  // 有時目標直接被推到視窗外）。停止捲動後被跳過的區塊集合固定，目標的絕對
  // 位置才會穩定，因此用短週期重測試斂即可。
  //
  // 收斂的 scrollTo 是瞬時的，會中途砍掉 scrollIntoView 的平滑動畫——
  // 兩個捲動寫入者同時在場，畫面上就是抖動。故先輪詢等平滑捲動結束
  // （scrollY 連續兩次不動；上限 1.6s 保險），同一時間只留一個寫入者。
  // 單飛：收斂期間使用者再點另一個目錄項（want 不同）時，兩個迴圈互搶
  // 一樣是閃跳——故每回合持有 w2eSettleRunId 編號，較新的跳轉使舊迴圈
  // 立即讓位（含等動畫階段），永遠只有最新目標在收斂。
  //
  // 使用者一開始自己捲（wheel/touch/方向鍵）就立刻放手，不跟使用者搖滾輪。
  function settleAnchorTo(el) {
    const myRun = ++w2eSettleRunId;   // 單飛：較新的跳轉會使本迴圈失效
    let stable = 0;
    let tries = 0;
    let lastWritten = null;   // 上次自己寫入的位置：偵測是否有別人也在捲視窗
    let userScrolled = false;
    const debug = scrollDebugOn();
    const stop = () => { userScrolled = true; };
    window.addEventListener('wheel', stop, { passive: true, once: true });
    window.addEventListener('touchstart', stop, { passive: true, once: true });
    window.addEventListener('keydown', (e) => {
      if (/^(Arrow|Page|Home|End|Space)/.test(e.key)) stop();
    });

    const tick = () => {
      if (userScrolled || !document.body.contains(el)) return;
      if (myRun !== w2eSettleRunId) return;   // 已被較新的跳轉取代，讓位
      const want = anchorTargetScrollTop(el);
      const y = window.pageYOffset;
      if (debug && lastWritten !== null && Math.abs(y - lastWritten) > 4) {
        console.warn('[w2e-anchor-settle] 外部捲動介入（非本迴圈所寫）',
                     { 預期: Math.round(lastWritten), 實際: Math.round(y) });
      }
      if (Math.abs(want - y) > 2) {
        window.scrollTo(0, want);
        lastWritten = want;
        stable = 0;
      } else if (++stable >= 2) {
        return;
      }
      tries++;
      if (tries >= 40) return;   // 約 6 秒上限
      setTimeout(tick, 150);
    };

    const t0 = Date.now();
    let lastY = window.pageYOffset;
    const waitAnimation = () => {
      if (userScrolled || !document.body.contains(el)) return;
      if (myRun !== w2eSettleRunId) return;   // 等動畫期間也被新跳轉取代
      const y = window.pageYOffset;
      const still = (y === lastY);
      lastY = y;
      if (still || Date.now() - t0 > 1600) {
        if (debug) console.log('[w2e-anchor-settle] 平滑捲動結束，開始收斂', { y: Math.round(y) });
        tick();
        return;
      }
      setTimeout(waitAnimation, 120);
    };
    setTimeout(waitAnimation, 150);
  }

  // 處理頁面加載時的錨點跳轉
  function handleInitialAnchor() {
    const hash = window.location.hash;
    if (hash && hash.length > 1) {
      const targetId = hash.substring(1); // 移除#號
      const targetElement = document.getElementById(targetId);
      
      if (targetElement) {
        // 延遲滾動，確保頁面布局完成
        setTimeout(() => {
          // 目標在「經文置頂」的 sticky 群內（講經頁）時用 block:'start'，
          // 讓 09c 寫在群上的 scroll-margin-top 生效；其餘維持置中。
          targetElement.scrollIntoView({
            behavior: 'smooth',
            block: anchorNeedsHeadroom(targetElement) ? 'start' : 'center'
          });
          settleAnchorTo(targetElement);
          
          // 添加臨時高亮效果；使用 class，避免經文的漸層背景蓋住 background-color。
          targetElement.classList.remove('anchor-target-highlight');
          void targetElement.offsetWidth;
          targetElement.classList.add('anchor-target-highlight');
          setTimeout(() => {
            targetElement.classList.remove('anchor-target-highlight');
          }, 3000);
        }, 300);
      }
    }
  }

  // ============ 事件監聽 ============
  
  // 首先初始化當前章節信息
  currentChapter = getCurrentChapter();
  
  // 初始化所有組件
  const toolbar = createReadingToolbar();
  const progressBar = createReadingProgress();
  const floatingTOC = createFloatingTOC();
  
  // 只在章節頁面創建action-buttons，首頁已有靜態HTML
  if (!currentChapter.isHomepage) {
    const actionButtons = createActionButtons();
  }
  
  addQAActions();
  applyReadingSettings();
  
  // 首頁專用：初始化浮動TOC
  if (currentChapter.isHomepage) {
    initializeHomepageTOC();
  }
  
  updateBookmarkCount();
  updateThemeButtons();
  updateReadingSettingsButtons();
  restoreBookmarkVisualStates();
  
  // 延遲執行章節跟踪，確保頁面完全渲染
  setTimeout(updateCurrentSection, 100);
  
  // 處理頁面加載時的錨點跳轉
  setTimeout(handleInitialAnchor, 200);
  
  // 如果是首頁，渲染動態TOC內容
  if (isIndexPage()) {
    renderIndexTOC();
  }

  document.addEventListener('keydown', (e) => {
    // Esc 關閉所有浮動面板（操作選單／浮動目錄／閱讀工具欄）
    if (e.key === 'Escape') {
      closeSidebars();
    }
  });

  document.addEventListener('click', (e) => {
    const action = e.target.dataset.action;
    
    // 點擊外部區域關閉所有打開的sidebars
    if (!action && !isClickInsideSidebar(e.target)) {
      closeSidebars();
    }
    
    if (!action) return;

    switch (action) {
      // 字體設置
      case 'font-decrease':
        updateFontSize(-FONT_SIZE_STEP);
        addFontAdjustFeedback(e.target);
        break;
      case 'font-normal':
        // 存的是「相對預設的級數」，所以這裡可以直接寫 0：代表「回到預設」，
        // 在目錄頁寫入也不會把內文鎖死（舊版存絕對 px 時才需要頁型守衛）。
        fontStep = 0;
        writeStorage(FONT_STEP_KEY, 0);
        fontSize = getDefaultFontSize();
        applyReadingSettings();
        updateFontSizeButtons();
        break;
      case 'font-increase':
        updateFontSize(FONT_SIZE_STEP);
        addFontAdjustFeedback(e.target);
        break;

      // 行距設置
      case 'line-tight':
        updateLineHeight(1.2);
        break;
      case 'line-normal':
        updateLineHeight(1.6);
        break;
      case 'line-loose':
        updateLineHeight(2.0);
        break;

      // 寬度設置
      case 'width-narrow':
        updateContentWidth(600);
        break;
      case 'width-normal':
        updateContentWidth(800);
        break;
      case 'width-wide':
        updateContentWidth(1000);
        break;

      // 主題切換
      case 'theme-light':
        document.body.classList.remove('dark-mode');
        localStorage.setItem('darkMode', false);
        updateThemeButtons();
        break;
      case 'theme-dark':
        document.body.classList.add('dark-mode');
        localStorage.setItem('darkMode', true);
        // 點夜間：回到預設粉色深色面板
        if (window.W2E && W2E.darkPalette) W2E.darkPalette('pink');
        updateThemeButtons();
        break;
      case 'theme-dark-neutral':
        // 三鈕互斥：墨夜自身即一個主題（不與「夜間」同時選中）
        document.body.classList.add('dark-mode');
        localStorage.setItem('darkMode', true);
        if (window.W2E && W2E.darkPalette) W2E.darkPalette('neutral');
        updateThemeButtons();
        break;

      // 操作按鈕
      case 'toggle-menu':
        // 兼容首頁和章節頁面的不同結構
        const actionButtons = e.target.closest('.action-buttons');
        let actionMenu = actionButtons.querySelector('.action-menu');
        
        // 如果沒找到.action-menu，可能是首頁結構，直接查找同級的.action-menu
        if (!actionMenu) {
          actionMenu = e.target.nextElementSibling;
          if (actionMenu && !actionMenu.classList.contains('action-menu')) {
            actionMenu = null;
          }
        }
        
        if (actionMenu) {
          actionMenu.classList.toggle('expanded');
        }
        e.target.classList.toggle('expanded');
        break;
      case 'toc':
        floatingTOC.classList.toggle('visible');
        // 關閉菜單
        document.querySelector('.action-menu').classList.remove('expanded');
        document.querySelector('.action-btn.menu-btn').classList.remove('expanded');
        // 如果TOC剛打開，立即定位當前章節
        if (floatingTOC.classList.contains('visible')) {
          setTimeout(updateCurrentSection, 100); // 等待CSS transition完成
        }
        break;
      case 'close-toc':
        floatingTOC.classList.remove('visible');
        break;
      case 'top':
        window.scrollTo({ top: 0, behavior: 'smooth' });
        // 關閉菜單
        document.querySelector('.action-menu').classList.remove('expanded');
        document.querySelector('.action-btn.menu-btn').classList.remove('expanded');
        break;
      case 'home':
        // 回到首頁 - 根據當前頁面語言版本決定目標首頁
        const homePageUrl = isTraditionalChinesePage() ? 'index_trad.html' : 'index.html';
        window.location.href = homePageUrl;
        break;

      case 'settings':
        toolbar.classList.toggle('hidden');
        // 關閉菜單
        document.querySelector('.action-menu').classList.remove('expanded');
        document.querySelector('.action-btn.menu-btn').classList.remove('expanded');
        break;
      case 'close-toolbar':
        toolbar.classList.add('hidden');
        break;

      // 問答操作
      case 'bookmark':
        const bookmarkElement = e.target.closest('.question, .answer');
        if (bookmarkElement) {
          toggleBookmark(bookmarkElement);
        }
        break;
      case 'copy-qa':
        const copyQAElement = e.target.closest('.question, .answer');
        if (copyQAElement) {
          const qaPairText = getQAPairText(copyQAElement);
          copyText(qaPairText);
        }
        break;
      case 'bookmark-qa':
        const qaBookmarkElement = e.target.closest('.question, .answer');
        if (qaBookmarkElement) {
          if (qaBookmarkElement.classList.contains('answer')) {
            toggleQAPairBookmark(qaBookmarkElement);
          } else if (qaBookmarkElement.classList.contains('question')) {
            // 如果是問題，找到對應的回答
            const answerElement = findAnswerForQuestion(qaBookmarkElement);
            if (answerElement) {
              toggleQAPairBookmark(answerElement);
            } else {
              // 如果沒有對應回答，提示用戶
              showToast('找不到對應的回答');
            }
          }
        }
        break;
      case 'copy-para':
        const copyParaElement = e.target.closest('.para-block');
        if (copyParaElement) {
          copyText(getParagraphText(copyParaElement));
        }
        break;
      case 'bookmark-para':
        const paraBookmarkElement = e.target.closest('.para-block');
        if (paraBookmarkElement) {
          toggleParagraphBookmark(paraBookmarkElement);
        }
        break;
      case 'share':
        const shareElement = e.target.closest('.question, .answer, .para-block');
        if (shareElement) {
          // 直接分享點擊的區塊（問題、回答或段落）
          const shareUrl = generateShareUrl(shareElement);
          const isQuestion = shareElement.classList.contains('question');
          const isParagraph = shareElement.classList.contains('para-block');
          const toastMessage = isParagraph
            ? getText('段落链接已复制', '段落連結已複製')
            : (isQuestion ? getText('问题链接已复制', '問題連結已複製') : getText('回答链接已复制', '回答連結已複製'));
          
          if (navigator.share) {
            navigator.share({
              url: shareUrl
            });
          } else {
            copyText(shareUrl);
            showToast(toastMessage);
          }
        } else {
          // 降級處理：分享頁面連結
          if (navigator.share) {
            navigator.share({
              url: window.location.href
            });
          } else {
            copyText(window.location.href);
            showToast(getText('页面链接已复制', '頁面連結已複製'));
          }
        }
        break;
      case 'clear-bookmarks':
        clearCurrentChapterBookmarks();
        break;
    }
  });

  // 浮動目錄點擊
  document.addEventListener('click', (e) => {
    // 目錄項點擊
    if (e.target.classList.contains('floating-toc-item')) {
      // 首頁的TOC項目：跳轉到其他頁面
      if (e.target.dataset.href) {
        const href = e.target.dataset.href;
        window.location.href = href;
        return;
      }
      
      // 其他頁面：頁面內跳轉
      const target = e.target.dataset.target;
      const element = document.querySelector(target);
      if (element) {
        element.scrollIntoView({ behavior: 'smooth', block: 'start' });
        // 跳到「從未渲染」的遠處章節時，content-visibility 的估算高度會在
        // 捲動途中換成真實高度，一次性捲動必然落偏（與 05 的 # 錨點同病），
        // 故同用 settleInPageAnchor 短週期重測試斂，一次點擊即定位正確。
        settleInPageAnchor(element);
        // 移除自動關閉sidebar，讓用戶可以連續導航
        // floatingTOC.classList.remove('visible');
      }
    }
    
    // 標籤頁切換
    if (e.target.classList.contains('floating-toc-tab')) {
      const tab = e.target.dataset.tab;
      
      // 更新標籤頁狀態
      document.querySelectorAll('.floating-toc-tab').forEach(t => t.classList.remove('active'));
      e.target.classList.add('active');
      
      // 切換內容
      const tocList = document.getElementById('toc-list');
      const bookmarksList = document.getElementById('bookmarks-list');
      const tocTitle = document.getElementById('toc-title');
      
      if (tab === 'toc') {
        // 目录模式：显示目录，隐藏书签
        if (tocList) tocList.style.display = 'block';
        if (bookmarksList) bookmarksList.style.display = 'none';
        if (tocTitle) {
          tocTitle.textContent = '📖 章節目錄';
          tocTitle.style.display = 'block';
        }
        
        // 切換到目錄標籤頁時，自動定位到當前章節
        // 添加小延遲確保DOM更新完成
        setTimeout(() => {
          updateCurrentSection();
        }, 50);
      } else if (tab === 'bookmarks') {
        // 书签模式：隐藏目录，只显示书签内容
        if (tocList) tocList.style.display = 'none';
        if (bookmarksList) bookmarksList.style.display = 'block';
        if (tocTitle) {
          tocTitle.textContent = '🔖 我的書籤';
          tocTitle.style.display = 'block';
        }
        
        // 立即顯示載入指示器，改善UX
        showBookmarkLoadingIndicator();
        
        // 使用requestAnimationFrame延遲渲染，讓載入動畫先顯示
        requestAnimationFrame(() => {
          renderBookmarks();
        });
      }
    }
    
    // 書籤項點擊
    const bookmarkItem = e.target.closest('.bookmark-item');
    if (bookmarkItem && !e.target.classList.contains('bookmark-delete')) {
      const target = bookmarkItem.dataset.target;
      const element = document.querySelector(target);
      if (element) {
        // 添加臨時高亮效果；使用 class，避免經文的漸層背景蓋住 background-color。
        element.classList.remove('anchor-target-highlight');
        void element.offsetWidth;
        element.classList.add('anchor-target-highlight');
        setTimeout(() => {
          element.classList.remove('anchor-target-highlight');
        }, 3000);

        element.scrollIntoView({
          behavior: 'smooth',
          // 目標在「經文置頂」的 sticky 群內（講經頁）時對齊視窗頂，
          // 讓 09c 寫在群上的 scroll-margin-top 生效；其餘置中。
          // 與 03d handleInitialAnchor 同規則，settleAnchorTo 才收斂得回同一落點。
          block: anchorNeedsHeadroom(element) ? 'start' : 'center'
        });
        // 同浮動目錄項：content-visibility 高度換算會讓一次性捲動落偏，
        // 用 03d 的 settleAnchorTo（置中＋經文讓位）重測試斂。
        settleAnchorTo(element);
        // 移除自動關閉側邊欄，讓用戶可以連續瀏覽書籤
        // floatingTOC.classList.remove('visible');
      }
    }
    
    // 書籤刪除按鈕
    if (e.target.classList.contains('bookmark-delete')) {
      e.stopPropagation();
      const bookmarkId = e.target.dataset.bookmarkId;
      if (bookmarkId) {
        removeBookmark(bookmarkId);
      }
    }
    
    // 書籤標記點擊 - 移除書籤
    if (e.target.classList.contains('bookmark-indicator')) {
      e.stopPropagation();
      const bookmarkedElement = e.target.closest('.question, .answer, .para-block');
      if (bookmarkedElement) {
        // 段落書籤：直接切換移除
        if (bookmarkedElement.classList.contains('para-block')) {
          toggleParagraphBookmark(bookmarkedElement);
          return;
        }
        // 首先檢查是否為問答書籤（通過檢查配對元素）
        let isQAPairBookmark = false;
        let answerElement = null;
        let questionElement = null;
        
        if (bookmarkedElement.classList.contains('answer')) {
          answerElement = bookmarkedElement;
          questionElement = findQuestionForAnswer(answerElement);
        } else {
          questionElement = bookmarkedElement;
          answerElement = findAnswerForQuestion(questionElement);
        }
        
        // 如果問題和回答都有書籤標記，說明是問答書籤
        if (questionElement && answerElement && 
            questionElement.classList.contains('bookmarked') && 
            answerElement.classList.contains('bookmarked')) {
          isQAPairBookmark = true;
        }
        
        if (isQAPairBookmark && answerElement) {
          // 問答書籤：使用問答切換功能移除
          toggleQAPairBookmark(answerElement);
        } else {
          // 單個元素書籤：使用原來的切換功能
          toggleBookmark(bookmarkedElement);
        }
      }
    }
  });

  function updateActiveButton(container, activeBtn) {
    container.querySelectorAll('.ctrl-btn').forEach(btn => btn.classList.remove('active'));
    activeBtn.classList.add('active');
  }

  // 為字體調整按鈕添加點擊反饋效果
  function addFontAdjustFeedback(button) {
    if (button.classList.contains('font-adjust')) {
      button.classList.add('clicked');
      setTimeout(() => {
        button.classList.remove('clicked');
      }, 150); // 150ms後移除反饋效果
    }
  }

  // 檢查點擊是否在sidebar內部
  function isClickInsideSidebar(target) {
    return target.closest('.action-menu') || 
           target.closest('.floating-toc') || 
           target.closest('.reading-toolbar');
  }

  // 關閉所有打開的sidebars
  function closeSidebars() {
    // 關閉操作菜單
    const openMenu = document.querySelector('.action-menu.expanded');
    if (openMenu) {
      openMenu.classList.remove('expanded');
      document.querySelector('.action-btn.menu-btn').classList.remove('expanded');
    }
    
    // 關閉浮動目錄
    const visibleTOC = document.querySelector('.floating-toc.visible');
    if (visibleTOC) {
      visibleTOC.classList.remove('visible');
    }
    
    // 關閉閱讀工具栏
    const visibleToolbar = document.querySelector('.reading-toolbar:not(.hidden)');
    if (visibleToolbar) {
      visibleToolbar.classList.add('hidden');
    }
  }

  // ========== 搜索按鈕智能顯示功能 ==========
  
  // 檢測頂部搜索控制按鈕是否在視窗中完全可見
  function areTopSearchControlsVisible() {
    const searchHeader = document.querySelector('.search-results-header');
    if (!searchHeader) return false;
    
    const rect = searchHeader.getBoundingClientRect();
    const viewportHeight = window.innerHeight;
    
    // 設置觸發閾值：當頂部按鈕開始被遮住時就顯示底部按鈕
    // 使用50px的緩衝區，確保用戶體驗的連續性
    const threshold = 50;
    
    // 檢查頂部控制按鈕是否有足夠的可見區域
    // 當按鈕開始被遮住超過閾值時，就認為不完全可見
    return rect.bottom > threshold && rect.top < (viewportHeight - threshold);
  }
  
  // 更新底部搜索按鈕的顯示狀態
  function updateBottomSearchButtonsVisibility() {
    const bottomFooter = document.querySelector('.search-results-footer');
    if (!bottomFooter) return;
    
    const areTopControlsVisible = areTopSearchControlsVisible();
    
    // 當頂部按鈕可見時隱藏底部按鈕，否則顯示底部按鈕
    if (areTopControlsVisible) {
      bottomFooter.style.display = 'none';
    } else {
      bottomFooter.style.display = 'block';
    }
  }

  // 滾動事件（帶節流優化）
  let scrollTimeout;
  function handleScroll() {
    updateReadingProgress();
    
    // 節流處理章節跟踪，避免過度頻繁更新
    clearTimeout(scrollTimeout);
    scrollTimeout = setTimeout(updateCurrentSection, 50);
    
    // 更新搜索按鈕顯示狀態
    updateBottomSearchButtonsVisibility();
  }
  
  window.addEventListener('scroll', handleScroll);
  
  // 窗口大小變化時更新搜索按鈕狀態
  window.addEventListener('resize', () => {
    setTimeout(updateBottomSearchButtonsVisibility, 100);
  });
  
  updateReadingProgress();
  updateCurrentSection(); // 初始化當前章節


  // 平滑滾動章節內 TOC 與回到頂部
  //
  // 為什麼 scrollIntoView 之後還要「收斂」：00-base.css 對
  // .question/.answer/.para-block 設了 `content-visibility: auto` +
  // `contain-intrinsic-size: auto 240px`，視窗外的區塊先以估計高度佔位、
  // 渲染後才換成真實高度。平滑捲動的落點是啟動當下的文件高度算出來的；
  // 捲動途中經過的區塊一個個換成真實高度後，文件總高跟著變，落點必然偏移
  // （ebook/ 實測偏 600+ px，方向取決於上方高度是膨脤還是縮小，兩本書都會發生）。
  // 03d 的 settleAnchorTo 接在「帶錨點載入」與書籤項點擊路徑；其餘頁內點擊
  // （目錄、回到頂部以外的 # 錨點）都在這裡，兩邊用同樣的「等動畫→短週期
  // 重測」收斂。浮動目錄項（04-events）、首頁目錄清單（03b）、.toc-count
  // 直跳（16）、lightbox「跳回圖片處」（09）也共用本函式——它們與 # 錨點
  // 同樣會跳到「從未渲染」的遠處內容，一次性捲動必然落偏；16/09 是隔離
  // IIFE，經 W2E.settleInPageAnchor 呼叫。
  // 收斂用 block:'start' 對齊（與 scrollIntoView 一致）：目標的
  // scroll-margin-top（講經頁 = 09c 逐群寫入的經文讓位高度）也要扣掉，
  // 否則收斂會把 scrollIntoView 特意留給停留經文的空間又拉回去。
  // 使用者一開始自己捲就立刻放手，不跟使用者搶滚輪。
  //
  // ⚠️ 不能「連續兩次量測相同」就收工：scrollIntoView 的落點本來就是用
  // 同一套估算高度算的，動畫剛結束時 want 與 scrollY 短暫一致，接著上方
  // 區塊換成真實高度、目標又滑走（ebook/ 實測定格偏 755px）。故：
  //   · 至少量測 MIN_TICKS 次（約 1.8s）才允許收工；
  //   · 文件總高一變（估算→真實）就把 stable 歸零重算。
  function anchorScrollMarginTop(el) {
    // getComputedStyle 不支援 scroll-margin-top 的舊瀏覽器回 0（= 舊行為）
    const v = parseFloat(getComputedStyle(el).scrollMarginTop);
    return isNaN(v) ? 0 : v;
  }

  function settleInPageAnchor(el) {
    const MIN_TICKS = 12;   // 約 1.8s：等高度換算（240px 估計→真實）收斂
    const MAX_TICKS = 40;   // 約 6s 上限
    const TICK_MS = 150;
    const myRun = ++w2eSettleRunId;   // 單飛：較新的跳轉會使本迴圈失效
    const debug = scrollDebugOn();
    let stable = 0;
    let tries = 0;
    let lastHeight = document.documentElement.scrollHeight;
    let lastWritten = null;   // 上次自己寫入的位置：偵測是否有別人也在捲視窗
    let userScrolled = false;
    const stop = () => { userScrolled = true; };
    window.addEventListener('wheel', stop, { passive: true, once: true });
    window.addEventListener('touchstart', stop, { passive: true, once: true });
    window.addEventListener('keydown', (e) => {
      if (/^(Arrow|Page|Home|End|Space)/.test(e.key)) stop();
    });

    const tick = () => {
      if (userScrolled || !document.body.contains(el)) return;
      if (myRun !== w2eSettleRunId) return;   // 已被較新的跳轉取代，讓位
      const height = document.documentElement.scrollHeight;
      if (height !== lastHeight) { lastHeight = height; stable = 0; }
      const want = Math.max(0, el.getBoundingClientRect().top + window.pageYOffset
                                       - anchorScrollMarginTop(el));
      const y = window.pageYOffset;
      if (debug && lastWritten !== null && Math.abs(y - lastWritten) > 4) {
        // 收斂期間視窗被本迴圈以外的力量拉走＝還有第二個捲動寫入者
        // （歷史案例：03d 側欄同步的 scrollIntoView 連帶捲動視窗）
        console.warn('[w2e-settle] 外部捲動介入（非本迴圈所寫）',
                     { 預期: Math.round(lastWritten), 實際: Math.round(y), 嘗試: tries });
      }
      if (Math.abs(want - y) > 2) {
        window.scrollTo(0, want);
        lastWritten = want;
        stable = 0;
      } else {
        stable++;
      }
      tries++;
      if (debug) {
        console.log('[w2e-settle]', { 嘗試: tries, want: Math.round(want),
          y: Math.round(window.pageYOffset), stable: stable, 文件高: height });
      }
      if ((tries >= MIN_TICKS && stable >= 3) || tries >= MAX_TICKS) return;
      setTimeout(tick, TICK_MS);
    };

    // 先等發動的平滑捲動結束才開始修正：下面的 scrollTo 是瞬時的，會中途
    // 砍掉 scrollIntoView 的平滑動畫——兩個捲動寫入者同時在場，畫面就是
    // 抖動／閃跳（與 03d 側欄面板同步互搶視窗的教訓同源）。輪詢 scrollY
    // 連續兩次不動＝動畫結束；上限 1.6s 後無論如何開始（保險）。
    const t0 = Date.now();
    let lastY = window.pageYOffset;
    const waitAnimation = () => {
      if (userScrolled || !document.body.contains(el)) return;
      if (myRun !== w2eSettleRunId) return;   // 等動畫期間也被新跳轉取代
      const y = window.pageYOffset;
      const still = (y === lastY);
      lastY = y;
      if (still || Date.now() - t0 > 1600) {
        if (debug) console.log('[w2e-settle] 平滑捲動結束，開始收斂', { y: Math.round(y) });
        tick();
        return;
      }
      setTimeout(waitAnimation, 120);
    };
    setTimeout(waitAnimation, TICK_MS);
  }

  // 供隔離 IIFE 模組（16-jump-share、09-image-lightbox）使用的對外介面
  W2E.settleInPageAnchor = settleInPageAnchor;

  document.querySelectorAll('a[href^="#"]').forEach(anchor => {
    anchor.addEventListener('click', function(e) {
      const href = this.getAttribute('href');
      const target = document.querySelector(href);
      if (target) {
        e.preventDefault();
        target.scrollIntoView({ behavior: 'smooth', block: 'start' });
        history.pushState(null, null, href);
        // href="" 或單純 "#"（回到頁頂）不需要收斂
        if (href.length > 1) settleInPageAnchor(target);
      }
    });
  });

  // ========== 目录折叠控制功能 ==========
  
  // 初始化目录折叠控制（首页和章节页面都需要）
  initTocCollapseControl();
  initFloatingLevelControls();
  
  // ============================================================
  // TOC 手動展開狀態快照（sessionStorage per-entry）
  //
  // 目的：使用者手動展開/收合的 TOC 節點，在離開頁面（點搜尋結果、TOC
  // 連結跳章節）再返回時能原樣重現——鍵含頁面路徑與書籤，兩本電子書
  // （wenda2_ebook / ebook）互不干擾、兩個分頁也不衝突。每次快照整批
  // 覆寫同一鍵，舊快照自動作廢，不會殘留舊書籤的殭屍項目。
  // ============================================================
  
  // 站內文檔頁：傳回「電子書根目錄」鍵（index.html / 0N.html 同屬一本書）；
  // 站外頁面或 file:// 環境回傳 null（不寫入）。
  function getTocSnapshotKey() {
    try {
      if (window.location.protocol === 'file:') return null;
      const segs = window.location.pathname.split('/');
      if (segs.length < 2) return null;
      return 'tocExpandState:' + segs[segs.length - 2];
    } catch (e) {
      return null;
    }
  }
  
  // 穩定書籤：優先 href（頁面＋錨點，TOC 改版仍穩定）；無 href 時用標題文字。
  function computeTocItemKey(item) {
    const link = item.querySelector('a');
    const href = link ? (link.getAttribute('href') || '') : '';
    if (href) return href;
    const clone = item.cloneNode(true);
    clone.querySelectorAll('ul, .toc-expand-icon').forEach(el => el.remove());
    const text = (clone.textContent || '').replace(/\s+/g, ' ').trim();
    return 't:' + text.slice(0, 120);
  }
  
  // 為所有目錄項補上 data-id（快照還原用的書籤）
  function ensureTocItemIds(tocContainer) {
    if (!tocContainer) return;
    tocContainer.querySelectorAll('.toc-item').forEach(item => {
      if (!item.getAttribute('data-id')) {
        item.setAttribute('data-id', computeTocItemKey(item));
      }
    });
  }
  
  // 依 data-id 找目錄項（CSS.escape 防特殊字元破壞選擇器）
  function tocItemById(tocContainer, id) {
    const esc = (window.CSS && CSS.escape) ? CSS.escape(id) : id.replace(/"/g, '\\"');
    return tocContainer.querySelector('.toc-item[data-id="' + esc + '"]');
  }
  
  // 把目前「手動展開的節點」（data-user-toggled 且有可見子項）快照到 sessionStorage。
  // 僅 index 頁寫入：章節頁的快照會殘留舊目錄的書籤，反而污染 index 的還原。
  function saveTocExpandSnapshot() {
    if (!isIndexPage()) return;
    const key = getTocSnapshotKey();
    if (!key) return;
    const tocContainer = document.getElementById('main-toc') || document.getElementById('chapter-toc');
    if (!tocContainer) return;
  
    const expanded = [];
    tocContainer.querySelectorAll('.toc-item[data-user-toggled="true"]').forEach(item => {
      const icon = item.querySelector('.toc-expand-icon');
      if (icon && icon.getAttribute('aria-expanded') === 'true' && hasVisibleDirectChildren(item)) {
        expanded.push(item.getAttribute('data-id'));
      }
    });
  
    try {
      sessionStorage.setItem(key, JSON.stringify(expanded));
    } catch (e) { /* 隱私模式等；忽略 */ }
  }
  
  // 還原快照：展開記錄中的節點（可見且存在者）
  function restoreTocExpandSnapshot() {
    const key = getTocSnapshotKey();
    if (!key) return;
    let expanded = null;
    try {
      const raw = sessionStorage.getItem(key);
      if (raw) expanded = JSON.parse(raw);
    } catch (e) { /* 解析失敗視同無快照 */ }
    if (!Array.isArray(expanded) || expanded.length === 0) return;
  
    const tocContainer = document.getElementById('main-toc') || document.getElementById('chapter-toc');
    if (!tocContainer) return;
  
    expanded.forEach(id => {
      if (!id) return;
      const item = tocItemById(tocContainer, id);
      if (!item) return; // 目錄改版後書籤可能失效，靜默略過
      const icon = item.querySelector('.toc-expand-icon');
      if (icon && icon.getAttribute('aria-expanded') === 'false') {
        const actuallyExpanded = hasVisibleDirectChildren(item);
        item.setAttribute('data-user-toggled', 'true');
        if (actuallyExpanded) {
          setTocIconState(icon, true);
        } else {
          expandTocItem(item);
          setTocIconState(icon, true);
        } 
      }
    });
  
    try { sessionStorage.removeItem(key); } catch (e) { /* 忽略 */ }
  }
  
  // 事件：點 TOC 連結（含葉節點整行點擊 link.click()）前快照；頁面卸載前也快照一次
  document.addEventListener('click', function(e) {
    if (e.target.closest && e.target.closest('#main-toc a, #chapter-toc a')) {
      saveTocExpandSnapshot();
    }
  }, true);
  window.addEventListener('pagehide', saveTocExpandSnapshot);
  
  // 展開/收合鈕狀態同步（.collapsed 樣式、▼/▶ 文字與 aria-expanded 一致）
  function setTocIconState(icon, expanded) {
    if (!icon) return;
    icon.classList.toggle('collapsed', !expanded);
    icon.textContent = expanded ? '▼' : '▶';
    icon.setAttribute('aria-expanded', expanded ? 'true' : 'false');
  }
  
  function initTocCollapseControl() {
    const tocContainer = document.getElementById('main-toc') || document.getElementById('chapter-toc');
    if (!tocContainer) return;
    
    // 检测实际的目录层级并隐藏不必要的按钮
    const maxLevel = detectAndHideLevelButtons(tocContainer);
    
    // 為目錄項補上 data-id（展開狀態快照的還原書籤）
    ensureTocItemIds(tocContainer);
    
    // 根據頁面類型設定不同的默認值
    const isChapterPage = document.getElementById('chapter-toc') !== null;
    const defaultLevel = isChapterPage ? '3' : '2'; // 章節頁面默認第3層，首頁默認第2層
    
    // 获取用户保存的偏好，使用對應的默認值
    const rawSavedLevel = localStorage.getItem('toc-display-level') || defaultLevel;
    
    // 智能選擇可用的層級
    const validLevel = selectValidLevel(rawSavedLevel, maxLevel, defaultLevel, tocContainer);
    
    // 初始化按钮状态
    updateLevelButtonsActive(validLevel);
    
    // 根据智能选择的层级设置初始显示
    setTocDisplayLevel(validLevel);
    
    // 绑定层级切换按钮事件
    bindLevelControlEvents();
    
    // 为有展开图标的目录项添加 toc-expandable 类
    initializeTocExpandableItems();
    
    // 绑定展开/折叠图标事件
    bindExpandCollapseEvents();
    
    // 绑定全部展开/折叠按钮事件
    bindExpandAllEvents();
    
    // 還原前次離開頁前手動展開的節點（sessionStorage 快照）
    restoreTocExpandSnapshot();
  }
  
  // 智能選擇可用的層級
  function selectValidLevel(savedLevel, maxLevel, defaultLevel, tocContainer) {
    const savedLevelNum = parseInt(savedLevel);
    const maxLevelNum = parseInt(maxLevel);
    const defaultLevelNum = parseInt(defaultLevel);
    
    // 檢查當前頁面實際存在的層級（有內容的層級）
    const availableLevels = [];
    
    // 檢查每個層級是否有實際的目錄項目
    for (let level = 1; level <= maxLevelNum; level++) {
      const itemsAtLevel = tocContainer.querySelectorAll(`.toc-item[data-level="${level}"]`);
      if (itemsAtLevel.length > 0) {
        availableLevels.push(level);
      }
    }
    
    // 也檢查是否有對應的層級按鈕可見
    const visibleButtons = [];
    const allLevelButtons = document.querySelectorAll('.toc-level-btn, .floating-level-btn');
    allLevelButtons.forEach(btn => {
      const level = parseInt(btn.getAttribute('data-level'));
      if (btn.style.display !== 'none' && !btn.hasAttribute('data-hidden-level')) {
        if (!visibleButtons.includes(level)) {
          visibleButtons.push(level);
        }
      }
    });
    
    // 取交集：既有內容又有按鈕的層級
    const validLevels = availableLevels.filter(level => visibleButtons.includes(level));
    
    if (debugOn()) console.log('有內容的層級:', availableLevels, '可見按鈕層級:', visibleButtons, '有效層級:', validLevels);
    if (debugOn()) console.log('保存的層級:', savedLevelNum, '最大層級:', maxLevelNum);
    
    // 如果保存的層級在有效層級中，直接使用
    if (validLevels.includes(savedLevelNum)) {
      if (debugOn()) console.log('使用保存的層級:', savedLevelNum);
      return savedLevel;
    }
    
    // 如果保存的層級不可用，選擇最接近的有效層級
    if (validLevels.length === 0) {
      console.warn('沒有找到有效層級，使用默認值');
      return defaultLevel;
    }
    
    // 找到最接近保存層級的有效層級
    let selectedLevel = validLevels[0];
    let minDistance = Math.abs(validLevels[0] - savedLevelNum);
    
    for (const level of validLevels) {
      const distance = Math.abs(level - savedLevelNum);
      if (distance < minDistance) {
        minDistance = distance;
        selectedLevel = level;
      }
    }
    
    if (debugOn()) console.log('智能選擇的層級:', selectedLevel, '原因: 最接近保存的層級', savedLevelNum);
    return selectedLevel.toString();
  }

  // 检测目录实际层级并隐藏不必要的层级按钮
  function detectAndHideLevelButtons(tocContainer) {
    let maxLevel = 1; // 默认至少有第1层
    
    // 检测所有目录项的层级
    const tocItems = tocContainer.querySelectorAll('.toc-item[data-level]');
    tocItems.forEach(item => {
      const level = parseInt(item.getAttribute('data-level'));
      if (level > maxLevel) {
        maxLevel = level;
      }
    });
    
    // 也检查传统的嵌套结构（ul > li）
    const nestedItems = tocContainer.querySelectorAll('ul li');
    if (nestedItems.length > 0) {
      // 计算嵌套深度
      nestedItems.forEach(item => {
        let depth = 1;
        let parent = item.parentElement;
        while (parent && parent !== tocContainer) {
          if (parent.tagName === 'UL') {
            depth++;
          }
          parent = parent.parentElement;
        }
        if (depth > maxLevel) {
          maxLevel = depth;
        }
      });
    }
    
    if (debugOn()) console.log('检测到的最大目录层级:', maxLevel);
    
    // 隐藏超出实际层级的按钮
    const allLevelButtons = document.querySelectorAll('.toc-level-btn, .floating-level-btn');
    allLevelButtons.forEach(btn => {
      const buttonLevel = parseInt(btn.getAttribute('data-level'));
      if (buttonLevel > maxLevel) {
        btn.style.display = 'none';
        // 同时为其父容器添加一个属性，表示这个按钮被隐藏了
        btn.setAttribute('data-hidden-level', 'true');
      } else {
        btn.style.display = '';
        btn.removeAttribute('data-hidden-level');
      }
    });
    
    // 返回检测到的最大层级，供其他函数使用
    return maxLevel;
  }
  
  function bindLevelControlEvents() {
    const levelButtons = document.querySelectorAll('.toc-level-btn');
    levelButtons.forEach(btn => {
      btn.addEventListener('click', function() {
        const level = this.getAttribute('data-level');
        
        // 更新所有按钮状态（包括浮动按钮）
        updateAllLevelButtonsActive(level);
        
        // 设置显示层级
        setTocDisplayLevel(level);
        
        // 保存用户偏好
        localStorage.setItem('toc-display-level', level);
      });
    });
  }
  
  function updateLevelButtonsActive(activeLevel) {
    // 保持向后兼容，但现在使用统一的更新函数
    updateAllLevelButtonsActive(activeLevel);
  }
  
  function setTocDisplayLevel(level) {
    const tocContainer = document.getElementById('main-toc') || document.getElementById('chapter-toc');
    if (!tocContainer) return;
    
    const allItems = tocContainer.querySelectorAll('.toc-item');
    const targetLevel = parseInt(level);
    
    // 最深的「顯示層級」（按鈕只到這一層；更深層如第 6 層不出現在按鈕中）。
    // 當選到最深顯示層級時，一併顯示更深一層的子項（例如坐禅2 的羅馬數字 h6，
    // 只有這處有第 6 層，不值得獨立成一個「顯示層級」按鈕）。
    let deepestButtonLevel = 0;
    document.querySelectorAll('.toc-level-btn, .floating-level-btn').forEach(btn => {
      const lv = parseInt(btn.getAttribute('data-level'));
      if (!isNaN(lv) && lv > deepestButtonLevel) deepestButtonLevel = lv;
    });
    const showDeeper = deepestButtonLevel > 0 && targetLevel >= deepestButtonLevel;
    
    // 清除所有手動標記，讓層級控制重新接管
    allItems.forEach(item => {
      item.removeAttribute('data-user-toggled');
      item.removeAttribute('data-manually-shown');
    });
    
    allItems.forEach(item => {
      const itemLevel = parseInt(item.getAttribute('data-level'));
      
      // 根據層級控制顯示/隱藏；選到最深層時連更深層（第 6 層）一起顯示
      if (itemLevel <= targetLevel || (showDeeper && itemLevel > targetLevel)) {
        item.classList.remove('hidden');
      } else {
        item.classList.add('hidden');
      }
      
      // 重新設置圖標狀態
      const expandIcon = item.querySelector('.toc-expand-icon');
      if (expandIcon) {
        if (itemLevel < targetLevel) {
          // 小於目標層級的項目自動展開
          setTocIconState(expandIcon, true);
        } else if (itemLevel === targetLevel) {
          // 等於目標層級的項目設為折疊狀態
          setTocIconState(expandIcon, false);
        }
      }
    });
  }
  
  // 同步图标状态与实际展开状态
  function syncIconStates() {
    const tocContainer = document.getElementById('main-toc') || document.getElementById('chapter-toc');
    if (!tocContainer) return;
    
    const expandableItems = tocContainer.querySelectorAll('.toc-item.toc-expandable');
    expandableItems.forEach(item => {
      const icon = item.querySelector('.toc-expand-icon');
      if (icon) {
        const actuallyExpanded = hasVisibleDirectChildren(item);
        
        if (actuallyExpanded) {
          setTocIconState(icon, true);
        } else {
          setTocIconState(icon, false);
        }
      }
    });
  }

  // 初始化可展开的目录项
  function initializeTocExpandableItems() {
    const tocContainer = document.getElementById('main-toc') || document.getElementById('chapter-toc');
    if (!tocContainer) return;
    
    // 为所有有展开图标的目录项添加 toc-expandable 类
    const itemsWithIcons = tocContainer.querySelectorAll('.toc-item .toc-expand-icon');
    itemsWithIcons.forEach(icon => {
      const tocItem = icon.closest('.toc-item');
      if (tocItem) {
        tocItem.classList.add('toc-expandable');
      }
    });
    
    // 同步图标状态
    syncIconStates();
  }

  // 检查一个目录项是否有可见的直接子项
  function hasVisibleDirectChildren(parentItem) {
    const parentLevel = parseInt(parentItem.getAttribute('data-level'));
    
    // 首先检查嵌套结构（首页TOC）：查找直接的ul子元素
    const nestedUl = parentItem.querySelector(':scope > ul');
    if (nestedUl) {
      const directChildren = nestedUl.querySelectorAll(':scope > .toc-item');
      for (let child of directChildren) {
        if (!child.classList.contains('hidden')) {
          return true;
        }
      }
      return false;
    }
    
    // 然后检查扁平结构（章节页TOC）：查找兄弟元素
    let nextSibling = parentItem.nextElementSibling;
    while (nextSibling && nextSibling.classList.contains('toc-item')) {
      const siblingLevel = parseInt(nextSibling.getAttribute('data-level'));
      
      if (siblingLevel <= parentLevel) {
        // 遇到同级或更高级别的项目，停止
        break;
      }
      
      if (siblingLevel === parentLevel + 1) {
        // 这是直接子项，检查是否可见
        if (!nextSibling.classList.contains('hidden')) {
          return true;
        }
      }
      
      nextSibling = nextSibling.nextElementSibling;
    }
    
    return false;
  }

  function bindExpandCollapseEvents() {
    const tocContainer = document.getElementById('main-toc') || document.getElementById('chapter-toc');
    if (!tocContainer) return;
    
    // 使用事件委托处理展开/折叠和跳转
    tocContainer.addEventListener('click', function(e) {
      // 检查是否直接点击了链接文字
      if (e.target.tagName === 'A') {
        // 直接点击链接文字，允许默认行为（页面跳转）
        return;
      }
      
      // 查找最近的目录项
      const tocItem = e.target.closest('.toc-item');
      if (!tocItem) return;
      
      // 检查是否点击了可展开的目录项（有三角形图标的）
      const expandableItem = tocItem.classList.contains('toc-expandable') ? tocItem : null;
      if (expandableItem) {
        e.preventDefault();
        e.stopPropagation();
        
        const icon = expandableItem.querySelector('.toc-expand-icon');
        if (icon) {
          // 检查实际的展开状态：查看是否有可见的直接子项
          const actuallyExpanded = hasVisibleDirectChildren(expandableItem);
          
          // 标记这个项目已经被用户手动操作
          expandableItem.setAttribute('data-user-toggled', 'true');
          
          if (actuallyExpanded) {
            // 当前已展开，执行折叠
            collapseTocItem(expandableItem);
            setTocIconState(icon, false);
          } else {
            // 当前已折叠，执行展开
            expandTocItem(expandableItem);
            setTocIconState(icon, true);
          }
          
          // 同步快照，離頁（點連結跳章節、開新分頁）再返回時能原樣重現
          saveTocExpandSnapshot();
        }
      } else {
        // 这是没有展开图标的目录项（叶子节点），处理整行点击跳转
        const link = tocItem.querySelector('a');
        if (link && !e.target.closest('a')) {
          // 点击的是目录项但不是链接本身，触发链接跳转
          e.preventDefault();
          e.stopPropagation();
          
          // 模拟点击链接
          link.click();
        }
      }
    });
  }
  
  function expandTocItem(parentItem) {
    const parentLevel = parseInt(parentItem.getAttribute('data-level'));
    const parentChapter = parentItem.getAttribute('data-chapter');
    
    // 首先检查嵌套结构（首页TOC）
    const nestedUl = parentItem.querySelector(':scope > ul');
    if (nestedUl) {
      const directChildren = nestedUl.querySelectorAll(':scope > .toc-item');
      directChildren.forEach(child => {
        const childLevel = parseInt(child.getAttribute('data-level'));
        const childChapter = child.getAttribute('data-chapter');
        
        // 只展開同一章節且是直接子項的項目
        if (childLevel === parentLevel + 1 && childChapter === parentChapter) {
          child.classList.remove('hidden');
          child.setAttribute('data-manually-shown', 'true');
        }
      });
      return;
    }
    
    // 处理扁平结构（章节页TOC）
    let nextSibling = parentItem.nextElementSibling;
    while (nextSibling && nextSibling.classList.contains('toc-item')) {
      const siblingLevel = parseInt(nextSibling.getAttribute('data-level'));
      const siblingChapter = nextSibling.getAttribute('data-chapter');
      
      if (siblingLevel <= parentLevel) {
        // 遇到同级或更高级别的项目，停止
        break;
      }
      
      // 只處理同一章節的子項目
      if (siblingLevel === parentLevel + 1 && siblingChapter === parentChapter) {
        // 这是直接子项，显示它
        nextSibling.classList.remove('hidden');
        // 添加标记，表示这是用户手动展开的
        nextSibling.setAttribute('data-manually-shown', 'true');
      }
      
      nextSibling = nextSibling.nextElementSibling;
    }
  }
  
  function collapseTocItem(parentItem) {
    const parentLevel = parseInt(parentItem.getAttribute('data-level'));
    const parentChapter = parentItem.getAttribute('data-chapter');
    
    // 首先检查嵌套结构（首页TOC）
    const nestedUl = parentItem.querySelector(':scope > ul');
    if (nestedUl) {
      const allChildren = nestedUl.querySelectorAll('.toc-item');
      allChildren.forEach(child => {
        const childLevel = parseInt(child.getAttribute('data-level'));
        const childChapter = child.getAttribute('data-chapter');
        
        // 只收縮同一章節且層級更深的項目
        if (childLevel > parentLevel && childChapter === parentChapter) {
          child.classList.add('hidden');
          child.removeAttribute('data-manually-shown');
          const childIcon = child.querySelector('.toc-expand-icon');
          if (childIcon) {
            setTocIconState(childIcon, false);
          }
        }
      });
      return;
    }
    
    // 处理扁平结构（章节页TOC）
    let nextSibling = parentItem.nextElementSibling;
    while (nextSibling && nextSibling.classList.contains('toc-item')) {
      const siblingLevel = parseInt(nextSibling.getAttribute('data-level'));
      const siblingChapter = nextSibling.getAttribute('data-chapter');
      
      if (siblingLevel <= parentLevel) {
        // 遇到同级或更高级别的项目，停止
        break;
      }
      
      // 只處理同一章節的子項目
      if (siblingChapter === parentChapter) {
        // 这是子项，隐藏它，并同时折叠其展开状态
        nextSibling.classList.add('hidden');
        // 清除手动展开标记
        nextSibling.removeAttribute('data-manually-shown');
        const childIcon = nextSibling.querySelector('.toc-expand-icon');
        if (childIcon) {
          setTocIconState(childIcon, false);
        }
      }
      
      nextSibling = nextSibling.nextElementSibling;
    }
  }
  
  function bindExpandAllEvents() {
    // 移除了全部展开/折叠按钮，因为现在只有3个层级按钮
    // 功能已经整合到层级按钮中
  }
  
  // ========== 浮动层级控制功能 ==========
  
  // 检测固定层级控制按钮是否在视窗中可见
  function areTocControlsVisible() {
    const tocControls = document.querySelector('.toc-level-controls');
    if (!tocControls) return false;
    
    const rect = tocControls.getBoundingClientRect();
    const viewportHeight = window.innerHeight;
    
    // 检查控制按钮是否在视窗内可见
    return rect.bottom > 0 && rect.top < viewportHeight;
  }
  
  // 检测目录内容是否在视窗中可见（确保有目录需要控制）
  function isTocContentVisible() {
    const mainToc = document.getElementById('main-toc') || document.getElementById('chapter-toc');
    if (!mainToc) return false;
    
    const rect = mainToc.getBoundingClientRect();
    const viewportHeight = window.innerHeight;
    
    // 目录内容的任何部分在视窗内都算可见
    return rect.bottom > 0 && rect.top < viewportHeight;
  }
  
  // 更新浮动层级控制的显示状态（全局函数，供搜索功能调用）
  function updateFloatingControlsState() {
    const floatingControls = document.getElementById('floating-level-controls');
    if (!floatingControls) return;
    
    const currentScrollY = window.scrollY;
    const isMobile = window.innerWidth <= 600;
    const scrollThreshold = isMobile ? 100 : 200;
    
    // 检查固定控制按钮是否可见
    const areControlsVisible = areTocControlsVisible();
    // 检查目录内容是否可见（确保有内容需要控制）
    const isTocContentAvailable = isTocContentVisible();
    
    // 只有在达到滚动阈值、固定控制按钮不可见、但目录内容仍可见时才显示浮动控制
    const shouldShow = currentScrollY > scrollThreshold && !areControlsVisible && isTocContentAvailable;
    
    if (shouldShow) {
      floatingControls.style.display = 'block';
    } else {
      floatingControls.style.display = 'none';
    }
  }
  
  function initFloatingLevelControls() {
    const floatingControls = document.getElementById('floating-level-controls');
    const tocControls = document.querySelector('.toc-level-controls');
    
    if (!floatingControls || !tocControls) return;
    
    // 确保浮动控制也应用层级检测（以防在初始化时有时序问题）
    const tocContainer = document.getElementById('main-toc') || document.getElementById('chapter-toc');
    if (tocContainer) {
      detectAndHideLevelButtons(tocContainer);
    }
    
    // 调试模式：检查元素是否正确创建
    const debugMode = window.location.hash.includes('debug');
    if (debugMode) {
      if (debugOn()) console.log('FloatingControls found:', floatingControls);
      if (debugOn()) console.log('Screen size:', window.innerWidth, 'x', window.innerHeight);
      if (debugOn()) console.log('Device pixel ratio:', window.devicePixelRatio);
      if (debugOn()) console.log('User agent:', navigator.userAgent);
    }
    
    // 绑定浮动按钮事件
    bindFloatingLevelEvents();
    
    // 绑定浮动层级控制的收縮/展開功能
    initFloatingLevelToggle();
    
    // 样式重置函数 - 清除JavaScript设置的内联样式
    function resetFloatingControlsStyles() {
      floatingControls.style.removeProperty('right');
      floatingControls.style.removeProperty('zIndex');
      floatingControls.style.removeProperty('position');
      if (debugMode) {
        if (debugOn()) console.log('Floating controls styles reset');
      }
    }
    
    // 重新应用正确的样式
    function applyCorrectStyles() {
      const isMobile = window.innerWidth <= 600;
      const isSmallMobile = window.innerWidth <= 400;
      
      if (isMobile) {
        // 移动端保持右側定位，設置必要的樣式
        floatingControls.style.zIndex = '10000';
        floatingControls.style.position = 'fixed';
        floatingControls.style.right = isSmallMobile ? '5px' : '8px';
        // 移除 left 設定，確保右側定位
        floatingControls.style.removeProperty('left');
      } else {
        // 桌面端时清除所有内联样式，让CSS媒体查询生效
        resetFloatingControlsStyles();
      }
      
      if (debugMode) {
        if (debugOn()) console.log('Styles applied for:', isMobile ? 'mobile' : 'desktop', 
                   `(${window.innerWidth}px)`);
      }
    }

    // 监听滚动，控制浮动按钮显示
    let lastScrollY = window.scrollY;
    const tocControlsRect = tocControls.getBoundingClientRect();
    const initialTop = tocControlsRect.top + window.scrollY;
    
    function handleScroll() {
      const currentScrollY = window.scrollY;
      // 检测移动端，降低显示门槛
      const isMobile = window.innerWidth <= 600;
      const scrollThreshold = isMobile ? 100 : 200; // 移动端更早显示
      
      // 检查固定控制按钮是否可见
      const areControlsVisible = areTocControlsVisible();
      // 检查目录内容是否可见
      const isTocContentAvailable = isTocContentVisible();
      
      // 只有在达到滚动阈值、固定控制按钮不可见、但目录内容仍可见时才显示浮动控制
      const shouldShowFloating = currentScrollY > scrollThreshold && !areControlsVisible && isTocContentAvailable;
      
      // 调试输出
      if (debugMode && currentScrollY > 50) {
        if (debugOn()) console.log(`Scroll: ${currentScrollY}px, Mobile: ${isMobile}, Threshold: ${scrollThreshold}, ControlsVisible: ${areControlsVisible}, TocContentVisible: ${isTocContentAvailable}, Show: ${shouldShowFloating}`);
      }
      
      if (shouldShowFloating) {
        // 滚动时显示浮动版本（仅当固定按钮不可见但目录内容可见时）
        floatingControls.style.display = 'block';
        // 应用正确的样式（基于当前屏幕尺寸）
        applyCorrectStyles();
      } else {
        // 页面顶部时、固定按钮可见时、或目录内容不可见时隐藏浮动版本
        floatingControls.style.display = 'none';
      }
      
      lastScrollY = currentScrollY;
    }
    
    // 添加滚动监听
    window.addEventListener('scroll', handleScroll, { passive: true });
    
    // 添加窗口大小变化监听（处理屏幕旋转）
    let resizeTimeout;
    window.addEventListener('resize', () => {
      // 去抖动处理，避免resize过程中频繁触发
      clearTimeout(resizeTimeout);
      resizeTimeout = setTimeout(() => {
        if (debugMode) {
          if (debugOn()) console.log('Resize detected, new size:', window.innerWidth, 'x', window.innerHeight);
        }
        // 重新应用字体设置，确保在屏幕尺寸变化时字体调整依然有效
        applyReadingSettings();
        // 重置所有内联样式，然后重新应用
        resetFloatingControlsStyles();
        handleScroll(); // 重新检查显示状态和应用样式
      }, 150); // 增加延迟确保resize完全完成
    }, { passive: true });
    
    // 添加方向变化监听（移动端特有）
    function handleOrientationChange() {
      setTimeout(() => {
        if (debugMode) {
          if (debugOn()) console.log('Orientation changed, new size:', window.innerWidth, 'x', window.innerHeight);
        }
        // 重新应用字体设置，确保方向变化后字体调整依然有效
        applyReadingSettings();
        resetFloatingControlsStyles();
        handleScroll();
      }, 200);
    }
    
    if (screen && screen.orientation) {
      screen.orientation.addEventListener('change', handleOrientationChange);
    } else {
      // 兼容旧浏览器的方向变化检测
      window.addEventListener('orientationchange', handleOrientationChange);
    }
    
    // 初始状态
    handleScroll();
  }
  
  function initFloatingLevelToggle() {
    const toggleBtn = document.getElementById('floating-level-toggle');
    const floatingControls = document.getElementById('floating-level-controls');
    
    if (!toggleBtn || !floatingControls) return;
    
    // 獲取保存的收縮狀態，默認為展開（false）
    const savedState = localStorage.getItem('floating-level-collapsed');
    const isCollapsed = savedState === 'true'; // 只有明確設置為 'true' 才收縮，其他情況（包括 null）都展開
    
    // 應用保存的狀態
    if (isCollapsed) {
      floatingControls.classList.add('collapsed');
      toggleBtn.innerHTML = '↔';
      toggleBtn.title = getI18nText('level_control.collapse_expand', false, '收縮/展開層級控制');
    } else {
      floatingControls.classList.remove('collapsed');
      toggleBtn.innerHTML = '⇄';
      toggleBtn.title = getI18nText('level_control.collapse_expand', false, '收縮/展開層級控制');
    }
    
    // 綁定點擊事件
    toggleBtn.addEventListener('click', function(e) {
      e.stopPropagation();
      
      const isNowCollapsed = floatingControls.classList.contains('collapsed');
      
      if (isNowCollapsed) {
        // 展開
        floatingControls.classList.remove('collapsed');
        toggleBtn.innerHTML = '⇄';
        localStorage.setItem('floating-level-collapsed', 'false');
      } else {
        // 收縮
        floatingControls.classList.add('collapsed');
        toggleBtn.innerHTML = '↔';
        localStorage.setItem('floating-level-collapsed', 'true');
      }
    });
  }
  
  function bindFloatingLevelEvents() {
    const floatingButtons = document.querySelectorAll('.floating-level-btn');
    floatingButtons.forEach(btn => {
      btn.addEventListener('click', function() {
        const level = this.getAttribute('data-level');
        
        // 更新所有按钮状态（包括顶部和浮动）
        updateAllLevelButtonsActive(level);
        
        // 设置显示层级
        setTocDisplayLevel(level);
        
        // 保存用户偏好
        localStorage.setItem('toc-display-level', level);
      });
    });
  }
  
  function updateAllLevelButtonsActive(activeLevel) {
    // 更新顶部按钮
    const topButtons = document.querySelectorAll('.toc-level-btn');
    topButtons.forEach(btn => {
      btn.classList.remove('active');
      if (btn.getAttribute('data-level') === activeLevel) {
        btn.classList.add('active');
      }
    });
    
    // 更新浮动按钮
    const floatingButtons = document.querySelectorAll('.floating-level-btn');
    floatingButtons.forEach(btn => {
      btn.classList.remove('active');
      if (btn.getAttribute('data-level') === activeLevel) {
        btn.classList.add('active');
      }
    });
  }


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
// ============================================================
// 09-image-lightbox.js — 章節內嵌圖 lightbox（原圖／縮放／同頁切換）
//
// 點擊 img[src*="assets/images/"] 開啟；同頁前後張；適窗／縮放／拖曳。
// 獨立 IIFE，避免與共享 DOMContentLoaded 作用域碰撞。
// ============================================================

(function () {
  const IMG_SEL = 'img[src*="assets/images/"]';
  const MIN_SCALE = 0.25;
  const MAX_SCALE = 8;
  const ZOOM_STEP = 1.25;

  let root = null;
  let stage = null;
  let imgEl = null;
  let counterEl = null;
  let btnPrev = null;
  let btnNext = null;
  let btnJump = null;
  let btnClose = null;
  let btnZoomIn = null;
  let btnZoomOut = null;
  let btnReset = null;

  let gallery = [];
  let index = 0;
  let open = false;
  let scale = 1;
  let fitScale = 1;
  let tx = 0;
  let ty = 0;
  let naturalW = 0;
  let naturalH = 0;

  let dragging = false;
  let dragStartX = 0;
  let dragStartY = 0;
  let dragOriginTx = 0;
  let dragOriginTy = 0;
  let moved = false;

  let pinchActive = false;
  let pinchStartDist = 0;
  let pinchStartScale = 1;
  let lastTapTime = 0;

  function t(sim, trad) {
    if (typeof getText === 'function') return getText(sim, trad);
    return trad;
  }

  function collectGallery() {
    return Array.from(document.querySelectorAll(IMG_SEL));
  }

  function ensureDom() {
    if (root) return;

    root = document.createElement('div');
    root.className = 'img-lightbox';
    root.setAttribute('role', 'dialog');
    root.setAttribute('aria-modal', 'true');
    root.setAttribute('aria-label', t('图片查看', '圖片檢視'));

    const toolbar = document.createElement('div');
    toolbar.className = 'img-lightbox__toolbar';

    btnPrev = makeBtn('prev', '‹', t('上一张', '上一張'));
    btnNext = makeBtn('next', '›', t('下一张', '下一張'));
    btnJump = makeBtn('jump', t('跳到问答', '跳到問答'), t('关闭并滚动到该图片所在问答', '關閉並捲動到該圖片所在問答'));
    btnZoomOut = makeBtn('zoom-out', '−', t('缩小', '縮小'));
    btnZoomIn = makeBtn('zoom-in', '+', t('放大', '放大'));
    btnReset = makeBtn('reset', '1:1', t('实际大小', '實際大小'));
    btnClose = makeBtn('close', '×', t('关闭', '關閉'));

    counterEl = document.createElement('span');
    counterEl.className = 'img-lightbox__counter';
    counterEl.setAttribute('aria-live', 'polite');

    toolbar.append(
      btnPrev, counterEl, btnNext, btnJump,
      btnZoomOut, btnZoomIn, btnReset, btnClose,
    );

    stage = document.createElement('div');
    stage.className = 'img-lightbox__stage';

    imgEl = document.createElement('img');
    imgEl.className = 'img-lightbox__img';
    imgEl.alt = '';
    stage.appendChild(imgEl);

    root.append(toolbar, stage);
    document.body.appendChild(root);

    btnPrev.addEventListener('click', (e) => { e.stopPropagation(); go(-1); });
    btnNext.addEventListener('click', (e) => { e.stopPropagation(); go(1); });
    btnJump.addEventListener('click', (e) => { e.stopPropagation(); jumpToSource(); });
    btnZoomIn.addEventListener('click', (e) => { e.stopPropagation(); zoomBy(ZOOM_STEP); });
    btnZoomOut.addEventListener('click', (e) => { e.stopPropagation(); zoomBy(1 / ZOOM_STEP); });
    btnReset.addEventListener('click', (e) => { e.stopPropagation(); toggleFitOrOne(); });
    btnClose.addEventListener('click', (e) => { e.stopPropagation(); closeLightbox(); });

    root.addEventListener('click', (e) => {
      if (moved) {
        moved = false;
        return;
      }
      if (e.target === root || e.target === stage) closeLightbox();
    });

    stage.addEventListener('pointerdown', onPointerDown);
    stage.addEventListener('pointermove', onPointerMove);
    stage.addEventListener('pointerup', onPointerUp);
    stage.addEventListener('pointercancel', onPointerUp);
    stage.addEventListener('wheel', onWheel, { passive: false });
    stage.addEventListener('dblclick', onDblClick);
    stage.addEventListener('touchstart', onTouchStart, { passive: false });
    stage.addEventListener('touchmove', onTouchMove, { passive: false });
    stage.addEventListener('touchend', onTouchEnd);
    stage.addEventListener('touchcancel', onTouchEnd);
  }

  function makeBtn(action, label, title) {
    const b = document.createElement('button');
    b.type = 'button';
    b.className = 'img-lightbox__btn';
    b.dataset.action = action;
    b.textContent = label;
    b.title = title;
    b.setAttribute('aria-label', title);
    return b;
  }

  function applyTransform() {
    imgEl.style.transform = `translate(${tx}px, ${ty}px) scale(${scale})`;
  }

  function clampPan() {
    const sw = stage.clientWidth;
    const sh = stage.clientHeight;
    const dw = naturalW * scale;
    const dh = naturalH * scale;
    const maxX = Math.max(0, (dw - sw) / 2);
    const maxY = Math.max(0, (dh - sh) / 2);
    tx = Math.min(maxX, Math.max(-maxX, tx));
    ty = Math.min(maxY, Math.max(-maxY, ty));
  }

  function computeFitScale() {
    const sw = Math.max(1, stage.clientWidth - 16);
    const sh = Math.max(1, stage.clientHeight - 16);
    if (!naturalW || !naturalH) return 1;
    return Math.min(1, sw / naturalW, sh / naturalH);
  }

  function setScale(next, pivotX, pivotY) {
    const prev = scale;
    scale = Math.min(MAX_SCALE, Math.max(MIN_SCALE, next));
    if (pivotX != null && pivotY != null && prev > 0) {
      const rect = stage.getBoundingClientRect();
      const cx = pivotX - rect.left - rect.width / 2;
      const cy = pivotY - rect.top - rect.height / 2;
      const ratio = scale / prev;
      tx = cx - (cx - tx) * ratio;
      ty = cy - (cy - ty) * ratio;
    }
    clampPan();
    applyTransform();
    updateResetLabel();
  }

  function zoomBy(factor, pivotX, pivotY) {
    setScale(scale * factor, pivotX, pivotY);
  }

  function updateResetLabel() {
    const nearFit = Math.abs(scale - fitScale) < 0.02;
    if (nearFit) {
      btnReset.textContent = '1:1';
      btnReset.title = t('实际大小', '實際大小');
      btnReset.setAttribute('aria-label', btnReset.title);
    } else {
      btnReset.textContent = t('适窗', '適窗');
      btnReset.title = t('适合窗口', '適合視窗');
      btnReset.setAttribute('aria-label', btnReset.title);
    }
  }

  function toggleFitOrOne() {
    const nearFit = Math.abs(scale - fitScale) < 0.02;
    if (nearFit) {
      setScale(1);
      tx = 0;
      ty = 0;
      clampPan();
      applyTransform();
    } else {
      fitToViewport();
    }
    updateResetLabel();
  }

  function fitToViewport() {
    fitScale = computeFitScale();
    scale = fitScale;
    tx = 0;
    ty = 0;
    applyTransform();
    updateResetLabel();
  }

  function updateNav() {
    const n = gallery.length;
    counterEl.textContent = n ? `${index + 1} / ${n}` : '0 / 0';
    btnPrev.disabled = index <= 0;
    btnNext.disabled = index >= n - 1;
  }

  function showAt(i) {
    if (i < 0 || i >= gallery.length) return;
    index = i;
    const src = gallery[i].currentSrc || gallery[i].src;
    imgEl.onload = () => {
      naturalW = imgEl.naturalWidth;
      naturalH = imgEl.naturalHeight;
      fitToViewport();
    };
    if (imgEl.src !== src) {
      imgEl.src = src;
    } else if (imgEl.complete && imgEl.naturalWidth) {
      naturalW = imgEl.naturalWidth;
      naturalH = imgEl.naturalHeight;
      fitToViewport();
    }
    updateNav();
  }

  function go(delta) {
    const next = index + delta;
    if (next < 0 || next >= gallery.length) return;
    showAt(next);
  }

  /** Closest Q/A card for the current gallery image; fall back to the img itself. */
  function sourceAnchor() {
    const img = gallery[index];
    if (!img || !document.body.contains(img)) return null;
    return img.closest('.question, .answer') || img;
  }

  function jumpToSource() {
    const target = sourceAnchor();
    closeLightbox();
    if (!target) return;
    // Wait a frame so body overflow is restored before scrolling.
    requestAnimationFrame(() => {
      target.scrollIntoView({ behavior: 'smooth', block: 'start' });
      // 從 lightbox 跳回圖片所在處常是遠跳：content-visibility 高度換算會讓
      // 一次性捲動落偏，共用 05 的收斂迴圈（隔離 IIFE，經 W2E 呼叫）。
      if (window.W2E && typeof window.W2E.settleInPageAnchor === 'function') {
        window.W2E.settleInPageAnchor(target);
      }
      if (target.id) {
        try {
          history.replaceState(null, '', `#${target.id}`);
        } catch (_) { /* ignore */ }
      }
    });
  }

  function openLightbox(fromImg) {
    ensureDom();
    gallery = collectGallery();
    const i = gallery.indexOf(fromImg);
    if (i < 0) return;
    open = true;
    root.classList.add('is-open');
    document.body.style.overflow = 'hidden';
    showAt(i);
  }

  function closeLightbox() {
    if (!open) return;
    open = false;
    root.classList.remove('is-open');
    document.body.style.overflow = '';
    dragging = false;
    pinchActive = false;
    stage.classList.remove('is-dragging');
  }

  function onPointerDown(e) {
    if (e.pointerType === 'touch') return;
    if (e.button != null && e.button !== 0) return;
    dragging = true;
    moved = false;
    dragStartX = e.clientX;
    dragStartY = e.clientY;
    dragOriginTx = tx;
    dragOriginTy = ty;
    stage.classList.add('is-dragging');
    try { stage.setPointerCapture(e.pointerId); } catch (_) { /* ignore */ }
  }

  function onPointerMove(e) {
    if (!dragging) return;
    const dx = e.clientX - dragStartX;
    const dy = e.clientY - dragStartY;
    if (Math.abs(dx) > 2 || Math.abs(dy) > 2) moved = true;
    tx = dragOriginTx + dx;
    ty = dragOriginTy + dy;
    clampPan();
    applyTransform();
  }

  function onPointerUp(e) {
    if (!dragging) return;
    if (moved) maybeSwipeNavigate(e.clientX, e.clientY);
    dragging = false;
    stage.classList.remove('is-dragging');
    try { stage.releasePointerCapture(e.pointerId); } catch (_) { /* ignore */ }
  }

  function onWheel(e) {
    if (!open) return;
    e.preventDefault();
    if (e.ctrlKey || e.metaKey) {
      const factor = e.deltaY < 0 ? ZOOM_STEP : 1 / ZOOM_STEP;
      zoomBy(factor, e.clientX, e.clientY);
    } else {
      // plain wheel also zooms (common for image viewers)
      const factor = e.deltaY < 0 ? ZOOM_STEP : 1 / ZOOM_STEP;
      zoomBy(factor, e.clientX, e.clientY);
    }
  }

  function onDblClick(e) {
    e.preventDefault();
    toggleFitOrOne();
  }

  function touchDistance(touches) {
    const a = touches[0];
    const b = touches[1];
    const dx = a.clientX - b.clientX;
    const dy = a.clientY - b.clientY;
    return Math.hypot(dx, dy);
  }

  function onTouchStart(e) {
    if (e.touches.length === 2) {
      e.preventDefault();
      pinchActive = true;
      dragging = false;
      pinchStartDist = touchDistance(e.touches);
      pinchStartScale = scale;
      return;
    }
    if (e.touches.length === 1) {
      const now = Date.now();
      if (now - lastTapTime < 300) {
        e.preventDefault();
        toggleFitOrOne();
        lastTapTime = 0;
        return;
      }
      lastTapTime = now;
      dragging = true;
      moved = false;
      dragStartX = e.touches[0].clientX;
      dragStartY = e.touches[0].clientY;
      dragOriginTx = tx;
      dragOriginTy = ty;
      stage.classList.add('is-dragging');
    }
  }

  function onTouchMove(e) {
    if (pinchActive && e.touches.length === 2) {
      e.preventDefault();
      const dist = touchDistance(e.touches);
      if (pinchStartDist > 0) {
        const midX = (e.touches[0].clientX + e.touches[1].clientX) / 2;
        const midY = (e.touches[0].clientY + e.touches[1].clientY) / 2;
        setScale(pinchStartScale * (dist / pinchStartDist), midX, midY);
      }
      return;
    }
    if (dragging && e.touches.length === 1) {
      e.preventDefault();
      const dx = e.touches[0].clientX - dragStartX;
      const dy = e.touches[0].clientY - dragStartY;
      if (Math.abs(dx) > 2 || Math.abs(dy) > 2) moved = true;
      tx = dragOriginTx + dx;
      ty = dragOriginTy + dy;
      clampPan();
      applyTransform();
    }
  }

  // 適窗狀態下的快速橫滑 → 切換上一/下一張（縮放中維持平移語意）。
  // 以指標位移判斷：適窗時 clampPan 會把 tx 壓回 0，不能看 tx 差值。
  function maybeSwipeNavigate(endX, endY) {
    if (scale > fitScale * 1.05) return;
    var dx = endX - dragStartX;
    var dy = endY - dragStartY;
    if (Math.abs(dx) > 80 && Math.abs(dx) > Math.abs(dy) * 2) {
      moved = true;
      go(dx < 0 ? 1 : -1);
    } else {
      tx = dragOriginTx; // 未達門檻：回彈
      ty = dragOriginTy;
      applyTransform();
    }
  }

  function onTouchEnd(e) {
    if (e.touches.length < 2) pinchActive = false;
    if (e.touches.length === 0) {
      if (dragging && moved) maybeSwipeNavigate(e.changedTouches[0].clientX, e.changedTouches[0].clientY);
      dragging = false;
      stage.classList.remove('is-dragging');
    } else if (e.touches.length === 1) {
      dragging = true;
      dragStartX = e.touches[0].clientX;
      dragStartY = e.touches[0].clientY;
      dragOriginTx = tx;
      dragOriginTy = ty;
    }
  }

  function onKeyDown(e) {
    if (!open) return;
    if (e.key === 'Escape') {
      e.preventDefault();
      closeLightbox();
    } else if (e.key === 'ArrowLeft') {
      e.preventDefault();
      go(-1);
    } else if (e.key === 'ArrowRight') {
      e.preventDefault();
      go(1);
    } else if (e.key === '+' || e.key === '=') {
      e.preventDefault();
      zoomBy(ZOOM_STEP);
    } else if (e.key === '-' || e.key === '_') {
      e.preventDefault();
      zoomBy(1 / ZOOM_STEP);
    } else if (e.key === '0') {
      e.preventDefault();
      fitToViewport();
    }
  }

  function onDocClick(e) {
    const img = e.target.closest(IMG_SEL);
    if (!img || !document.body.contains(img)) return;
    if (root && root.contains(img)) return;
    e.preventDefault();
    openLightbox(img);
  }

  function onResize() {
    if (!open) return;
    fitScale = computeFitScale();
    if (scale <= fitScale * 1.02) {
      fitToViewport();
    } else {
      clampPan();
      applyTransform();
      updateResetLabel();
    }
  }

  document.addEventListener('click', onDocClick);
  document.addEventListener('keydown', onKeyDown);
  window.addEventListener('resize', onResize);

  W2E.openImageLightbox = openLightbox;
  W2E.closeImageLightbox = closeLightbox;
})();
  // ============================================================
  // 09b-para-track.js — 講經「段落跟播」
  //
  // 適用頁面：存在帶 data-start/data-end 的 .para-block 段落（books2ebook 依
  // audio_map3/<series>.json 於建置時注入）。整講播放（.qa-play）由
  // 08-qa-audio.js 提供，本模組透過其暴露的 W2E.qaAudio 介面掛接。
  //
  // 功能：
  //   1. 每個含段落時間的講次 h2 旁插入「段落跟播」文字 checkbox
  //      （localStorage
  //      paraTrackEnabled，預設 ON）。ON 時播放中依 audio.currentTime    //      高亮當前段落（.para-active，上一段不做任何視覺改變），並平滑捲動：
    //      目標 = min(當前段頂 − 22% 視窗高, 當前段頂 − 上一段高 − 24px)，
    //      再以「當前段頂 − 停留經文高 − 24px」為上限（經文置頂開啟時，
    //      使高亮段落永遠落在停留經文下方）。僅在段落切換時捲動。
  //   2. 跟播 ON 時點擊任一段落 → 播放所屬講次音檔並 seek 至該段起點，
  //      之後一路順播到底，不在段末自停。點擊 data-para-zero 的零長度段落
  //      （zero:true 或 start==end，本身沒有播放時間）則依文件順序找同講
  //      下一個可播放段落，從其起點開始；連續零長度段會一路略過，且不跨講。
  //      拖選文字、有反白選區，或點到段落內按鈕/連結時不觸發；**只有真的
  //      可點播的段落**才顯示手形游標——建立講次索引時逐段掛
  //      `.para-clickable`，CSS 據此上 pointer
  //      （body.para-track-on .para-block.para-clickable）。不跟播的段落
  //      （沒有時間／零長度標記、講尾已無下一段，或不屬於任何講次區段）
  //      保持文字游標，點了沒反應就不該掛手指頭。
  //   3. toggle 即時生效、不需重新載入；只操作 .para-active
  //      一個 class，不與搜尋高亮等其他模組衝突。
  //
  // 以具名 IIFE 隔離作用域（本檔被串接進共用的 DOMContentLoaded 函式中）。
  // ============================================================
  ;(function () {
    var PARA_SELECTOR = '.para-block[data-start], .para-block[data-para-zero]';
    var paras = Array.prototype.slice.call(
      document.querySelectorAll(PARA_SELECTOR)
    );
    if (!paras.length) return;
    if (!window.W2E || !W2E.qaAudio) return;

    var TRACK_KEY = 'paraTrackEnabled';
    var SCROLL_THROTTLE_MS = 250;
    var ZERO_CLICK_SCROLL_HOLD_MS = 800;

    var qa = W2E.qaAudio;
    var audio = qa.audio;

    function loadState(key, dflt) {
      try {
        var v = localStorage.getItem(key);
        return v == null ? dflt : v === '1';
      } catch (e) {
        return dflt;
      }
    }

    function saveState(key, val) {
      try { localStorage.setItem(key, val ? '1' : '0'); } catch (e) {}
    }

    var trackOn = loadState(TRACK_KEY, true);

    function isTrad() {
      return typeof isTraditionalChinesePage === 'function' && isTraditionalChinesePage();
    }

    function ptText(key, fallback) {
      if (typeof getI18nText === 'function') {
        return getI18nText(key, isTrad(), fallback, {});
      }
      return fallback;
    }

    // ---- 建立「講次 → 段落清單」索引 ----------------------------------
    // 講次 = 含 .qa-play 的 h2；其後直到下一個 h2 之間、且帶齊
    // data-start/data-end 的 .para-block 為該講段落（h3 小節不打斷歸屬）。
    //
    // ⚠️ 必須以「文件順序」走訪（TreeWalker），不可只掃 h2 的直接兄弟節點：
    // 09c 經文置頂自 2026-10 起由 books2ebook 建置期直接輸出
    // `.sutra-pin-group > .sutra-pin-host > .sutra-text.para-block` 包層，經文
    // 之後的講解段落因此是 h2 的**孫節點**。舊的 `h2.nextElementSibling` 掃描
    // 只認得第一段經文之前的那些直屬段落：四十二章 L1 只認 24/63 段（其餘段落在
    // 經文之後，落在包層內），L2–L14 一段都認不到 →「段落跟播」toggle 要麼只跟到
    // 一小截、要麼整個不出現。lengqie/liuzutanjing/lengyanjing 同一原因。
    var sections = [];          // [{btn, paras:[定時段], sequence:[定時／零長度段]}]
    var paraSection = new Map(); // el → section
    var playBtnByH2 = new Map(); // h2 → .qa-play（同一 h2 只認第一個鈕）
    Array.prototype.slice.call(
      document.querySelectorAll('h2 .qa-play')
    ).forEach(function (btn) {
      var h2 = btn.closest('h2');
      if (h2 && !playBtnByH2.has(h2)) playBtnByH2.set(h2, btn);
    });

    if (document.body && typeof document.createTreeWalker === 'function') {
      var walker = document.createTreeWalker(document.body, NodeFilter.SHOW_ELEMENT);
      var cur = null;
      while (walker.nextNode()) {
        var el = walker.currentNode;
        // 任何 h2 都是講次邊界：有播放鈕者開新講次，其餘（頁首「本章目录」等）
        // 結束前一講，與原本 nextElementSibling 掃描的語意一致。
        if (el.tagName === 'H2') {
          var btn = playBtnByH2.get(el);
          cur = btn ? { btn: btn, paras: [], sequence: [] } : null;
          if (cur) sections.push(cur);
          continue;
        }
        if (!cur || !el.classList || !el.classList.contains('para-block')) continue;
        if (el.hasAttribute('data-start') && el.hasAttribute('data-end')) {
          var s = parseFloat(el.getAttribute('data-start'));
          var e = parseFloat(el.getAttribute('data-end'));
          if (isFinite(s) && isFinite(e) && e > s) {
            var timed = { el: el, start: s, end: e };
            cur.paras.push(timed);
            // sequence 保持文件順序，供零長度段找「下一段」；paras 之後
            // 依音檔時間排序，專供播放中高亮定位，兩者不可混用。
            cur.sequence.push(timed);
          }
        } else if (el.hasAttribute('data-para-zero')) {
          cur.sequence.push({ el: el });
        }
      }
    }

    // 回傳點擊後實際要播放的定時段：一般段落是自己；零長度段則是
    // 文件順序中的下一個定時段。搜尋限制在同一 sec，講尾不會跨講。
    function clickTarget(sec, el) {
      var found = false;
      for (var i = 0; i < sec.sequence.length; i++) {
        var item = sec.sequence[i];
        if (!found) {
          if (item.el !== el) continue;
          found = true;
        }
        if (isFinite(item.start)) return item;
      }
      return null;
    }

    // 一段時間都沒對到的講次不建 toggle；段內依時間排序後才掛 paraSection
    sections = sections.filter(function (sec) { return sec.paras.length > 0; });
    sections.forEach(function (sec) {
      sec.paras.sort(function (a, b) { return a.start - b.start; });
      sec.paras.forEach(function (p, i) { p.trackIndex = i; });
      sec.sequence.forEach(function (item) {
        paraSection.set(item.el, sec);
        // `.para-clickable` = 手形游標的唯一依據：一般定時段可播自己；
        // 零長度段只有在同講後面找得到定時段時才可點。不可改回
        // `.para-block[data-start]`：有時間不代表已歸屬可播放講次。
        if (clickTarget(sec, item.el)) item.el.classList.add('para-clickable');
      });
    });
    if (!sections.length) return;

    // ---- 講次 h2 旁的「段落跟播」toggle -------------------------------
    // 文字 checkbox（取代舊 🎯 純圖示按鈕，好理解用途）：
    // <label class="para-track-toggle"><input type="checkbox"><span>段落跟播</span></label>
    var toggleLabel = ptText('paraTrack.toggle', '段落跟播');
    var toggles = [];
    sections.forEach(function (sec) {
      var t = document.createElement('label');
      t.className = 'para-track-toggle';
      t.title = toggleLabel;
      var box = document.createElement('input');
      box.type = 'checkbox';
      box.checked = trackOn;
      box.setAttribute('aria-label', toggleLabel);
      var txt = document.createElement('span');
      txt.textContent = toggleLabel;
      t.appendChild(box);
      t.appendChild(txt);
      sec.btn.parentNode.insertBefore(t, sec.btn.nextSibling);
      toggles.push(t);
      box.addEventListener('change', function () {
        trackOn = box.checked;
        saveState(TRACK_KEY, trackOn);
        syncToggleUI();
        if (!trackOn) {
          clickScrollHold = null;
          clearParaClasses();
        }
      });
    });

    function syncToggleUI() {
      toggles.forEach(function (t) {
        t.classList.toggle('on', trackOn);
        t.setAttribute('aria-pressed', trackOn ? 'true' : 'false');
        var box = t.querySelector('input[type="checkbox"]');
        if (box && box.checked !== trackOn) box.checked = trackOn;
      });
      // 跟播開關同步到 body，供 CSS 把可點播段落切成手形游標
      if (document.body) document.body.classList.toggle('para-track-on', trackOn);
    }

    syncToggleUI();

    // ---- 段落高亮與捲動 -----------------------------------------------
    var activePara = null;   // 目前高亮的段落元素
    var prevPara = null;     // 上一段（僅供捲動定位保留可見，不做視覺改變）
    var clickScrollHold = null; // 零長度點擊後，平滑捲動期間擋掉舊時間事件

    function clearParaClasses() {
      if (activePara) activePara.classList.remove('para-active');
      if (prevPara) prevPara.classList.remove('para-prev');
      activePara = null;
      prevPara = null;
    }

    function setActivePara(el, prevEl) {
      if (el === activePara) return;
      clearParaClasses();
      activePara = el;
      prevPara = prevEl || null;
      el.classList.add('para-active');
      if (prevPara) prevPara.classList.add('para-prev');
      scrollToPara(el, prevEl);
    }

    function scrollToPara(el, prevEl) {
      // 目標：當前段頂停在視窗上方約 1/4；若上一段存在，保留其底部貼近
      // 視窗頂端可見（取較小 scrollTop，即「頂 − 上一段高 − 24px」錨點）。
      var y = el.getBoundingClientRect().top + window.pageYOffset;
      var target = y - window.innerHeight * 0.22;
      if (prevEl) {
        var prevH = prevEl.getBoundingClientRect().height;
        target = Math.min(target, y - prevH - 24);
      }
      // 經文置頂（09c-sutra-pin）：目標段落所在的 sticky 群經文捲動後會停在
      // 視窗頂（top:0、佔高 reserve），捲動上限取「段頂 − reserve − 24px」，
      // 確保高亮段落捲動後永遠落在停留經文下方、不被蓋住。
      if (window.W2E && W2E.sutraPin && W2E.sutraPin.reserveFor) {
        var reserve = W2E.sutraPin.reserveFor(el);
        if (reserve > 0) target = Math.min(target, y - reserve - 24);
      }
      window.scrollTo({ top: Math.max(0, target), behavior: 'smooth' });
    }

    function findSectionByButton(btn) {
      if (!btn) return null;
      for (var i = 0; i < sections.length; i++) {
        if (sections[i].btn === btn) return sections[i];
      }
      return null;
    }

    function sectionIndexOf(sec, time) {
      // 回傳 time 所在的段落 index；落在兩段之間時取下一段的上一段（-1=尚未到首段）
      var list = sec.paras;
      if (time < list[0].start) return -1;
      for (var i = list.length - 1; i >= 0; i--) {
        if (list[i].start <= time) return i;
      }
      return -1;
    }

    function updateTracking() {
      // 零長度點擊已明確選定下一個有聲段。剛 seek／切換音檔時，瀏覽器
      // 可能先送一個仍帶舊 currentTime 的 timeupdate；若照它重算，會在
      // 平滑捲動途中把目標改回前段。只在此短暫窗口內保住點擊目標，
      // 逾時、換講或關閉跟播後立即恢復一般時間追蹤。
      if (clickScrollHold) {
        if (trackOn && Date.now() < clickScrollHold.until &&
            qa.getActiveButton() === clickScrollHold.btn) return;
        clickScrollHold = null;
      }
      var sec = findSectionByButton(qa.getActiveButton());
      if (!sec) { clearParaClasses(); return; }
      var idx = sectionIndexOf(sec, audio.currentTime);
      if (idx < 0) { clearParaClasses(); return; }
      var cur = sec.paras[idx];
      setActivePara(cur.el, idx > 0 ? sec.paras[idx - 1].el : null);
    }

    // ---- timeupdate：節流的高亮跟播 -------------------------------------
    var lastTrackTs = 0;
    audio.addEventListener('timeupdate', function () {
      if (!trackOn || audio.paused) return;
      var now = Date.now();
      if (now - lastTrackTs < SCROLL_THROTTLE_MS) return;
      lastTrackTs = now;
      updateTracking();
    });
    // 切換講次（點章節喇叭）→ 清掉段落高亮，等 timeupdate 重新定位
    sections.forEach(function (sec) {
      sec.btn.addEventListener('click', function () {
        if (!trackOn) return;
        // 章節鈕播放從頭開始：清掉前一段落高亮，等 timeupdate 重新定位
        clickScrollHold = null;
        clearParaClasses();
      });
    });

    // ---- 點段落即播（僅跟播 ON 時） ------------------------------------
    // 誤觸排除：拖選文字（按下/放開距離過大或放開時有反白選區）、
    // 點到段落內的互動元件（⋯ 按鈕列、書籤標識、連結、按鈕）都不觸發播放。
    var downPos = null;
    document.addEventListener('mousedown', function (e) {
      if (!trackOn) { downPos = null; return; }
      downPos = (e.target && e.target.closest && e.target.closest(PARA_SELECTOR))
        ? { x: e.clientX, y: e.clientY }
        : null;
    }, true);
    document.addEventListener('click', function (e) {
      if (!trackOn) return;
      var el = e.target && e.target.closest
        ? e.target.closest(PARA_SELECTOR)
        : null;
      if (!el) return;
      // 段落內的操作元件：交給各自的處理，不觸發播放
      if (e.target.closest('.qa-actions, .bookmark-indicator, a, button')) return;
      // 拖選：按下與放開距離超過 8px，視為選取操作
      if (downPos) {
        var dx = e.clientX - downPos.x;
        var dy = e.clientY - downPos.y;
        if (dx * dx + dy * dy > 64) return;
      }
      // 放開時有反白選區：視為選取文字，不播放
      try {
        var sel = window.getSelection();
        if (sel && !sel.isCollapsed && String(sel).length > 0) return;
      } catch (err) { /* 取不到選區時照常走播放流程 */ }
      var sec = paraSection.get(el);
      if (!sec) return;
      var target = clickTarget(sec, el);
      if (!target) return;
      var start = target.start;
      var zeroClick = target.el !== el;
      clickScrollHold = zeroClick ? {
        btn: sec.btn, until: Date.now() + ZERO_CLICK_SCROLL_HOLD_MS
      } : null;

      function doSeek() { qa.seekAbs(start); }

      if (qa.getActiveButton() !== sec.btn) {
        // 換講：qa.play 會在 loadedmetadata 時 seek 回 0，故我們的 seek
        // 註冊在其後（once），確保最後停在段落起點
        qa.play(sec.btn);
        if (audio.readyState >= 1) {
          doSeek();
        } else {
          audio.addEventListener('loadedmetadata', doSeek, { once: true });
        }
      } else {
        doSeek();
        if (audio.paused) {
          var p = audio.play();
          if (p && p.catch) p.catch(function () {});
        }
      }
      // 立即回饋高亮（不等 timeupdate）。零長度段必須只對齊實際開播段，
      // 不可沿用「保留前一個有聲段」的 prevEl：前一有聲段與目標之間夾著
      // 被點擊的零長度段，保留前段會把它一起捲回視窗頂附近，看起來像
      // 平滑捲動到目標後又返回原段。一般段落點擊仍保留原有定位行為。
      var idx = target.trackIndex;
      var previous = !zeroClick && idx > 0 ? sec.paras[idx - 1].el : null;
      setActivePara(target.el, previous);
    });
  })();
  // ============================================================
  // 09c-sutra-pin.js — 講經「經文置頂」（原經文原尺寸停留）
  //
  // 適用頁面：章節內含 .sutra-text 原經文（quote 區塊，講經系列與坐禅2）。
  // 向下捲動時，把「即將捲出視窗頂」的那段原經文停在視窗最上方，呈現
  // 「畫面繼續捲動、上方經文段落卻停留」的閱讀效果（Confluence 固定表頭
  // 概念）；不管有沒有開啟段落跟播都會生效。
  //
  // 例外：body.no-sutra-pin（books2ebook 對成書 PDF 轉檔的書——金剛經
  // 心經／圓覺經——依書籍設定輸出）整頁不提供置頂：這兩本的經文區塊
  // 只用於樣式與搜尋錨點，建置期不輸出包層，本模組連 runtime 後備
  // 包法也一併跳過（沒有 toggle、沒有 sticky、沒有讓位高度）。
  //
  // 做法：原生 position: sticky——停留中的經文就是原版經文本身，原尺寸、
  // 原樣式、無白邊；講解段落從它下方滑過。
  //
  //   1. 為每段經文包一層 .sutra-pin-host（只包層、不搬動順序，sticky 的
  //      定位單位），09b-para-track 以 nextElementSibling 掃描段落的邏輯
  //      照常運作（.para-block 節點不變）。
  //      2026-10 起講經系列由 books2ebook 在建置期直接輸出 host/group
  //      包層；本模組偵測到既有包層即沿用（host 偵測見程式碼、group 偵測
  //      見「包 sticky 群」段落），runtime 包法僅作為未包層頁面的後備。
  //      建置期的包層會讓**連續多段經文共用同一個 host**（原書常把一段
  //      經文縮排切成數段；若各包一 host，sticky 的活動範圍就只剩經文
  //      自身高度 → 等於沒有置頂效果），故 host 需去重、量測需量 host
  //      整體高度（見 measureGroups / reserveFor）。
  //      **例外**：章首「全文經文」（.sutra-full）絕不置頂——不進本模組
  //      的經文清單、不包 host/group（見下方 sutras 選取器的說明）。
  //   2. 再以「經文 → 邊界元素」為範圍包 .sutra-pin-group：邊界 = 下一段
  //      經文、任何 h1–h6（章節名/品名小節名）、任何圖片（figure/img），
  //      取文件順序最先者；章節尾（下一個 h2）之前若無這些邊界就到章節尾
  //      為止。sticky 的移動範圍被限制在 group 內，因此停留中的經文天生
  //      不可能蓋住下一段經文、章節名或圖片——會遮住之前就先讓位（歸位
  //      隨畫面捲走），正好呈現「永遠是最後看到的一段經文停留」。
  //   3. 過長（> 45% 視窗高，接近滿版）的經文整段不停留（.sutra-pin-tall
  //      → position: static）：停留中的經文會蓋住其後講解，經文若高到
  //      接近或超過整個畫面，就沒空間讀講解，該段一律放棄置頂。
  //   4. 「經文置頂」toggle（講次 h2 旁，localStorage sutraPinEnabled，
  //      預設 ON；關閉時 body.sutra-pin-off → 全部照常捲動）。
  //   5. 錨點跳轉讓位：把「本群經文停留時的高度 + 間隙」寫成群的
  //      --w2e-pin-reserve（04c-qa-audio.css 據此設 .para-block/標題的
  //      scroll-margin-top），使所有把目標對齊視窗頂的跳轉（外部連結、
  //      章節錨點、浮動目錄、書籤、.toc-count 直跳、?q= 搜尋結果）都會
  //      停在停留經文「下方」，不會被蓋住。經文高度隨字級/版面變化，
  //      故與過長判定一起在 scheduleTallCheck 重算。
  //   6. 另以 body.sutra-pin-suppress 在 hashchange／帶 hash 載入／
  //      程式化 scrollIntoView 時短路暫停停留，避免蓋住跳轉目標；
  //      09b 跟播捲動前可呼叫 W2E.sutraPin.reserveFor(el) 取得停留經文
  //      高度作為捲動上限（當前段頂 − 經文高 − 24px），使高亮段落永遠
  //      落在停留經文下方、不被蓋住。
  //
  // 以具名 IIFE 隔離作用域（本檔被串接進共用的 DOMContentLoaded 函式中）。
  // ============================================================
  ;(function () {
    if (typeof isIndexPage === 'function' && isIndexPage()) return;

    // 成書 PDF 轉檔的書（金剛經 心經／圓覺經）不提供經文置頂：books2ebook
    // 對 sutra_pin=False 的書在 <body> 輸出 no-sutra-pin。此處直接整頁
    // 返回——runtime 後備包法（把 .sutra-text 包進 host/group）對這些
    // 頁面同樣不做，否則建置期省下的包層會在這裡被補回來。
    if (document.body && document.body.classList &&
        document.body.classList.contains('no-sutra-pin')) return;

    // 章首「全文經文」（.sutra-full）：books2ebook 建置期對「文字以章標題
    // 開頭」的經文塊（例：《四十二章經》每章開頭的整章經文）加的標記。
    // 它是章首引文、不是正在講解的經文段，**絕不置頂**——建置期不包
    // host/group，此處從經文清單排除（後備包法遍歷的正是這份清單，故
    // runtime 也不會把它包進去）。否則它會與緊接的第一句重引經文一起
    // 停在視窗頂（或自成一 host，在章首講解捲動時整段全文佔住畫面）。
    var sutras = Array.prototype.slice.call(
      document.querySelectorAll('.sutra-text:not(.sutra-full)')
    );
    if (!sutras.length || !document.body) return;

    var PIN_KEY = 'sutraPinEnabled';
    // 經文高 > 55% 視窗高 → 不停留（至少留 45% 畫面讀講解）
    // 2026-09 由 0.45 提高：閱讀設定的預設字級 16→20px 後，同一段經文的行高
    // 多了 25%，45% 門檻等於把「可停留的經文長度」從約 16 行砍到 13 行，
    // 常見的段落長度會突然不再置頂。55% 讓原本的停留體驗回來。
    var TALL_RATIO = 0.55;
    // 錨點讓位時，目標段落頂端與停留經文底端之間留的白（避免緊貼）
    var RESERVE_GAP = 16;

    function loadState(key, dflt) {
      try {
        var v = localStorage.getItem(key);
        return v == null ? dflt : v === '1';
      } catch (e) {
        return dflt;
      }
    }

    function saveState(key, val) {
      try { localStorage.setItem(key, val ? '1' : '0'); } catch (e) {}
    }

    var pinOn = loadState(PIN_KEY, true);

    function isTrad() {
      return typeof isTraditionalChinesePage === 'function' && isTraditionalChinesePage();
    }

    function spText(key, fallback) {
      if (typeof getI18nText === 'function') {
        return getI18nText(key, isTrad(), fallback, {});
      }
      return fallback;
    }

    function isBefore(a, b) {
      return !!(a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING);
    }

    // el 在 container 的直接子層祖先（el 位於 container 子樹內時才有值）
    function topLevelWithin(el, container) {
      while (el && el.parentNode !== container) el = el.parentNode;
      return el && el.parentNode === container ? el : null;
    }

    // ---- 為每段經文包 host（只包層，不改變 DOM 順序）-------------------
    // hostOf[i] = 第 i 段經文所屬的 host；hosts = 去重後的 host 清單。
    // 建置期（books2ebook）輸出的包層會讓**連續多段經文共用同一個 host**
    // （一段經文常被原書縮排切成數段，若各包一 host，sticky 的活動範圍就
    // 只剩經文自身高度 → 等於沒有置頂效果），故 host 必須去重、量測時
    // 量「host 整體高度」而非第一段經文。
    var hostOf = [];
    var hosts = [];
    sutras.forEach(function (s) {
      var parent = s.parentNode;
      if (!parent) { hostOf.push(null); return; }
      var host;
      if (parent.classList && parent.classList.contains('sutra-pin-host')) {
        host = parent;
      } else {
        host = document.createElement('div');
        host.className = 'sutra-pin-host';
        parent.insertBefore(host, s);
        host.appendChild(s);
      }
      hostOf.push(host);
      if (hosts.indexOf(host) === -1) hosts.push(host);
    });
    if (!hosts.length) return;

    // ---- 包 sticky 群：經文 → 下一邊界 ----------------------------------
    // 邊界（文件順序取最先者）：下一段經文的 host、h1–h6 章節名/小節名、
    // figure/img 圖片。sticky 範圍被限制在群內 → 停留中的經文永遠蓋不到
    // 這些元素（群底緣最多貼齊邊界頂緣）。指標依文件順序單向推進，O(n)。
    // 2026-10 起講經系列頁面由 books2ebook 在建置期直接輸出
    // .sutra-pin-group / .sutra-pin-host（結構靜態已知）；此處偵測到既有
    // 包層即沿用、跳過 DOM 手術——長文啟動不再插入/搬移近全頁的節點
    // （楞伽經 1482 群 ≈ 3000 次節點移動）。runtime 包法保留作為
    // 未包層頁面（舊產物/其他來源）的後備。
    var BOUNDARY_SEL = 'h1,h2,h3,h4,h5,h6,img,figure';
    var boundaries = Array.prototype.slice.call(
      document.body.querySelectorAll(BOUNDARY_SEL)
    );
    var bPtr = 0;
    var groups = [];
    sutras.forEach(function (s, i) {
      var host = hostOf[i];
      if (!host) return;
      var parent = host.parentNode;
      // 建置期包層：host 的父層已是群 → 直接採用，本段免手術
      if (parent.classList && parent.classList.contains('sutra-pin-group')) {
        if (groups.indexOf(parent) === -1) groups.push(parent);
        return;
      }
      var group = document.createElement('div');
      group.className = 'sutra-pin-group';

      // 推進邊界指標到本經文之後，取第一個 h/img 邊界
      while (bPtr < boundaries.length &&
             !isBefore(s, boundaries[bPtr])) bPtr++;
      var endEl = null;
      for (var k = bPtr; k < boundaries.length; k++) {
        var b = boundaries[k];
        if (!isBefore(s, b)) continue;
        if (host.contains(b)) continue;
        endEl = b;
        break;
      }

      // 候選收尾點（映射到本經文父節點的直接子層）：下一段經文的 host、
      // 第一個 h/img 邊界；取文件順序最前者為群尾。
      var cands = [];
      if (hostOf[i + 1]) {
        var nh = topLevelWithin(hostOf[i + 1], parent);
        if (nh && nh !== host && isBefore(host, nh)) cands.push(nh);
      }
      if (endEl) {
        var eh = topLevelWithin(endEl, parent);
        if (eh && eh !== host && isBefore(host, eh)) cands.push(eh);
      }
      var endRef = null;
      for (var c = 0; c < cands.length; c++) {
        if (!endRef || isBefore(cands[c], endRef)) endRef = cands[c];
      }

      // 群佔據經文原位（不能插在邊界處，否則經文會被搬到講解後面）；
      // 再把 host 之後、群尾之前的兄弟節點依序搬進群（不改變順序）
      parent.insertBefore(group, host);
      group.appendChild(host);
      while (group.nextElementSibling && group.nextElementSibling !== endRef) {
        group.appendChild(group.nextElementSibling);
      }
      groups.push(group);
    });

    // ---- 章節（h2）→ 群清單（用於 toggle 放置與跨章節自然失效）----------
    var sections = [];          // [{h2, groups: [Element]}]
    var pre = { h2: null, groups: [] };
    var cur = null;
    Array.prototype.slice.call(
      document.body.querySelectorAll('h2, .sutra-pin-group')
    ).forEach(function (el) {
      if (el.tagName === 'H2') {
        cur = { h2: el, groups: [] };
        sections.push(cur);
      } else if (cur) {
        cur.groups.push(el);
      } else {
        pre.groups.push(el);
      }
    });
    if (pre.groups.length) sections.unshift(pre);

    // ---- 過長經文不停留 + 錨點讓位高度 ----------------------------------
    // 停留中的經文天生會蓋住其後講解（sticky 本質）；經文若高到接近或超過
    // 整個畫面，停留後幾乎沒有空間讀講解，該段就放棄置頂。
    // 同時把「經文高 + 間隙」寫進群的 --w2e-pin-reserve：CSS 用它當群內
    // 目標（段落 / 標題 / label）的 scroll-margin-top，讓所有把目標對齊
    // 視窗頂的跳轉都停在停留經文下方。停用置頂（.sutra-pin-tall）或用
    // toggle 關閉置頂時歸零（此值為 inline style，樣式表覆寫無效，故
    // syncToggleUI 會觸發重算）。
    //
    // 長文啟動效能（2026-10）：量測改為「接近視窗才量」——
    //   · measuredGroups 記錄已量過的群；resize／字型／閱讀設定變化與
    //     toggle 重算只掃這些群，不再每次全頁（楞伽經 1482 群）掃一遍。
    //   · 未量過的群交 IntersectionObserver：進入視窗前緣（rootMargin
    //     100px）時量一次即退訂。此時經文已被 content-visibility 真實
    //     render，量到的是實際高度——舊版啟動即全量掃，視窗外群量到的
    //     全是 contain-intrinsic-size 的 240px 佔位值，讓位高度初始
    //     並不準；量過後 `contain-intrinsic-size: auto` 會記住實際高度，
    //     之後的觸發重算即使該群已捻出視窗也能量到正確值。
    //   · 未量群維持 CSS 預設 --w2e-pin-reserve: 0px（04c-qa-audio.css），
    //     行為與無經文置頂的頁面一致；錨點跳轉的路徑由 reserveFor()
    //     即時量測（目標必然已在視窗內、經文已 render）。
    //   · 讀寫分批：先讀完本批所有高度、再一次寫 class/inline style，
    //     避免逐群 read→write 交錯連續觸發 reflow（layout thrashing）。
    var measuredGroups = [];

    function measureGroups(list) {
      if (!list || !list.length) return;
      var vh = window.innerHeight;
      if (!vh) return;
      var heights = [];
      for (var i = 0; i < list.length; i++) {
        // 量「host 整體高度」：一個 host 可能含多段經文（建置期把連續經文
        // 併進同一 host），只量第一段會嚴重低估，導致過長判定失準、
        // 讓位高度（--w2e-pin-reserve）不足，目標段落會被停留經文蓋住。
        var host = list[i].firstElementChild;
        heights.push(host ? host.offsetHeight : null);
      }
      for (var j = 0; j < list.length; j++) {
        var h = heights[j];
        if (h == null) continue;
        var g = list[j];
        var tall = h > vh * TALL_RATIO;
        g.classList.toggle('sutra-pin-tall', tall);
        g.style.setProperty('--w2e-pin-reserve',
                            (!pinOn || tall) ? '0px' : (h + RESERVE_GAP) + 'px');
        if (measuredGroups.indexOf(g) === -1) measuredGroups.push(g);
      }
    }

    function applyTallClasses() {
      measureGroups(measuredGroups);
    }

    // 未量群：進入視窗前緣量一次即退訂（尺寸其後的變化由下方
    // ResizeObserver / resize / style 觸發 applyTallClasses 重算）
    if (window.IntersectionObserver) {
      var groupObserver = new IntersectionObserver(function (entries) {
        var pending = [];
        entries.forEach(function (en) {
          if (!en.isIntersecting) return;
          groupObserver.unobserve(en.target);
          pending.push(en.target);
        });
        measureGroups(pending);
      }, { rootMargin: '100px 0px' });
      groups.forEach(function (g) { groupObserver.observe(g); });
    } else {
      // 無 IO 支援：退回全量（行為同舊版）
      measureGroups(groups);
    }

    // 經文高度會隨閱讀設定（字級／行距／版面寬）、視窗縮放、字型或圖片載入
    // 而改變。若只在載入時量一次，使用者把字級調大後，原本不算高的經文可能
    // 變成接近滿版卻仍卡在置頂狀態（蓋住講解）；因此任何尺寸變化都重新量測
    // （重算範圍＝已量過的群，見 measureGroups 註解）。
    var tallScheduled = false;
    function scheduleTallCheck() {
      if (tallScheduled) return;
      tallScheduled = true;
      var run = function () { tallScheduled = false; applyTallClasses(); };
      if (window.requestAnimationFrame) window.requestAnimationFrame(run);
      else setTimeout(run, 50);
    }

    window.addEventListener('resize', scheduleTallCheck);
    window.addEventListener('orientationchange', scheduleTallCheck);
    window.addEventListener('load', scheduleTallCheck);
    if (window.ResizeObserver) {
      var tallObserver = new ResizeObserver(scheduleTallCheck);
      sutras.forEach(function (s) { tallObserver.observe(s); });
    }
    // 閱讀設定以 inline style 套在 <html>/<body> 上（--line-height、font-size、
    // max-width）：一起監看，變化時補一次量測。
    if (window.MutationObserver) {
      var tallStyleObserver = new MutationObserver(scheduleTallCheck);
      [document.documentElement, document.body].forEach(function (el) {
        if (el) tallStyleObserver.observe(el, {
          attributes: true, attributeFilter: ['style']
        });
      });
    }
    if (document.fonts && document.fonts.ready && document.fonts.ready.then) {
      document.fonts.ready.then(scheduleTallCheck);
    }

    // ---- 「經文置頂」toggle（講次 h2 旁，樣式沿用段落跟播）--------------
    var toggles = [];
    var toggleLabel = spText('sutraPin.toggle', '經文置頂');
    sections.forEach(function (sec) {
      if (!sec.h2 || !sec.groups.length) return;
      var t = document.createElement('label');
      t.className = 'sutra-pin-toggle';
      t.title = toggleLabel;
      var box = document.createElement('input');
      box.type = 'checkbox';
      box.checked = pinOn;
      box.setAttribute('aria-label', toggleLabel);
      var txt = document.createElement('span');
      txt.textContent = toggleLabel;
      t.appendChild(box);
      t.appendChild(txt);
      // 插入順序：排在「段落跟播」toggle 之後（無則排在 .qa-play 之後）
      var play = sec.h2.querySelector('.qa-play');
      var track = sec.h2.querySelector('.para-track-toggle');
      if (track) track.parentNode.insertBefore(t, track.nextSibling);
      else if (play) play.parentNode.insertBefore(t, play.nextSibling);
      else sec.h2.appendChild(t);
      toggles.push(t);
      box.addEventListener('change', function () {
        pinOn = box.checked;
        saveState(PIN_KEY, pinOn);
        syncToggleUI();
      });
    });

    function syncToggleUI() {
      if (document.body) {
        document.body.classList.toggle('sutra-pin-off', !pinOn);
      }
      toggles.forEach(function (t) {
        t.classList.toggle('on', pinOn);
        t.setAttribute('aria-pressed', pinOn ? 'true' : 'false');
        var box = t.querySelector('input[type="checkbox"]');
        if (box && box.checked !== pinOn) box.checked = pinOn;
      });
      // 讓位高度是 inline style（優先級高於樣式表），關閉置頂時必須重算
      scheduleTallCheck();
    }

    syncToggleUI();

    // ---- 錨點跳轉保護：短暫停停留，避免蓋住跳轉目標 ----------------------
    var suppressTimer = null;
    function suppressPin(ms) {
      if (!document.body) return;
      document.body.classList.add('sutra-pin-suppress');
      if (suppressTimer) clearTimeout(suppressTimer);
      suppressTimer = setTimeout(function () {
        document.body.classList.remove('sutra-pin-suppress');
        suppressTimer = null;
      }, ms || 450);
    }

    // 攔截 scrollIntoView：目錄/搜尋/書籤的程式化捲動先停停留再捲
    // （否則捲動目標會被停留中的經文蓋住）
    var origScrollIntoView = Element.prototype.scrollIntoView;
    if (origScrollIntoView) {
      Element.prototype.scrollIntoView = function () {
        suppressPin(600);
        return origScrollIntoView.apply(this, arguments);
      };
    }
    window.addEventListener('hashchange', function () { suppressPin(600); });
    // 帶錨點載入：目標會停在視窗最頂
    if (location.hash) suppressPin(800);

    // 視窗頂 → 目標之間要留的高度（= 停留經文高度 + 間隙）。
    // 逐群寫在群的 --w2e-pin-reserve（CSS 端轉成 scroll-margin-top）；
    // 09b 跟播與 03d 錨點讓位直接呼叫本函式，兩者用同一個數字。
    // 置頂關閉或該經文過長（不會停留）時回 0。
    function reserveFor(el) {
      if (!pinOn || !el || !el.closest) return 0;
      var g = el.closest('.sutra-pin-group');
      if (!g || g.classList.contains('sutra-pin-tall')) return 0;
      // 與 measureGroups 一致：量 host 整體高度（host 可能含多段經文）
      var host = g.firstElementChild;
      return host ? host.offsetHeight + RESERVE_GAP : 0;
    }

    // ---- 對外介面 ------------------------------------------------------
    window.W2E = window.W2E || {};
    window.W2E.sutraPin = {
      // 09b 跟播捲動前呼叫；03d 帶錨點載入時據此決定對齊方式
      reserveFor: reserveFor,
      isEnabled: function () { return pinOn; }
    };
  })();
// ============================================================
// 10-search-return.js — 搜尋狀態快照/還原 + 簡繁切換原位恢復
//
// 兩端配合（都在本 bundle 內）：
//   ① index 頁：搜尋／分頁／捲動時把 {q, scope, displayed, scrollY}
//      存進 sessionStorage（per-tab），restoreSearchFromHash（01e）回來時
//      一併還原「已顯示筆數」與「捲動位置」。
//   ② 簡繁切換原位恢復：/lang-switch.js 在 ebook 雙頁跳轉前寫入
//      sessionStorage('w2e:langjump') = {id, frac}；本模組偵測到後直接
//      還原（優先同 id 錨點，其次比例），讀完即清。
// ============================================================

// 搜尋狀態快照鍵（sessionStorage：關閉分頁即失效，不同分頁互不干擾）
var W2E_SEARCH_SNAPSHOT_KEY = 'w2eSearchSnapshot';

// 讀取快照；解析失敗視同無快照
function readSearchSnapshot() {
  try {
    var raw = sessionStorage.getItem(W2E_SEARCH_SNAPSHOT_KEY);
    return raw ? JSON.parse(raw) : null;
  } catch (e) {
    return null;
  }
}

// 寫入快照（q 為空字串時直接移除鍵）
function writeSearchSnapshot(state) {
  try {
    if (state && state.q && String(state.q).trim()) {
      sessionStorage.setItem(W2E_SEARCH_SNAPSHOT_KEY, JSON.stringify(state));
    } else {
      sessionStorage.removeItem(W2E_SEARCH_SNAPSHOT_KEY);
    }
  } catch (e) { /* 隱私模式等；忽略 */ }
}

// ------------------------------------------------------------
// index 頁：持續記錄 {q, scope, displayed, scrollY}
// ------------------------------------------------------------

// 由目前 UI 狀態組快照並寫入 sessionStorage
function captureSearchSnapshot() {
  if (!isIndexPage()) return;
  var input = document.getElementById('search-input');
  if (!input) return;
  var q = (input.value || '').trim();
  if (!q || q.length < 2) return; // 無有效查詢就不留快照
  writeSearchSnapshot({
    q: q,
    scope: (typeof searchScope !== 'undefined' && searchScope) || 'both',
    displayed: (typeof displayedResultsCount !== 'undefined') ? displayedResultsCount : 0,
    scrollY: Math.round(window.scrollY || 0)
  });
}

// index 頁啟動：接上持續快照（節流）
function initSearchSnapshotCapture() {
  if (!isIndexPage()) return;

  var lastWrite = 0;
  function throttledCapture() {
    var now = Date.now();
    if (now - lastWrite < 400) return;
    lastWrite = now;
    captureSearchSnapshot();
  }

  window.addEventListener('scroll', throttledCapture, { passive: true });
  window.addEventListener('pagehide', captureSearchSnapshot);

  // 分頁「顯示更多／全部」改變 displayedResultsCount → 立即快照
  ['search-load-more', 'search-load-all', 'search-load-more-bottom', 'search-load-all-bottom'].forEach(function (id) {
    var btn = document.getElementById(id);
    if (btn) btn.addEventListener('click', function () { setTimeout(captureSearchSnapshot, 0); });
  });
}

// ------------------------------------------------------------
// index 頁：還原捲動位置（01e 的 restoreSearchFromHash 呼叫）
// ------------------------------------------------------------

// 還原上次離開時的捲動位置；targetY 明確傳入，不重讀快照（避免還原途中
// 自己的 scroll 快照蓋寫目標值造成追逐迴圈）
function restoreSearchScroll(targetY) {
  if (typeof targetY !== 'number' || targetY <= 0) {
    var snap = readSearchSnapshot();
    if (!snap || typeof snap.scrollY !== 'number' || snap.scrollY <= 0) return;
    targetY = snap.scrollY;
  }

  var tries = 0;
  var maxTries = 20; // 最多約 2 秒；版面（字型/圖片）就緒後停
  var timer = setInterval(function () {
    tries++;
    // 查詢已變更（使用者自己改了關鍵字）→ 放棄舊位置
    var input = document.getElementById('search-input');
    var q = input ? (input.value || '').trim() : '';
    if (!q || q.length < 2) {
      clearInterval(timer);
      return;
    }
    window.scrollTo(0, targetY);
    var settled = (Math.abs(window.scrollY - targetY) < 4) || tries >= maxTries;
    if (settled) clearInterval(timer);
  }, 100);
}

// ------------------------------------------------------------
// 「回到搜尋結果」浮動按鈕已於 2026-09 移除（行為依賴 sessionStorage
// 快照跨分頁複製，在 noopener 新分頁下多數情況拿不到快照、出現時機不穩）。
// 保留 index 頁的搜尋狀態快照：使用者直接用瀏覽器返回/回到 index 時
// 仍由 01e 的 restoreSearchFromHash 還原查詢與捲動位置。
// ------------------------------------------------------------

// ------------------------------------------------------------
// 簡繁切換原位恢復（原 11-reading-resume.js 的 ②；該模組已移除）
//
// /lang-switch.js 在 ebook 雙頁跳轉前寫入 sessionStorage('w2e:langjump')
// = {id, frac}：本端偵測到後直接還原（優先同 id 錨點，其次比例），讀完即清。
// 總目錄頁只有目錄沒有正文，也照樣消化（避免標記外溢到下一頁）。
// ------------------------------------------------------------
function scrollToFraction(frac) {
  var doc = document.documentElement;
  var total = doc.scrollHeight - window.innerHeight;
  if (total <= 0) return;
  window.scrollTo(0, Math.round(frac * total));
}

function tryLangJumpRestore() {
  var raw = null;
  try { raw = sessionStorage.getItem('w2e:langjump'); } catch (e) { return false; }
  if (!raw) return false;
  try { sessionStorage.removeItem('w2e:langjump'); } catch (e) {}
  var info = null;
  try { info = JSON.parse(raw); } catch (e) { return false; }
  if (!info) return false;
  setTimeout(function () {
    var el = info.id && document.getElementById(info.id);
    if (el) {
      el.scrollIntoView({ block: 'start' });
    } else if (typeof info.frac === 'number' && info.frac > 0) {
      scrollToFraction(info.frac);
    }
  }, 60);
  return true;
}

tryLangJumpRestore();

initSearchSnapshotCapture();
// ============================================================
// 13-player-persist.js — 音檔播放跨頁持續性
//
// 靜態站無法讓 <audio> 跨頁存活；改以「狀態快照 → 喚回播放」：
//   ① 播放中每 3 秒與離頁前，把 {src, 進度秒, 檔名, 頁面, 段落錨點}
//      快照到 sessionStorage('w2e:playerState')（08 播放器的狀態經
//      W2E.qaAudio 讀取）。
//   ② 任何頁面載入後若有 12 小時內的快照，左下角浮出續播膠囊
//      「▶ 檔名 12:34」：點「續播」——同頁優先交回 08 播放器
//      （找到原播放鈕重播再 seek），他頁則自建 Audio 從斷點續播；
//      「回到段落」跳回原文頁面錨點；✕ 丟棄快照。
// ============================================================

;(function () {
  var KEY = 'w2e:playerState';
  var FRESH_MS = 12 * 3600 * 1000;
  var SAVE_MS = 3000;

  function tt(sim, trad) {
    return (typeof isTraditionalChinesePage === 'function' && isTraditionalChinesePage()) ? trad : sim;
  }

  function read() {
    try { return JSON.parse(sessionStorage.getItem(KEY) || 'null'); } catch (e) { return null; }
  }
  function write(state) {
    try {
      if (state) sessionStorage.setItem(KEY, JSON.stringify(state));
      else sessionStorage.removeItem(KEY);
    } catch (e) {}
  }
  function fmt(s) {
    s = Math.max(0, Math.floor(s || 0));
    var h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), sec = s % 60;
    function p(n) { return (n < 10 ? '0' : '') + n; }
    return (h ? p(h) + ':' : '') + p(m) + ':' + p(sec);
  }
  function absUrl(u) {
    try { return new URL(u, window.location.href).href; } catch (e) { return u; }
  }

  // ---- 快照：從 08 播放器讀狀態 ----------------------------------------
  function capture() {
    var qa = window.W2E && W2E.qaAudio;
    if (!qa || !qa.audio || !qa.audio.src) return;
    var a = qa.audio;
    if (isNaN(a.currentTime)) return;
    var btn = qa.getActiveButton && qa.getActiveButton();
    var file = '', range = '';
    var bar = document.querySelector('.qa-player.visible');
    if (bar) {
      var f = bar.querySelector('.qa-player-file');
      var r = bar.querySelector('.qa-player-range');
      if (f) file = f.textContent || '';
      if (r) range = r.textContent || '';
    }
    if (!file) file = decodeURIComponent(a.src.split('/').pop() || '');
    var anchor = null;
    if (btn) {
      var host = btn.closest('[id]');
      anchor = host ? host.id : null;
    }
    // 只記「有進度」的狀態；停在段落起點就不打擾
    if (a.currentTime < 2) return;
    write({
      src: a.src,
      t: Math.round(a.currentTime * 10) / 10,
      file: file,
      range: range,
      page: window.location.pathname,
      anchor: anchor,
      playing: !a.paused,
      ts: Date.now()
    });
  }

  setInterval(capture, SAVE_MS);
  window.addEventListener('pagehide', capture);
  document.addEventListener('visibilitychange', function () {
    if (document.visibilityState === 'hidden') capture();
  });

  // ---- 續播膠囊 ---------------------------------------------------------
  var state = read();
  if (!state || !state.src) return;
  if (Date.now() - (state.ts || 0) > FRESH_MS) { write(null); return; }
  // 同頁且播放器已可見（使用者正在操作 08 播放器）→ 不打擾
  if (state.page === window.location.pathname &&
      document.querySelector('.qa-player.visible')) return;

  var pill = document.createElement('div');
  pill.className = 'w2e-audio-resume';
  pill.innerHTML =
    '<button type="button" class="w2e-audio-resume-play">▶</button>' +
    '<div class="w2e-audio-resume-info">' +
      '<div class="w2e-audio-resume-file" title="' + state.file.replace(/"/g, '&quot;') + '"></div>' +
      '<div class="w2e-audio-resume-time">' + fmt(state.t) + '</div>' +
    '</div>' +
    (state.anchor && state.page !== window.location.pathname
      ? '<a class="w2e-audio-resume-back" href="' + state.page + '#' + state.anchor + '">' +
        tt('回到段落', '回到段落') + '</a>'
      : '') +
    '<button type="button" class="w2e-audio-resume-close" aria-label="' + tt('关闭', '關閉') + '">✕</button>';
  pill.querySelector('.w2e-audio-resume-file').textContent = state.file;
  document.body.appendChild(pill);
  requestAnimationFrame(function () { pill.classList.add('visible'); });

  var extraAudio = null;

  function setPlayingUI(playing) {
    pill.querySelector('.w2e-audio-resume-play').textContent = playing ? '⏸' : '▶';
    pill.classList.toggle('is-playing', playing);
  }

  function resumeSamePage() {
    // 在原文頁：找回 08 播放器的對應播放鈕，重播該段後 seek 到斷點
    var qa = W2E.qaAudio;
    var btns = Array.prototype.slice.call(document.querySelectorAll('button.qa-play'));
    var target = null;
    for (var i = 0; i < btns.length; i++) {
      if (absUrl(btns[i].getAttribute('data-audio')) === state.src) {
        var s = parseFloat(btns[i].getAttribute('data-start')) || 0;
        var en = parseFloat(btns[i].getAttribute('data-end'));
        if (state.t >= s && (isNaN(en) || state.t <= en + 1)) { target = btns[i]; break; }
        if (!target) target = btns[i];
      }
    }
    if (!target) return false;
    qa.play(target);
    setTimeout(function () { qa.seekAbs(state.t); }, 300);
    return true;
  }

  pill.querySelector('.w2e-audio-resume-play').addEventListener('click', function () {
    if (extraAudio) {
      if (extraAudio.paused) { extraAudio.play().catch(function () {}); }
      else { extraAudio.pause(); }
      return;
    }
    if (state.page === window.location.pathname && window.W2E && W2E.qaAudio) {
      if (resumeSamePage()) { pill.remove(); write(null); showToastIfAble(tt('已从断点续播', '已從斷點續播')); return; }
    }
    extraAudio = new Audio(state.src);
    extraAudio.currentTime = state.t;
    extraAudio.play().then(function () { setPlayingUI(true); })
      .catch(function () { setPlayingUI(false); });
    extraAudio.addEventListener('pause', function () { setPlayingUI(false); });
    extraAudio.addEventListener('playing', function () { setPlayingUI(true); });
    extraAudio.addEventListener('timeupdate', function () {
      var tEl = pill.querySelector('.w2e-audio-resume-time');
      if (tEl) tEl.textContent = fmt(extraAudio.currentTime);
    });
    extraAudio.addEventListener('error', function () {
      setPlayingUI(false);
      showToastIfAble(tt('音档加载失败', '音檔載入失敗'));
    });
  });

  pill.querySelector('.w2e-audio-resume-close').addEventListener('click', function () {
    if (extraAudio) { extraAudio.pause(); extraAudio = null; }
    write(null);
    pill.remove();
  });

  function showToastIfAble(msg) {
    if (typeof showToast === 'function') showToast(msg);
  }
})();
// ============================================================
// 14-search-plus.js — 搜尋體驗補強
//
// ① 快捷鍵：index 頁按 「/」 或 Ctrl/Cmd+K 直接啟用並聚焦搜尋框。
// ② 結果鍵盤導覽：在搜尋框或結果區按 ↓/↑ 移動焦點（.kb-focus），
//    Enter 開啟該筆結果，Esc 收合焦點/關閉面板。
// ③ 章節頁關鍵字高亮：章節 URL 帶 ?q=（由「回到搜尋結果」流程附加）
//    且帶 #錨點時，把查詢詞在錨點所在區塊以 <mark class="w2e-hl">
//    標出，並 toast 命中數。只處理錨點區塊，避免全文標記造成卡頓。
// ============================================================

;(function () {
  function tt(sim, trad) {
    return (typeof isTraditionalChinesePage === 'function' && isTraditionalChinesePage()) ? trad : sim;
  }
  function isEditable(el) {
    return el && (el.closest('input, textarea, select, [contenteditable="true"]'));
  }

  // ---------- index 頁：快捷鍵 + 結果鍵盤導覽 --------------------------
  var input = document.getElementById('search-input');
  var results = document.getElementById('search-results');
  var resultsList = document.getElementById('search-results-list');

  if (input && results && resultsList) {
    document.addEventListener('keydown', function (e) {
      if (isEditable(e.target)) return;
      var focusHotkey = e.key === '/' ||
        ((e.ctrlKey || e.metaKey) && (e.key === 'k' || e.key === 'K'));
      if (!focusHotkey) return;
      e.preventDefault();
      // 面板未啟用時，先點啟用鈕（沿用既有初始化流程，含進度提示）
      var activateBtn = document.getElementById('search-activate-btn');
      var container = document.getElementById('search-container');
      if (activateBtn && container && container.style.display === 'none') {
        activateBtn.click();
      }
      input.focus();
      input.select();
    });

    var focusIdx = -1;
    function items() {
      return Array.prototype.slice.call(resultsList.querySelectorAll('li, .search-result'));
    }
    function moveFocus(delta) {
      var list = items();
      if (!list.length) return;
      list.forEach(function (el) { el.classList.remove('kb-focus'); });
      focusIdx = (focusIdx + delta + list.length) % list.length;
      var el = list[focusIdx];
      el.classList.add('kb-focus');
      el.scrollIntoView({ block: 'nearest' });
    }
    function clearFocus() {
      focusIdx = -1;
      items().forEach(function (el) { el.classList.remove('kb-focus'); });
    }
    document.addEventListener('keydown', function (e) {
      if (results.style.display === 'none') return;
      if (e.key === 'ArrowDown') { e.preventDefault(); moveFocus(1); }
      else if (e.key === 'ArrowUp') { e.preventDefault(); moveFocus(-1); }
      else if (e.key === 'Enter' && focusIdx >= 0 && !isEditable(e.target)) {
        var list = items();
        if (list[focusIdx]) { e.preventDefault(); list[focusIdx].click(); }
      } else if (e.key === 'Escape' && focusIdx >= 0) {
        clearFocus();
      }
    });
    // 換搜尋/換頁後焦點失效：以 MutationObserver 監看結果列表重繪
    // （Chrome 已移除 DOMSubtreeModified 支援，舊寫法不會觸發且每頁報錯）。
    // 只監看 childList/subtree：clearFocus 自身的 classList 變更屬 attribute
    // mutation，不會再觸發本 observer，無自觸發迴圈。
    if (typeof MutationObserver === 'function') {
      new MutationObserver(clearFocus).observe(resultsList, { childList: true, subtree: true });
    } else {
      resultsList.addEventListener('DOMSubtreeModified', clearFocus);
    }
  }

  // ---------- 章節頁：?q= 關鍵字高亮（限錨點區塊） ----------------------
  var q = null;
  try { q = new URLSearchParams(window.location.search).get('q'); } catch (e) {}
  if (!q || !window.location.hash || typeof isIndexPage === 'function' && isIndexPage()) return;

  var terms = q.trim().split(/\s+/).filter(function (t) { return t.length >= 1; });
  if (!terms.length) return;

  var target = null;
  try { target = document.getElementById(decodeURIComponent(window.location.hash.slice(1))); } catch (e) {}
  if (!target) return;
  var block = target.closest('.question, .answer, .para-block') || target;

  // TreeWalker 走文字節點，逐詞包 <mark>（跳過既有互動元件）
  var SKIP = 'SCRIPT,STYLE,MARK,BUTTON,A,TEXTAREA';
  var walker = document.createTreeWalker(block, NodeFilter.SHOW_TEXT, {
    acceptNode: function (node) {
      if (!node.nodeValue || !node.nodeValue.trim()) return NodeFilter.FILTER_REJECT;
      var p = node.parentNode;
      while (p && p !== block) {
        if (p.nodeType === 1 && SKIP.indexOf(p.tagName) !== -1) return NodeFilter.FILTER_REJECT;
        p = p.parentNode;
      }
      return NodeFilter.FILTER_ACCEPT;
    }
  });
  var nodes = [];
  while (walker.nextNode()) nodes.push(walker.currentNode);

  var hits = 0;
  nodes.forEach(function (node) {
    var text = node.nodeValue;
    var lower = text;
    var matched = terms.filter(function (t) { return lower.indexOf(t) !== -1; });
    if (!matched.length) return;
    var frag = document.createDocumentFragment();
    var cursor = 0;
    // 逐字掃描找最早命中的詞（CJK 多為單字/詞級查詢）
    while (cursor < text.length) {
      var best = -1, bestTerm = null;
      for (var i = 0; i < matched.length; i++) {
        var idx = text.indexOf(matched[i], cursor);
        if (idx !== -1 && (best === -1 || idx < best)) { best = idx; bestTerm = matched[i]; }
      }
      if (best === -1) {
        frag.appendChild(document.createTextNode(text.slice(cursor)));
        break;
      }
      if (best > cursor) frag.appendChild(document.createTextNode(text.slice(cursor, best)));
      var mark = document.createElement('mark');
      mark.className = 'w2e-hl';
      mark.textContent = text.substr(best, bestTerm.length);
      frag.appendChild(mark);
      hits++;
      cursor = best + bestTerm.length;
    }
    node.parentNode.replaceChild(frag, node);
  });

  if (hits && typeof showToast === 'function') {
    showToast(tt('已在结果区块高亮 ', '已在結果區塊高亮 ') + hits + (isTraditionalChinesePage() ? ' 處「%s」'.replace('%s', q) : ' 处「%s」'.replace('%s', q)));
  }
})();
// ============================================================
// 15-mobile-toc.js — 手機版目錄操作
//
// ① 行動裝置（≤768px）開啟浮動目錄時鋪半透明 backdrop，
//    點 backdrop 即關閉（等效點目錄的 ✕）。
// ② 手勢：自螢幕左緣（≤28px 起點）右滑 >70px 開啟目錄；
//    目錄內左滑 >70px 關閉。
//
// 「回到頂端」只保留在右下角功能選單（☰ → ↑，見 02-reader-ux.js
// `data-action="top"`），不再另做常駐懸浮鈕。
// ============================================================

;(function () {
  function isMobileView() { return window.innerWidth <= 768; }

  // ---------- backdrop ----------
  var backdrop = document.createElement('div');
  backdrop.className = 'w2e-toc-backdrop';
  document.body.appendChild(backdrop);

  function tocEl() { return document.querySelector('.floating-toc'); }
  function tocVisible() {
    var toc = tocEl();
    return !!toc && (toc.classList.contains('visible') || toc.classList.contains('is-open'));
  }
  function closeToc() {
    var toc = tocEl();
    if (!toc) return;
    var close = toc.querySelector('.ctrl-btn[data-action="close-toc"], [data-action="close-toc"]');
    if (close) { close.click(); return; }
    toc.classList.remove('visible');
    syncBackdrop();
  }
  function openToc() {
    var btn = document.querySelector('.action-btn[data-action="toc"]');
    if (btn) btn.click();
    setTimeout(syncBackdrop, 50);
  }
  function syncBackdrop() {
    backdrop.classList.toggle('visible', isMobileView() && tocVisible());
  }
  backdrop.addEventListener('click', closeToc);

  // 目錄 class 變化 → 同步 backdrop（也涵蓋電腦版縮放視窗的情形）
  var mo = new MutationObserver(syncBackdrop);
  function observeToc() { var t = tocEl(); if (t) mo.observe(t, { attributes: true, attributeFilter: ['class'] }); }
  observeToc();
  window.addEventListener('resize', syncBackdrop);

  // ---------- 手勢 ----------
  var startX = 0, startY = 0, tracking = false, fromPanel = false;
  document.addEventListener('touchstart', function (e) {
    if (!isMobileView() || e.touches.length !== 1) return;
    var x = e.touches[0].clientX;
    var inToc = !!(e.target.closest && e.target.closest('.floating-toc'));
    if (x <= 28 || inToc) {
      tracking = true;
      fromPanel = inToc;
      startX = x; startY = e.touches[0].clientY;
    }
  }, { passive: true });
  document.addEventListener('touchend', function (e) {
    if (!tracking) return;
    tracking = false;
    var t = e.changedTouches[0];
    var dx = t.clientX - startX, dy = t.clientY - startY;
    if (Math.abs(dy) > 60) return;
    if (!fromPanel && dx > 70 && !tocVisible()) openToc();
    else if (fromPanel && dx < -70 && tocVisible()) closeToc();
  }, { passive: true });
})();
// ============================================================
// 16-jump-share.js — 目錄計數直跳主題第一則問答／標題分享連結
//
// ① 章節目錄的 .toc-count「(50)」變成可點：跳到該主題下第一則
//    .question（沒有問題的主題退回原錨點行為）。
// ② h2/h3 帶 id 的標題在 hover/focus 時顯示 🔗 錨點鈕，點擊複製
//    「頁面#錨點」連結（沿用 03d 的 copyText + 02 的穩定 ID）。
// ============================================================

;(function () {
  function tt(sim, trad) {
    return (typeof isTraditionalChinesePage === 'function' && isTraditionalChinesePage()) ? trad : sim;
  }

  // ---------- ① .toc-count → 主題第一則問答 ---------------------------
  function headingLevel(el) { return parseInt(el.tagName.slice(1), 10); }

  function firstQuestionInSection(heading) {
    var level = headingLevel(heading);
    var cur = heading.nextElementSibling;
    while (cur) {
      if (/^H[2-6]$/.test(cur.tagName) && headingLevel(cur) <= level) break;
      if (cur.classList && cur.classList.contains('question')) return cur;
      var found = cur.querySelector && cur.querySelector('.question');
      if (found) return found;
      cur = cur.nextElementSibling;
    }
    return null;
  }

  document.querySelectorAll('.toc-count').forEach(function (badge) {
    var li = badge.closest('li');
    if (!li) return;
    var link = li.querySelector('a[href^="#"]');
    if (!link) return;
    badge.setAttribute('role', 'button');
    badge.setAttribute('tabindex', '0');
    badge.title = tt('跳到本主题第一则问答', '跳到本主題第一則問答');
    function go(e) {
      e.preventDefault();
      e.stopPropagation();
      var id = link.getAttribute('href').slice(1);
      var heading = document.getElementById(id);
      if (!heading) return;
      var q = firstQuestionInSection(heading);
      var target = q || heading;
      target.scrollIntoView({ behavior: 'smooth', block: 'start' });
      // 遠跳到未渲染的問答時，content-visibility 估算高度會在捲動途中換成
      // 真實高度而落偏——共用 05 的收斂迴圈（本模組是隔離 IIFE，經 W2E 呼叫）
      if (window.W2E && typeof window.W2E.settleInPageAnchor === 'function') {
        window.W2E.settleInPageAnchor(target);
      }
      if (q) {
        q.classList.remove('anchor-target-highlight');
        void q.offsetWidth;
        q.classList.add('anchor-target-highlight');
        setTimeout(function () { q.classList.remove('anchor-target-highlight'); }, 3000);
      }
      try { history.replaceState(null, '', '#' + target.id); } catch (_) {}
    }
    badge.addEventListener('click', go);
    badge.addEventListener('keydown', function (e) {
      if (e.key === 'Enter' || e.key === ' ') go(e);
    });
  });

  // ---------- ② 標題錨點分享 -------------------------------------------
  if (typeof isIndexPage !== 'function' || !isIndexPage()) {
    document.querySelectorAll('h2[id], h3[id]').forEach(function (h) {
      if (h.querySelector('.anchor-share')) return;
      var btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'anchor-share';
      btn.textContent = '🔗';
      btn.title = tt('复制本节链接', '複製本節連結');
      btn.setAttribute('aria-label', btn.title);
      btn.addEventListener('click', function (e) {
        e.preventDefault();
        e.stopPropagation();
        var url = window.location.origin + window.location.pathname + '#' + h.id;
        if (typeof copyText === 'function') copyText(url);
        else if (navigator.clipboard) navigator.clipboard.writeText(url);
      });
      h.appendChild(btn);
    });
  }
})();
// ============================================================
// 17-theme-pwa.js — 深色面板配色（粉夜/墨夜）＋ PWA 註冊
//
// ① 深色模式第二套配色「墨夜」（中性深灰＋暖金，適合長時間夜讀）：
//    偏好存 localStorage('w2e:darkPalette')，'neutral' 時於
//    body 掛 .dark-neutral（防閃爍由模板 prepaint 腳本掛到 <html>）。
//    工具欄主題列由 02-reader-ux.js 產生第三顆鈕，事件在 04-events.js。
// ② PWA：/wenda2_ebook/ 與 /ebook/ 下註冊 /sw.js，離線可開曾讀頁面；
//    音檔刻意不快取（避免佔滿裝置儲存）。
// ============================================================

;(function () {
  // ---- 深色面板配色 ----
  function applyPalette() {
    var dark = document.body.classList.contains('dark-mode');
    var neutral = false;
    try { neutral = localStorage.getItem('w2e:darkPalette') === 'neutral'; } catch (e) {}
    document.body.classList.toggle('dark-neutral', dark && neutral);
    document.documentElement.classList.remove('dark-neutral');
  }
  applyPalette();

  // 主題切換（04-events.js 點 theme-* 鈕改 body.dark-mode）後跟隨重評估
  var mo = new MutationObserver(function (muts) {
    for (var i = 0; i < muts.length; i++) {
      if (muts[i].type === 'attributes') { applyPalette(); break; }
    }
  });
  mo.observe(document.body, { attributes: true, attributeFilter: ['class'] });

  window.W2E = window.W2E || {};
  W2E.darkPalette = function (name) {
    try {
      if (name === 'neutral' || name === 'pink') localStorage.setItem('w2e:darkPalette', name);
      else localStorage.removeItem('w2e:darkPalette');
    } catch (e) {}
    applyPalette();
  };

  // 主題三鈕互斥（日間／夜間粉／墨夜）：active 狀態統一由
  // 02-reader-ux.js 的 updateThemeButtons() 依 body class + 面板偏好管理。
  if (typeof updateThemeButtons === 'function') updateThemeButtons();

  // ---- PWA ----
  var inEbook = /^\/(wenda2_ebook|ebook)(\/|$)/.test(window.location.pathname);
  if (inEbook && 'serviceWorker' in navigator) {
    navigator.serviceWorker.register('/sw.js', { scope: '/' }).catch(function () {});
  }
})();
  // ============================================================
  // 18-chapter-prefetch.js — 章節頁預取（暖機 Service Worker 快取）
  //
  // 背景：章節頁 HTML 很大（楞伽經 1.38MB → gzip 392KB）。2026-10-21 起
  // sw.js 對電子書頁面改採 network-first——每次導覽都重驗新鮮度（ETag
  // 條件請求，未變更回 304、近乎零成本），快取只在離線時使用。
  //
  // 本模組用兩個入口把章節頁提前塞進 SW 的 PAGES_CACHE：
  //   1. 指標／觸控／鍵盤聚焦即將點擊的連結（pointerenter、touchstart、
  //      focusin 事件代理）——點擊前先抓，使用者意圖明確，不受省流量
  //      設定限制（反正點下去也要下載同一份）。
  //   2. 首頁閒置時逐一預取同語言的全部章節頁（requestIdleCallback、
  //      低優先、逐一序列避免搶頻寬），讓「點任何一章」離線也開得出來。
  //      受 navigator.connection 守門：saveData 或 2g/3g 不做整批預取。
  //
  // 預取走 fetch() → 經過 sw.js 的 fetch handler（isEbookHtml → networkFirst()）
  // 直接寫入 PAGES_CACHE；同時也暖 HTTP 快取，SW 尚未接管時亦有幫助。
  // 跨語言頁（*_trad.html）刻意不預取，避免資料量翻倍；fetch 皆以
  // priority:'low' 發出（不支援的瀏覽器自動忽略此選項）。
  //
  // 以具名 IIFE 隔離作用域（本檔被串接進共用的 DOMContentLoaded 函式中）。
  // ============================================================
  ;(function () {
    // script.js 只在兩套電子書頁面載入，此為雙保險
    var path = window.location.pathname;
    if (!/^\/(wenda2_ebook|ebook)\//.test(path)) return;

    var prefetched = {};   // "pathname?search" -> true（去重；含進行中）
    var isTrad = (typeof isTraditionalChinesePage === 'function')
      && isTraditionalChinesePage();
    var isIndex = (typeof isIndexPage === 'function') ? isIndexPage() : false;

    // 只預取「同目錄、副檔名 .html、同語言、非本頁」的站內連結
    function linkTarget(raw) {
      if (!raw) return null;
      raw = String(raw).trim();
      if (/^(https?:|mailto:|tel:|data:)/i.test(raw)) return null;
      if (!/\.html?(\?|#|$)/i.test(raw)) return null;   // 純錨點/其他副檔名不取
      var url;
      try { url = new URL(raw, window.location.href); } catch (e) { return null; }
      if (url.origin !== window.location.origin) return null;
      if (url.pathname === window.location.pathname) return null;   // 本頁（含錨點）
      // 同目錄：根目錄與其他子站的導覽頁不預取
      var dir = window.location.pathname.replace(/[^/]*$/, '');
      if (url.pathname.indexOf(dir) !== 0) return null;
      // 語言變體：只預取與當前頁同語言的頁面，避免資料量翻倍
      if (/_trad\.html?$/i.test(url.pathname) !== isTrad) return null;
      return url;
    }

    function fetchKey(url) {
      return url.pathname + url.search;
    }

    function prefetch(url) {
      var key = fetchKey(url);
      if (prefetched[key]) return;
      prefetched[key] = true;
      var cached = (window.caches && window.caches.match)
        ? window.caches.match(key).catch(function () { return null; })
        : Promise.resolve(null);
      cached.then(function (hit) {
        // SW 已有此頁（含先前版本快取）→ 不重抓
        if (hit) return null;
        return fetch(key, { priority: 'low' });
      }).catch(function () {
        // 失敗靜默（離線、404、字檔大小寫……），解鎖讓懸停可重試
        delete prefetched[key];
        return null;
      });
    }

    // ---- 1. 指標即將點擊：事件代理預取 -------------------------------
    var onIntent = function (e) {
      var t = e.target;
      var a = (t && t.closest) ? t.closest('a[href]') : null;
      if (!a) return;
      var url = linkTarget(a.getAttribute('href'));
      if (url) prefetch(url);
    };
    document.addEventListener('pointerenter', onIntent, true);
    document.addEventListener('touchstart', onIntent, true);
    document.addEventListener('focusin', onIntent, true);

    // ---- 2. 首頁閒置：整批預取同語言章節頁 ---------------------------
    function bulkTargets() {
      var seen = {};
      var out = [];
      var links = document.querySelectorAll('a[href]');
      for (var i = 0; i < links.length; i++) {
        var url = linkTarget(links[i].getAttribute('href'));
        if (!url) continue;
        var key = fetchKey(url);
        if (seen[key]) continue;
        seen[key] = true;
        out.push(url);
      }
      return out;
    }

    function connectionAllowsBulk() {
      var c = navigator.connection || navigator.webkitConnection || null;
      if (!c) return true;          // 無資訊（多半為桌面/不限制）→ 允許
      if (c.saveData) return false; // 使用者要求省流量
      var t = c.effectiveType;
      if (t === 'slow-2g' || t === '2g' || t === '3g') return false;
      return true;
    }

    function runBulkPrefetch() {
      if (!isIndex || !connectionAllowsBulk()) return;
      var queue = bulkTargets();
      var i = 0;
      var step = function () {
        if (i >= queue.length) return;
        var url = queue[i++];
        var key = fetchKey(url);
        if (prefetched[key]) { step(); return; }
        prefetched[key] = true;
        var cached = (window.caches && window.caches.match)
          ? window.caches.match(key).catch(function () { return null; })
          : Promise.resolve(null);
        cached
          .then(function (hit) { return hit ? null : fetch(key, { priority: 'low' }); })
          .catch(function () { return null; })  // 失敗靜默，續下一個
          .then(step);                          // 逐一序列，不搶點擊的頻寬
      };
      step();
    }

    function idle(fn) {
      if (window.requestIdleCallback) {
        window.requestIdleCallback(fn, { timeout: 3000 });
      } else {
        setTimeout(fn, 1200);   // Safari 等無 rIC：load 後 1.2s 再開始
      }
    }

    if (document.readyState === 'complete') {
      idle(runBulkPrefetch);
    } else {
      window.addEventListener('load', function () { idle(runBulkPrefetch); });
    }
  })();
  // ============================================================
  // 19-render-prewarm.js — 向下捲動前的背景預熱（預先渲染）
  //
  // 問題：00-base.css 對 .question/.answer/.para-block/article.qa-pair
  //       設了 `content-visibility: auto`——視窗外的區塊不排版也不繪製，
  //       只用 `contain-intrinsic-size: auto 240px` 的估計高度佔位。
  //       使用者向下捲動時，區塊要等瀏覽器「跑到附近」才渲染 → 捲動中
  //       會看到一列空白／內容慢半拍（章節越長越明顯）。
  //
  // 做法：背景先把「視窗下方一段區間」的區塊渲染好（content-visibility:
  //       visible），使用者捲到那裡時內容已經在畫面上，幾乎不用等待。
  //       - IntersectionObserver 的 rootMargin 向下擴張（預設 8 個視窗高），
  //         進入預熱區 → 加 .w2e-prewarmed；CSS 連帶把內層的 .question/
  //         .answer/.para-block 一起設為 visible（外層不 visible 時，
  //         內層再怎麼 visible 也不會被渲染）。
  //       - 捲到上方、離開預熱區 → 收回 .w2e-prewarmed，交回
  //         content-visibility 的「記憶高度」（contain-intrinsic-size: auto
  //         會記住上次渲染過的真實高度 → 收回不造成捲動位置跳動）。
  //       - 區塊內 loading="lazy" 的圖片一併改為 eager 並 decode()，
  //         免得捲到才開始下載。
  //       - 省流量/慢速網路（navigator.connection.saveData、2g/3g）時
  //         不預熱圖片（本地渲染預熱仍做）。
  //       - 沒有 IntersectionObserver 的瀏覽器 → 略過，維持原行為。
  //         實測（headless Chrome，問答錄2 04 章 2,020 則）：預熱 8 屏 ≈
  //         6,500px 的內文已渲染完成，且無 long task（分批處理的結果）。
  //       - 可用 window.W2E_PREWARM = { below: 2, images: false } 覆寫。
  //
  // 以獨立 IIFE 隔離作用域（本檔被串接進共用的 DOMContentLoaded 函式中，
  // 執行時 DOM 已就緒）。
  // ============================================================
  ;(function () {
    'use strict';

    // 首頁沒有長文捲動；只在章節頁運作
    if (typeof isIndexPage === 'function' && isIndexPage()) return;
    // 沒有 IntersectionObserver → 維持原行為
    if (!('IntersectionObserver' in window)) return;

    var CFG = (typeof window.W2E_PREWARM === 'object' && window.W2E_PREWARM) || {};

    function positive(v, fallback) {
      var n = Number(v);
      return (isFinite(n) && n > 0) ? n : fallback;
    }

    var BELOW = positive(CFG.below, 8);        // 預熱視窗倍數（視窗下方）
    var KEEP_ABOVE = positive(CFG.keepAbove, 0.5); // 視窗上方保留（避免剛捲過就重繪）
    var WARM_IMAGES = CFG.images !== false;   // 是否一併預熱圖片
    var BATCH = positive(CFG.batch, 8);       // 每批處理幾個區塊（避免一次掉幀）

    var CLASS = 'w2e-prewarmed';
    var SELECTOR = 'article.qa-pair, .para-block';

    var targets = document.querySelectorAll(SELECTOR);
    if (!targets.length) return;

    // ---- 圖片預熱 ---------------------------------------------------
    function imagesAllowed() {
      if (!WARM_IMAGES) return false;
      var c = navigator.connection || navigator.webkitConnection || null;
      if (!c) return true;              // 無連線資訊（多半桌面）→ 允許
      if (c.saveData) return false;     // 使用者要求省流量
      var t = c.effectiveType;
      return !(t === 'slow-2g' || t === '2g' || t === '3g');
    }

    function warmImages(el) {
      if (!imagesAllowed()) return;
      var imgs = el.querySelectorAll('img[loading="lazy"]');
      for (var i = 0; i < imgs.length; i++) {
        var img = imgs[i];
        // 尚未開始下載時改成 eager → 立即進 fetch 佇列
        img.setAttribute('loading', 'eager');
        // 預先解碼：捲到時不必再等 decode
        if (typeof img.decode === 'function') {
          try { img.decode().catch(function () { }); } catch (e) { /* 忽略 */ }
        }
      }
    }

    // ---- 預熱 / 收回 ------------------------------------------------
    function promote(el) {
      if (!el.classList.contains(CLASS)) el.classList.add(CLASS);
      warmImages(el);
    }

    function release(el) {
      el.classList.remove(CLASS);
    }

    // 進入預熱區的區塊分批處理（requestIdleCallback）：一次全改會讓瀏覽器
    // 在同一幀做完大量排版，反而造成掉幀；分批讓渲染落在閒置時段。
    var queue = [];
    var scheduled = false;

    function flush() {
      scheduled = false;
      var n = 0;
      while (queue.length && n < BATCH) {
        promote(queue.shift());
        n++;
      }
      if (queue.length) schedule();
    }

    function schedule() {
      if (scheduled) return;
      scheduled = true;
      if (window.requestIdleCallback) {
        window.requestIdleCallback(flush, { timeout: 500 });
      } else {
        setTimeout(flush, 32);
      }
    }

    // ---- IntersectionObserver：預熱區 -------------------------------
    var observer = new IntersectionObserver(function (entries) {
      for (var i = 0; i < entries.length; i++) {
        var entry = entries[i];
        if (entry.isIntersecting) {
          // 尚未預熱且未排進佇列 → 排入（避免同一區塊重複入列）
          if (!entry.target.classList.contains(CLASS) &&
              queue.indexOf(entry.target) === -1) queue.push(entry.target);
        } else {
          // 離開預熱區（往回捲）→ 收回；已經排進佇列的也要取消
          var idx = queue.indexOf(entry.target);
          if (idx !== -1) queue.splice(idx, 1);
          release(entry.target);
        }
      }
      if (queue.length) schedule();
    }, {
      // 預熱區＝視窗上方保留 KEEP_ABOVE 屏、視窗下方 BELOW 屏
      rootMargin: (-KEEP_ABOVE * 100) + '% 0px ' + (BELOW * 100) + '% 0px',
      threshold: 0
    });

    for (var j = 0; j < targets.length; j++) observer.observe(targets[j]);

    // 診斷用（除錯時可在 console 看預熱狀態）
    if (window.W2E) {
      window.W2E.prewarm = {
        className: CLASS,
        below: BELOW,
        keepAbove: KEEP_ABOVE,
        images: WARM_IMAGES,
        observer: observer
      };
    }
  })();
});
