"""GOLD exportada em Parquet (D40): leitura pelo DuckDB, os arquivos publicados e a equivalência
com o PostgreSQL.

Os testes sem banco usam os Parquet versionados em dashboards/streamlit/dados/. Os de integração
exportam a GOLD atual para uma pasta temporária e comparam cada consulta do app nas duas fontes;
também conferem R01–R15 dos arquivos publicados contra o SQL (arquivos desatualizados falham).
"""

import json
import re

import pandas as pd
import pytest

from brasil_em_dados import exportar_gold
from brasil_em_dados import fonte_parquet as fp
from brasil_em_dados.analise import consultas as q
from brasil_em_dados.config import PASTA_CONSULTAS_ANALISE, PASTA_DADOS_APP
from brasil_em_dados.dashboard.dados import normalizar_tipos


@pytest.fixture(scope="module")
def publicada() -> fp.FonteParquet:
    return fp.FonteParquet(PASTA_DADOS_APP)


# -- sem banco ------------------------------------------------------------------------------------

@pytest.mark.parametrize("sql, esperado", [
    ("WHERE ano = :ano", "WHERE ano = $ano"),
    ("WHERE a = :indicador AND b = :ano", "WHERE a = $indicador AND b = $ano"),
    ("SELECT x::text, '12:30' FROM t", "SELECT x::text, '12:30' FROM t"),
])
def test_parametros_do_sqlalchemy_viram_os_do_duckdb(sql, esperado):
    assert fp.traduzir_parametros(sql) == esperado


def test_tipos_alinhados_aos_do_read_sql_do_postgres():
    df = pd.DataFrame({
        "ano": pd.Series([2010, 2011], dtype="int16"),
        "instalacao": pd.Series([2013, None], dtype="Int32"),
        "comparavel": pd.Series([True, None], dtype="boolean"),
        "cheio": pd.Series([True, False], dtype="boolean"),
        "coleta": pd.to_datetime(["2026-11-14 20:38:05"]).tz_localize("America/Sao_Paulo")
                    .repeat(2),
    })
    saida = fp.alinhar_tipos(df)
    assert saida["ano"].dtype == "int64"
    assert saida["instalacao"].dtype == "float64" and pd.isna(saida["instalacao"][1])
    assert saida["comparavel"].dtype == "object"
    assert saida["comparavel"].tolist() == [True, None]
    assert saida["cheio"].dtype == "bool"
    assert str(saida["coleta"].dtype) == "datetime64[us, UTC]"
    assert saida["coleta"][0] == pd.Timestamp("2026-11-14 23:38:05", tz="UTC")


def test_pasta_sem_algum_arquivo_e_recusada_com_o_nome_dele(tmp_path):
    (tmp_path / "dim_municipio.parquet").write_bytes(
        (PASTA_DADOS_APP / "dim_municipio.parquet").read_bytes())
    with pytest.raises(fp.ErroFonteParquet) as erro:
        fp.FonteParquet(tmp_path)
    assert "variacao_anual" in str(erro.value) and "dim_municipio" not in str(erro.value)


def test_arquivo_corrompido_e_recusado_com_o_nome_dele(tmp_path):
    for view in fp.VIEWS_GOLD:
        origem = PASTA_DADOS_APP / f"{view}.parquet"
        (tmp_path / origem.name).write_bytes(origem.read_bytes())
    (tmp_path / "variacao_anual.parquet").write_bytes(b"isto nao e parquet")
    with pytest.raises(fp.ErroFonteParquet, match="variacao_anual.parquet"):
        fp.FonteParquet(tmp_path)


def test_erro_do_duckdb_vira_erro_fonte_parquet(publicada):
    with pytest.raises(fp.ErroFonteParquet):
        publicada.consultar("SELECT coluna_inexistente FROM gold.dim_municipio", {})


def test_sem_icu_usa_a_collation_do_nucleo():
    class Conexao:
        def __init__(self):
            self.comandos = []

        def execute(self, sql):
            self.comandos.append(sql)
            if "'pt'" in sql:
                raise RuntimeError("Catalog Error: collation pt não existe")

    conexao = Conexao()
    assert fp._ordenar_como_o_postgres(conexao, (RuntimeError,)) == "nocase.noaccent"
    assert len(conexao.comandos) == 2


def test_views_sao_as_que_as_consultas_do_app_leem():
    lidas = set()
    for arquivo in PASTA_CONSULTAS_ANALISE.glob("*.sql"):
        lidas |= set(re.findall(r"\bgold\.(\w+)", arquivo.read_text(encoding="utf-8")))
    assert lidas == set(fp.VIEWS_GOLD)


def test_arquivos_publicados_batem_com_os_metadados(publicada):
    metadados = fp.ler_metadados(PASTA_DADOS_APP)
    assert set(metadados) == {"exportado_em", "commit", "alteracoes_locais", "ultima_coleta",
                              "linhas"}
    assert list(metadados["linhas"]) == list(fp.VIEWS_GOLD)
    for view, linhas in metadados["linhas"].items():
        contagem = publicada.consultar(f"SELECT count(*) AS n FROM gold.{view}", {})["n"][0]
        assert contagem == linhas, view


def test_metadados_ausentes_viram_erro_fonte_parquet(tmp_path):
    with pytest.raises(fp.ErroFonteParquet):
        fp.ler_metadados(tmp_path)


def test_consultas_do_app_rodam_nos_parquet_com_a_ordem_do_postgres(publicada):
    municipios = q.municipios(publicada)
    assert len(municipios) == 295
    nomes = municipios["nome_municipio"].tolist()
    assert nomes.index("Água Doce") < nomes.index("Alfredo Wagner")  # não é a ordem dos bytes
    painel = q.painel(publicada, 2023)  # parâmetro :ano
    assert len(painel) == 295 and set(painel["ano"]) == {2023}


def test_valores_monetarios_continuam_exatos(publicada):
    """DECIMAL(18,2) no Parquet: o valor volta igual, sem arredondamento de float."""
    valor = publicada._conexao.execute(
        "SELECT typeof(valor), valor FROM gold.grade_indicador_municipio_ano "
        "WHERE valor IS NOT NULL LIMIT 1").fetchone()
    assert valor[0] == "DECIMAL(18,2)"


# -- integração: PostgreSQL × Parquet -------------------------------------------------------------

CHAMADAS = [
    (q.municipios,), (q.variacao_censo,), (q.painel_serie,), (q.fontes_series,), (q.cobertura,),
    *[(q.agregado, nivel, indicador) for nivel in q.NIVEIS for indicador in q.INDICADORES_SOMAVEIS],
    *[(q.participacao_serie, indicador) for indicador in q.INDICADORES_SOMAVEIS],
    (q.participacao, "pop_censo", 2022), (q.participacao, "pib_corrente", 2023),
    (q.participacao, "pop_estimada", 2012),
    (q.painel, 2010), (q.painel, 2023),
    (q.variacao_anual, "pop_estimada"), (q.variacao_anual, "pib_corrente"),
]


@pytest.fixture(scope="module")
def exportada(engine_readonly, tmp_path_factory):
    """A GOLD atual exportada para uma pasta temporária (não toca os arquivos publicados)."""
    pasta = tmp_path_factory.mktemp("gold_parquet")
    metadados = exportar_gold.exportar(engine_readonly, pasta)
    return pasta, metadados


@pytest.mark.integracao
def test_exportacao_grava_as_views_e_os_metadados(exportada):
    pasta, metadados = exportada
    assert sorted(p.name for p in pasta.iterdir()) == sorted(
        [f"{v}.parquet" for v in fp.VIEWS_GOLD] + [fp.ARQUIVO_METADADOS])  # sem pasta temporária
    assert json.loads((pasta / fp.ARQUIVO_METADADOS).read_text(encoding="utf-8")) == metadados


@pytest.mark.integracao
@pytest.mark.parametrize("chamada", CHAMADAS, ids=lambda c: "-".join(map(str, [c[0].__name__,
                                                                              *c[1:]])))
def test_cada_consulta_do_app_e_igual_nas_duas_fontes(engine_readonly, exportada, chamada):
    funcao, *args = chamada
    pd.testing.assert_frame_equal(normalizar_tipos(funcao(engine_readonly, *args)),
                                  normalizar_tipos(funcao(fp.FonteParquet(exportada[0]), *args)))


@pytest.mark.integracao
def test_r01_a_r15_dos_parquet_publicados_batem_com_o_sql(engine_readonly, publicada):
    from brasil_em_dados.verificacao import referencias as r
    from brasil_em_dados.verificacao.ferramentas import ler_catalogo

    consultas = {c.nome.upper(): c.sql for c in ler_catalogo(r.PASTA_REFERENCIAS).values()}
    linhas = r.comparar(r.valores_sql(engine_readonly, consultas), r.valores_streamlit(publicada))
    divergentes = [(l.codigo, l.componente, l.sql, l.streamlit) for l in linhas if not l.confere]
    assert not divergentes, ("Parquet publicados desatualizados? Rode "
                             f"python -m brasil_em_dados.exportar_gold: {divergentes}")
    assert len(linhas) == 44
