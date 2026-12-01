"""Textos do app: formatadores pt-BR (só texto, regra 11), 'sem dado' (regra 5) e títulos."""

import math

import pandas as pd
import pytest

from brasil_em_dados.dashboard import textos as t


@pytest.mark.parametrize(("funcao", "valor", "esperado"), [
    (t.inteiro, 7_610_361, "7.610.361"),
    (t.inteiro, -1_100, "−1.100"),
    (t.reais, 513_392_972_000.0, "R$ 513.392.972.000,00"),
    (t.reais, 218_625.97, "R$ 218.625,97"),
    (t.reais_abreviado, 513_392_972_000.0, "R$ 513,4 bi"),
    (t.habitantes_abreviado, 7_610_361, "7,61 mi"),
    (lambda v: t.percentual(v, 4), 8.0984, "8,0984%"),
    (t.percentual, 46.1, "46,1%"),
    (lambda v: t.variacao(v, 2), 27.53, "+27,53%"),
    (t.variacao, -17.0, "−17,0%"),
    (t.variacao, 0.0, "0,0%"),
    (t.pontos, 2.84, "+2,84 p.p."),
])
def test_formatadores(funcao, valor, esperado):
    assert funcao(valor) == esperado


@pytest.mark.parametrize("ausente", [None, math.nan, pd.NA, float("nan")])
@pytest.mark.parametrize("funcao", [t.inteiro, t.reais, t.reais_abreviado, t.percentual,
                                    t.variacao, t.pontos, t.habitantes_abreviado])
def test_ausencia_aparece_como_sem_dado_e_nunca_como_zero(funcao, ausente):
    assert funcao(ausente) == "sem dado"


def test_coluna_formata_cada_valor():
    serie = pd.Series([1_000.0, None])
    assert t.coluna(serie, t.inteiro).tolist() == ["1.000", "sem dado"]


def test_titulos_afirmam_o_achado_com_os_numeros():
    assert t.titulo_serie_pib("de Santa Catarina", 2010, 153_726_009_000, 2023, 513_392_972_000) == (
        "PIB nominal de Santa Catarina: de R$ 153,7 bi (2010) para R$ 513,4 bi (2023), em valores "
        "correntes")
    assert t.titulo_lider("Joinville", 8.0984, "a população no Censo 2022") == (
        "Joinville lidera a população no Censo 2022, com 8,1% do estado")
    assert "13,5 vezes" in t.titulo_per_capita("Araquari", 218_625.97, "Pescaria Brava",
                                                16_142.0, 2023)
    assert t.titulo_participacao("Itajaí", 2010, 6.5444, 2023, 9.3877).startswith("Itajaí ganhou")
    assert t.posicao_texto(3, 295) == "3º de 295" and t.posicao_texto(None, 295) == "sem dado"


def test_titulos_de_pib_dizem_nominal_e_de_estimativa_nao_trazem_variacao():
    assert "nominal" in t.titulo_serie_pib("de X", 2010, 1.0, 2023, 2.0)
    assert "nominal" in t.titulo_saltos(61, 51)
    estimativa = t.titulo_estimativa("de SC", 2011, 6_317_054, 2021, 7_338_473)
    assert "%" not in estimativa and "três bases" in estimativa  # regra 12


def test_avisos_citam_as_regras():
    assert "regra 3" in t.AVISO_PIB_NOMINAL and "crescimento real" in t.AVISO_PIB_NOMINAL
    assert "regra 4" in t.AVISO_PER_CAPITA and "não é renda" in t.AVISO_PER_CAPITA
    assert "regra 12" in t.AVISO_QUEBRAS and "regra 13" in t.AVISO_DUPLA_CONTAGEM
    assert "regra 2" in t.AVISO_CENSO_OFICIAL and "A1" in t.AVISO_A1
    assert t.ROTULO_MEDIANA == "mediana entre os municípios"  # decisão D34


def test_territorio_com_preposicao_nao_gera_de_a_regiao():
    assert t.de_territorio(None) == "de Santa Catarina"
    assert t.de_territorio("Florianópolis") == "da região de Florianópolis"
    titulos = [
        t.titulo_serie_pib(t.de_territorio("Caçador"), 2010, 1.0, 2023, 2.0),
        t.titulo_ganhos_perdas_percentual(3, 16, "Caçador"),
        t.titulo_estimativa(t.de_territorio("Caçador"), 2011, 1.0, 2021, 2.0),
        t.titulo_serie_pib(t.de_municipio("Laguna"), 2010, 1.0, 2023, 2.0),
    ]
    for titulo in titulos:
        assert "de a região" not in titulo and "de de" not in titulo
    assert "municípios da região de Caçador perderam" in titulos[1]


def test_rotulo_da_mediana_diz_de_onde_e_nunca_per_capita_do_territorio():
    assert t.rotulo_mediana(None) == "mediana entre os municípios"
    assert t.rotulo_mediana("Lages") == "mediana entre os municípios da região de Lages"
    for rotulo in (t.rotulo_mediana(None), t.rotulo_mediana("Lages")):
        assert "per capita" not in rotulo


def test_marcacoes_das_quebras_seguem_a_c8():
    assert t.QUEBRAS_ESTIMATIVA == {2013: "quebra de série: nova projeção",
                                    2018: "revisão da projeção"}
    assert "2017→2018" in t.AVISO_REVISAO_2018 and "regra 12" in t.AVISO_REVISAO_2018


# -- títulos sem teste unitário até o D38 (ausência vira "sem dado", nunca zero) -----------------

def test_titulo_concentracao():
    assert t.titulo_concentracao(40.6, 46.1, 2023) == (
        "Os 10 maiores municípios somam 40,6% da população (Censo 2022) e 46,1% do PIB nominal "
        "de 2023")
    assert "sem dado do PIB nominal" in t.titulo_concentracao(40.6, None, 2023)


def test_titulo_regioes_censo():
    assert t.titulo_regioes_censo("Florianópolis", 33.79, "Lages", 3.29) == (
        "Entre os Censos, a região de Florianópolis cresceu mais (+33,8%) e a de Lages, menos (+3,3%)")


def test_titulo_regioes_pib_pop():
    assert t.titulo_regioes_pib_pop(2, 7, 2022) == (
        "Em 2 das 7 regiões intermediárias, a participação no PIB nominal supera a participação "
        "na população (PIB nominal de 2022 × Censo 2022)")


def test_titulo_per_capita_municipio_sem_variacao_e_com_ausencia():
    texto = t.titulo_per_capita_municipio("Balneário Rincão", 2013, 11099.0, 2023, 26294.0)
    assert texto.startswith("PIB per capita de Balneário Rincão: R$ ") and "2013" in texto
    assert "%" not in texto  # sem variação: o denominador muda (limitações, seção 9)
    assert "sem dado em 2013" in t.titulo_per_capita_municipio("X", 2013, None, 2023, 1.0)


@pytest.mark.parametrize("c2010, c2022, esperado", [
    (421240, 537211, "Censo de X: 421.240 pessoas em 2010 e 537.211 em 2022"),
    (None, 15981, "Censo de X: sem dado em 2010 e 15.981 pessoas em 2022"),
    (None, None, "Censo de X: sem dado em 2010 e sem dado em 2022"),
    (421240, None, "Censo de X: 421.240 pessoas em 2010 e sem dado em 2022"),
])
def test_titulo_censos_poe_pessoas_no_primeiro_valor_presente(c2010, c2022, esperado):
    assert t.titulo_censos("X", c2010, c2022) == esperado


def test_titulo_ganhos_participacao():
    assert t.titulo_ganhos_participacao(5, 10, "Itajaí", 2.8433, 2023) == (
        "Dos 10 maiores municípios em PIB nominal de 2023, 5 ganharam participação no estado "
        "desde 2010; maior variação: Itajaí (+2,84 p.p.)")


METADADOS = {"exportado_em": "2026-11-30T21:40:07-03:00", "commit": "b65a0a7f75e36891",
             "alteracoes_locais": False, "ultima_coleta": "2026-11-14T20:38:05.461000-03:00",
             "linhas": {}}


def test_nota_da_exportacao_curta_e_detalhada():
    assert t.nota_exportacao(METADADOS) == "Dados exportados em 30/11/2026."
    detalhada = t.nota_exportacao(METADADOS, detalhada=True)
    assert detalhada.startswith("Dados exportados em 30/11/2026, a partir do commit b65a0a7; "
                                "última coleta no IBGE em 14/11/2026.")
    assert "mudanças locais" not in detalhada


def test_nota_da_exportacao_usa_o_fuso_gravado_e_avisa_mudancas_locais():
    # 23:30 em Brasília é 02:30 do dia seguinte em UTC: a data exibida é a de Brasília.
    metadados = {**METADADOS, "exportado_em": "2026-11-30T23:30:00-03:00",
                 "alteracoes_locais": True, "commit": "abc1234567", "ultima_coleta": None}
    assert t.nota_exportacao(metadados) == "Dados exportados em 30/11/2026."
    detalhada = t.nota_exportacao(metadados, detalhada=True)
    assert "commit abc1234 (com mudanças locais)" in detalhada and "coleta" not in detalhada


def test_textos_do_limite_de_saltos_vem_da_constante():
    from brasil_em_dados.analise.calculos import LIMITE_SALTO_PERCENTUAL

    assert LIMITE_SALTO_PERCENTUAL == 50.0
    assert float(LIMITE_SALTO_PERCENTUAL).is_integer()  # o texto usa 0 casas
    assert t.LIMITE_SALTO == "50%"
    assert t.ROTULO_SALTOS == "Variações acima de 50% em módulo"
    assert t.titulo_saltos(61, 51) == ("61 variações anuais do PIB nominal passaram de 50% em "
                                       "módulo, em 51 municípios")


def test_numero_br_e_um_so_no_projeto():
    from brasil_em_dados.analise import graficos

    assert t.numero_br is graficos.numero_br
    assert t.numero_br(-1234.5, 1) == "−1.234,5"
    assert graficos.numero_br(-1234.5, 2, menos="-") == "-1.234,50"  # tabelas do pandas
    assert graficos.numero_br(-0.0, 2, menos="-") == "-0,00"  # como antes, nas tabelas
    assert t.numero_br(-0.0, 2) == "0,00"  # e como antes, nos textos


# -- revisão dos textos para o visitante (01/12/2026) ---------------------------------------------

def test_titulos_do_pop2_dizem_a_medida_de_cada_grafico():
    assert t.titulo_ganhos_perdas_percentual(70, 293, None) == (
        "Maiores ganhos e perdas em %: 70 de 293 municípios perderam população entre os Censos "
        "2010 e 2022")
    assert t.titulo_ganhos_perdas_pessoas(None) == (
        "Maiores ganhos e perdas em pessoas entre os Censos 2010 e 2022")
    assert t.titulo_ganhos_perdas_pessoas("Lages") == (
        "Maiores ganhos e perdas em pessoas na região de Lages entre os Censos 2010 e 2022")


def test_motivo_da_variacao_entre_os_censos():
    assert t.motivo_variacao_censo("sem Censo 2010: município instalado em 2013", 2013) == (
        "Variação entre os Censos não calculada: sem Censo 2010 (município instalado em 2013).")
    assert t.motivo_variacao_censo(None, None) == ""
    assert t.motivo_variacao_censo("sem valor em um dos Censos", None) == (
        "Variação entre os Censos não calculada: sem valor em um dos Censos.")


def test_aviso_de_municipio_novo_nao_contradiz_a_estimativa_de_2012():
    assert "sem dado antes" not in t.AVISO_NAO_INSTALADO
    assert "estimativa de 2012 existe" in t.AVISO_NAO_INSTALADO
    assert t.AVISO_2012_MUNICIPIO.startswith(
        "2012: os totais do estado e da região excluem Pescaria Brava (4212650)")
    assert "fica fora dos totais do estado e da região" in t.AVISO_NAO_INSTALADO
    assert "total estadual" not in t.AVISO_NAO_INSTALADO + t.AVISO_2012_MUNICIPIO
    assert t.MOTIVO_QUEBRA_2013 == ("Variação 2012→2013 não calculada: quebra de série (nova "
                                    "projeção por UF, regra 12).")


def test_regras_de_leitura_tem_uma_frase_cada_e_o_link_do_repositorio():
    for regra in t.REGRAS_DE_LEITURA:
        assert regra.endswith(".") and regra.count(". ") == 0, regra
    assert t.DETALHES_REGRAS.endswith("https://github.com/laisalegri/brasil-em-dados-sc")
    assert "docs/" not in t.DETALHES_REGRAS


def test_anos_da_serie_sem_traco_para_um_ano_so():
    assert t.anos_da_serie(2010, 2010) == "2010"
    assert t.anos_da_serie(2010, 2023) == "2010–2023"
    assert t.anos_da_serie(None, None) == "sem dado"
    assert t.anos_da_serie(2010, None) == "sem dado"


def test_nomes_das_series_cobrem_o_catalogo():
    from brasil_em_dados.extract import catalogo
    assert set(t.NOMES_SERIES) == {s.cod_serie for s in catalogo.series()}


def test_legenda_do_pop1_sem_censo():
    assert t.sem_censo(2010, ["Pescaria Brava", "Balneário Rincão"], [2013, 2013]) == (
        "Sem Censo 2010: Balneário Rincão e Pescaria Brava (municípios instalados em 2013).")
    assert t.sem_censo(2010, ["Pescaria Brava"], [2013]) == (
        "Sem Censo 2010: Pescaria Brava (município instalado em 2013).")
    assert t.sem_censo(2022, ["C", "A", "B"], [None, 2013, 2013]) == "Sem Censo 2022: A, B e C."
