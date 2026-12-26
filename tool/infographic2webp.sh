#!/usr/bin/env bash
# infographic2webp.sh — infographic.html 圖解圖片的 WebP 產生器。
#
# 「圖解」頁只吃兩個目錄（root AGENTS.md 規則 11：顯示用圖片一律 WebP）：
#   infographic/webp/    全尺寸 WebP（lightbox 用，data-src）
#   infographic/thumbs/  640px 縮圖（grid 用）
#
# 兩種用法：
#   1) 預設：由既有 webp/ 重生 thumbs/（640px）——原始圖檔不在 repo 內，
#      縮圖遺失或需重切時永遠可用這條路。
#   2) --from-originals DIR：把外部原始圖（png/jpg/jpeg/webp，檔名即名詞編號）
#      轉成 webp/ 全尺寸 + thumbs/ 640px。來源品質請用 ≥1280px 寬的圖。
#
# 依賴：cwebp（libwebp；brew install webp）。品質與電子書同一政策：85。
# 用法：
#   tool/infographic2webp.sh                       # 只重生 thumbs/
#   tool/infographic2webp.sh --from-originals DIR  # 原始圖 → webp/ + thumbs/
set -euo pipefail

REPO="$(cd "$(dirname "$0")/.." && pwd)"
WEBP_DIR="$REPO/infographic/webp"
THUMB_DIR="$REPO/infographic/thumbs"
QUALITY=85
THUMB_WIDTH=640

command -v cwebp >/dev/null 2>&1 || { echo "✗ 找不到 cwebp（brew install webp）" >&2; exit 1; }

mkdir -p "$WEBP_DIR" "$THUMB_DIR"

convert_one() { # $1=來源檔 $2=輸出目錄 $3=附加參數
    local src="$1" outdir="$2" extra="${3:-}" base out
    base="$(basename "$src")"
    base="${base%.[eE][xX][tT]}"; base="${base%.*}"           # 去副檔名（保留名詞編號與空格）
    out="$outdir/$base.webp"
    # shellcheck disable=SC2086
    cwebp -quiet -q "$QUALITY" $extra "$src" -o "$out" >/dev/null
    echo "  $out"
}

if [[ "${1:-}" == "--from-originals" ]]; then
    ORIG="${2:?用法：infographic2webp.sh --from-originals DIR}"
    [[ -d "$ORIG" ]] || { echo "✗ 來源目錄不存在：$ORIG" >&2; exit 1; }
    echo "→ 原始圖 → ${WEBP_DIR}（品質 ${QUALITY}）＋ ${THUMB_DIR}（寬 ${THUMB_WIDTH}）"
    n=0
    while IFS= read -r -d '' f; do
        convert_one "$f" "$WEBP_DIR"
        convert_one "$f" "$THUMB_DIR" "-resize $THUMB_WIDTH 0"
        n=$((n+1))
    done < <(find "$ORIG" -maxdepth 1 -type f \
              \( -iname '*.png' -o -iname '*.jpg' -o -iname '*.jpeg' -o -iname '*.webp' \) -print0 | sort -z)
    echo "✅ 完成：$n 張（webp/ + thumbs/ 各 ${n}）"
else
    echo "→ 由 $WEBP_DIR 重生 ${THUMB_DIR}（寬 ${THUMB_WIDTH}）"
    n=0
    while IFS= read -r -d '' f; do
        convert_one "$f" "$THUMB_DIR" "-resize $THUMB_WIDTH 0"
        n=$((n+1))
    done < <(find "$WEBP_DIR" -maxdepth 1 -type f -iname '*.webp' -print0 | sort -z)
    echo "✅ 完成：thumbs/ $n 張"
fi
