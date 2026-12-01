"""Exporta as views da GOLD para Parquet (D40): python -m brasil_em_dados.exportar_gold.

Lê cada view de fonte_parquet.VIEWS_GOLD como bed_readonly (transação READ ONLY) e grava
<view>.parquet e metadados.json em dashboards/streamlit/dados/, a pasta que o app publicado lê.
Os tipos vêm do information_schema: numeric(18,2) continua DECIMAL(18,2), sem passar por float.
A gravação vai primeiro para uma pasta temporária; os arquivos só são trocados depois de
conferir as linhas de cada um.
"""

import argparse
import json
import logging
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Callable, Mapping, Sequence
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import pandas as pd
from sqlalchemy import Connection, Engine, text

from brasil_em_dados.config import PASTA_DADOS_APP, RAIZ_PROJETO
from brasil_em_dados.db import ErroConfiguracao, transacao_somente_leitura
from brasil_em_dados.fonte_parquet import ARQUIVO_METADADOS, VIEWS_GOLD
from brasil_em_dados.logs import configurar_logging

logger = logging.getLogger("brasil_em_dados.exportar_gold")

DESCRICAO = "Exporta as views da GOLD para Parquet, para o app Streamlit publicado (D40)."
# numeric sem precisão declarada (somas e percentuais das views): 28 dígitos inteiros e 10
# casas. Hoje os valores têm até 12 dígitos inteiros e 4 casas; o que não couber é recusado.
DECIMAL_LIVRE = (38, 10)
TIPOS_DIRETOS = {
    "text": "VARCHAR", "character varying": "VARCHAR", "character": "VARCHAR",
    "smallint": "SMALLINT", "integer": "INTEGER", "bigint": "BIGINT", "boolean": "BOOLEAN",
    "date": "DATE", "timestamp with time zone": "TIMESTAMPTZ",
    "timestamp without time zone": "TIMESTAMP",
}
CONSULTA_COLUNAS = """
    SELECT table_name, column_name, data_type, numeric_precision, numeric_scale
    FROM information_schema.columns
    WHERE table_schema = 'gold'
    ORDER BY table_name, ordinal_position
"""
CONSULTA_ULTIMA_COLETA = "SELECT max(data_coleta) FROM gold.grade_indicador_municipio_ano"


class ErroExportacao(Exception):
    """View ausente, tipo sem correspondência ou valor que não cabe no tipo do Parquet."""


def tipo_duckdb(tipo_pg: str, precisao: int | None, escala: int | None) -> str:
    """Tipo do DuckDB (e do Parquet) para um tipo de coluna do PostgreSQL."""
    if tipo_pg == "numeric":
        if precisao is None:
            precisao, escala = DECIMAL_LIVRE
        return f"DECIMAL({precisao},{escala or 0})"
    if tipo_pg not in TIPOS_DIRETOS:
        raise ErroExportacao(f"Tipo sem correspondência no Parquet: {tipo_pg}")
    return TIPOS_DIRETOS[tipo_pg]


def conferir_decimais(valores: pd.Series, precisao: int, escala: int, rotulo: str) -> None:
    """Recusa valor com mais casas ou mais dígitos inteiros do que DECIMAL(precisao,escala)."""
    for valor in valores.dropna():
        sinal, digitos, expoente = Decimal(valor).as_tuple()
        casas = max(-int(expoente), 0)
        inteiros = max(len(digitos) + int(expoente), 0)
        if casas > escala or inteiros > precisao - escala:
            raise ErroExportacao(f"{rotulo}: valor não cabe em DECIMAL({precisao},{escala})")


def _texto_ou_nulo(valor: object) -> str | None:
    """Valor como texto para o CAST do DuckDB (exato para Decimal); ausência continua NULL."""
    if valor is None or valor is pd.NA or valor is pd.NaT:
        return None
    if isinstance(valor, float):
        if pd.isna(valor):
            return None
        if valor.is_integer():  # inteiro de coluna com NULL, que o pandas lê como float
            return str(int(valor))
    if isinstance(valor, pd.Timestamp | datetime):
        return valor.isoformat()
    return str(valor)


def colunas_por_view(conexao: Connection) -> dict[str, list[tuple[str, str]]]:
    """(coluna, tipo do DuckDB) de cada view exportada, na ordem da view."""
    colunas: dict[str, list[tuple[str, str]]] = {}
    for tabela, coluna, tipo, precisao, escala in conexao.execute(text(CONSULTA_COLUNAS)):
        if tabela in VIEWS_GOLD:
            colunas.setdefault(tabela, []).append((coluna, tipo_duckdb(tipo, precisao, escala)))
    faltando = [v for v in VIEWS_GOLD if v not in colunas]
    if faltando:
        raise ErroExportacao(f"Views ausentes no schema gold: {', '.join(faltando)}")
    return colunas


def gravar_parquet(df: pd.DataFrame, colunas: Sequence[tuple[str, str]], arquivo: Path) -> int:
    """Grava o DataFrame com os tipos dados (CAST a partir de texto); devolve as linhas gravadas."""
    import duckdb

    for coluna, tipo in colunas:
        if tipo.startswith("DECIMAL("):
            precisao, escala = (int(x) for x in tipo[8:-1].split(","))
            conferir_decimais(df[coluna], precisao, escala, f"{arquivo.stem}.{coluna}")
    texto = pd.DataFrame({c: pd.Series([_texto_ou_nulo(v) for v in df[c]], dtype="object")
                          for c, _ in colunas})
    selecao = ", ".join(f'CAST("{c}" AS {t}) AS "{c}"' for c, t in colunas)
    destino = arquivo.as_posix().replace("'", "''")
    with duckdb.connect(":memory:") as conexao:
        conexao.register("origem", texto)
        # ORDER BY ALL: mesma ordem a cada exportação, para o Git só ver mudança quando os dados
        # mudam.
        conexao.execute(f"COPY (SELECT {selecao} FROM origem ORDER BY ALL) TO '{destino}' "
                        "(FORMAT parquet, COMPRESSION zstd)")
        return conexao.execute(f"SELECT count(*) FROM read_parquet('{destino}')").fetchone()[0]


def commit_atual(raiz: Path = RAIZ_PROJETO,
                 ignorar: Path | None = None) -> tuple[str | None, bool | None]:
    """Hash do commit em uso e se há mudanças locais não commitadas (None sem Git).

    `ignorar`: a pasta de destino da exportação, cujos arquivos mudam com a própria exportação e
    não são mudança de código.
    """
    filtro = ["--", "."]
    if ignorar is not None and ignorar.resolve().is_relative_to(raiz.resolve()):
        filtro.append(f":(exclude){ignorar.resolve().relative_to(raiz.resolve()).as_posix()}")
    try:
        commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=raiz, capture_output=True,
                                text=True, check=True).stdout.strip()
        status = subprocess.run(["git", "status", "--porcelain", *filtro], cwd=raiz,
                                capture_output=True, text=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError):
        return None, None
    return commit, bool(status.strip())


def montar_metadados(exportado_em: datetime, commit: str | None, alteracoes_locais: bool | None,
                     ultima_coleta: datetime | None, linhas: Mapping[str, int]) -> dict[str, Any]:
    """Conteúdo de metadados.json."""
    return {
        "exportado_em": exportado_em.isoformat(timespec="seconds"),
        "commit": commit,
        "alteracoes_locais": alteracoes_locais,
        "ultima_coleta": ultima_coleta.isoformat() if ultima_coleta else None,
        "linhas": dict(linhas),
    }


def exportar(engine: Engine, pasta: Path = PASTA_DADOS_APP,
             agora: Callable[[], datetime] = lambda: datetime.now().astimezone(),
             commit: Callable[[Path], tuple[str | None, bool | None]] = (
                 lambda pasta: commit_atual(ignorar=pasta))
             ) -> dict[str, Any]:
    """Exporta as views e grava metadados.json; devolve os metadados."""
    pasta.mkdir(parents=True, exist_ok=True)
    linhas: dict[str, int] = {}
    with tempfile.TemporaryDirectory(dir=pasta, prefix=".exportando_") as temporaria:
        temp = Path(temporaria)
        with transacao_somente_leitura(engine) as conexao:  # uma transação: um retrato único
            colunas = colunas_por_view(conexao)
            for view in VIEWS_GOLD:
                df = pd.read_sql(text(f"SELECT * FROM gold.{view}"), conexao, coerce_float=False)
                gravadas = gravar_parquet(df, colunas[view], temp / f"{view}.parquet")
                if gravadas != len(df):
                    raise ErroExportacao(f"{view}: {gravadas} linhas gravadas de {len(df)}")
                linhas[view] = gravadas
                logger.info("gold.%s: %d linhas exportadas.", view, gravadas)
            ultima_coleta = conexao.execute(text(CONSULTA_ULTIMA_COLETA)).scalar()
        hash_commit, alteracoes = commit(pasta)
        metadados = montar_metadados(agora(), hash_commit, alteracoes, ultima_coleta, linhas)
        (temp / ARQUIVO_METADADOS).write_text(
            json.dumps(metadados, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        # Substitui os arquivos anteriores; metadados.json por último, para só descrever uma
        # exportação depois que todos os Parquet dela estão no lugar.
        for arquivo in sorted(temp.iterdir(), key=lambda a: a.name == ARQUIVO_METADADOS):
            shutil.move(str(arquivo), pasta / arquivo.name)
    return metadados


def main(argv: list[str] | None = None, engine: Engine | None = None) -> int:
    """Linha de comando; devolve 0 em sucesso e 1 em falha (o log diz o motivo)."""
    parser = argparse.ArgumentParser(prog="python -m brasil_em_dados.exportar_gold",
                                     description=DESCRICAO)
    parser.add_argument("--pasta", type=Path, default=PASTA_DADOS_APP,
                        help="pasta de destino (padrão: dashboards/streamlit/dados)")
    args = parser.parse_args(argv)
    configurar_logging()
    import duckdb

    from brasil_em_dados import db
    try:
        if engine is None:
            engine = db.engine_readonly()
        metadados = exportar(engine, args.pasta)
    except ErroConfiguracao as exc:
        logger.error("Exportação não rodou: %s", exc)  # só nomes de variáveis
        return 1
    except ErroExportacao as exc:
        logger.error("Exportação interrompida: %s", exc)
        return 1
    except (*db.ERROS_DE_CONEXAO, duckdb.Error) as exc:
        # A mensagem do driver pode trazer host, porta e usuário: só o tipo e o SQLSTATE.
        logger.error("Exportação interrompida (%s, SQLSTATE %s); detalhes omitidos. Os arquivos "
                     "publicados não foram trocados.", type(exc).__name__, db.sqlstate(exc))
        return 1
    logger.info("Exportação concluída: %d views em %s (última coleta: %s).",
                len(metadados["linhas"]), args.pasta, metadados["ultima_coleta"])
    if metadados["alteracoes_locais"]:
        logger.warning("Há mudanças não commitadas: o commit em metadados.json não descreve "
                       "todo o código que exportou.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
