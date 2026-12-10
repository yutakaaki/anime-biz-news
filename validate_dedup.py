"""重複判定（dedup.should_merge）の回帰テスト。API を呼ばないので無料・即時。

使い方:
    python3 validate_dedup.py

dedup.py の規則は実地で何度も調整しており（作品名の除去、市場スコープの衝突、
重なり係数、固有名2語）、片方を直すともう片方が壊れやすい。過去に実際に起きた
事故と、その修正後に守りたい挙動をここに固定する。
期待値の根拠は各ケースの note に書く。
"""
from __future__ import annotations

import sys

from dedup import should_merge

SIM = 0.35  # run.py の DEDUP_SIM 既定値

# (見出しA, 見出しB, 統合すべきか, 根拠)
CASES: list[tuple[str, str, bool, str]] = [
    # --- 統合すべき: 同一ニュースが複数媒体から来る ---
    ("Bowen Yang Boosts ‘Oh, Mary!’, Reece Weaver Cheers ‘Chicago’ And ‘Titanique’ Sails On Broadway",
     "Bowen Yang And Reece Weaver Extend Broadway Engagements In ‘Oh, Mary!’ And ‘Chicago’",
     True, "bowen+reece の2語が一般語でない＝同一の出来事。規則3が本来救う形"),
    ("Sylvain Chomet Insists Dior Ad Was Hand-Drawn, But Acknowledges ‘Automated Interpolation’",
     "‘Triplets of Belleville’ Director Sylvain Chomet Fires Back at AI Accusations Over Dior Ad",
     True, "chomet+sylvain+dior。Cartoon Brew と Variety の同一ニュース"),
    ("Japan Box Office: Rascal Does Not Dream of a Dear Friend Anime Film Debuts at No. 4 - Crunchyroll",
     "Japan Box Office: Rascal Does Not Dream of a Dear Friend Anime Film Debuts at No. 4 - IMDb",
     True, "Googleニュースが同一記事を媒体名違いで2本配信。末尾の媒体名は除去される"),
    ("【人気】ヤンデレ悪魔との酒飲みサバイバルゲーム『PUKEY GODDESS SHOT TRICK』発売初日にSteam同接「10万人」を突破",
     "【盛況】ヤンデレ悪魔との“酒飲み”サバイバルゲーム『PUKEY GODDESS SHOT TRICK』販売本数が「50万本」を突破",
     True, "同一媒体の続報。見出しがほぼ同文なので重なり係数で統合"),

    # --- 統合してはいけない: プラットフォーム名・一般語の共有だけ（2026-12-10に修正） ---
    ("‘AGT’ Winner Mat Franco Rustles Up Magic Special For Netflix",
     "Jon Rudnitsky Lands Netflix Launch For Hybrid Documentary/Comedy Special ‘Special Boy’",
     False, "netflix+special の共有だけ。別人の別特番"),
    ("『魔法少女ノ魔女裁判』がSteam版・Switch版あわせて累計販売本数“80万本”を達成",
     "「東方Project」原作19タイトルがSteamで20%～30%オフに。『東方紅魔郷：New Classic』はSwitch版など含めて初セール",
     False, "steam+switch の共有だけ。販売本数の達成とセール告知で別ニュース"),
    ("Fox’s Microdrama Gamble: Analyzing Holywater Deal One Year On",
     "Prime Video Lines Up Multi-Year Children’s & Family Programming Deal With Andy Heyward’s Kartoon Studios",
     False, "deal+year の共有だけ"),
    ("Prime Video Lines Up Multi-Year Children’s & Family Programming Deal With Andy Heyward’s Kartoon Studios",
     "Children’s & Family Emmy Awards 2027 Nominations Revealed – Full List",
     False, "children+family はジャンル区分の名前。契約と賞のノミネートで別ニュース"),
    ("Kai Cenat Inks Major Amazon Pact Spanning Exclusive Twitch Livestreams, Prime Video Series",
     "‘Fallout Shelter: The Experiment’ Trailer: 30 Contestants Test Their Post-Apocalyptic Skills",
     False, "prime+series の共有だけ。正しい束に無関係な記事が混ざる事故だった"),

    # --- 統合してはいけない: 一般名詞の共有だけ（辞書で弱くする。2026-12-11） ---
    ("Why YouTube Is Pushing for a Federal Production Tax Credit to Include Creators",
     "Trump “Pretty Sure” Federal Film Tax Credit Will Pass Congress, Sooner Or Later",
     False, "federal+credit の共有だけ。働きかけと見通し発言で別ニュース。手書き一覧では漏れた"),
    ("Robert Pattinson Says ‘The Batman 2’ Is ‘So Ambitious’ and a ‘Different Take’ on the Hero",
     "New James Bond Found As Amazon MGM Studios Taps Robert Pattinson To Play Next 007",
     False, "pattinson 1語しか一般語でない。同一人物の別ニュース"),
    ("David Ellison Mulls Tapping Elon Musk for Paramount Investment While Closing in on Warner",
     "HBO Max And Paramount+ Will Eventually Combine After “Short-Term” Bundling Phase, David Ellison Says",
     False, "ellison 1語のみ。david は辞書にある。同一人物の別発言"),
    ("Kai Cenat Inks Major Amazon Pact Spanning Exclusive Twitch Livestreams, Prime Video Series",
     "Amazon Signs Wide-Ranging Deal With Livestreamer Kai Cenat",
     False, "【既知の限界】本当は同一ニュースだが、kai が3文字で数えられず cenat 1語"
            "しか残らないため分かれる。カードが2枚になるだけで記事は消えないので許容する"),

    # --- 統合してはいけない: 作品名の共有だけ（Spider-Man事故の再発防止） ---
    ("‘Spider-Man: Brand New Day’ Soundtrack Announced",
     "‘Spider-Man: Brand New Day’ Review: A Franchise Finds Its Feet",
     False, "作品名は除去され、残りの実質語は共有しない。話題作の全記事が1カードに吸われた事故"),

    # --- 統合してはいけない: 市場スコープの衝突（興行の角度違い） ---
    ("‘Zootopia 2’ Global Box Office Hits $257 Million",
     "‘Zootopia 2’ U.S. Box Office Opens To $124 Million",
     False, "世界興行とUS興行は同一作品でも別ニュース"),

    # --- 統合してはいけない: 興行の予測と実績（ユーザーの中核用途）---
    ("Box Office: ‘Hunger Games: Sunrise on the Reaping’ Targets Huge Debut Above $100 Million",
     "Box Office: ‘Sunrise on the Reaping’ Reignites ‘Hunger Games’ Franchise With $120 Million Opening",
     False, "土曜の予測と月曜の実績。両方読みたいので別カードにする"),
]


def main() -> int:
    bad = 0
    for a, b, want, note in CASES:
        got = should_merge(a, b, SIM)
        if got != want:
            bad += 1
            print(f"NG 期待={'統合' if want else '別'} 実際={'統合' if got else '別'}")
            print(f"   A: {a}")
            print(f"   B: {b}")
            print(f"   根拠: {note}\n")
    print(f"{len(CASES) - bad}/{len(CASES)} 件一致" + ("" if bad else " ✅"))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
