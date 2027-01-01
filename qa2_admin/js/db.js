// IndexedDB。files 與 summaries 只是快取，可隨時清掉；drafts 與 archive 是使用者的修改。

const NAME = 'qa2Admin';
const STORES = { drafts: 'key', archive: 'at', files: 'path', summaries: 'path', meta: 'key' };
export const CACHES = ['files', 'summaries'];

let opening = null;

function open() {
    opening ||= new Promise((resolve, reject) => {
        const request = indexedDB.open(NAME, 1);
        request.onupgradeneeded = () => {
            for (const [name, keyPath] of Object.entries(STORES)) request.result.createObjectStore(name, { keyPath });
        };
        request.onsuccess = () => {
            request.result.onversionchange = () => request.result.close();
            request.result.onclose = () => { opening = null; };
            resolve(request.result);
        };
        request.onerror = () => reject(request.error);
        request.onblocked = () => reject(new Error('資料庫被其他分頁佔用'));
    }).catch((error) => {
        opening = null;         // 不要記住失敗，之後還能重試
        throw error;
    });
    return opening;
}

async function run(stores, mode, work) {
    const db = await open();
    return new Promise((resolve, reject) => {
        const tx = db.transaction(stores, mode);
        let request;
        tx.oncomplete = () => resolve(request?.result);
        tx.onerror = tx.onabort = () => reject(tx.error || new Error('資料庫交易中止'));
        try {
            request = work((name) => tx.objectStore(name));
        } catch (error) {
            reject(error);
            tx.abort();
        }
    });
}

export const db = {
    get: (store, key) => run(store, 'readonly', (s) => s(store).get(key)),
    all: (store) => run(store, 'readonly', (s) => s(store).getAll()),
    // 同一個交易裡寫入與刪除，要嘛全部成功、要嘛全部不變。
    write: (store, puts, deletes = []) => run(store, 'readwrite', (s) => {
        puts.forEach((record) => s(store).put(record));
        deletes.forEach((key) => s(store).delete(key));
    }),
    clear: (stores) => run(stores, 'readwrite', (s) => { stores.forEach((name) => s(name).clear()); }),
};
