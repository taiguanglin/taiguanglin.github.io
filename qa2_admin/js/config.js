export { API_ROOT, MOCK } from './api_root.js';

export const OWNER = 'taiguanglin';
export const REPO = 'taiguanglin.github.io';
export const BRANCH = 'main';

export const DATA = 'qa2_data/';
export const TOC_PATH = 'qa2_data/toc/new.json';
export const TAGS_PATH = 'qa2_data/tags.json';

// 同一份檔案可能放在 /tool/qa2/admin/ 或 /qa2_admin/，兩處都要找得到站台根目錄。
const page = new URL('../', import.meta.url);
export const SITE = new URL(page.pathname.replace(/(tool\/qa2\/admin|qa2_admin)\/$/, ''), page).href;
export const SHARED = new URL('shared/', page).href;

export const siteUrl = (path) => SITE + path.split('/').map(encodeURIComponent).join('/');
export const audioUrl = (file) => siteUrl('audio/' + file);
export const imageUrl = (file) => siteUrl('qa2_data/images/' + file);
