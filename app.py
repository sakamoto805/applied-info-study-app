"""
応用情報技術者試験 — 勉強進捗管理
科目A: 応用情報試験.com「過去問道場」の午前・中分類に準拠
https://www.ap-siken.com/apkakomon.php
"""
from __future__ import annotations

from datetime import date

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from ap_siken_reference import (
    AM_DOMAINS,
    GROUP_COLORS,
    REFERENCE_URL,
    SITE_TOTAL_QUESTIONS,
    am_total_questions_default,
    pm_total_questions_default,
)
from data_store import DEFAULT_DATA_PATH, LogEntry, load, merge_logs_by_date, parse_date, save

st.set_page_config(page_title="応用情報 進捗管理", layout="wide")


def ensure_default_meta(meta) -> bool:
    """目標が未設定のときだけ、サイトの分野別収録数で埋める（旧データの __legacy_total__ だけの場合は触らない）。"""
    changed = False
    if not meta.a_output_scope_by_domain:
        for d in AM_DOMAINS:
            meta.a_output_scope_by_domain[d.key] = float(d.questions_in_db)
            changed = True
    if meta.b_output_scope <= 0:
        meta.b_output_scope = float(pm_total_questions_default())
        changed = True
    return changed


def total_scope_a(meta) -> float:
    """科目Aアウトプットの目標合計（問）。"""
    s = sum(float(meta.a_output_scope_by_domain.get(d.key, 0)) for d in AM_DOMAINS)
    s += float(meta.a_output_scope_by_domain.get("__legacy_total__", 0))
    return s


def daily_a_output_sum(entry: LogEntry) -> float:
    return sum(float(v) for v in entry.a_output_by_domain.values())


def burn_down_series(
    sorted_dates: list[str],
    scope: float,
    daily_done: dict[str, float],
) -> tuple[list[str], list[float]]:
    remaining: list[float] = []
    cum = 0.0
    for d in sorted_dates:
        cum += daily_done.get(d, 0.0)
        remaining.append(max(0.0, scope - cum))
    return sorted_dates, remaining


def ideal_burn_line(
    start_d: date,
    end_d: date,
    scope: float,
    all_dates: list[str],
) -> list[float | None]:
    if not all_dates or scope <= 0:
        return [None] * len(all_dates)
    total_days = (end_d - start_d).days
    if total_days <= 0:
        return [None] * len(all_dates)
    out: list[float | None] = []
    for ds in all_dates:
        d = parse_date(ds)
        if d is None or d < start_d or d > end_d:
            out.append(None)
            continue
        day_index = (d - start_d).days
        ideal = scope * (1 - day_index / total_days)
        out.append(max(0.0, ideal))
    return out


def fig_bar_a_input(merged: dict[str, LogEntry], domain_keys: list[str]) -> go.Figure:
    """科目Aインプット: 中分野別の累計分（棒グラフ・色は系統別）。"""
    totals: dict[str, float] = {k: 0.0 for k in domain_keys}
    for e in merged.values():
        for k, m in e.a_input_minutes.items():
            if k in totals:
                totals[k] += float(m)
            else:
                totals[k] = totals.get(k, 0.0) + float(m)

    key_to_domain = {d.key: d for d in AM_DOMAINS}
    labels = []
    colors = []
    vals = []
    for k in domain_keys:
        d = key_to_domain.get(k)
        labels.append(d.name if d else k)
        colors.append(GROUP_COLORS.get(d.group, "#64748b") if d else "#94a3b8")
        vals.append(totals.get(k, 0.0))

    fig = go.Figure(
        data=[
            go.Bar(
                x=labels,
                y=vals,
                marker_color=colors,
                text=[f"{v:.0f}分" if v else "" for v in vals],
                textposition="outside",
            )
        ]
    )
    fig.update_layout(
        title="科目Aのインプット（過去問道場・午前の中分野別・累計分）",
        yaxis_title="分",
        height=480,
        margin=dict(t=50, b=120),
        xaxis_tickangle=-45,
    )
    return fig


def fig_burn_down(
    title: str,
    scope: float,
    merged: dict[str, LogEntry],
    daily_fn,
    exam_date_str: str,
    color: str,
) -> go.Figure:
    daily: dict[str, float] = {}
    for d, e in merged.items():
        daily[d] = daily.get(d, 0.0) + daily_fn(e)

    all_days = sorted(set(daily.keys()))
    if not all_days:
        all_days = [date.today().strftime("%Y-%m-%d")]

    _, rem = burn_down_series(all_days, scope, daily)

    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=all_days,
            y=rem,
            mode="lines+markers",
            name="実績（残り）",
            line=dict(color=color, width=2),
            marker=dict(size=8),
        )
    )

    ex = parse_date(exam_date_str)
    first = parse_date(all_days[0])
    if ex and first and scope > 0:
        ideal = ideal_burn_line(first, ex, scope, all_days)
        if any(v is not None for v in ideal):
            fig.add_trace(
                go.Scatter(
                    x=all_days,
                    y=ideal,
                    mode="lines",
                    name="理想線（線形）",
                    line=dict(color="#94a3b8", dash="dash", width=2),
                )
            )

    fig.update_layout(
        title=title,
        yaxis_title="残り問数",
        xaxis_title="日付",
        height=420,
        margin=dict(t=50, b=60),
        legend=dict(orientation="h", yanchor="bottom", y=1.02),
    )
    fig.update_yaxes(rangemode="tozero")
    return fig


def domain_input_form(prefix: str, domain_keys: list[str]) -> dict[str, float]:
    key_to_domain = {d.key: d for d in AM_DOMAINS}
    out: dict[str, float] = {}
    by_group: dict[str, list] = {}
    for k in domain_keys:
        d = key_to_domain.get(k)
        g = d.group if d else "その他"
        by_group.setdefault(g, []).append(k)

    for g in ("テクノロジ系", "マネジメント系", "ストラテジ系"):
        if g not in by_group:
            continue
        with st.expander(f"{g}（{len(by_group[g])}分野）", expanded=(g == "テクノロジ系")):
            cols = st.columns(3)
            for i, dk in enumerate(by_group[g]):
                dom = key_to_domain[dk]
                with cols[i % 3]:
                    v = st.number_input(
                        f"{dom.name}（分）",
                        min_value=0.0,
                        value=0.0,
                        step=15.0,
                        key=f"{prefix}_in_{dk}",
                    )
                    if v > 0:
                        out[dk] = v
    return out


def domain_output_form(prefix: str, domain_keys: list[str]) -> dict[str, float]:
    key_to_domain = {d.key: d for d in AM_DOMAINS}
    out: dict[str, float] = {}
    by_group: dict[str, list] = {}
    for k in domain_keys:
        d = key_to_domain.get(k)
        g = d.group if d else "その他"
        by_group.setdefault(g, []).append(k)

    for g in ("テクノロジ系", "マネジメント系", "ストラテジ系"):
        if g not in by_group:
            continue
        with st.expander(f"{g} — 今日解いた問数", expanded=False):
            cols = st.columns(3)
            for i, dk in enumerate(by_group[g]):
                dom = key_to_domain[dk]
                with cols[i % 3]:
                    v = st.number_input(
                        f"{dom.name}",
                        min_value=0.0,
                        value=0.0,
                        step=1.0,
                        key=f"{prefix}_out_{dk}",
                    )
                    if v > 0:
                        out[dk] = v
    return out


def main() -> None:
    st.title("応用情報技術者試験 — 勉強進捗管理")
    st.caption(
        f"午前（科目A）の分野・収録問数は "
        f"[応用情報試験.com・過去問道場]({REFERENCE_URL}) "
        f"の分類に合わせています（サイト全体 {SITE_TOTAL_QUESTIONS} 問のうち、"
        f"午前中分類の合計は {am_total_questions_default()} 問を既定の目標に使用）。"
    )

    data = load()
    if ensure_default_meta(data.meta):
        save(data)

    domain_keys = [d.key for d in AM_DOMAINS]

    with st.sidebar:
        st.header("全体設定")
        st.markdown(f"[過去問道場を開く]({REFERENCE_URL})")
        data.meta.exam_date = st.text_input(
            "試験日（YYYY-MM-DD）",
            value=data.meta.exam_date or date.today().strftime("%Y-%m-%d"),
        )
        data.meta.b_output_scope = st.number_input(
            "科目B（午後）アウトプットの目標総問数",
            min_value=0.0,
            value=float(data.meta.b_output_scope),
            step=10.0,
            help=f"既定: サイト全体 {SITE_TOTAL_QUESTIONS} 問 − 午前中分類合計 {am_total_questions_default()} 問 = {pm_total_questions_default()} 問（目安）",
        )
        if st.button("午前の目標問数をサイトの収録数で上書き"):
            for d in AM_DOMAINS:
                data.meta.a_output_scope_by_domain[d.key] = float(d.questions_in_db)
            save(data)
            st.success("更新しました")
            st.rerun()

        with st.expander("午前・分野別の目標問数（上級）"):
            st.caption("道場の分野別に合わせて調整できます。")
            for d in AM_DOMAINS:
                data.meta.a_output_scope_by_domain[d.key] = float(
                    st.number_input(
                        d.name,
                        min_value=0.0,
                        value=float(data.meta.a_output_scope_by_domain.get(d.key, d.questions_in_db)),
                        step=1.0,
                        key=f"scope_{d.key}",
                    )
                )

        if st.button("設定を保存"):
            save(data)
            st.success("保存しました")

        st.divider()
        st.caption(f"データ: `{DEFAULT_DATA_PATH}`")

    tabs = st.tabs(["記録入力", "進捗閲覧"])

    with tabs[0]:
        st.subheader("今日の記録を追加")
        log_date = st.date_input("日付", value=date.today())

        st.markdown("##### 科目Aのインプット（学習時間・分）")
        a_input_vals = domain_input_form("log", domain_keys)

        st.markdown("##### 科目Aのアウトプット（過去問・解いた問数）")
        a_out_vals = domain_output_form("log", domain_keys)

        st.markdown("##### 科目Bのアウトプット（午後・解いた問数）")
        b_out = st.number_input(
            "科目B 合計（問）",
            min_value=0.0,
            value=0.0,
            step=1.0,
        )

        if st.button("記録を反映", type="primary"):
            ds = log_date.strftime("%Y-%m-%d")
            entry = LogEntry(
                date=ds,
                a_input_minutes=dict(a_input_vals),
                a_output_by_domain=dict(a_out_vals),
                b_output_done=float(b_out),
            )
            if (
                not entry.a_input_minutes
                and not entry.a_output_by_domain
                and entry.b_output_done == 0
            ):
                st.warning("いずれかの項目を入力してください。")
            else:
                data.logs.append(entry)
                save(data)
                st.success("保存しました。")
                st.rerun()

    merged = merge_logs_by_date(data.logs)
    scope_a = total_scope_a(data.meta)

    with tabs[1]:
        if not merged:
            st.info("ログがまだありません。上のフォームから記録を追加してください。")

        st.divider()
        g1, g2 = st.columns(2)
        with g1:
            st.plotly_chart(
                fig_bar_a_input(merged, domain_keys),
                use_container_width=True,
            )
        with g2:
            st.plotly_chart(
                fig_burn_down(
                    "科目Aのアウトプット（バーンダウン・午前・合計）",
                    scope_a,
                    merged,
                    daily_a_output_sum,
                    data.meta.exam_date,
                    "#22c55e",
                ),
                use_container_width=True,
            )

        st.plotly_chart(
            fig_burn_down(
                "科目Bのアウトプット（バーンダウン・午後・合計）",
                data.meta.b_output_scope,
                merged,
                lambda e: float(e.b_output_done),
                data.meta.exam_date,
                "#f97316",
            ),
            use_container_width=True,
        )

        st.divider()
        st.subheader("科目A（分野別）の内訳")
        key_to_domain = {d.key: d for d in AM_DOMAINS}
        selected_domain_key = st.selectbox(
            "表示する分野",
            domain_keys,
            format_func=lambda k: key_to_domain[k].name,
        )
        selected_domain = key_to_domain[selected_domain_key]
        selected_goal = float(
            data.meta.a_output_scope_by_domain.get(
                selected_domain_key,
                selected_domain.questions_in_db,
            )
        )
        st.caption(f"目標: {selected_goal:.0f} 問")

        st.plotly_chart(
            fig_burn_down(
                f"科目A（{selected_domain.name}）のバーンダウン",
                selected_goal,
                merged,
                lambda e, dk=selected_domain_key: float(e.a_output_by_domain.get(dk, 0.0)),
                data.meta.exam_date,
                GROUP_COLORS.get(selected_domain.group, "#22c55e"),
            ),
            use_container_width=True,
        )

        # 分野ごとの「累計（達成）」を折れ線で表示（バーンダウンの累積版）
        dates_sorted = sorted(merged.keys()) if merged else [date.today().strftime("%Y-%m-%d")]
        daily_vals = [
            float(merged[d].a_output_by_domain.get(selected_domain_key, 0.0))
            for d in dates_sorted
        ] if merged else [0.0]
        cum_vals: list[float] = []
        s = 0.0
        for v in daily_vals:
            s += v
            cum_vals.append(s)

        fig_cum = go.Figure()
        fig_cum.add_trace(
            go.Scatter(
                x=dates_sorted,
                y=cum_vals,
                mode="lines+markers",
                name="累計（解いた問数）",
                line=dict(
                    color=GROUP_COLORS.get(selected_domain.group, "#22c55e"),
                    width=2,
                ),
                marker=dict(size=8),
            )
        )
        fig_cum.add_trace(
            go.Scatter(
                x=dates_sorted,
                y=[selected_goal] * len(dates_sorted),
                mode="lines",
                name="目標",
                line=dict(color="#94a3b8", dash="dash", width=2),
            )
        )
        fig_cum.update_layout(
            title=f"科目A（{selected_domain.name}）累計推移",
            yaxis_title="問数",
            xaxis_title="日付",
            height=380,
            margin=dict(t=50, b=60),
            legend=dict(orientation="h", yanchor="bottom", y=1.02),
        )
        fig_cum.update_yaxes(rangemode="tozero")
        st.plotly_chart(fig_cum, use_container_width=True)

        with st.expander("科目A — 分野別の累計（解いた問数）"):
            cum: dict[str, float] = {k: 0.0 for k in domain_keys}
            for e in sorted(data.logs, key=lambda x: x.date):
                for k, v in e.a_output_by_domain.items():
                    if k in cum:
                        cum[k] += float(v)
                    elif not k.startswith("__"):
                        cum[k] = cum.get(k, 0.0) + float(v)
            rows = []
            key_to_domain = {d.key: d for d in AM_DOMAINS}
            for k in domain_keys:
                d = key_to_domain[k]
                goal = float(data.meta.a_output_scope_by_domain.get(k, d.questions_in_db))
                done = cum.get(k, 0.0)
                rows.append(
                    {
                        "系": d.group,
                        "分野": d.name,
                        "目標": goal,
                        "累計": done,
                        "残り": max(0.0, goal - done),
                    }
                )
            st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

        with st.expander("生データ（ログ一覧）"):
            if data.logs:
                rows = []
                for e in sorted(data.logs, key=lambda x: x.date, reverse=True):
                    rows.append(
                        {
                            "日付": e.date,
                            "Aインプット": e.a_input_minutes,
                            "Aアウトプット": e.a_output_by_domain,
                            "B": e.b_output_done,
                        }
                    )
                st.dataframe(pd.DataFrame(rows), use_container_width=True)
            else:
                st.write("なし")

        with st.expander("ログを削除（最新1件）"):
            if st.button("直近の1件を削除") and data.logs:
                data.logs.pop()
                save(data)
                st.success("削除しました")
                st.rerun()


if __name__ == "__main__":
    main()
