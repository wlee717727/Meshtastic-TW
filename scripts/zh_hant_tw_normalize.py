#!/usr/bin/env python3
"""Normalize the zh-Hant-TW strings in Localizable.xcstrings to Taiwan usage.

Run after every upstream sync:

    python3 scripts/zh_hant_tw_normalize.py            # rewrite in place
    python3 scripts/zh_hant_tw_normalize.py --check    # report only, exit 1 on problems

What it does (zh-Hant-TW only, other languages are never touched):
  * replaces Mainland-China terms with Taiwan terms (發送 -> 傳送, 數據 -> 資料 ...)
  * reports format specifiers that differ from the English source (%lld vs %d ...)
  * reports strings that are missing a zh-Hant-TW translation

The file is written back byte-for-byte in Xcode's own JSON layout.
"""
import json
import re
import sys
from pathlib import Path

CATALOG = Path(__file__).resolve().parent.parent / "Localizable.xcstrings"
LANG = "zh-Hant-TW"

# Words that contain a "bad" term but are correct Taiwan usage.
PROTECT = ["數據機", "版面配置", "用戶端", "屬實時", "支持者"]

# Ordered: longer phrases first.
REPLACE = [
    ("日誌記錄", "記錄"),
    ("日誌", "記錄"),
    ("在線上", "線上"),
    ("在線", "線上"),
    ("發送", "傳送"),
    ("配置", "設定"),
    ("斷開無線電", "中斷無線電連線"),
    ("斷開連線", "中斷連線"),
    ("斷開", "中斷"),
    ("運行", "執行"),
    ("數據", "資料"),
    ("固件", "韌體"),
    ("緩存", "快取"),
    ("硬件", "硬體"),
    ("軟件", "軟體"),
    ("網絡", "網路"),
    ("激活", "啟用"),
    ("實時", "即時"),
    ("添加", "加入"),
    ("通信", "通訊"),
    ("端口", "連接埠"),
    ("字節", "位元組"),
    ("服務器", "伺服器"),
    ("默認", "預設"),
    ("信息", "資訊"),
    ("屏幕", "螢幕"),
    ("視頻", "影片"),
    ("點擊", "點一下"),
    ("客户", "客戶"),
    ("用戶", "使用者"),
    ("您本地的", "您所在區域的"),
    ("本地網路", "區域網路"),
    ("本地 Wi-Fi", "區域 Wi-Fi"),
    ("本地 Mesh", "區域 Mesh"),
    ("本地干擾", "區域干擾"),
    ("本地主題", "區域主題"),
    ("本地端", "本機"),
    ("本地", "本機"),
    ("列表", "清單"),
    ("清單幫助", "清單說明"),
    ("應用通知", "App 通知"),
    ("設定設定", "設定"),
    ("...", "…"),
]

# Reviewed by hand: the translation differs from the source on purpose and is safe.
# "Security config received: @" is missing its "%" upstream; the code passes an argument.
# "Relayed by %d %@" folds the noun argument into "個節點".
SPEC_OK = {"Security config received: @", "Relayed by %d %@"}

SPEC = re.compile(r"%(?:\d+\$)?(?:ll|l|h)?[@dDuUxXoOfeEgGcCsSaAp]")


def normalize(text: str) -> str:
    holders = {}
    for i, word in enumerate(PROTECT):
        token = f"\u0000{i}\u0000"
        holders[token] = word
        text = text.replace(word, token)
    for old, new in REPLACE:
        text = text.replace(old, new)
    for token, word in holders.items():
        text = text.replace(token, word)
    return text


def units(loc):
    """Yield every stringUnit dict inside a localization (plain or with variations)."""
    if "stringUnit" in loc:
        yield loc["stringUnit"]
    for variation in loc.get("variations", {}).values():
        for case in variation.values():
            yield from units(case)


def specs(text):
    return sorted(re.sub(r"\d+\$", "", s) for s in SPEC.findall(text))


def main():
    check_only = "--check" in sys.argv
    raw = CATALOG.read_text(encoding="utf-8")
    data = json.loads(raw)
    changed, mismatched, missing = [], [], []

    for key, entry in data["strings"].items():
        if not entry.get("shouldTranslate", True):
            continue
        loc = entry.get("localizations", {}).get(LANG)
        if not loc:
            missing.append(key)
            continue
        source = entry.get("localizations", {}).get("en", {}).get("stringUnit", {}).get("value", key)
        for unit in units(loc):
            new = normalize(unit["value"])
            if new != unit["value"]:
                changed.append((key, unit["value"], new))
                unit["value"] = new
            if "variations" not in loc and key not in SPEC_OK and specs(source) != specs(unit["value"]):
                mismatched.append((key, unit["value"]))

    for key, old, new in changed:
        print(f"[用語] {key[:60]!r}\n    {old}\n -> {new}")
    for key, value in mismatched:
        print(f"[格式符號不符] {key!r} -> {value!r}")
    for key in missing:
        print(f"[缺翻譯] {key!r}")
    print(f"\n用語修正 {len(changed)} 處，格式符號不符 {len(mismatched)} 條，缺翻譯 {len(missing)} 條")

    if check_only:
        sys.exit(1 if (changed or mismatched or missing) else 0)
    if changed:
        out = json.dumps(data, ensure_ascii=False, indent=2, separators=(",", " : "))
        CATALOG.write_text(out, encoding="utf-8")
        print(f"已寫回 {CATALOG.name}")


if __name__ == "__main__":
    main()
