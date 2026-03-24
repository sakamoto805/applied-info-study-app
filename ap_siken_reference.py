"""
応用情報試験.com「過去問道場」に掲載されている午前（科目A）の分野・収録問数。
参照: https://www.ap-siken.com/apkakomon.php
（サイト全体の過去問題は3,280問と記載。以下は分野別の中分類ごとの収録数の合計）
"""
from __future__ import annotations

from dataclasses import dataclass

REFERENCE_URL = "https://www.ap-siken.com/apkakomon.php"
SITE_TOTAL_QUESTIONS = 3280  # サイト表記の道場収録総数


@dataclass(frozen=True)
class Domain:
    """午前試験の中分類（過去問道場の分野名に合わせる）。"""

    key: str  # 内部キー（安定した識別子）
    name: str  # 表示名（サイトの分野名）
    group: str  # テクノロジ系 / マネジメント系 / ストラテジ系
    questions_in_db: int  # 道場に収録されている問題数（サイト表記）


# apkakomon.php に記載の分野別問数（取得時点のサイト情報に基づく）
AM_DOMAINS: tuple[Domain, ...] = (
    # テクノロジ系
    Domain("tech_kiso", "基礎理論", "テクノロジ系", 123),
    Domain("tech_algo", "アルゴリズムとプログラミング", "テクノロジ系", 119),
    Domain("tech_comp", "コンピュータ構成要素", "テクノロジ系", 110),
    Domain("tech_syscomp", "システム構成要素", "テクノロジ系", 136),
    Domain("tech_sw", "ソフトウェア", "テクノロジ系", 126),
    Domain("tech_hw", "ハードウェア", "テクノロジ系", 66),
    Domain("tech_ui", "ユーザーインタフェース", "テクノロジ系", 21),
    Domain("tech_media", "情報メディア", "テクノロジ系", 28),
    Domain("tech_db", "データベース", "テクノロジ系", 184),
    Domain("tech_net", "ネットワーク", "テクノロジ系", 160),
    Domain("tech_sec", "セキュリティ", "テクノロジ系", 264),
    Domain("tech_dev", "システム開発技術", "テクノロジ系", 110),
    Domain("tech_sw_mgmt", "ソフトウェア開発管理技術", "テクノロジ系", 61),
    # マネジメント系
    Domain("mgt_pm", "プロジェクトマネジメント", "マネジメント系", 107),
    Domain("mgt_sm", "サービスマネジメント", "マネジメント系", 81),
    Domain("mgt_audit", "システム監査", "マネジメント系", 74),
    # ストラテジ系
    Domain("strat_sys", "システム戦略", "ストラテジ系", 58),
    Domain("strat_plan", "システム企画", "ストラテジ系", 56),
    Domain("strat_mgmt", "経営戦略マネジメント", "ストラテジ系", 72),
    Domain("strat_tech", "技術戦略マネジメント", "ストラテジ系", 18),
    Domain("strat_bio", "ビジネスインダストリ", "ストラテジ系", 61),
    Domain("strat_corp", "企業活動", "ストラテジ系", 105),
    Domain("strat_law", "法務", "ストラテジ系", 86),
)


def am_domain_by_key() -> dict[str, Domain]:
    return {d.key: d for d in AM_DOMAINS}


def am_total_questions_default() -> int:
    """午前・中分類の収録問数の合計（バーンダウン「科目A」の既定総量）。"""
    return sum(d.questions_in_db for d in AM_DOMAINS)


def pm_total_questions_default() -> int:
    """サイト全体3280問 − 午前中分類合計を目安とした科目B（午後）の既定総量。"""
    return max(0, SITE_TOTAL_QUESTIONS - am_total_questions_default())


GROUP_COLORS = {
    "テクノロジ系": "#3b82f6",
    "マネジメント系": "#22c55e",
    "ストラテジ系": "#a855f7",
}
