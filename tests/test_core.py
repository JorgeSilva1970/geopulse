import math
import os

os.environ["DATABASE_URL"] = ""

import pandas as pd
import pytest

from core.analytics import dependencies as dep
from core.analytics import game_theory as gt
from core.analytics import risk_index, scenarios
from core.ai.agent import keyword_classify
from core.countries import name, to_iso3
from core.templates import build_workbook, templates_zip


def test_hhi_and_chokepoint():
    assert dep.hhi([1, 1]) == pytest.approx(0.5)
    assert dep.chokepoint_cost_increase(0.5, 3) == pytest.approx(math.sqrt(2) - 1)
    assert math.isinf(dep.chokepoint_cost_increase(1.0, 3))
    a, b = dep.chokepoint_cost_increase(0.5, 3), dep.chokepoint_cost_increase(0.9, 3)
    assert b > 5 * a  # não-linearidade


def test_import_dependencies_geodep():
    df = pd.DataFrame({"produto": ["X", "X", "Y", "Y", "Y"], "pais": ["CHN", "JPN", "DEU", "ESP", "FRA"],
                       "valor": [90, 10, 30, 30, 40], "hhi_mundial": [0.6, 0.6, 0.1, 0.1, 0.1],
                       "racio_imp_exp": [3, 3, 0.5, 0.5, 0.5]})
    r = dep.import_dependencies(df).set_index("produto")
    assert r.loc["X", "estado"] == "DEPENDÊNCIA"
    assert r.loc["Y", "estado"] == "Diversificado"
    cut = dep.country_cutoff(df, ["CHN"], 3).set_index("produto")
    assert cut.loc["X", "quota_perdida"] == pytest.approx(0.9)


def test_games():
    pd_game = gt.PRESETS["Canadá vs. potências médias — curto prazo (aceitar tarifas)"]
    assert gt.nash_equilibria(pd_game) == [(1, 1)]
    assert "Prisioneiro" in gt.classify(pd_game)
    sh = gt.PRESETS["Canadá vs. potências médias — reabertura permanente dos acordos"]
    assert set(gt.nash_equilibria(sh)) == {(0, 0), (1, 1)}
    assert "Veado" in gt.classify(sh)


def test_risk_index():
    wide = pd.DataFrame({"wgi_pv": [1.0, -1.5], "inflation": [2, 30], "gdp_growth": [2, -1]}, index=["PRT", "RUS"])
    r = risk_index.compute(["PRT", "RUS"], wide, None, pd.Series({"RUS": 80.0}), None,
                           pd.Series({"PRT": 10.0, "RUS": 90.0})).set_index("iso3")
    assert r.loc["RUS", "score"] > r.loc["PRT", "score"]
    assert r.loc["RUS", "company_risk"] > r.loc["PRT", "company_risk"]


def test_scenarios():
    df = pd.DataFrame({"prob": [0.5, 0.5], "impacto": [-4, 4]})
    assert scenarios.expected_impact(df) == (0.0, 4.0)
    rob = scenarios.robustness_matrix(["A", "B"], ["s1", "s2"],
                                      {("A", "s1"): 5, ("A", "s2"): -5, ("B", "s1"): 2, ("B", "s2"): 2}, {"s1": .5, "s2": .5})
    assert rob.index[0] == "B"


def test_countries_and_templates():
    assert to_iso3("Portugal") == "PRT" and to_iso3("PT") == "PRT" and name("DEU") == "Alemanha"
    assert len(build_workbook()) > 1000 and len(templates_zip()) > 1000


def test_keyword_classify():
    df = pd.DataFrame({"id": ["a", "b"], "title": ["EU imposes new sanctions on Russia", "Local festival"]})
    lb = {x["id"]: x for x in keyword_classify(df)}
    assert lb["a"]["category"] == "sancoes" and lb["b"]["category"] == "outro"


def test_db_roundtrip(tmp_path, monkeypatch):
    from core import db
    db.ensure_demo_watchlist()
    wl = db.list_watchlists()[0]
    n = db.upsert_articles([{"iso3": "CHN", "title": "China export controls on gallium", "url": "https://x.test/1"}])
    assert n in (0, 1)
    assert not db.articles_df(["CHN"]).empty
    db.replace_exposures(wl.id, pd.DataFrame({"iso3": ["CHN"], "tipo": ["fornecedores"], "valor": [10.0], "nota": [""]}))
    assert db.get_exposures(wl.id)["valor"].sum() == 10.0


# ----------------------------------------------------------------------------- v2
def test_credibility():
    from core.credibility import tier
    assert tier("https://ec.europa.eu/commission/x") == 1
    assert tier("https://www.ustr.gov/a") == 1
    assert tier("https://www.bruegel.org/x") == 2
    assert tier("https://www.ft.com/content/x") == 3
    assert tier("https://randomblog.example.com") == 4


def test_stress_cutoff_capped():
    from core.engine import stress
    inp = stress.StressInput(quota_input_pais=0.95, sigma=1.3)
    r = stress.run(inp).set_index("cenario")
    assert r.loc["Base", "impacto_total"] == 0
    assert r.loc["Rutura severa", "corte_abastecimento"] <= inp.receita * 0.95 * inp.margem_contribuicao + 1
    assert r.loc["Rutura severa", "ebit"] < r.loc["Choque moderado", "ebit"] < r.loc["Base", "ebit"]
    assert not stress.tornado(inp).empty


def test_doc_parser_and_concentration():
    from core.engine import doc_parser
    csv = b"componente,pais,fornecedor,valor\nIman,China,A,940\nIman,Japao,B,60\nConector,Alemanha,C,700\nConector,Vietname,D,300\n"
    d = doc_parser.parse(csv, "bom.csv")
    c = doc_parser.concentration(d.supply).set_index("produto")
    assert c.loc["Iman", "diversifyeu_50"] and not c.loc["Conector", "diversifyeu_50"]  # Alemanha é UE
    f = doc_parser.extract_facts("Força maior; pagamento em USD; FOB Xangai; HS 8505.11; origem China e EUA")
    assert "CHN" in f["paises"] and "USA" in f["paises"] and "FOB" in f["incoterms"] and "8505.11" in f["codigos_hs"]


def test_sanctions_screen():
    from core.sources import sanctions
    df = pd.DataFrame({"lista": ["OFAC SDN"], "uid": ["1"], "nome": ["ROSOBORONEXPORT"], "tipo": ["Entity"],
                       "programa": ["X"], "pais": [""], "obs": [""]})
    df["norm"] = df["nome"].map(sanctions.normalize)
    hits = sanctions.screen(["Rosoboronexport OAO", "Padaria Lisboa Lda"], df)
    assert list(hits["consulta"].unique()) == ["Rosoboronexport OAO"]


def test_decision_local_and_pdf():
    from core.engine import decision, report_render
    from core.pdf_report import build
    req = decision.DecisionRequest(descricao="Importar ímanes", industria="automovel", operacao="compra_importacao",
                                   contrapartes=["CHN", "RUS"], omega=0.85, pesquisa_web=False)
    rep = decision.analyze(req)
    assert rep["nivel_alerta"] in ("CRÍTICO", "ELEVADO") and rep["pre_analise"]["chokepoint"]["diversifyeu_50"]
    assert "RUS" in rep["pre_analise"]["regimes_sancoes"]
    assert len(rep["alternativas"]) >= 4 and rep["fontes"]
    assert "Fontes" in report_render.to_markdown(rep)
    assert build(rep)[:4] == b"%PDF"


def test_api(monkeypatch):
    import importlib
    monkeypatch.setenv("GEOPULSE_API_TOKEN", "tok")
    import api.main as m
    importlib.reload(m)
    from fastapi.testclient import TestClient
    c = TestClient(m.app)
    assert c.get("/health").status_code == 200
    assert c.get("/api/v1/meta").status_code == 401
    h = {"Authorization": "Bearer tok"}
    r = c.post("/api/v1/decision", headers=h, json={"descricao": "Exportar para os EUA", "operacao": "venda_exportacao",
                                                    "contrapartes": ["USA"], "pesquisa_web": False})
    assert r.status_code == 200 and r.json()["analysis_id"]
    assert c.get(f"/api/v1/reports/{r.json()['analysis_id']}/pdf", headers=h).content[:4] == b"%PDF"


def test_migration_adds_columns(tmp_path):
    import sqlalchemy as sa
    from core import db
    eng = sa.create_engine(f"sqlite:///{tmp_path / 'old.db'}")
    with eng.begin() as c:
        c.execute(sa.text("CREATE TABLE watchlists (id INTEGER PRIMARY KEY, name VARCHAR(120), countries JSON, sectors JSON, "
                          "topics JSON, company_profile TEXT, created_at DATETIME, updated_at DATETIME)"))
    db._migrate(eng)
    cols = {c["name"] for c in sa.inspect(eng).get_columns("watchlists")}
    assert {"industry", "hq", "activities", "hs_codes", "alert_threshold"} <= cols


def test_every_field_has_help():
    """Todos os campos de entrada das páginas têm legenda (ícone ❓)."""
    import ast
    import glob

    from core.help_texts import HELP
    widgets = {"text_input", "text_area", "number_input", "slider", "select_slider", "selectbox", "multiselect",
               "toggle", "checkbox", "radio", "file_uploader"}
    missing = []
    for f in glob.glob("views/*.py"):
        for node in ast.walk(ast.parse(open(f, encoding="utf-8").read())):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr in widgets:
                kw = {k.arg: k.value for k in node.keywords}
                if "help" not in kw:
                    missing.append(f"{f}:{node.lineno}")
                elif isinstance(kw["help"], ast.Subscript) and isinstance(kw["help"].slice, ast.Constant):
                    assert kw["help"].slice.value in HELP, f"chave inexistente em {f}:{node.lineno}"
    assert not missing, f"campos sem legenda: {missing}"


def test_malformed_model_report_does_not_break_outputs():
    """O modelo pode devolver texto onde se esperam objetos: ecrã/Markdown/PDF não podem falhar."""
    from unittest import mock

    from core import config
    from core.engine import decision, report_render
    from core.pdf_report import build
    bad = {"nivel_alerta": "ALTO", "score_risco": "70", "sintese_executiva": "x", "factos_chave": ["facto em texto"],
           "matriz_impacto": ["Tarifas: risco elevado"], "chokepoint": "texto", "alternativas": [{"opcao": "A", "pontuacao": "7,5"}, "B"],
           "estrategia": "aceitar", "plano_acao": {"imediato_0_30d": ["Rever contratos"]}, "alertas_precoces": ["GTA"],
           "incertezas": "y", "fontes_usadas": ["1", "x"], "fontes_adicionais": ["https://exemplo.pt"]}
    with mock.patch.object(config, "ai_enabled", lambda: True), mock.patch.object(decision, "structure", lambda *a, **k: dict(bad)):
        rep = decision.analyze(decision.DecisionRequest(descricao="teste", pesquisa_web=False))
    assert rep["nivel_alerta"] == "ELEVADO" and rep["factos_chave"][0]["facto"] == "facto em texto"
    assert rep["alternativas"][0]["pontuacao"] == 7.5 and rep["plano_acao"]["imediato_0_30d"][0]["acao"] == "Rever contratos"
    assert "facto em texto" in report_render.to_markdown(rep) and build(rep)[:4] == b"%PDF"
