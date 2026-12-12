"""Modelos Excel em branco (1.ª folha = instruções) e leitura de uploads."""
from __future__ import annotations

import io
import zipfile

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill

from .countries import to_iso3

HEADER = PatternFill("solid", fgColor="0F2A44")

SHEETS = {
    "Exposicao_Paises": {
        "cols": ["pais", "tipo", "valor", "nota"],
        "example": [["CHN", "fornecedores", 1200000, "Eletrónica e ímanes"], ["USA", "clientes", 2500000, "Vendas"],
                    ["DEU", "clientes", 3100000, ""], ["TWN", "fornecedores", 400000, "Microcontroladores"]],
        "help": "Um registo por país e tipo de exposição. tipo ∈ fornecedores | clientes | ativos | pessoas | "
                "logística. valor em € (ou outra unidade comum a todas as linhas).",
    },
    "Dependencias_Import": {
        "cols": ["produto", "pais", "valor", "hhi_mundial", "racio_imp_exp"],
        "example": [["Ímanes de terras raras", "CHN", 900000, 0.62, 3.5], ["Ímanes de terras raras", "JPN", 100000, 0.62, 3.5],
                    ["Microcontroladores", "TWN", 300000, 0.35, 8], ["Microcontroladores", "MYS", 150000, 0.35, 8],
                    ["Aço laminado", "ESP", 500000, 0.12, 0.8], ["Aço laminado", "DEU", 400000, 0.12, 0.8]],
        "help": "Importações por produto e país fornecedor. hhi_mundial (0–1) = concentração das exportações mundiais "
                "do produto (critério C2; ex.: CEPII BACI/GeoDep, UN Comtrade). racio_imp_exp = importações/exportações "
                "do produto pelo seu país (C3). As duas últimas colunas são opcionais.",
    },
    "Dependencias_Export": {
        "cols": ["produto", "pais", "valor", "hhi_mundial_import", "racio_exp_imp"],
        "example": [["Componentes metalomecânicos", "DEU", 3000000, 0.2, 2.1],
                    ["Componentes metalomecânicos", "USA", 2000000, 0.2, 2.1],
                    ["Componentes metalomecânicos", "FRA", 300000, 0.2, 2.1]],
        "help": "Exportações por produto e país de destino. Colunas opcionais como acima (versão exportação).",
    },
}

INSTRUCTIONS = [
    "GeoPulse — modelos de carregamento de dados",
    "",
    "1. Preencha apenas as folhas de que precisa; mantenha os nomes das colunas na linha 1.",
    "2. País: use o código ISO3 (PRT, CHN, USA…). Também se aceita ISO2 ou o nome em PT/EN (é convertido).",
    "3. Apague as linhas de exemplo antes de carregar os seus dados.",
    "4. Valores numéricos sem símbolos de moeda; use a mesma unidade em toda a folha.",
    "5. Carregue o ficheiro na página respetiva: 'Watchlist & Exposição' ou 'Dependências & Chokepoints'.",
    "",
]


def build_workbook(with_examples: bool = True) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Instrucoes"
    for i, line in enumerate(INSTRUCTIONS + [f"• {k}: {v['help']}" for k, v in SHEETS.items()], start=1):
        c = ws.cell(row=i, column=1, value=line)
        c.alignment = Alignment(wrap_text=True, vertical="top")
    ws["A1"].font = Font(bold=True, size=14)
    ws.column_dimensions["A"].width = 120
    for name, spec in SHEETS.items():
        sh = wb.create_sheet(name)
        sh.append(spec["cols"])
        for c in sh[1]:
            c.font, c.fill = Font(bold=True, color="FFFFFF"), HEADER
        if with_examples:
            for row in spec["example"]:
                sh.append(row)
        for col in "ABCDE":
            sh.column_dimensions[col].width = 28
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def templates_zip() -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("GeoPulse_modelos_em_branco.xlsx", build_workbook(False))
        z.writestr("GeoPulse_modelos_com_exemplo.xlsx", build_workbook(True))
        for name, spec in SHEETS.items():
            z.writestr(f"{name}.csv", ",".join(spec["cols"]) + "\n")
        z.writestr("LEIA-ME.txt", "\n".join(INSTRUCTIONS + [f"{k}: {v['help']}" for k, v in SHEETS.items()]))
    return buf.getvalue()


def read_upload(file, sheet: str) -> pd.DataFrame:
    """Lê CSV ou a folha `sheet` de um Excel e normaliza a coluna 'pais' para ISO3."""
    fname = getattr(file, "name", "").lower()
    if fname.endswith((".xlsx", ".xlsm", ".xls")):
        xl = pd.ExcelFile(file)
        target = sheet if sheet in xl.sheet_names else xl.sheet_names[-1]
        df = xl.parse(target)
    else:
        df = pd.read_csv(file, sep=None, engine="python")
    df.columns = [str(c).strip().lower() for c in df.columns]
    if "pais" in df.columns:
        df["pais"] = df["pais"].map(lambda v: to_iso3(str(v)) or str(v).upper())
    return df.dropna(how="all")
