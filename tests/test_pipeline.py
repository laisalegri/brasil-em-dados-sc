"""Testes do pipeline completo (python -m brasil_em_dados.pipeline), sem banco, rede ou logs."""

import logging
from unittest.mock import patch

import pytest

from brasil_em_dados import pipeline
from brasil_em_dados.db import ErroConfiguracao


def _etapa(nome, codigo, chamadas):
    def executar():
        chamadas.append(nome)
        if isinstance(codigo, Exception):
            raise codigo
        return codigo
    return pipeline.Etapa(nome, f"cmd {nome}", executar)


def _relogio():
    tempos = iter(range(0, 100, 2))  # cada leitura avança 2 s: cada etapa dura 2 s
    return lambda: float(next(tempos))


def test_ordem_das_etapas_e_os_comandos_do_readme():
    assert [e.nome for e in pipeline.ETAPAS] == ["ddl", "coleta", "carga", "gold"]
    assert [e.comando for e in pipeline.ETAPAS] == [
        "python -m brasil_em_dados.db.aplicar_ddl",
        "python -m brasil_em_dados.extract todas",
        "python -m brasil_em_dados.load tudo",
        "python -m brasil_em_dados.db.aplicar_gold",
    ]


def test_todas_as_etapas_ok():
    chamadas = []
    etapas = [_etapa(n, 0, chamadas) for n in ("a", "b", "c")]
    resultados = pipeline.executar(etapas, relogio=_relogio())
    assert chamadas == ["a", "b", "c"]
    assert [r.situacao for r in resultados] == [pipeline.OK] * 3
    assert [r.segundos for r in resultados] == [2.0, 2.0, 2.0]


@pytest.mark.parametrize("falha", [1, RuntimeError("erro simulado")])
def test_para_na_primeira_falha(falha):
    chamadas = []
    etapas = [_etapa("a", 0, chamadas), _etapa("b", falha, chamadas), _etapa("c", 0, chamadas)]
    resultados = pipeline.executar(etapas, relogio=_relogio())
    assert chamadas == ["a", "b"]  # "c" nunca roda
    assert [r.situacao for r in resultados] == [pipeline.OK, pipeline.FALHA, pipeline.NAO_EXECUTADA]
    assert resultados[2].segundos is None


def test_main_devolve_0_ou_1_e_registra_o_resumo(caplog):
    chamadas = []
    with patch.object(pipeline, "configurar_logging"), caplog.at_level(logging.INFO):
        assert pipeline.main([], etapas=[_etapa("a", 0, chamadas)]) == 0
        assert "Pipeline concluído" in caplog.text
        caplog.clear()
        assert pipeline.main([], etapas=[_etapa("a", 0, chamadas), _etapa("b", 2, chamadas),
                                         _etapa("c", 0, chamadas)]) == 1
    assert "Pipeline interrompido" in caplog.text
    assert "não executada" in caplog.text


def test_cada_etapa_chama_a_linha_de_comando_existente():
    alvos = {}

    def falso(nome):
        def main(argv):
            alvos[nome] = argv
            return 0
        return main

    with patch("brasil_em_dados.db.aplicar_ddl.main", falso("ddl")), \
         patch("brasil_em_dados.extract.__main__.main", falso("coleta")), \
         patch("brasil_em_dados.load.__main__.main", falso("carga")), \
         patch("brasil_em_dados.db.aplicar_gold.main", falso("gold")):
        assert all(e.executar() == 0 for e in pipeline.ETAPAS)
    assert alvos == {"ddl": [], "coleta": ["todas"], "carga": ["tudo"], "gold": []}


def test_erro_nao_tratado_vai_para_o_log_com_traceback(caplog):
    with caplog.at_level(logging.ERROR, logger="brasil_em_dados"):
        pipeline.executar([_etapa("a", RuntimeError("erro simulado"), [])], relogio=_relogio())
    registro = next(r for r in caplog.records if "erro não tratado" in r.getMessage())
    assert registro.exc_info is not None  # logger.exception guarda o traceback


def test_env_incompleto_vira_uma_linha_sem_traceback(caplog):
    erro = ErroConfiguracao("Variáveis de ambiente ausentes para o perfil app: PG_PASSWORD")
    with caplog.at_level(logging.ERROR, logger="brasil_em_dados"):
        resultados = pipeline.executar([_etapa("a", erro, [])], relogio=_relogio())
    assert resultados[0].situacao == pipeline.FALHA
    registros = [r for r in caplog.records if r.levelno >= logging.ERROR]
    assert len(registros) == 1 and registros[0].exc_info is None
    assert "PG_PASSWORD" in registros[0].getMessage()


def test_linha_da_falha_no_resumo_sai_em_error(caplog):
    resultados = [pipeline.ResultadoEtapa("a", pipeline.OK, 1.0),
                  pipeline.ResultadoEtapa("b", pipeline.FALHA, 2.0),
                  pipeline.ResultadoEtapa("c", pipeline.NAO_EXECUTADA, None)]
    with caplog.at_level(logging.INFO, logger="brasil_em_dados"):
        pipeline.registrar_resumo(resultados)
    niveis = {r.getMessage().split()[0]: r.levelno for r in caplog.records
              if r.getMessage().split()[0] in {"a", "b", "c"}}
    assert niveis == {"a": logging.INFO, "b": logging.ERROR, "c": logging.INFO}


def test_argumento_extra_e_recusado():
    with pytest.raises(SystemExit) as saida:
        pipeline.main(["extra"], etapas=[])  # nunca roda as etapas reais
    assert saida.value.code == 2
