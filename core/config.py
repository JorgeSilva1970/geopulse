"""Configuração central do GeoPulse (variáveis de ambiente com valores por omissão)."""
from __future__ import annotations

import os
from pathlib import Path

try:  # .env local (desenvolvimento); no Render as variáveis vêm do painel
    from dotenv import load_dotenv

    load_dotenv()
except Exception:  # pragma: no cover
    pass

BASE_DIR = Path(__file__).resolve().parent.parent

APP_NAME = "GeoPulse"
APP_TAGLINE = "Inteligência geoeconómica para decisões de gestão"
APP_VERSION = "2.0.0"


def _db_url() -> str:
    url = os.getenv("DATABASE_URL", "").strip()
    if not url:
        return f"sqlite:///{BASE_DIR / 'geopulse.db'}"
    # O Render entrega postgres:// — o SQLAlchemy 2 + psycopg3 precisa de postgresql+psycopg://
    if url.startswith("postgres://"):
        url = url.replace("postgres://", "postgresql+psycopg://", 1)
    elif url.startswith("postgresql://"):
        url = url.replace("postgresql://", "postgresql+psycopg://", 1)
    return url


DATABASE_URL = _db_url()

# --- Claude (Anthropic) -------------------------------------------------------
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "").strip()
# Modelo principal (análise/briefings) e modelo rápido (classificação em lote)
ANTHROPIC_MODEL = os.getenv("ANTHROPIC_MODEL", "claude-sonnet-5-5")
ANTHROPIC_FAST_MODEL = os.getenv("ANTHROPIC_FAST_MODEL", "claude-haiku-5-5")
# Ferramenta de pesquisa web do lado do servidor da API (opcional)
ANTHROPIC_WEB_SEARCH_TOOL = os.getenv("ANTHROPIC_WEB_SEARCH_TOOL", "web_search_20250305")
ANTHROPIC_WEB_SEARCH_MAX_USES = int(os.getenv("ANTHROPIC_WEB_SEARCH_MAX_USES", "5"))

# --- Fontes de dados -----------------------------------------------------------
RELIEFWEB_APPNAME = os.getenv("RELIEFWEB_APPNAME", "").strip()  # appname aprovado pela ReliefWeb (opcional)
INSNAPS_URL = os.getenv("INSNAPS_URL", "https://www.producthunt.com/products/geopolitics-conflict-monitor")
HTTP_TIMEOUT = int(os.getenv("HTTP_TIMEOUT", "25"))
USER_AGENT = os.getenv("USER_AGENT", "GeoPulse/1.0 (strategic analysis; contact: admin@example.com)")

# Proteção simples por palavra-passe (opcional) — recomendado no Render
APP_PASSWORD = os.getenv("APP_PASSWORD", "").strip()


def ai_enabled() -> bool:
    return bool(ANTHROPIC_API_KEY)
