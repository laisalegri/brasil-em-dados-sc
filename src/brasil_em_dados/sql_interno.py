"""SQL fixo usado pelo próprio código (carga, aplicadores, exportador e ferramentas do agente).

Cada consulta fica em sql/internas/<nome>.sql, com a descrição na primeira linha. Ficam no Python,
como exceção registrada em docs/decisoes.md (D41/D42): o SQL montado com nome de tabela ou de view,
o SET TRANSACTION READ ONLY e o SQL do DuckDB do modo Parquet.

Cada arquivo é lido uma vez por processo: uma edição no .sql vale depois de reiniciar.
"""

import re
from functools import cache
from pathlib import Path

from brasil_em_dados.config import PASTA_SQL_INTERNAS

_NOME = re.compile(r"^[a-z][a-z0-9_]*$")


class ErroSqlInterno(Exception):
    """Nome fora do padrão ou arquivo inexistente em sql/internas/."""


@cache
def _ler(nome: str, pasta: Path) -> str:
    if not _NOME.match(nome):
        raise ErroSqlInterno(f"Nome de consulta inválido: {nome!r}")
    arquivo = pasta / f"{nome}.sql"
    if not arquivo.is_file():
        raise ErroSqlInterno(f"Consulta inexistente: sql/internas/{arquivo.name}")
    return arquivo.read_text(encoding="utf-8")


def ler(nome: str, pasta: Path = PASTA_SQL_INTERNAS) -> str:
    """Texto de sql/internas/<nome>.sql (lido uma vez por processo)."""
    return _ler(nome, pasta)
