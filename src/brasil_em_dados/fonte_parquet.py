"""Leitura da GOLD exportada em Parquet (D40): o app publicado roda sem PostgreSQL.

O DuckDB cria, em memória, o schema `gold` com uma view sobre cada arquivo e roda os mesmos
arquivos de sql/analise/. Só muda a marcação dos parâmetros: `:nome` (SQLAlchemy) vira `$nome`
(DuckDB). Os tipos do resultado são alinhados aos do PostgreSQL lido pelo pandas, para que o app
e a checagem R01–R15 vejam os mesmos DataFrames nas duas fontes.

Nada aqui lê o .env nem abre conexão com o banco.
"""

import json
import logging
import re
from pathlib import Path
from typing import Any

import pandas as pd

from brasil_em_dados.config import PASTA_DADOS_APP

logger = logging.getLogger(__name__)

# As 7 views da GOLD que o app lê (sql/analise/); o exportador grava uma por arquivo.
VIEWS_GOLD: tuple[str, ...] = (
    "agregado_regiao_ano",
    "dim_municipio",
    "grade_indicador_municipio_ano",
    "painel_municipio_ano",
    "participacao_estadual",
    "variacao_anual",
    "variacao_populacao_censo",
)
ARQUIVO_METADADOS = "metadados.json"
COLLATIONS = ("pt", "nocase.noaccent")  # em ordem de preferência; ver _ordenar_como_o_postgres

# `:nome`, mas não o `::` de conversão de tipo do PostgreSQL.
_PARAMETRO = re.compile(r"(?<![:\w]):([A-Za-z_]\w*)")


class ErroFonteParquet(Exception):
    """Arquivo exportado ausente ou ilegível (a mensagem traz só o nome do arquivo)."""


def traduzir_parametros(sql: str) -> str:
    """Troca os parâmetros `:nome` do SQLAlchemy por `$nome` do DuckDB."""
    return _PARAMETRO.sub(r"$\1", sql)


def alinhar_tipos(df: pd.DataFrame) -> pd.DataFrame:
    """Tipos como o pandas lê do PostgreSQL (read_sql): inteiros em int64, ou float64 se houver
    ausência; lógicos em bool, ou object com None se houver ausência; datas com fuso em UTC.

    DECIMAL não é tratado aqui: o DuckDB devolve float64 e o PostgreSQL, Decimal; os dois viram
    float64 em dashboard.dados.normalizar_tipos, que conhece as colunas numéricas. Uma coluna
    numeric nova na GOLD precisa entrar em COLUNAS_NUMERICAS (o teste de igualdade das duas fontes
    acusa a falta).
    """
    saida = df.copy()
    for nome, tipo in saida.dtypes.items():
        coluna = saida[nome]
        if pd.api.types.is_bool_dtype(tipo):
            saida[nome] = (coluna.astype("object").where(coluna.notna(), None)
                           if coluna.isna().any() else coluna.astype("bool"))
        elif pd.api.types.is_integer_dtype(tipo):
            saida[nome] = (coluna.astype("float64") if coluna.isna().any()
                           else coluna.astype("int64"))
        elif isinstance(tipo, pd.DatetimeTZDtype):
            saida[nome] = coluna.dt.tz_convert("UTC")
    return saida


def ler_metadados(pasta: Path = PASTA_DADOS_APP) -> dict[str, Any]:
    """Conteúdo de metadados.json (data da exportação, commit, última coleta, linhas por view)."""
    arquivo = pasta / ARQUIVO_METADADOS
    try:
        return json.loads(arquivo.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ErroFonteParquet(f"Não foi possível ler {arquivo.name}") from exc


def _ordenar_como_o_postgres(conexao: Any, erros: tuple[type[Exception], ...]) -> str:
    """Ordem de texto do PostgreSQL ("Água Doce" antes de "Alfredo Wagner"), não a dos bytes.

    "pt" vem do ICU, que acompanha o pacote do DuckDB; sem ele, "nocase.noaccent" (do núcleo)
    dá a mesma ordem nos nomes de municípios e regiões de SC. Devolve a collation usada.
    """
    for collation in COLLATIONS:
        try:
            conexao.execute(f"SET default_collation = '{collation}'")
        except erros:
            logger.warning("Collation %s indisponível no DuckDB; tentando a próxima.", collation)
            continue
        return collation
    raise ErroFonteParquet("Nenhuma collation de texto disponível no DuckDB")


class FonteParquet:
    """Os Parquet de uma pasta expostos como gold.<view> num DuckDB em memória."""

    def __init__(self, pasta: Path = PASTA_DADOS_APP) -> None:
        try:
            import duckdb  # só o modo Parquet precisa do DuckDB
        except ImportError as exc:
            raise ErroFonteParquet("Pacote duckdb não instalado") from exc

        self._erros = (duckdb.Error,)
        self.pasta = pasta
        faltando = [v for v in VIEWS_GOLD if not (pasta / f"{v}.parquet").is_file()]
        if faltando:
            raise ErroFonteParquet(f"Arquivos exportados ausentes: {', '.join(faltando)}")
        self._conexao = duckdb.connect(":memory:")
        self.collation = _ordenar_como_o_postgres(self._conexao, self._erros)
        self._conexao.execute("CREATE SCHEMA gold")
        for view in VIEWS_GOLD:
            caminho = (pasta / f"{view}.parquet").as_posix().replace("'", "''")
            try:  # o DuckDB lê o esquema do arquivo aqui: arquivo corrompido falha já na abertura
                self._conexao.execute(
                    f"CREATE VIEW gold.{view} AS SELECT * FROM read_parquet('{caminho}')")
            except self._erros as exc:
                raise ErroFonteParquet(f"Arquivo ilegível: {view}.parquet") from exc

    def consultar(self, sql: str, parametros: dict[str, object]) -> pd.DataFrame:
        """Roda o SQL (com parâmetros `:nome`) e devolve o DataFrame com os tipos alinhados."""
        # Um cursor por consulta: o Streamlit atende cada sessão numa thread, e a conexão do
        # DuckDB não deve ser usada por duas threads ao mesmo tempo.
        try:
            with self._conexao.cursor() as cursor:
                df = cursor.execute(traduzir_parametros(sql), parametros).df()
        except self._erros as exc:
            raise ErroFonteParquet(f"Falha ao consultar os Parquet ({type(exc).__name__})") \
                from exc
        return alinhar_tipos(df)
