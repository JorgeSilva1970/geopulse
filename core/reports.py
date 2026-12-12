"""Exportação de relatórios (Markdown → HTML autónomo, pronto a imprimir para PDF)."""
from __future__ import annotations

import html
from datetime import datetime

try:
    import markdown as _md
except Exception:  # pragma: no cover
    _md = None

CSS = """
body{font-family:Inter,Segoe UI,Arial,sans-serif;max-width:960px;margin:40px auto;padding:0 24px;color:#1b2430;line-height:1.55}
h1{color:#0f2a44;border-bottom:3px solid #e4572e;padding-bottom:6px}h2{color:#0f2a44;margin-top:1.8em}
table{border-collapse:collapse;width:100%;margin:12px 0;font-size:.92em}th,td{border:1px solid #d5dbe3;padding:6px 8px;vertical-align:top}
th{background:#0f2a44;color:#fff}tr:nth-child(even) td{background:#f5f7fa}a{color:#1f6feb}
.meta{color:#6b7785;font-size:.85em}footer{margin-top:40px;color:#6b7785;font-size:.8em;border-top:1px solid #d5dbe3;padding-top:8px}
@media print{body{margin:0}a{color:#1b2430}}
"""


def to_html(markdown_text: str, title: str) -> str:
    body = (_md.markdown(markdown_text, extensions=["tables", "fenced_code", "sane_lists"]) if _md
            else f"<pre>{html.escape(markdown_text)}</pre>")
    now = datetime.now().strftime("%d/%m/%Y %H:%M")
    return (f"<!DOCTYPE html><html lang='pt-PT'><head><meta charset='utf-8'><title>{html.escape(title)}</title>"
            f"<style>{CSS}</style></head><body><p class='meta'>GeoPulse · gerado em {now}</p>{body}"
            "<footer>Documento de apoio à decisão gerado pelo GeoPulse. Verifique as fontes citadas; não constitui "
            "aconselhamento jurídico, de compliance ou financeiro.</footer></body></html>")
