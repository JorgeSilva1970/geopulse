"""Recolha agendada (Render Cron Job): python -m jobs.collect

Para cada watchlist: recolhe notícias, classifica, atualiza indicadores (1×/semana), calcula o Índice GeoPulse,
guarda um snapshot, gera alertas executivos e notifica (email/webhook). Atualiza as listas de sanções semanalmente. Opcionalmente gera um briefing diário (GEOPULSE_DAILY_BRIEFING=1).
"""
from __future__ import annotations

import logging
import os
from datetime import date

from core import alerts, collector, config, context, db
from core.ai import agent

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("geopulse.cron")


def main() -> None:
    db.engine()
    db.ensure_demo_watchlist()
    weekly = date.today().weekday() == 0 or os.getenv("GEOPULSE_FORCE_INDICATORS") == "1"
    for wl in db.list_watchlists():
        log.info("Watchlist %s (%d países)", wl.name, len(wl.countries))
        rep = collector.collect_news(wl.countries, wl.topics, collector.CollectOptions(days=2))
        log.info("  novos itens: %s · avisos: %s", rep["novos"], len(rep["erros"]))
        log.info("  classificados: %s", collector.classify_pending(wl.countries, wl.company_profile))
        if weekly:
            log.info("  indicadores: %s", collector.refresh_indicators(wl.countries) or "ok")
        risk = collector.compute_risk(wl).dropna(subset=["score"])
        if not risk.empty:
            db.save_risk_snapshot(wl.id, risk)
        log.info("  alertas criados: %s", len(alerts.generate(wl)))
        if os.getenv("GEOPULSE_DAILY_BRIEFING") == "1" and config.ai_enabled():
            try:
                b = agent.briefing(context.build(wl, days=7), wl.name, ", ".join(wl.countries),
                                   "Briefing diário automático: o que mudou nas últimas 48 horas.", web_search=False)
                db.save_analysis("briefing", f"Briefing diário — {wl.name} — {date.today():%Y-%m-%d}", b, wid=wl.id)
            except Exception as exc:  # noqa: BLE001
                log.warning("  briefing falhou: %s", exc)
    if weekly or not db.sanctions_meta():
        n, errs = collector.refresh_sanctions()
        log.info("Listas de sanções: %s registos %s", n, errs or "")
    log.info("Notificações enviadas: %s", alerts.notify_pending())
    log.info("Artigos antigos removidos: %s", db.purge_old_articles(180))


if __name__ == "__main__":
    main()
