"""タイトル類似によるクロスソース重複集約（追加ライブラリ不要の軽量版）。

同一ニュースが複数媒体から流入する（例: 「Ninja Hattori 8 Lions TV Asahi ライセンス契約」が
英語3媒体）。日英をまたいだ集約は埋め込みが要るため将来対応。ここは同一言語の言い換え
見出しを、有意トークンの Jaccard 類似で束ねる。
"""
from __future__ import annotations

import re
import unicodedata

# ありふれて区別に効かない語（英）。媒体名やニュース一般語も弱く除去。
_STOP = {
    "a", "an", "the", "and", "or", "of", "to", "for", "in", "on", "at", "as", "by",
    "is", "are", "be", "with", "from", "into", "over", "after", "new", "news",
    "latest", "com", "co", "jp", "anime", "first",
    # 一般的すぎて固有名にならない語（box office 等のノイズ対策）
    "box", "office", "weekend", "report", "says", "video",
}
# 日本語の助詞・一般語（bigramノイズ低減用）
_JA_STOP = {"する", "した", "して", "こと", "これ", "それ", "という", "など", "また"}


def _strip_source(title: str) -> str:
    """末尾の「 - 媒体名」「（媒体名）」等を弱く除去（媒体名は重複判定のノイズ）。"""
    title = re.sub(r"\s[-–—|]\s*[^-–—|]{1,30}$", "", title)
    title = re.sub(r"[（(][^（）()]{1,20}[）)]\s*$", "", title)
    return title


# 引用符付き作品名（'Spider-Man: Brand New Day' / 『鬼滅の刃』等）。位置を問わず除去。
# 話題作はレビュー/サントラ/興行/リーク等の別ストーリーが全て作品名を共有するため、
# 作品名トークンだけで誤マージされる（Spider-Man開幕週の記事が全部1カードに吸われた事故）。
_QUOTED_TITLE_RE = re.compile(
    "['‘]([^'’]{2,60})['’](?:s)?"      # 'Title' / 'Title's
    "|\"([^\"]{2,60})\""                               # "Title"
    "|[『「【]([^』」】]{2,60})[』」】]"                 # 『タイトル』「タイトル」【タイトル】
)


def _strip_work_titles(title: str) -> str:
    """引用符付きの作品名を全て除去してから類似判定する（残りの実質語で比較）。
    残りが空になる場合＝見出しが作品名そのものの場合は除去しない。"""
    rest = _QUOTED_TITLE_RE.sub(" ", title)
    return rest if rest.strip() else title


def tokens(title: str) -> set[str]:
    """有意トークン集合：英数語(2文字以上,ストップ語除く) + CJK文字bigram。"""
    t = _strip_work_titles(unicodedata.normalize("NFKC", _strip_source(title)))
    t = t.lower()
    words = {w for w in re.findall(r"[a-z0-9]{2,}", t) if w not in _STOP}
    cjk = re.findall(r"[぀-ヿ一-鿿]", t)
    bigrams = {cjk[i] + cjk[i + 1] for i in range(len(cjk) - 1)}
    bigrams -= _JA_STOP
    return words | bigrams


def similarity(a: str, b: str) -> float:
    ta, tb = tokens(a), tokens(b)
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta | tb)


# 「固有名を2語共有」規則（should_merge の3番目）で、それ単独では同一の出来事を
# 立証できない語。プラットフォーム名・企業名・ニュース一般語は、無関係な記事が
# 何百本も共有するため、2語そろっても別ニュースのことがある。
# 実測(2026-12-10, 直近ウィンドウ70件): 誤マージ4束の発火語は全てここの語だった。
#   steam+switch → 魔女裁判80万本 と 東方ProjectのSteamセール
#   deal+year    → Fox×Holywater分析 と Prime Video×Kar契約
#   netflix+special → Mat Franco特番 と Jon Rudnitsky特番
#   prime+series → Kai Cenat×Amazon と Fallout Shelter予告
# トークン自体は消さない（Jaccard/overlap では引き続き効かせる）。この規則でだけ
# 「2語のうち1語以上は一覧の外」を要求する。cenat/rascal 等の実際の固有名は一覧外
# なので、Kai Cenat(Variety＋Deadline) のような正しい統合は維持される。
_WEAK_ENTITY = {
    # 配信・プラットフォーム・ストア
    "netflix", "disney", "hulu", "crunchyroll", "abema", "roku", "peacock",
    "paramount", "max", "hbo", "prime", "amazon", "apple", "youtube", "tiktok",
    "steam", "switch", "nintendo", "playstation", "xbox", "epic",
    # 企業・スタジオ（単独では出来事を特定しない）
    "sony", "warner", "universal", "fox", "toei", "kadokawa", "bandai", "namco",
    "studio", "studios", "entertainment", "media", "group", "corp", "inc",
    # ニュース一般語（4文字以上で _STOP に入っていないもの）
    "deal", "deals", "pact", "year", "years", "week", "month", "season", "series",
    "special", "trailer", "launch", "launches", "announce", "announced",
    "announces", "reveal", "reveals", "release", "released", "releases",
    "film", "films", "movie", "movies", "show", "shows", "game", "games",
    "global", "worldwide", "million", "billion", "gross", "debut", "debuts",
    "streaming", "stream", "rights", "license", "licensing", "market",
    "sales", "revenue", "data", "chart", "charts", "ranking", "top",
    "signs", "inks", "lands", "sets", "star", "stars", "cast", "best", "more",
    # 以下は archive.jsonl の見出し5,356件で頻出する英数語(4文字以上)の上位100語を
    # 数えて拾った（2026-12-10）。固有名のつもりで残っていたが、無関係な記事が
    # 大量に共有する語。例: children+family（Prime Video×Kartoon契約 と
    # Children's & Family Emmy ノミネート発表が1束になっていた）。
    # 地理・市場
    "japan", "korea", "china", "india", "world", "international", "america",
    "american", "europe", "asia", "hollywood",
    # ジャンル・作品の種別・業界一般名詞
    "animation", "animated", "manga", "comic", "comics", "webtoon", "franchise",
    "generative", "content", "production", "theatrical", "premiere", "feature",
    "director", "producer", "creator", "creative", "company", "industry",
    "merger", "drama", "comedy", "action", "thriller", "horror", "fantasy",
    "documentary", "children", "family", "kids", "live", "short",
    # 賞・ランキング
    "awards", "award", "emmy", "oscar", "oscars", "nominations", "nominees",
    "winner", "winners", "list", "full", "record", "biggest",
    # 企業名の断片（単独では出来事を特定しない）
    "bros", "skydance", "kartoon",
    # 年・一般動詞・機能語（_STOP に入れると Jaccard の挙動まで変わるのでここだけ）
    "2025", "2026", "2027", "2028", "will", "that", "this", "about", "next",
    "time", "back", "down", "take", "takes", "make", "gets", "ever", "could",
    "post", "lead", "second", "date", "opening", "opens", "hits",
}

OVERLAP_MIN = 0.45  # 重なり係数（小さい方の集合基準）のしきい値
MIN_SHARED = 3      # 重なり係数で集約する際に必要な共有トークン数（一般語のみの誤マージ防止）

# 市場スコープ語（興行ニュースの「角度」を分けるため）。一方が世界/グローバル、
# 他方がUS/国内なら、同じ作品でも別ニュース扱いにして統合しない（別カードで表示）。
_GLOBAL_RE = re.compile(r"global|worldwide|overseas|world|international|グローバル|世界|海外", re.I)
_DOMESTIC_RE = re.compile(r"\bu\.?s\.?\b|\busa\b|\bdomestic\b|north america|国内|北米", re.I)


def _scope_conflict(a: str, b: str) -> bool:
    """一方が『グローバル/世界』、他方が『US/国内』の見出し＝別スコープの興行ニュース。
    同一作品でも角度が違うので統合しない（例: US興行 $124M vs グローバル興行 $257M）。
    スコープ語が無い一般の言い換え見出し（gumi出資 等）には影響しない。"""
    ga, gb = bool(_GLOBAL_RE.search(a)), bool(_GLOBAL_RE.search(b))
    da, db = bool(_DOMESTIC_RE.search(a)), bool(_DOMESTIC_RE.search(b))
    return (ga and db) or (gb and da)


# 英語の一般名詞は辞書で機械的に弱くする（手書きの一覧では追いつかないため）。
# 2026-12-11: 手書き一覧だけでは `federal`＋`credit` の共有で
# 「YouTubeが連邦税控除をクリエイターにも広げるよう働きかけ」(Variety) と
# 「トランプ『連邦映画税控除は通ると思う』」(Deadline) が1束になっていた。
# 出現頻度では分けられない（federal 9回 と godzilla 9回、children 8回 と sonic 6回が
# 同じ帯にいる）。分かれ目は頻度ではなく語の種類＝一般名詞か固有名詞か。
# web2 (/usr/share/dict/words) は約236,000語の英語語彙。federal/credit/special/children
# は載っており、cenat/holywater/chiikawa/godzilla/crunchyroll は載っていない。
# 辞書が無い環境では _WEAK_ENTITY だけで動く（挙動は緩くなるが壊れない）。
_DICT_PATH = "/usr/share/dict/words"


def _load_dict() -> frozenset[str]:
    try:
        with open(_DICT_PATH, encoding="utf-8", errors="ignore") as f:
            return frozenset(w.strip().lower() for w in f if len(w.strip()) >= 4)
    except OSError:
        return frozenset()


_ENGLISH_WORDS = _load_dict()


def _base_forms(t: str):
    """web2 は見出し語（原形）しか持たないので、素朴に語尾を戻した候補も試す。
    2026-12-11: shares/renewed/platforms/layoffs/insiders/steps が辞書に無いため
    固有名詞として扱われ、「Lioness は更新されず」が他の6本の更新ニュース全部と
    統合される磁石になっていた。"""
    yield t
    if t.endswith("ies") and len(t) > 4:
        yield t[:-3] + "y"
    if t.endswith("es") and len(t) > 4:
        yield t[:-2]
    if t.endswith("s") and len(t) > 4:
        yield t[:-1]
    if t.endswith("ed") and len(t) > 5:
        yield t[:-2]
        yield t[:-1]
    if t.endswith("ing") and len(t) > 6:
        yield t[:-3]
        yield t[:-3] + "e"
    if t.endswith("er") and len(t) > 5:
        yield t[:-2]
    if t.endswith("ly") and len(t) > 5:
        yield t[:-2]


def _is_weak(token: str) -> bool:
    """それ単独では「同一の出来事」を立証できない語か。"""
    if token in _WEAK_ENTITY:
        return True
    return any(f in _ENGLISH_WORDS for f in _base_forms(token))


def should_merge(a: str, b: str, threshold: float = 0.5) -> bool:
    """同一ニュースとみなすか。Jaccardが低くても、言い換え見出しを救うため
    「小さい方の集合に対する重なり（overlap係数）が高く、共有語が十分」なら集約する。
    ただし市場スコープが衝突（世界 vs US）する興行見出しは別ニュースとして分ける。
    """
    if _scope_conflict(a, b):
        return False
    ta, tb = tokens(a), tokens(b)
    if not ta or not tb:
        return False
    inter = len(ta & tb)
    if inter == 0:
        return False
    if inter / len(ta | tb) >= threshold:          # 通常のJaccard
        return True
    # 共有する語が多く、片方にほぼ含まれる（言い換え見出しの同一ニュース）
    overlap = inter / min(len(ta), len(tb))
    if overlap >= OVERLAP_MIN and inter >= MIN_SHARED and min(len(ta), len(tb)) >= 4:
        return True
    # 4文字以上の固有名（英数語）を2つ以上共有＝同一の出来事（例: MIXI＋Runway）。
    # 「一般語でない語を2語以上」共有することを要求する。1語でよい設計だと、
    # 固有名1語＋一般語1語で発火し、ある人物の名前を含む見出しがその人物の
    # 無関係な記事を全部吸い込む磁石になる（実測2026-12-11: pattinson 1語で
    # 「The Batman 2の発言」が007起用・Avengers再上映・Brad Pittの発言と統合、
    # ellison 1語で「Musk勧誘」がHBO Max統合発言・決算と統合）。
    # 実測: 直近2,500件で媒体をまたぐ発火が 660組 → 38組。
    strong = [t for t in (ta & tb) if t.isascii() and t.isalnum() and len(t) >= 4]
    if len(strong) < 2:
        return False
    return sum(1 for t in strong if not _is_weak(t)) >= 2


SKIP_SIM = 0.60  # 判定前の重複スキップ用のしきい値（表示時の集約より厳しい）


def is_duplicate(a: str, b: str, threshold: float = SKIP_SIM) -> bool:
    """判定前に「これは既出だから判定しない」と切るための重複判定。

    should_merge（表示時の集約）より意図的に厳しく、Jaccard だけで見る。
    重なり係数の救済・固有名2語の救済は使わない。

    理由は損失の非対称性（2026-12-11の監査で判明）:
    表示時の誤統合はカードが1枚にまとまるだけで、「報道媒体」行から元記事に
    辿れる。一方こちらの誤判定は記事が判定にすら回らず seen に記録されるので
    二度と現れない。実測では過去21日の重複スキップ963件のうち865件が
    別ニュースで、「【週末アニメ映画ランキング】魔法使いの夜 興行収入4.5億円」が
    「金曜ロードショーに興行収入51億円超えのアニメが登場」と同一視されて
    消えていた（共有は興行収入・億円・登場の定型句だけ。日本語を2文字刻みで
    比べるため、4文字の熟語1つで MIN_SHARED=3 を満たしてしまう）。
    """
    if _scope_conflict(a, b):
        return False
    ta, tb = tokens(a), tokens(b)
    if not ta or not tb:
        return False
    return len(ta & tb) / len(ta | tb) >= threshold


def cluster(titles: list[str], threshold: float = 0.5) -> list[list[int]]:
    """貪欲法でタイトルを近接クラスタにまとめ、各クラスタのインデックス列を返す。"""
    n = len(titles)
    used = [False] * n
    clusters: list[list[int]] = []
    for i in range(n):
        if used[i]:
            continue
        group = [i]
        used[i] = True
        for j in range(i + 1, n):
            if used[j]:
                continue
            if should_merge(titles[i], titles[j], threshold):
                group.append(j)
                used[j] = True
        clusters.append(group)
    return clusters


def is_similar(a: str, b: str, threshold: float = 0.5) -> bool:
    return should_merge(a, b, threshold)
