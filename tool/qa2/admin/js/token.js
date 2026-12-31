// 權杖只存在 sessionStorage（關閉分頁即消失），勾選「記住」才放 localStorage。
const KEY = 'qa2admin:token';

function read(store) {
    try { return store.getItem(KEY) || ''; } catch { return ''; }
}

export const token = {
    get: () => read(sessionStorage) || read(localStorage),
    remembered: () => !!read(localStorage),
    set(value, remember) {
        this.clear();
        (remember ? localStorage : sessionStorage).setItem(KEY, value.trim());
    },
    clear() {
        sessionStorage.removeItem(KEY);
        localStorage.removeItem(KEY);
    },
};
