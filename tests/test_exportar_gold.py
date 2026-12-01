"""Exportador da GOLD para Parquet (D40), sem banco: tipos, valores exatos, metadados e CLI."""

import logging
import subprocess
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from unittest.mock import patch

import duckdb
import pandas as pd
import pytest

from brasil_em_dados import exportar_gold as ex
from brasil_em_dados.db import ErroConfiguracao

BRT = timezone(timedelta(hours=-3))


@pytest.mark.parametrize("tipo, precisao, escala, esperado", [
    ("numeric", 18, 2, "DECIMAL(18,2)"),
    ("numeric", None, None, "DECIMAL(38,10)"),
    ("text", None, None, "VARCHAR"),
    ("smallint", 16, 0, "SMALLINT"),
    ("bigint", 64, 0, "BIGINT"),
    ("boolean", None, None, "BOOLEAN"),
    ("timestamp with time zone", None, None, "TIMESTAMPTZ"),
])
def test_tipo_do_postgres_vira_tipo_do_parquet(tipo, precisao, escala, esperado):
    assert ex.tipo_duckdb(tipo, precisao, escala) == esperado


def test_tipo_sem_correspondencia_e_recusado():
    with pytest.raises(ex.ErroExportacao):
        ex.tipo_duckdb("jsonb", None, None)


def test_decimais_que_cabem_passam():
    ex.conferir_decimais(pd.Series([Decimal("8.0984"), Decimal("513392972000.00"), None]),
                         38, 10, "v.c")


@pytest.mark.parametrize("valor", [Decimal("0.00000000001"), Decimal("1" * 29)])
def test_decimal_que_nao_cabe_e_recusado(valor):
    with pytest.raises(ex.ErroExportacao, match="v.c"):
        ex.conferir_decimais(pd.Series([valor]), 38, 10, "v.c")


@pytest.mark.parametrize("valor, esperado", [
    (None, None), (float("nan"), None), (pd.NA, None), (pd.NaT, None),
    (2013.0, "2013"),  # inteiro de coluna com NULL, lido como float
    (Decimal("6362734.00"), "6362734.00"), (True, "True"), ("Água Doce", "Água Doce"),
    (datetime(2026, 11, 14, 20, 38, 5, tzinfo=BRT), "2026-11-14T20:38:05-03:00"),
])
def test_valor_vira_texto_para_o_cast(valor, esperado):
    assert ex._texto_ou_nulo(valor) == esperado


def test_parquet_guarda_tipos_valores_exatos_e_nulos(tmp_path):
    df = pd.DataFrame({
        "cod": ["4212650", "4205407"],
        "ano": [2012.0, None],
        "valor": [Decimal("12345678901234.56"), None],
        "percentual": [Decimal("8.0984"), Decimal("-0.0001")],
        "comparavel": [True, None],
        "coleta": [datetime(2026, 11, 14, 20, 38, 5, tzinfo=BRT)] * 2,
    })
    colunas = [("cod", "VARCHAR"), ("ano", "SMALLINT"), ("valor", "DECIMAL(18,2)"),
               ("percentual", "DECIMAL(38,10)"), ("comparavel", "BOOLEAN"),
               ("coleta", "TIMESTAMPTZ")]
    arquivo = tmp_path / "t.parquet"
    assert ex.gravar_parquet(df, colunas, arquivo) == 2
    with duckdb.connect() as conexao:
        conexao.execute("SET TimeZone = 'UTC'")
        tipos = [linha[1] for linha in conexao.execute(
            f"DESCRIBE SELECT * FROM '{arquivo.as_posix()}'").fetchall()]
        linhas = conexao.execute(f"SELECT * FROM '{arquivo.as_posix()}' ORDER BY cod").fetchall()
    assert tipos == ["VARCHAR", "SMALLINT", "DECIMAL(18,2)", "DECIMAL(38,10)", "BOOLEAN",
                     "TIMESTAMP WITH TIME ZONE"]
    assert linhas[0][:5] == ("4205407", None, None, Decimal("-0.0001"), None)
    assert linhas[1][:5] == ("4212650", 2012, Decimal("12345678901234.56"), Decimal("8.0984"),
                             True)
    assert linhas[1][5] == datetime(2026, 11, 14, 23, 38, 5, tzinfo=timezone.utc)


def test_mesmos_dados_geram_os_mesmos_bytes(tmp_path):
    """Ordem fixa (ORDER BY ALL): reexportar sem mudança não muda o arquivo no Git."""
    df = pd.DataFrame({"cod": ["b", "a", "c"], "v": [Decimal("1.5"), Decimal("2"), None]})
    colunas = [("cod", "VARCHAR"), ("v", "DECIMAL(18,2)")]
    ex.gravar_parquet(df, colunas, tmp_path / "1.parquet")
    ex.gravar_parquet(df.iloc[::-1], colunas, tmp_path / "2.parquet")
    assert (tmp_path / "1.parquet").read_bytes() == (tmp_path / "2.parquet").read_bytes()


def test_metadados():
    metadados = ex.montar_metadados(datetime(2026, 11, 30, 21, 40, 7, 123, tzinfo=BRT), "abc123",
                                    False, datetime(2026, 11, 14, 20, 38, 5, tzinfo=BRT),
                                    {"dim_municipio": 295})
    assert metadados == {"exportado_em": "2026-11-30T21:40:07-03:00", "commit": "abc123",
                         "alteracoes_locais": False,
                         "ultima_coleta": "2026-11-14T20:38:05-03:00",
                         "linhas": {"dim_municipio": 295}}


def test_sem_git_o_commit_fica_nulo():
    with patch.object(ex.subprocess, "run", side_effect=OSError("git não encontrado")):
        assert ex.commit_atual() == (None, None)
    erro = subprocess.CalledProcessError(128, ["git"])
    with patch.object(ex.subprocess, "run", side_effect=erro):
        assert ex.commit_atual() == (None, None)


def test_mudancas_na_pasta_exportada_nao_contam_como_mudanca_local(tmp_path):
    chamadas = []

    def falso_run(comando, **kwargs):
        chamadas.append(comando)
        saida = "abc\n" if "rev-parse" in comando else ""
        return subprocess.CompletedProcess(comando, 0, stdout=saida)

    destino = tmp_path / "dashboards" / "streamlit" / "dados"
    with patch.object(ex.subprocess, "run", side_effect=falso_run):
        assert ex.commit_atual(tmp_path, ignorar=destino) == ("abc", False)
    assert chamadas[1][-1] == ":(exclude)dashboards/streamlit/dados"


def test_banco_fora_do_ar_devolve_1_sem_detalhes_da_conexao(caplog, tmp_path):
    from sqlalchemy import create_engine

    # Porta 1 recusa conexão; usuário e senha sentinela não podem aparecer no log.
    engine = create_engine("postgresql+psycopg://usuario_x:senha_x@127.0.0.1:1/banco_x",
                           connect_args={"connect_timeout": 3})
    with patch.object(ex, "configurar_logging"), \
         caplog.at_level(logging.ERROR, logger="brasil_em_dados"):
        assert ex.main(["--pasta", str(tmp_path)], engine=engine) == 1
    assert "OperationalError" in caplog.text
    for detalhe in ("usuario_x", "senha_x", "banco_x"):
        assert detalhe not in caplog.text
    assert all(r.exc_info is None for r in caplog.records)
    assert [p.name for p in tmp_path.iterdir()] == []  # a pasta temporária também foi removida


def test_env_incompleto_devolve_1_sem_traceback(caplog, tmp_path):
    falha = ErroConfiguracao("Variáveis de ambiente ausentes para o perfil readonly: PG_HOST")
    with patch.object(ex, "configurar_logging"), \
         patch("brasil_em_dados.db.engine_readonly", side_effect=falha), \
         caplog.at_level(logging.ERROR, logger="brasil_em_dados"):
        assert ex.main(["--pasta", str(tmp_path)]) == 1
    assert "PG_HOST" in caplog.text
    assert all(r.exc_info is None for r in caplog.records)
    assert list(tmp_path.iterdir()) == []


def test_argumento_extra_e_recusado():
    with pytest.raises(SystemExit) as saida:
        ex.main(["extra"])
    assert saida.value.code == 2
