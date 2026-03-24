"""応用情報 勉強ログの永続化（JSON）。"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import date, datetime
from pathlib import Path
from typing import Any

DEFAULT_DATA_PATH = Path(__file__).resolve().parent / "study_data.json"


@dataclass
class Meta:
    exam_date: str = ""  # YYYY-MM-DD
    # 科目A: 分野別の目標問数（キーは ap_siken_reference.Domain.key）
    a_output_scope_by_domain: dict[str, float] = field(default_factory=dict)
    b_output_scope: float = 0.0  # 科目B（午後）の総目標問数


@dataclass
class LogEntry:
    date: str  # YYYY-MM-DD
    # 科目Aインプット: 分野キー -> 分
    a_input_minutes: dict[str, float] = field(default_factory=dict)
    # 科目Aアウトプット: 分野キー -> その日に解いた問数
    a_output_by_domain: dict[str, float] = field(default_factory=dict)
    # 科目Bアウトプット: 1日の合計（問数）
    b_output_done: float = 0.0


@dataclass
class StudyData:
    meta: Meta = field(default_factory=Meta)
    logs: list[LogEntry] = field(default_factory=list)


def _parse_entry(d: dict[str, Any]) -> LogEntry:
    legacy_a = float(d.get("a_output_done") or 0)
    out_dom = dict(d.get("a_output_by_domain") or {})
    if legacy_a and not out_dom:
        out_dom["__legacy_total__"] = legacy_a
    return LogEntry(
        date=d["date"],
        a_input_minutes=dict(d.get("a_input_minutes") or {}),
        a_output_by_domain=out_dom,
        b_output_done=float(d.get("b_output_done") or 0),
    )


def _parse_meta(raw: dict[str, Any]) -> Meta:
    m = Meta(
        exam_date=str(raw.get("exam_date") or ""),
        b_output_scope=float(raw.get("b_output_scope") or 0),
    )
    scopes = raw.get("a_output_scope_by_domain")
    if isinstance(scopes, dict) and scopes:
        m.a_output_scope_by_domain = {str(k): float(v) for k, v in scopes.items()}
    else:
        legacy = float(raw.get("a_output_scope") or 0)
        if legacy > 0:
            m.a_output_scope_by_domain = {"__legacy_total__": legacy}
    return m


def load(path: Path | None = None) -> StudyData:
    p = path or DEFAULT_DATA_PATH
    if not p.exists():
        return StudyData()
    raw = json.loads(p.read_text(encoding="utf-8"))
    meta = _parse_meta(raw.get("meta") or {})
    logs = [_parse_entry(x) for x in raw.get("logs", [])]
    return StudyData(meta=meta, logs=logs)


def save(data: StudyData, path: Path | None = None) -> None:
    p = path or DEFAULT_DATA_PATH
    payload = {
        "meta": asdict(data.meta),
        "logs": [asdict(e) for e in data.logs],
    }
    p.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def merge_logs_by_date(logs: list[LogEntry]) -> dict[str, LogEntry]:
    """同一日のログを1件に集約。"""
    by: dict[str, LogEntry] = {}
    for e in sorted(logs, key=lambda x: x.date):
        if e.date not in by:
            by[e.date] = LogEntry(
                date=e.date,
                a_input_minutes=dict(e.a_input_minutes),
                a_output_by_domain=dict(e.a_output_by_domain),
                b_output_done=e.b_output_done,
            )
        else:
            cur = by[e.date]
            for k, v in e.a_input_minutes.items():
                cur.a_input_minutes[k] = cur.a_input_minutes.get(k, 0) + v
            for k, v in e.a_output_by_domain.items():
                cur.a_output_by_domain[k] = cur.a_output_by_domain.get(k, 0) + v
            cur.b_output_done += e.b_output_done
    return by


def parse_date(s: str) -> date | None:
    s = (s or "").strip()
    if not s:
        return None
    try:
        return datetime.strptime(s, "%Y-%m-%d").date()
    except ValueError:
        return None
