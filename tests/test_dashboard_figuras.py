"""Gráficos plotly do app: padrão dos notebooks (título, unidade, fonte, paleta) e regras 5 e 12."""

import pandas as pd
import pytest

from brasil_em_dados.analise.graficos import CORES_BASES, PALETA
from brasil_em_dados.dashboard import figuras
from brasil_em_dados.dashboard import textos as t

FONTE = "IBGE (teste)"


def _rodape(fig) -> str:
    rodapes = [a.text for a in fig.layout.annotations if a.text.startswith("Fonte: ")]
    assert len(rodapes) == 1
    return rodapes[0]


@pytest.mark.parametrize(("minimo", "maximo", "zero"), [
    (0, 513_392_972_000, True), (-80, 215, True), (6_317_054, 7_338_473, False), (0.5, 0.5, False),
])
def test_ticks_cobrem_os_valores(minimo, maximo, zero):
    valores, textos = figuras.ticks(minimo, maximo, t.formatar_reais, incluir_zero=zero)
    assert valores[0] <= minimo and valores[-1] >= maximo
    assert len(valores) == len(textos)
    if zero:
        assert 0 in valores


def test_ticks_so_mudam_o_texto():
    valores, textos = figuras.ticks(0, 513_392_972_000, t.formatar_reais)
    assert valores[-1] >= 513_392_972_000  # o valor do tick continua em reais (regra 11)
    assert textos[-1].endswith("bi")


def test_barras_tem_titulo_unidade_fonte_e_paleta():
    fig = figuras.barras_horizontais(["A", "B"], [2.0, None], titulo="A lidera",
                                     rotulo_eixo="PIB nominal (R$)", fonte=FONTE,
                                     formatar=t.formatar_reais)
    assert fig.layout.title.text == "A lidera"
    assert fig.layout.xaxis.title.text == "PIB nominal (R$)"
    assert _rodape(fig) == f"Fonte: {FONTE}, elaboração própria."
    assert fig.layout.separators == ",."
    barra = fig.data[0]
    assert barra.x == (2.0, None)  # ausente vira lacuna, não zero (regra 5)
    assert barra.marker.color == PALETA["principal"]


def test_rodape_fica_afastado_do_titulo_do_eixo_e_cabe_na_margem():
    nota = "Linha 2 da nota."
    fig = figuras.barras_horizontais(["A"], [1.0], titulo="T", rotulo_eixo="Eixo", fonte=FONTE,
                                     formatar=t.formatar_reais, nota=nota)
    rodape = next(a for a in fig.layout.annotations if a.text.startswith("Fonte: "))
    linhas = rodape.text.count("<br>") + 1
    assert rodape.yshift == -figuras.RECUO_RODAPE
    assert figuras.RECUO_RODAPE >= 60  # com -45 colava no título do eixo X (ECO3)
    assert fig.layout.margin.b >= figuras.RECUO_RODAPE + 14 * linhas


def test_nota_entra_no_rodape():
    fig = figuras.colunas_anuais([2010], [1.0], titulo="x", rotulo_eixo="y", fonte=FONTE,
                                 formatar=str, nota="10 maiores")
    assert _rodape(fig).endswith("<br>10 maiores")


def test_referencia_desenha_a_mediana_com_o_rotulo():
    fig = figuras.barras_horizontais(["A"], [3.0], titulo="x", rotulo_eixo="y", fonte=FONTE,
                                     formatar=t.reais, referencia=(2.0, "Mediana entre os municípios"))
    textos = [a.text for a in fig.layout.annotations]
    assert any(texto.startswith("Mediana entre os municípios: R$ 2,00") for texto in textos)


def test_colunas_destacam_o_ano_do_filtro():
    fig = figuras.colunas_anuais([2022, 2023], [1.0, 2.0], titulo="x", rotulo_eixo="y",
                                 fonte=FONTE, formatar=str, ano_destaque=2023)
    assert list(fig.data[0].marker.color) == [PALETA["principal"], PALETA["contraste"]]


def test_estimativa_tem_uma_linha_por_base_e_marca_as_quebras():
    dados = pd.DataFrame({
        "ano": [2011, 2012, 2013, 2017, 2018],
        "valor": [1.0, 2.0, 3.0, 4.0, 5.0],
        "base_estimativa": ["ate_2012", "ate_2012", "2013_2017", "2013_2017", "desde_2018"],
    })
    fig = figuras.linhas_por_base(dados, titulo="x", rotulo_eixo="y", fonte=FONTE, formatar=str)
    assert [list(linha.x) for linha in fig.data] == [[2011, 2012], [2013, 2017], [2018]]
    assert [linha.line.color for linha in fig.data] == [CORES_BASES["ate_2012"],
                                                       CORES_BASES["2013_2017"],
                                                       CORES_BASES["desde_2018"]]
    quebras = {forma.x0 for forma in fig.layout.shapes}
    assert {2012.5, 2017.5} <= quebras
    textos = {a.text for a in fig.layout.annotations}
    assert {"2013: quebra de série: nova projeção", "2018: revisão da projeção"} <= textos


def test_estimativa_sem_base_e_recusada():
    dados = pd.DataFrame({"ano": [2011], "valor": [1.0], "base_estimativa": [None]})
    with pytest.raises(ValueError, match="regra 12"):
        figuras.linhas_por_base(dados, titulo="x", rotulo_eixo="y", fonte=FONTE, formatar=str)


def test_linhas_nao_ligam_lacunas():
    fig = figuras.linhas({"A": ([2010, 2011, 2012], [1.0, None, 3.0])}, titulo="x",
                         rotulo_eixo="y", fonte=FONTE, formatar=str)
    assert fig.data[0].connectgaps is False
    assert fig.data[0].y == (1.0, None, 3.0)


def test_cores_por_sinal_e_destaque():
    assert figuras.cores_por_sinal([1.0, -1.0, None]) == [PALETA["principal"], PALETA["contraste"],
                                                          PALETA["neutra"]]
    assert figuras.cores_destaque(["a", "b"], "b") == [PALETA["principal"], PALETA["contraste"]]


def _anotacoes(fig) -> list[str]:
    return [a.text for a in fig.layout.annotations]


def test_barra_ausente_mostra_sem_dado_e_nao_vira_zero():
    horizontal = figuras.barras_horizontais(["A", "B"], [2.0, None], titulo="x", rotulo_eixo="y",
                                            fonte=FONTE, formatar=t.reais)
    assert horizontal.data[0].x == (2.0, None)
    assert _anotacoes(horizontal).count("sem dado") == 1
    colunas = figuras.colunas_anuais([2010, 2022], [None, 5.0], titulo="x", rotulo_eixo="y",
                                     fonte=FONTE, formatar=t.reais)
    assert colunas.data[0].y == (None, 5.0)
    assert _anotacoes(colunas).count("sem dado") == 1


def test_divergentes_destacam_pelo_codigo_e_nao_pelo_nome():
    fig = figuras.barras_divergentes(["Mesmo nome", "Mesmo nome"], [1.0, -1.0], titulo="x",
                                     rotulo_eixo="y", fonte=FONTE, formatar=str,
                                     chaves=["1", "2"], destaque="2")
    assert list(fig.data[0].marker.color) == [PALETA["principal"], PALETA["terceira"]]
    with pytest.raises(ValueError, match="chave"):
        figuras.barras_divergentes(["A"], [1.0], titulo="x", rotulo_eixo="y", fonte=FONTE,
                                   formatar=str, destaque="A")


# -- figuras sem teste unitário até o D38 ---------------------------------------------------------

def _rodape(fig) -> str:
    return next(a.text for a in fig.layout.annotations if a.text.startswith("Fonte: "))


def test_halteres_liga_os_dois_pontos_e_nao_desenha_traco_com_ausencia():
    fig = figuras.halteres(["A", "B"], [6.5444, None], [9.3877, 3.0], nome_inicio="2010",
                           nome_fim="2023", titulo="T", rotulo_eixo="%", fonte="IBGE",
                           formatar=t.percentual)
    tracos = [d for d in fig.data if d.mode == "lines"]
    assert len(tracos) == 1 and list(tracos[0].y) == ["A", "A"]  # B não tem 2010: sem traço
    pontos = {d.name: d for d in fig.data if d.mode == "markers"}
    assert list(pontos["2010"].x) == [6.5444, None]  # ausência continua ausência, nunca zero
    assert list(pontos["2010"].text) == ["6,5%", ""]
    assert pontos["2023"].marker.color == PALETA["principal"]
    assert _rodape(fig).startswith("Fonte: IBGE")


@pytest.mark.parametrize("horizontal", [True, False])
def test_barras_agrupadas_uma_serie_por_cor_e_sem_dado_no_rotulo(horizontal):
    fig = figuras.barras_agrupadas(["Lages", "Caçador"], {"PIB": [3.57, None], "População": [4.8, 3.01]},
                                   titulo="T", rotulo_eixo="%", fonte="IBGE",
                                   formatar=t.percentual, horizontal=horizontal)
    assert [d.name for d in fig.data] == ["PIB", "População"]
    assert fig.data[0].marker.color != fig.data[1].marker.color
    assert list(fig.data[0].text) == ["3,6%", "sem dado"]
    valores = fig.data[0].x if horizontal else fig.data[0].y
    assert list(valores) == [3.57, None]
    assert fig.data[0].orientation == ("h" if horizontal else "v")
    assert fig.layout.barmode == "group"


# -- gráficos em meia largura (PER3; conferência do app publicado em 01/12/2026) -----------------

TITULO_LONGO = ("Estimativa de população de Florianópolis: 427,3 mil em 2011 e 516,5 mil em 2021, "
                "em três bases")
ESTIMATIVA = pd.DataFrame({
    "ano": [2011, 2012, 2013, 2017, 2018, 2021],
    "valor": [427.0, 433.0, 453.0, 485.0, 492.0, 516.0],
    "base_estimativa": ["ate_2012", "ate_2012", "2013_2017", "2013_2017", "desde_2018", "desde_2018"],
})


def _area(fig) -> float:
    return fig.layout.height - fig.layout.margin.t - fig.layout.margin.b


def test_grafico_estreito_quebra_o_titulo_e_poe_a_legenda_na_vertical():
    estreito = figuras.linhas_por_base(ESTIMATIVA, titulo=TITULO_LONGO, rotulo_eixo="y",
                                       fonte=FONTE, formatar=str, estreito=True)
    largo = figuras.linhas_por_base(ESTIMATIVA, titulo=TITULO_LONGO, rotulo_eixo="y",
                                    fonte=FONTE, formatar=str)
    linhas = estreito.layout.title.text.split("<br>")
    assert len(linhas) >= 2 and all(len(l) <= figuras.CARACTERES_TITULO_ESTREITO for l in linhas)
    assert " ".join(linhas) == TITULO_LONGO  # só quebra, nada some
    assert largo.layout.title.text == TITULO_LONGO
    assert estreito.layout.legend.orientation == "v" and largo.layout.legend.orientation == "h"
    # Topo com espaço para título, 3 linhas de legenda e a faixa das marcações; área igual.
    faixa = figuras.FAIXA_MARCACOES + figuras.LINHA_MARCACAO  # duas marcações, uma por linha
    esperado = 30 + figuras.LINHA_TITULO * len(linhas) + figuras.LINHA_LEGENDA * 3 + faixa
    assert estreito.layout.margin.t == esperado
    assert _area(estreito) == _area(largo)


def test_marcacoes_das_quebras_ficam_acima_do_grafico_a_direita_da_linha():
    fig = figuras.linhas_por_base(ESTIMATIVA, titulo="x", rotulo_eixo="y", fonte=FONTE,
                                  formatar=str, estreito=True)
    marcacoes = [a for a in fig.layout.annotations if a.text[:4] in ("2013", "2018")]
    # Cada uma à direita da sua linha; no estreito, 2013 na linha de cima e 2018 na de baixo.
    assert [(a.x, a.xanchor, a.y, a.yref, a.yanchor, a.yshift) for a in marcacoes] == [
        (2012.5, "left", 1, "paper", "bottom", figuras.LINHA_MARCACAO),
        (2017.5, "left", 1, "paper", "bottom", 0)]
    # A legenda fica acima da faixa das marcações (não as cobre).
    faixa = figuras.FAIXA_MARCACOES + figuras.LINHA_MARCACAO
    assert fig.layout.legend.y == pytest.approx(1 + faixa / _area(fig))
    largo = figuras.linhas_por_base(ESTIMATIVA, titulo="x", rotulo_eixo="y", fonte=FONTE,
                                    formatar=str)
    assert {a.yshift for a in largo.layout.annotations if a.text[:4] in ("2013", "2018")} == {0}


def test_alinhar_topos_iguala_a_margem_sem_mudar_a_area():
    estimativa = figuras.linhas_por_base(ESTIMATIVA, titulo=TITULO_LONGO, rotulo_eixo="y",
                                         fonte=FONTE, formatar=str, estreito=True)
    censo = figuras.colunas_anuais([2010, 2022], [421240, 537211], titulo="Censo", rotulo_eixo="y",
                                   fonte=FONTE, formatar=str, estreito=True)
    areas = (_area(estimativa), _area(censo))
    figuras.alinhar_topos(estimativa, censo)
    assert estimativa.layout.margin.t == censo.layout.margin.t
    assert (_area(estimativa), _area(censo)) == areas


# -- faixa do eixo de valores (conferência do app publicado em 01/12/2026) ------------------------

def _pct(v: float) -> str:
    return f"{v:.1f}%"


def test_barras_mostram_o_tick_redondo_seguinte_quando_esta_perto():
    # VG3: a maior barra (46,1%) não corta o eixo; o tick de 50% aparece.
    fig = figuras.barras_horizontais(["Pop", "PIB"], [40.58, 46.06], titulo="x", rotulo_eixo="y",
                                     fonte=FONTE, formatar=_pct)
    inicio, fim = fig.layout.xaxis.range
    assert inicio == 0 and fim >= 50 and 50 in fig.layout.xaxis.tickvals


def test_folga_para_o_rotulo_sem_eixo_vazio():
    # ECO1: R$ 49,8 bi colado no tick de 50 bi; a folga do rótulo vem da faixa.
    fig = figuras.barras_horizontais(["A", "B"], [49.8e9, 20e9], titulo="x", rotulo_eixo="y",
                                     fonte=FONTE, formatar=str)
    assert fig.layout.xaxis.range[1] == pytest.approx(49.8e9 * (1 + figuras.FOLGA_ROTULO))
    # POP2: de −17% a +108%; o eixo não vai até −50% nem até +150% (tick redondo longe).
    divergentes = figuras.barras_divergentes(["A", "B"], [-17.0, 108.3], titulo="x",
                                             rotulo_eixo="y", fonte=FONTE, formatar=str)
    inicio, fim = divergentes.layout.xaxis.range
    assert -17.0 - 0.15 * 125.3 < inicio < -17.0 and 108.3 < fim < 125


def test_halteres_comecam_no_zero():
    # ECO2: participações entre 1,7% e 11,7%; o eixo começa no 0%, não no menor valor.
    fig = figuras.halteres(["Joinville", "Palhoça"], [11.7, 1.7], [9.7, 2.2], nome_inicio="2010",
                           nome_fim="2023", titulo="x", rotulo_eixo="y", fonte=FONTE, formatar=_pct)
    assert fig.layout.xaxis.range[0] == 0 and 0 in fig.layout.xaxis.tickvals
