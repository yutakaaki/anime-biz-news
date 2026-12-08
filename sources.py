"""収集元の定義。

2種類：
1. Google ニュース RSS 検索（キーワードがヒットしたものを広く収集。日英対応）
2. 指定サイトの直接フィード（カテゴリ別フィードがあればそれを使う）

直接フィードURLは「候補」。取れない/存在しないものは fetcher 側で握りつぶす。
PoC段階なので少数から。日経はログイン/有料中心のため初期スコープ外。
"""
from __future__ import annotations

import urllib.parse


def google_news_rss(query: str, lang: str = "ja") -> str:
    q = urllib.parse.quote(query)
    if lang == "ja":
        return f"https://news.google.com/rss/search?q={q}&hl=ja&gl=JP&ceid=JP:ja"
    return f"https://news.google.com/rss/search?q={q}&hl=en-US&gl=US&ceid=US:en"


# (フィードURL, 媒体名)
DIRECT_FEEDS = [
    ("https://variety.com/feed/", "Variety"),
    ("https://deadline.com/feed/", "Deadline"),
    # 興行収入(Box Office)専用カテゴリフィード。メインフィードは10本で数時間で流れるが、
    # 専用フィードは興行記事だけなので10本で3日以上もつ＝取りこぼしがほぼ無くなる。
    ("https://variety.com/v/film/box-office/feed/", "Variety(Box Office)"),
    ("https://deadline.com/v/box-office/feed/", "Deadline(Box Office)"),
    # 深掘り(コラム)強化: セクション直接フィードが生きている媒体（2026-08-04実測）
    ("https://www.forbes.com/hollywood-entertainment/feed/", "Forbes(Hollywood)"),
    ("https://www.economist.com/culture/rss.xml", "Economist(Culture)"),
    ("https://www.cartoonbrew.com/feed", "Cartoon Brew"),
    ("https://animeanime.jp/rss/index.rdf", "アニメ！アニメ！"),
    ("https://0115765.com/feed", "アニメ業界ニュース(0115765)"),
    ("http://animationbusiness.info/feed", "アニメーションビジネス・ジャーナル"),
    # ("https://branc.jp/feed", "Branc"),  # フィードが404のため無効化
    # アニメ・業界特化の深掘り/ニュース媒体（低ノイズ）
    ("https://www.animenewsnetwork.com/news/rss.xml", "Anime News Network"),
    ("https://news.animenomics.com/feed", "Animenomics"),
    # 企業リリースを取り上げる日本の報道側を直接RSSで取る。
    # 実測で直接RSSは中央値3.8時間・94%が12時間以内、Googleニュース経由は9.2時間。
    # 個別企業のリリースを個々に追うのではなく、報じる側を速く拾う方針。
    ("https://rss.itmedia.co.jp/rss/2.0/aiplus.xml", "ITmedia AI+"),
    ("https://news.denfaminicogamer.jp/feed", "電ファミニコゲーマー"),
]

# Google ニュース検索クエリ（メインテーマ: コンテンツ × AI × ビジネス）
GOOGLE_QUERIES_JA = [
    # コンテンツ × ビジネス
    "アニメ 興行収入",
    "アニメ 配信 契約",
    "アニメ 製作委員会 出資",
    "アニメ ライセンス 海外",
    "アニメ制作会社 決算 OR 買収",
    "コンテンツ 海外売上 OR 市場規模",
    # 手薄だったジャンルの補強（玩具・トレカ・出版・電子書籍・キャラクター商材）。
    # 深掘り記事の約6割がAI関連に偏っていたため、お金の動く別領域を足す。
    "玩具 OR フィギュア 市場規模 OR 売上 OR 決算",
    "トレーディングカード OR トレカ 市場 OR 売上 OR 決算",
    "電子書籍 OR 漫画アプリ 売上 OR 市場規模 OR 決算",
    "出版社 OR コミック 売上 OR 市場規模 OR 決算",
    "キャラクタービジネス OR 版権収入 OR ライセンス収入",
    # コンテンツ × AI
    "生成AI アニメ OR 映像 OR 映画",
    "AI 映像制作 OR アニメ制作",
    "生成AI 著作権 アニメ OR 映画 OR 映像",
    "AI 吹き替え OR 翻訳 アニメ OR 映画",
    "AI エンタメ 投資 OR 資金調達",
    # ペイウォール系・大手新聞を site: 指定で収集（本文は取れないが見出し＋概要で判定・表示）。
    # forbesjapan.com / newsweekjapan.jp はここから外した（2026-12-09）。2026-08-23に
    # fetcher.HTML_LISTINGS で日本版のトップページを直接読む経路を作り、本文が全文
    # 取れるようになったため、Googleニュース経由（リダイレクトURLで本文が取れない）は
    # 劣った重複でしかない。英語版の forbes.com / newsweek.com は別媒体なので残す。
    "アニメ OR コンテンツ産業 site:nikkei.com",
    "アニメ OR コンテンツ産業 site:business.nikkei.com",
    "アニメ OR コンテンツ産業 site:sankei.com",
    "アニメ OR コンテンツ産業 site:yomiuri.co.jp",
    "アニメ OR 生成AI site:gamebiz.jp",
]
GOOGLE_QUERIES_EN = [
    # コンテンツ × ビジネス
    "anime box office",
    "anime licensing deal",
    "anime streaming rights",
    "anime studio acquisition OR investment",
    # コンテンツ × AI
    "generative AI animation OR anime",
    "AI film production OR video generation studio",
    "generative AI content copyright OR licensing",
    "AI dubbing OR localization film OR anime",
    # オピニオン/ライフスタイル面（RSS非公開の媒体はGoogleニュースのパス付きsite:で収集。
    # ペイウォールでもタイトル+概要で判定・表示できればOK）
    # 「OR AI」は入れない。Bloomberg OpinionはAI金融/AI政策の論説を大量に出すため、
    # AIの1語がmovie/film/hollywood/streaming/animeの5語を飲み込む（実測: 55件中43件が
    # Nvidia・AI相場・AI政策、コンテンツ関連は1件のみ、採用0件）。AIを外すと1位に
    # 「Will Netflix Stomach Costly Flops From Its New Film Label?」が来る。
    "site:bloomberg.com/opinion movie OR film OR hollywood OR streaming OR anime",
    # site:newsweek.com/opinion は記事を返さない（Googleニュース上は「Result Page 564 for
    # Latest Opinion News & Archive」等の目次ページばかりで、全期間の収集実績0件）。
    # Newsweekの論説は下の site:newsweek.com 側で拾う。
    "site:reuters.com/lifestyle",
    # コラム/深掘りが多い一般媒体を site: 指定でテーマ絞り収集
    "anime OR animation OR \"generative AI\" site:hollywoodreporter.com",
    "anime OR animation OR \"generative AI\" site:reuters.com",
    # EconomistのエンタメビジネスはCulture以外(Business/Briefing/Leaders)にも載るため、
    # セクション横断のキーワード検索で補完（Culture直接フィードと併用）
    "anime OR animation OR film OR hollywood OR streaming OR \"generative AI\" site:economist.com",
    "anime OR animation OR \"generative AI\" site:forbes.com",
    "anime OR animation OR \"generative AI\" site:newsweek.com",
    "anime OR animation OR \"generative AI\" site:bloomberg.com",
]


def _label(q: str, lang: str) -> str:
    """digest表示用のソース名。site: クエリは媒体ドメインを見やすく出す。"""
    if "site:" in q:
        dom = q.split("site:", 1)[1].strip().split()[0]  # キーワード付きでもドメイン部だけ
        return f"Googleニュース({dom})"
    prefix = "Googleニュース" if lang == "ja" else "Google News"
    return f"{prefix}: {q}"


def all_feeds() -> list[tuple[str, str]]:
    feeds = list(DIRECT_FEEDS)
    for q in GOOGLE_QUERIES_JA:
        feeds.append((google_news_rss(q, "ja"), _label(q, "ja")))
    for q in GOOGLE_QUERIES_EN:
        feeds.append((google_news_rss(q, "en"), _label(q, "en")))
    return feeds
