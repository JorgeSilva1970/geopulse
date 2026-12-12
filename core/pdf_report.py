"""PDF executivo do relatório de decisão (reportlab, fonte DejaVu para acentos e símbolos ω σ ≥)."""
from __future__ import annotations

import io
from html import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from .config import BASE_DIR
from .countries import name
from .industries import INDUSTRIES, OPERATION_TYPES, URGENCY

NAVY, ORANGE, GREY = colors.HexColor("#0F2A44"), colors.HexColor("#E4572E"), colors.HexColor("#6B7785")
LEVEL_COLOR = {"CRÍTICO": "#9B2226", "ELEVADO": "#E76F51", "MODERADO": "#E9C46A", "CONTROLADO": "#2A9D8F"}

_fonts = False


def _register():
    global _fonts
    if _fonts:
        return
    fd = BASE_DIR / "assets" / "fonts"
    pdfmetrics.registerFont(TTFont("DejaVu", str(fd / "DejaVuSans.ttf")))
    pdfmetrics.registerFont(TTFont("DejaVu-Bold", str(fd / "DejaVuSans-Bold.ttf")))
    pdfmetrics.registerFontFamily("DejaVu", normal="DejaVu", bold="DejaVu-Bold", italic="DejaVu", boldItalic="DejaVu-Bold")
    _fonts = True


def _styles():
    ss = getSampleStyleSheet()
    base = ParagraphStyle("b", parent=ss["Normal"], fontName="DejaVu", fontSize=9, leading=12.5, alignment=TA_LEFT)
    return {
        "b": base, "s": ParagraphStyle("s", parent=base, fontSize=7.5, leading=10, textColor=GREY),
        "h1": ParagraphStyle("h1", parent=base, fontName="DejaVu-Bold", fontSize=15, leading=19, textColor=NAVY),
        "h2": ParagraphStyle("h2", parent=base, fontName="DejaVu-Bold", fontSize=11, leading=14, textColor=NAVY,
                             spaceBefore=9, spaceAfter=4),
        "c": ParagraphStyle("c", parent=base, fontSize=7.8, leading=10),
    }


def _p(t, st):
    return Paragraph(escape(str(t if t is not None else "")).replace("\n", "<br/>"), st)


def _table(rows, widths, st, header=True):
    data = [[_p(c, st["c"]) for c in r] for r in rows]
    t = Table(data, colWidths=widths, repeatRows=1 if header else 0)
    style = [("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#D5DBE3")), ("VALIGN", (0, 0), (-1, -1), "TOP"),
             ("LEFTPADDING", (0, 0), (-1, -1), 3), ("RIGHTPADDING", (0, 0), (-1, -1), 3)]
    if header:
        style += [("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E8EEF5"))]
    t.setStyle(TableStyle(style))
    return t


def build(r: dict) -> bytes:
    _register()
    st = _styles()
    buf = io.BytesIO()
    W = A4[0] - 30 * mm

    def footer(canvas, doc):
        canvas.saveState()
        canvas.setFont("DejaVu", 7)
        canvas.setFillColor(GREY)
        canvas.drawString(15 * mm, 9 * mm, f"GeoPulse · {r.get('id')} · {r.get('gerado_em')} · apoio à decisão — "
                                          "não substitui aconselhamento jurídico/compliance")
        canvas.drawRightString(A4[0] - 15 * mm, 9 * mm, f"p. {doc.page}")
        canvas.restoreState()

    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm, topMargin=14 * mm,
                            bottomMargin=16 * mm, title=f"GeoPulse {r.get('id')}")
    p = r.get("pedido", {})
    fb = {s["id"]: s for s in r.get("catalogo", [])}

    def rf(ids):
        ids = [i for i in (ids or []) if i in fb]
        return (" " + " ".join(f"[{i}]" for i in ids)) if ids else ""

    E = [_p("Relatório de Alerta, Sugestão e Decisão Justificada", st["h1"]),
         _p(f"{r.get('id')} · {r.get('gerado_em')} · modo: {r.get('modo')}", st["s"]), Spacer(1, 4),
         _p(f"{INDUSTRIES.get(p.get('industria'), {}).get('label', p.get('industria') or '—')} · "
            f"{OPERATION_TYPES.get(p.get('operacao'), {}).get('label', '')} · contrapartes: "
            f"{', '.join(name(c) for c in p.get('contrapartes', [])) or '—'} · {URGENCY.get(p.get('urgencia'), '')}", st["b"]),
         Spacer(1, 6)]
    lvl = r.get("nivel_alerta", "ELEVADO")
    banner = Table([[_p(f"NÍVEL DE ALERTA: {lvl}", ParagraphStyle("x", parent=st["b"], fontName="DejaVu-Bold", textColor=colors.white)),
                     _p(f"Score {r.get('score_final')}/100", ParagraphStyle("y", parent=st["b"], textColor=colors.white)),
                     _p(f"DECISÃO: {r.get('decisao_recomendada')}", ParagraphStyle("z", parent=st["b"], fontName="DejaVu-Bold", textColor=colors.white))]],
                   colWidths=[W * 0.36, W * 0.24, W * 0.40])
    banner.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), colors.HexColor(LEVEL_COLOR.get(lvl, "#E76F51"))),
                                ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6)]))
    E += [banner, _p("1. Síntese executiva", st["h2"]), _p(r.get("sintese_executiva"), st["b"]), _p("2. Factos-chave", st["h2"])]
    for f in r.get("factos_chave", []):
        E.append(_p(f"• ({f.get('natureza', '')}) {f.get('facto')}{rf(f.get('fontes'))}", st["b"]))
    ch, pch = r.get("chokepoint", {}) or {}, (r.get("pre_analise") or {}).get("chokepoint") or {}
    E += [_p("3. Chokepoints e dependência estrutural", st["h2"]),
          _table([["ω (quota dominante)", "σ (substituibilidade)", "Aumento de custo num corte", "Mecanismos UE"],
                  [f"{ch.get('omega_pct', '—')}%", ch.get("sigma", "—"),
                   (f"{pch.get('aumento_custo_corte_pct'):,.0f}% — {pch.get('leitura', '')}"
                    if pch.get("aumento_custo_corte_pct") is not None else pch.get("leitura", "—")),
                   ch.get("estado_mecanismos_ue", "")]], [W * .2, W * .2, W * .25, W * .35], st),
          _p(f"{ch.get('avaliacao', '')} Critérios GeoDep: {'; '.join(ch.get('criterios_geodep', []) or ['—'])}", st["b"]),
          _p("4. Matriz de impacto", st["h2"]),
          _table([["Dimensão", "P", "I", "Análise"]] + [[m.get("dimensao"), m.get("probabilidade"), m.get("impacto"),
                                                       f"{m.get('analise')}{rf(m.get('fontes'))}"] for m in r.get("matriz_impacto", [])],
                 [W * .25, W * .05, W * .05, W * .65], st)]
    stt = (r.get("pre_analise") or {}).get("stress_test")
    if stt:
        E += [_p("5. Stress-test de margem (EBIT)", st["h2"]),
              _table([["Cenário", "Impacto", "EBIT", "Margem", "Δ EBIT"]] +
                     [[s["cenario"], f"{s['impacto_total']:,.0f} €", f"{s['ebit']:,.0f} €", f"{100 * s['margem_ebit']:.1f}%",
                       f"{100 * s['variacao_ebit_pct']:.0f}%"] for s in stt], [W * .3, W * .18, W * .18, W * .16, W * .18], st)]
    tri = (r.get("pre_analise") or {}).get("triagem_sancoes")
    if tri and tri.get("correspondencias"):
        E += [_p("Triagem de sanções — possíveis correspondências (verificação manual obrigatória)", st["h2"]),
              _table([["Consulta", "Nome na lista", "Lista / programa", "Score"]] +
                     [[h["consulta"], h["nome_lista"], f"{h['lista']} · {h['programa']}", h["score"]] for h in tri["correspondencias"][:10]],
                     [W * .22, W * .3, W * .36, W * .12], st)]
    E += [_p("6. Alternativas de decisão", st["h2"]),
          _table([["Opção", "Arquétipo", "Prós", "Contras", "Custo / reversib. / horizonte", "Nota"]] +
                 [[a.get("opcao"), a.get("arquetipo"), a.get("pros"), a.get("contras"),
                   f"{a.get('custo')} / {a.get('reversibilidade')} / {a.get('horizonte')}", a.get("pontuacao")]
                  for a in sorted(r.get("alternativas", []), key=lambda x: -float(x.get("pontuacao") or 0))],
                 [W * .2, W * .15, W * .2, W * .2, W * .17, W * .08], st)]
    e = r.get("estrategia", {})
    E += [_p("7. Decisão justificada (teoria dos jogos)", st["h2"]),
          Paragraph(f"<b>{escape(str(e.get('arquetipo')))}</b> · jogo: {escape(str(e.get('tipo_jogo')))} · "
                    f"choque: {escape(str(e.get('natureza_choque')))}", st["b"]),
          _p(e.get("justificacao"), st["b"]), _p("8. Plano de ação", st["h2"])]
    rows = [["Horizonte", "Ação", "Responsável"]]
    for k, lbl in (("imediato_0_30d", "0–30 dias"), ("tatico_3_6m", "3–6 meses"), ("estrutural_12m", "12+ meses")):
        rows += [[lbl, x.get("acao"), x.get("responsavel")] for x in (r.get("plano_acao", {}) or {}).get(k, [])]
    E += [_table(rows, [W * .15, W * .6, W * .25], st), _p("9. Alertas precoces e gatilhos", st["h2"]),
          _table([["Indicador", "Gatilho", "Ação"]] + [[a.get("indicador"), a.get("gatilho"), a.get("acao")]
                                                      for a in r.get("alertas_precoces", [])], [W * .4, W * .25, W * .35], st),
          _p("10. Incertezas", st["h2"])] + [_p(f"• {u}", st["b"]) for u in r.get("incertezas", [])]
    E.append(_p("11. Fontes e referências", st["h2"]))
    E.append(_table([["#", "Nível", "Fonte", "URL"]] +
                    [[s.get("id") or "—", s.get("nivel_label", "") + ("" if s.get("verificada") else " ⚠ não verificada"),
                      s.get("titulo"), s.get("url")] for s in r.get("fontes", [])], [W * .05, W * .2, W * .35, W * .4], st))
    doc.build(E, onFirstPage=footer, onLaterPages=footer)
    return buf.getvalue()
