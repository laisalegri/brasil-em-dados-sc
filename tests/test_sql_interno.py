"""SQL fixo do código em sql/internas/ (D41/D42), o 00 com o nome do banco por variável e o
script de estudo com as listas de credenciais do agente. Sem banco."""

import importlib.util
import re

import pytest

from brasil_em_dados import sql_interno
from brasil_em_dados.config import PASTA_DDL, PASTA_SQL_INTERNAS, RAIZ_PROJETO

ARQUIVOS = sorted(PASTA_SQL_INTERNAS.glob("*.sql"))
CHAMADA = re.compile(r"sql_interno\.ler\(\"([a-z0-9_]+)\"\)")


def test_cada_consulta_usada_no_codigo_existe_e_cada_arquivo_e_usado():
    usadas = set()
    for arquivo in (RAIZ_PROJETO / "src").rglob("*.py"):
        usadas |= set(CHAMADA.findall(arquivo.read_text(encoding="utf-8")))
    assert usadas == {a.stem for a in ARQUIVOS}


@pytest.mark.parametrize("arquivo", ARQUIVOS, ids=lambda a: a.name)
def test_arquivo_tem_descricao_e_nenhuma_credencial(arquivo):
    texto = arquivo.read_text(encoding="utf-8")
    assert texto.startswith("-- "), "a primeira linha descreve onde a consulta é usada"
    assert not re.search(r"password|senha|postgres(?:ql)?://", texto, re.IGNORECASE)


@pytest.mark.parametrize("nome", ["../ddl/00_banco_e_usuarios", "Maiuscula", "x y", ""])
def test_nome_fora_do_padrao_e_recusado(nome):
    with pytest.raises(sql_interno.ErroSqlInterno):
        sql_interno.ler(nome)


def test_arquivo_inexistente_e_recusado(tmp_path):
    with pytest.raises(sql_interno.ErroSqlInterno, match="inexistente"):
        sql_interno.ler("nao_existe", tmp_path)


def test_registro_do_ddl_e_o_mesmo_de_antes():
    """A tabela public.ddl_aplicado continua com as mesmas colunas e restrições."""
    criar = sql_interno.ler("registro_ddl_criar")
    assert "CREATE TABLE IF NOT EXISTS public.ddl_aplicado" in criar
    assert r"'^[0-9]{2}_[a-z0-9_]+\.sql$'" in criar and "'^[0-9a-f]{64}$'" in criar


# -- 00_banco_e_usuarios.sql: nome do banco pela variável do psql ---------------------------------

def test_00_usa_a_variavel_banco_com_o_padrao_brasil_em_dados():
    texto = (PASTA_DDL / "00_banco_e_usuarios.sql").read_text(encoding="utf-8")
    comandos = [l for l in texto.splitlines() if l.strip() and not l.lstrip().startswith("--")]
    assert r"\if :{?banco}" in comandos and r"    \set banco brasil_em_dados" in comandos
    # Fora do padrão da variável, o nome não aparece em nenhum comando.
    fixos = [l for l in comandos if "brasil_em_dados" in l and r"\set banco" not in l]
    assert not fixos
    assert r"\connect :banco" in comandos
    assert sum(':"banco"' in l for l in comandos) == 3  # REVOKE e dois GRANT
    assert "format('CREATE DATABASE %I" in texto and "datname = :'banco'" in texto


# -- scripts/estudo_agent_sdk.py ------------------------------------------------------------------

def test_estudo_usa_as_listas_de_credenciais_do_agente():
    from brasil_em_dados.verificacao import seguranca

    caminho = RAIZ_PROJETO / "scripts" / "estudo_agent_sdk.py"
    spec = importlib.util.spec_from_file_location("estudo_agent_sdk_listas", caminho)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    assert modulo.CREDENCIAIS_DE_API is seguranca.CREDENCIAIS_DE_API
    assert modulo.PROVEDORES_DE_NUVEM is seguranca.PROVEDORES_DE_NUVEM
