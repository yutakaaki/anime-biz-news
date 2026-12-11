#!/usr/bin/env python3
"""直近1週間の「取りこぼし」点検。APIは呼ばない（0円）。

見るもの:
  1. 便ごとの 重複スキップ / 新規 / 上限落ち / 判定数 / コスト
  2. 重複スキップされた記事の全件と、その照合先（＝見たい記事が消えていないか）
  3. 上限で落ちた件数の累計（＝MAX_CLASSIFY を上げるべきかの判断材料）

使い方: python3 weekly_check.py [日数]   既定7日
"""
import json
import re
import sys
import datetime as dt
from collections import Counter

sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
import dedup  # noqa: E402

DAYS = int(sys.argv[1]) if len(sys.argv) > 1 else 7
CUT = dt.datetime.now() - dt.timedelta(days=DAYS)
MAX_CLASSIFY = 60

# ビジネス軸の語。重複スキップの中から「惜しいもの」を拾うためだけに使う。
KW = ("興行", "興収", "決算", "売上", "市場規模", "買収", "出資", "製作委員会", "配信契約",
      "ライセンス", "版権", "動員", "部数", "生成AI", "著作権",
      "million", "billion", "box office", "Box Office", "acquisition", "licensing",
      "revenue", "earnings", "invest", "funding", "layoff", "deal")


def parse_log(path):
    """cron.log から便ごとの数字を拾う。"""
    runs = []
    cur = None
    re_start = re.compile(r"^===== (\d{4}-\d\d-\d\d \d\d:\d\d:\d\d) 実行開始")
    re_sum = re.compile(r"^収集 (\d+) 件（既読 (\d+).*?媒体加算 (\d+) / 重複スキップ (\d+) / 新規 (\d+)）")
    re_cost = re.compile(r"判定API実測: (\d+)回 .*? ([\d.]+)円")
    re_show = re.compile(r"^新着 (\d+) 件 / 表示 (\d+) 件")
    with open(path, encoding="utf-8", errors="ignore") as f:
        for line in f:
            m = re_start.match(line)
            if m:
                cur = {"t": dt.datetime.strptime(m.group(1), "%Y-%m-%d %H:%M:%S")}
                runs.append(cur)
                continue
            if cur is None:
                continue
            m = re_sum.match(line)
            if m:
                cur.update(collected=int(m.group(1)), read=int(m.group(2)),
                           buzz=int(m.group(3)), dup=int(m.group(4)), new=int(m.group(5)))
                continue
            m = re_cost.search(line)
            if m:
                cur.update(calls=int(m.group(1)), yen=float(m.group(2)))
                continue
            m = re_show.match(line)
            if m:
                cur.update(fresh=int(m.group(1)), shown=int(m.group(2)))
    return [r for r in runs if r["t"] >= CUT and "new" in r]


def main():
    runs = parse_log("state/cron.log")
    print(f"■ 直近{DAYS}日の {len(runs)} 便\n")
    print(f"{'日時':<13}{'収集':>6}{'新規':>6}{'重複ｽｷｯﾌﾟ':>10}{'上限落ち':>9}{'判定':>6}{'円':>8}{'表示':>6}")
    tot_yen = tot_over = tot_dup = tot_calls = 0
    for r in runs:
        over = max(0, r["new"] - MAX_CLASSIFY)
        tot_yen += r.get("yen", 0)
        tot_over += over
        tot_dup += r["dup"]
        tot_calls += r.get("calls", 0)
        print(f"{r['t'].strftime('%m/%d %H:%M'):<13}{r['collected']:>6}{r['new']:>6}"
              f"{r['dup']:>10}{over:>9}{r.get('calls', 0):>6}{r.get('yen', 0):>8.2f}{r.get('shown', 0):>6}")
    days = max(1, DAYS)
    print(f"\n  重複スキップ 計 {tot_dup} 件（1便あたり {tot_dup/max(1,len(runs)):.1f}）")
    print(f"  上限落ち     計 {tot_over} 件（1便あたり {tot_over/max(1,len(runs)):.1f}）")
    print(f"  判定         計 {tot_calls} 回 / {tot_yen:.0f}円  →  月換算 {tot_yen/days*30:.0f}円")
    if tot_over and tot_calls:
        unit = tot_yen / tot_calls                      # 1件あたりの実測単価
        for cap in (MAX_CLASSIFY + 60, MAX_CLASSIFY + 120):
            # 各便で cap 件まで判定した場合の判定数を再計算する
            calls = sum(min(r["new"], cap) for r in runs)
            print(f"  ※上限を{cap}件にした場合: 判定 {calls}回 / "
                  f"月換算 約{unit * calls / days * 30:.0f}円")

    # ── 重複スキップの中身 ───────────────────────────────
    seen = json.load(open("state/seen.json"))
    rows = [(v.get("ts", 0), v.get("label"), v.get("source", ""), v.get("title", ""))
            for v in seen.values()]
    rows.sort()
    cut_ts = CUT.timestamp()
    skips = [r for r in rows if r[0] >= cut_ts and r[1] == "重複スキップ"]
    print(f"\n■ 重複スキップされた {len(skips)} 件と、その照合先")
    print("  （照合先と「別のニュース」に見えるものが混じっていたら、しきい値を上げる）\n")
    for ts, _, src, ti in skips:
        # run.py は store.recent_titles（対象外ラベル・直近7日）とだけ照合するので揃える
        pool = [r for r in rows
                if ts - 7 * 86400 <= r[0] < ts and r[1] == "対象外"]
        hits = [p for p in pool if dedup.is_duplicate(ti, p[3], dedup.SKIP_SIM)]
        flag = " ★" if any(k in ti for k in KW) else "  "
        print(f"{flag}{dt.datetime.fromtimestamp(ts).strftime('%m/%d %H:%M')} [{src[:20]}] {ti[:84]}")
        for h in hits[:2]:
            print(f"      → {h[1]} | {h[3][:84]}")
        if not hits:
            print("      → 照合先が現ロジックでは見つからない"
                  "（修正前=12/11 14:00 以前の便、または照合先が21日の保持期間を過ぎた）")
    print("\n  ★ = ビジネス軸の語を含む。ここに本物が混じっていないかを見る。")

    # ── 媒体加算（カードに媒体名だけ足された分）───────────
    buzz = [r for r in rows if r[0] >= cut_ts and r[1] == "媒体加算"]
    print(f"\n■ 媒体加算 {len(buzz)} 件（既存カードの媒体リストに加算。記事は消えていない）")
    for _, _, src, ti in buzz[:10]:
        print(f"  [{src[:20]}] {ti[:84]}")

    print(f"\n■ ラベル内訳（{DAYS}日）")
    for lab, c in Counter(r[1] for r in rows if r[0] >= cut_ts).most_common():
        print(f"  {c:5d}  {lab}")


if __name__ == "__main__":
    main()
