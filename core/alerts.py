"""Monitorização contínua e alertas executivos proativos (+ notificação por email e webhook)."""
from __future__ import annotations

import json
import os
import smtplib
from email.message import EmailMessage

import pandas as pd

from . import config, db
from .ai import agent
from .countries import name
from .sources.http import http
from .sources.topics import EVENT_CATEGORIES

SMTP_HOST = os.getenv("SMTP_HOST", "")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
ALERT_EMAIL_TO = os.getenv("ALERT_EMAIL_TO", "")
ALERT_WEBHOOK_URL = os.getenv("ALERT_WEBHOOK_URL", "")   # Slack / Teams / genérico (JSON {"text": ...})
APP_URL = os.getenv("APP_URL", "")


def generate(wl, days: int = 3, use_ai: bool = True) -> list[int]:
    """Cria alertas para eventos graves recentes nos países da watchlist. Devolve IDs criados."""
    arts = db.articles_df(wl.countries, days=days)
    if arts.empty:
        return []
    thr = wl.alert_threshold or 4
    a = arts[(arts["severity"].fillna(0) >= thr) & (arts["relevance"].fillna(3) >= 3) & (arts["tier"].fillna(4) <= 3)]
    created = []
    for iso, g in a.groupby("iso3"):
        g = g.sort_values("severity", ascending=False).head(6)
        level = "CRÍTICO" if (g["severity"] >= 5).any() else "ELEVADO"
        lines = [f"- [{EVENT_CATEGORIES.get(r.category or '', '—')} · sev {int(r.severity)}] {r.title} ({r.source}) {r.url}"
                 for r in g.itertuples()]
        body = "\n".join(lines)
        if use_ai and config.ai_enabled():
            try:
                body = agent.complete(
                    f"Escreve um ALERTA EXECUTIVO (PT-PT, máx. 160 palavras) para a empresa: {wl.company_profile}\n"
                    f"País: {name(iso)}. Eventos:\n{body}\n\nEstrutura: **O que aconteceu** · **Porque importa para nós** · "
                    "**Ação imediata sugerida** (2–3 pontos). Cita as fontes pelo nome. Não inventes factos.",
                    model=config.ANTHROPIC_FAST_MODEL, max_tokens=600) + "\n\nFontes:\n" + body
            except Exception:  # noqa: BLE001
                pass
        aid = db.add_alert(wl.id, level, f"{level}: {name(iso)} — {g.iloc[0]['title'][:180]}", body, iso, list(g["id"]))
        if aid:
            created.append(aid)
    return created


def _send_email(subject: str, text: str) -> None:
    if not (SMTP_HOST and ALERT_EMAIL_TO):
        return
    msg = EmailMessage()
    msg["Subject"], msg["From"], msg["To"] = subject, SMTP_USER or "geopulse@localhost", ALERT_EMAIL_TO
    msg.set_content(text)
    with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=20) as s:
        s.starttls()
        if SMTP_USER:
            s.login(SMTP_USER, SMTP_PASSWORD)
        s.send_message(msg)


def _send_webhook(text: str) -> None:
    if ALERT_WEBHOOK_URL:
        http().post(ALERT_WEBHOOK_URL, data=json.dumps({"text": text}), headers={"Content-Type": "application/json"}, timeout=15)


def notify_pending() -> int:
    n = 0
    for a in db.list_alerts(status="novo"):
        if a.notified:
            continue
        text = f"{a.title}\n\n{a.body}" + (f"\n\nAbrir GeoPulse: {APP_URL}" if APP_URL else "")
        try:
            _send_email(f"[GeoPulse] {a.title}", text)
            _send_webhook(text)
            db.update_alert(a.id, notified=1)
            n += 1
        except Exception:  # noqa: BLE001
            continue
    return n


def channels() -> dict:
    return {"email": bool(SMTP_HOST and ALERT_EMAIL_TO), "webhook": bool(ALERT_WEBHOOK_URL)}


def alerts_df(wid: int | None = None) -> pd.DataFrame:
    rows = [{"id": a.id, "criado": a.created_at, "nivel": a.level, "titulo": a.title, "pais": a.iso3, "estado": a.status,
             "notificado": bool(a.notified), "corpo": a.body} for a in db.list_alerts(wid)]
    return pd.DataFrame(rows, columns=["id", "criado", "nivel", "titulo", "pais", "estado", "notificado", "corpo"])
