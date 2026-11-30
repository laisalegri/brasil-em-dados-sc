"""Pipeline completo num comando: python -m brasil_em_dados.pipeline.

Ordem: aplicar_ddl → coleta de todas as fontes (RAW) → carga de tudo (SILVER) → aplicar_gold.
Cada etapa é a mesma linha de comando que pode ser rodada sozinha (README). O pipeline para
na primeira etapa que falhar e termina com um resumo: etapa, situação e tempo.
"""

import argparse
import logging
import sys
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass

from brasil_em_dados.db import ErroConfiguracao
from brasil_em_dados.logs import configurar_logging

# Nome fixo: com `python -m`, __name__ vira "__main__" e o log ficaria fora de "brasil_em_dados".
logger = logging.getLogger("brasil_em_dados.pipeline")

OK, FALHA, NAO_EXECUTADA = "OK", "FALHA", "não executada"
DESCRICAO = "Pipeline completo: DDL, coleta, carga na SILVER e GOLD, parando na primeira falha."


@dataclass(frozen=True)
class Etapa:
    """Uma etapa: nome, comando equivalente e função que devolve o código de saída (0 = sucesso)."""

    nome: str
    comando: str
    executar: Callable[[], int]


@dataclass(frozen=True)
class ResultadoEtapa:
    """Situação e duração (segundos) de uma etapa; `None` quando não foi executada."""

    nome: str
    situacao: str
    segundos: float | None


def _ddl() -> int:
    from brasil_em_dados.db import aplicar_ddl
    return aplicar_ddl.main([])


def _coleta() -> int:
    from brasil_em_dados.extract.__main__ import main
    return main(["todas"])


def _carga() -> int:
    from brasil_em_dados.load.__main__ import main
    return main(["tudo"])


def _gold() -> int:
    from brasil_em_dados.db import aplicar_gold
    return aplicar_gold.main([])


ETAPAS: tuple[Etapa, ...] = (
    Etapa("ddl", "python -m brasil_em_dados.db.aplicar_ddl", _ddl),
    Etapa("coleta", "python -m brasil_em_dados.extract todas", _coleta),
    Etapa("carga", "python -m brasil_em_dados.load tudo", _carga),
    Etapa("gold", "python -m brasil_em_dados.db.aplicar_gold", _gold),
)


def executar(etapas: Sequence[Etapa] = ETAPAS,
             relogio: Callable[[], float] = time.perf_counter) -> list[ResultadoEtapa]:
    """Roda as etapas em ordem e para na primeira falha; as seguintes ficam 'não executada'."""
    resultados: list[ResultadoEtapa] = []
    falhou = False
    for etapa in etapas:
        if falhou:
            resultados.append(ResultadoEtapa(etapa.nome, NAO_EXECUTADA, None))
            continue
        logger.info("Etapa %s: %s", etapa.nome, etapa.comando)
        inicio = relogio()
        try:
            codigo = etapa.executar()
        except ErroConfiguracao as exc:
            # .env incompleto: a mensagem lista só nomes de variáveis; uma linha basta.
            logger.error("Etapa %s não rodou: %s", etapa.nome, exc)
            codigo = 1
        except Exception:  # erro não previsto pela etapa: registra e para, sem seguir adiante
            logger.exception("Etapa %s terminou com erro não tratado", etapa.nome)
            codigo = 1
        segundos = relogio() - inicio
        falhou = codigo != 0
        resultados.append(ResultadoEtapa(etapa.nome, FALHA if falhou else OK, segundos))
    return resultados


def registrar_resumo(resultados: Sequence[ResultadoEtapa]) -> None:
    """Escreve no log uma linha por etapa e o tempo total."""
    logger.info("Resumo do pipeline:")
    for r in resultados:
        tempo = "—" if r.segundos is None else f"{r.segundos:.1f} s"
        nivel = logging.ERROR if r.situacao == FALHA else logging.INFO
        logger.log(nivel, "  %-6s %-14s %s", r.nome, r.situacao, tempo)
    total = sum(r.segundos or 0.0 for r in resultados)
    situacao = "concluído" if all(r.situacao == OK for r in resultados) else "interrompido"
    logger.info("Pipeline %s em %.1f s", situacao, total)


def main(argv: list[str] | None = None, etapas: Sequence[Etapa] = ETAPAS) -> int:
    """Linha de comando; devolve 0 se todas as etapas deram certo e 1 se alguma falhou."""
    parser = argparse.ArgumentParser(prog="python -m brasil_em_dados.pipeline",
                                     description=DESCRICAO)
    parser.parse_args(argv)
    configurar_logging()
    resultados = executar(etapas)
    configurar_logging()  # as etapas reconfiguram o log; garante o resumo no console e no arquivo
    registrar_resumo(resultados)
    return 0 if all(r.situacao == OK for r in resultados) else 1


if __name__ == "__main__":
    sys.exit(main())
