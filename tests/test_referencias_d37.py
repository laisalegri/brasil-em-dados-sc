"""Os valores fixados do T27 são os da tabela do D37 (docs/validacao_dashboards.md). Sem banco."""

import pytest

from brasil_em_dados.config import RAIZ_PROJETO
from tests.referencias_d37 import R01_R15_DO_D37

DOCUMENTO = RAIZ_PROJETO / "docs" / "validacao_dashboards.md"


def _coluna_sql() -> dict[str, list[str]]:
    """Componentes da coluna SQL de cada linha R01–R15, separados por ';' e por espaço."""
    componentes = {}
    for linha in DOCUMENTO.read_text(encoding="utf-8").splitlines():
        celulas = [c.strip() for c in linha.strip().strip("|").split("|")]
        if celulas and celulas[0] in R01_R15_DO_D37:
            componentes[celulas[0]] = celulas[2].replace(";", " ").split()
    return componentes


def _como_no_documento(valor: object) -> str:
    return "não" if valor is False else "sim" if valor is True else str(valor)


@pytest.mark.parametrize("codigo", sorted(R01_R15_DO_D37))
def test_valores_fixados_sao_os_da_coluna_sql_do_d37(codigo):
    assert _coluna_sql()[codigo] == [_como_no_documento(v) for v in R01_R15_DO_D37[codigo]]
