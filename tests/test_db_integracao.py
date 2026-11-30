"""Testes de integração das conexões e dos usuários (D17).

Fixtures em conftest.py. Nenhum teste altera dados: as tentativas de criar tabela rodam em
transações desfeitas. Para rodar só estes: `pytest -m integracao`; para pular: `-m "not integracao"`.
"""

import pytest
from sqlalchemy import text

from brasil_em_dados import db
from tests.apoio_banco import BLOQUEIOS_READONLY, sqlstate_em_transacao_desfeita

pytestmark = pytest.mark.integracao

TABELA_TESTE = "teste_permissao_readonly"


def _banco_configurado() -> str:
    """O banco de PG_DATABASE (.env ou processo): o projeto pode rodar num banco de outro nome."""
    return db.ler_ambiente()["PG_DATABASE"]


# Usuário, banco e dono do banco. O dono bed_app é o que o 00_banco_e_usuarios.sql cria
# (OWNER bed_app) e distingue o banco do projeto de outro banco qualquer, como o postgres.
CONSULTA_CONEXAO = """
    SELECT current_user, current_database(), pg_get_userbyid(datdba)
    FROM pg_database WHERE datname = current_database()
"""


def test_bed_app_conecta_no_banco_configurado_e_criado_pelo_00(engine_app):
    with engine_app.connect() as conn:
        usuario, banco, dono = conn.execute(text(CONSULTA_CONEXAO)).one()
    assert (usuario, banco, dono) == ("bed_app", _banco_configurado(), "bed_app")


def test_bed_readonly_conecta_no_banco_configurado_e_criado_pelo_00(engine_readonly):
    with engine_readonly.connect() as conn:
        usuario, banco, dono = conn.execute(text(CONSULTA_CONEXAO)).one()
    assert (usuario, banco, dono) == ("bed_readonly", _banco_configurado(), "bed_app")


def test_bed_readonly_tem_transacao_somente_leitura_por_padrao(engine_readonly):
    with engine_readonly.connect() as conn:
        valor = conn.execute(text("SHOW default_transaction_read_only")).scalar()
    assert valor == "on"


def test_bed_readonly_nao_consegue_criar_tabela(engine_readonly):
    sqlstate = sqlstate_em_transacao_desfeita(
        engine_readonly,
        lambda conn: conn.execute(text(f"CREATE TABLE public.{TABELA_TESTE} (x integer)")))
    assert sqlstate in BLOQUEIOS_READONLY, f"CREATE TABLE não foi bloqueado (SQLSTATE {sqlstate})"
    # O que importa: a tabela não existe.
    with engine_readonly.connect() as conn:
        existe = conn.execute(text(f"SELECT to_regclass('public.{TABELA_TESTE}')")).scalar()
    assert existe is None


def test_bed_readonly_nao_consegue_criar_tabela_temporaria(engine_readonly):
    sqlstate = sqlstate_em_transacao_desfeita(
        engine_readonly,
        lambda conn: conn.execute(text(f"CREATE TEMP TABLE {TABELA_TESTE} (x integer)")))
    assert sqlstate in BLOQUEIOS_READONLY, (
        f"CREATE TEMP TABLE não foi bloqueado (SQLSTATE {sqlstate})")
