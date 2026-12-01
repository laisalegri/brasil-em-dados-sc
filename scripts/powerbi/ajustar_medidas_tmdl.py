"""Ajusta Medidas.tmdl em disco (Desktop FECHADO) para as páginas do D35. Idempotente.

Uso: python scripts/powerbi/ajustar_medidas_tmdl.py <pasta BrasilEmDadosSC.SemanticModel>

- Acrescenta medidas de exibição em texto para os cartões ("... (exibição)"): ausência vira
  "sem dado" (C4, regra 5) e o número aparece exato, como no Streamlit. As medidas numéricas
  originais não mudam (o número nunca vira zero).
- Acrescenta as medidas das páginas Início (INI) e Sobre os dados (SOB), lidas de
  'gold grade_indicador_municipio_ano' (mesma lógica de sql/analise/fontes_series.sql e cobertura.sql).
- Participações nos títulos com 2 casas decimais (VG3, POP1, ECO1, PER5).
- PER Identificação devolve "" quando não há município (o cartão não mostra "(Em branco)").
- Escreve as medidas 'Aviso ...' e 'Rodapé' com os textos de dashboard/textos.py (fonte única;
  D41/D42) e o 'PER3b Título' com a lógica de textos.titulo_censos. As caixas de texto de aviso
  do PBIR são cópias desses textos: tests/test_powerbi.py confere que continuam iguais.
- Revisão de 01/12/2026: reescreve, a partir de textos.py, os textos do Perfil (PERFIL), os
  títulos do POP2 e do VG4 (TITULOS) e as tabelas legíveis do POP4 e do SOB1 (TABELAS), com a
  descrição /// de cada uma (DESCRICOES); acrescenta cópias "(gráfico)" das medidas usadas em
  gráfico e tabela, para só o rótulo do gráfico ser abreviado; e grava os formatos (FORMATOS,
  definir_formato). formatStringDefinition é objeto filho da medida e vem depois das
  propriedades, como grava o TmdlSerializer da Microsoft.
"""
from __future__ import annotations

import re
import sys
import uuid
from pathlib import Path

from brasil_em_dados.dashboard import textos as t


INTEIRO = 'VAR _v = [{m}] RETURN IF ( ISBLANK ( _v ), "sem dado", FORMAT ( _v, "#,0" ) )'
REAIS = 'VAR _v = [{m}] RETURN IF ( ISBLANK ( _v ), "sem dado", "R$ " & FORMAT ( _v, "#,0.00" ) )'
REAIS_ABREV = ('VAR _v = [{m}] RETURN IF ( ISBLANK ( _v ), "sem dado", IF ( _v >= 1000000000, '
               '"R$ " & FORMAT ( _v, "0,,,.0" ) & " bi", IF ( _v >= 1000000, "R$ " & FORMAT ( _v, '
               '"0,,.0" ) & " mi", "R$ " & FORMAT ( _v, "#,0" ) ) ) )')
VARIACAO1 = ('VAR _v = [{m}] RETURN IF ( ISBLANK ( _v ), "sem dado", FORMAT ( _v, '
             '"+0.0;−0.0;0.0" ) & "%" )')
VARIACAO2 = ('VAR _v = [{m}] RETURN IF ( ISBLANK ( _v ), "sem dado", FORMAT ( _v, '
             '"+0.00;−0.00;0.00" ) & "%" )')

EXIBICAO = [  # (medida numérica, modelo, pasta)
    ("VG1a População (Censo 2022)", INTEIRO, "1 Visão geral"),
    ("VG1b PIB nominal no ano", REAIS_ABREV, "1 Visão geral"),
    ("VG1c Municípios", INTEIRO, "1 Visão geral"),
    ("POP2 Municípios comparáveis", INTEIRO, "2 População"),
    ("POP2 Cresceram", INTEIRO, "2 População"),
    ("POP2 Perderam população", INTEIRO, "2 População"),
    ("POP2 Variação: mediana entre os municípios", VARIACAO1, "2 População"),
    ("POP4 Estimativa no ano selecionado", INTEIRO, "2 População"),
    ("ECO3 PIB per capita: mediana entre os municípios", REAIS, "3 Economia"),
    ("ECO3 Municípios com valor", INTEIRO, "3 Economia"),
    ("ECO4 Variações acima de 50% em módulo", INTEIRO, "3 Economia"),
    ("ECO4 Municípios com saltos", INTEIRO, "3 Economia"),
    ("PER1 População (Censo 2010)", INTEIRO, "4 Perfil"),
    ("PER1 População (Censo 2022)", INTEIRO, "4 Perfil"),
    ("PER1 Variação entre os Censos", VARIACAO2, "4 Perfil"),
    ("PER1 PIB nominal no ano", REAIS_ABREV, "4 Perfil"),
    ("PER1 PIB per capita no ano", REAIS, "4 Perfil"),
]

GRADE = "'gold grade_indicador_municipio_ano'"
NOVAS = [  # (nome, expressão, pasta, formato, descrição)
    ("INI Texto de abertura",
     f'"População e PIB dos " & COUNTROWS ( \'gold dim_municipio\' ) & " municípios de Santa Catarina, '
     f'de " & MIN ( {GRADE}[ano] ) & " a " & MAX ( {GRADE}[ano] ) & ", a partir de dados públicos do IBGE."',
     "0 Início", None, "Início: abertura com o número de municípios e os anos da GOLD (app.py)."),
    ("INI Pergunta central",
     f'"Pergunta central: como os municípios de Santa Catarina se diferenciam em população e dimensão '
     f'econômica, e como esses indicadores evoluíram entre " & MIN ( {GRADE}[ano] ) & " e " & '
     f'MAX ( {GRADE}[ano] ) & "?"',
     "0 Início", None, "Início: pergunta central com os anos da GOLD (app.py)."),
    ("SOB1 Anos",
     f'VAR _i = MIN ( {GRADE}[ano] ) VAR _f = MAX ( {GRADE}[ano] ) RETURN IF ( NOT ISBLANK ( _i ), _i & "–" & _f )',
     "5 Sobre", None, "SOB1: anos cobertos pela série (mín.–máx.), como em sql/analise/fontes_series.sql."),
    ("SOB1 Última coleta",
     f'VAR _d = MAX ( {GRADE}[data_coleta] ) RETURN IF ( NOT ISBLANK ( _d ), FORMAT ( _d, "dd/MM/yyyy" ) )',
     "5 Sobre", None, "SOB1: data da última coleta da série (max(data_coleta))."),
    ("SOB2 Linhas (município × ano)",
     f"COUNTROWS ( {GRADE} )", "5 Sobre", "#,0",
     "SOB2: linhas da grade por indicador e status, como em sql/analise/cobertura.sql (contagem)."),
    ("POP2 Título (pessoas)", '""', "2 População", None,  # expressão em DEFINICOES (TITULOS)
     "POP2: título do gráfico em pessoas (textos.titulo_ganhos_perdas_pessoas)."),
    # Cópias só para os rótulos dos gráficos, com mil/mi/bi (FORMATOS); as tabelas de dados
    # continuam com a medida original, em valor exato.
    ("VG2 PIB nominal (gráfico)", "[VG2 PIB nominal (valores correntes)]", "1 Visão geral", None,
     "VG2: o mesmo valor, em bi com 1 casa (513,4) só nos rótulos do gráfico; R$ bi no eixo."),
    ("ECO1 PIB nominal no ano (gráfico)", "[ECO1 PIB nominal no ano]", "3 Economia", None,
     "ECO1: o mesmo valor, com rótulo abreviado só no gráfico."),
    ("PER2 PIB nominal (gráfico)", "[PER2 PIB nominal (valores correntes)]", "4 Perfil", None,
     "PER2: o mesmo valor, em mi ou bi e sem o R$ só nos rótulos do gráfico; R$ no título do eixo."),
    ("POP1 População (gráfico)", "[POP1 População (Censo)]", "2 População", None,
     "POP1: o mesmo valor, com rótulo abreviado (616,3 mil) só no gráfico."),
    ("ECO3 Rótulo do cartão", '""', "3 Economia", None,
     "ECO3: título do cartão da mediana, como no Streamlit."),
    ("POP4 Estimativa", '""', "2 População", "#,0",
     "POP4: estimativa do estado ou da região no ano da linha, numa coluna só (a base vem ao lado)."),
    ("POP4 Pares (linha)", '""', "2 População", "#,0",
     "POP4: pares municipais da variação da linha (2012→2013 ou 2017→2018)."),
    ("POP4 Com variação (linha)", '""', "2 População", "#,0",
     "POP4: pares com variação calculada na linha."),
    ("POP4 Motivo (linha)", '""', "2 População", None,
     "POP4: motivo legível da variação entre bases (textos.MOTIVOS_ENTRE_BASES)."),
    ("SOB1 Série (nome)", '""', "5 Sobre", None, "SOB1: nome legível da série (textos.NOMES_SERIES)."),
]

TROCAS = [  # (medida, trecho antigo, trecho novo)
    ("VG3 Título", '(Censo 2022)], "0.0" )', '(Censo 2022)], "0.00" )'),
    ("VG3 Título", '(PIB nominal no ano)], "0.0" )', '(PIB nominal no ano)], "0.00" )'),
    ("POP1 Título", "'gold participacao_estadual'[participacao_percentual] ), \"0.0\" )",
     "'gold participacao_estadual'[participacao_percentual] ), \"0.00\" )"),
    ("ECO1 Título", "'gold participacao_estadual'[participacao_percentual] ), \"0.0\" )",
     "'gold participacao_estadual'[participacao_percentual] ), \"0.00\" )"),
    ("PER5 Título", 'FORMAT ( _vi, "0.0" )', 'FORMAT ( _vi, "0.00" )'),
    ("PER5 Título", 'FORMAT ( _vf, "0.0" )', 'FORMAT ( _vf, "0.00" )'),
    ("PER Identificação",
     "LOOKUPVALUE ( 'gold dim_municipio'[nome_regiao_imediata], 'gold dim_municipio'[cod_municipio], _m ) )",
     "LOOKUPVALUE ( 'gold dim_municipio'[nome_regiao_imediata], 'gold dim_municipio'[cod_municipio], _m ), \"\" )"),
]


class ErroTmdl(Exception):
    """Medida esperada ausente, trecho a trocar fora do esperado ou texto que não cabe na medida."""


# Medida de texto fixo do Power BI → constante do Streamlit (fonte única: textos.py).
AVISOS = {
    "Rodapé": t.RODAPE,
    "Aviso PIB nominal": t.AVISO_PIB_NOMINAL,
    "Aviso revisão do PIB": t.AVISO_REVISAO_PIB,
    "Aviso distribuição do PIB": t.AVISO_DISTRIBUICAO,
    "Aviso PIB per capita": t.AVISO_PER_CAPITA,
    "Aviso denominador do per capita": t.AVISO_DENOMINADOR,
    "Aviso A1": t.AVISO_A1,
    "Aviso participação": t.AVISO_PARTICIPACAO,
    "Aviso sem per capita regional": t.AVISO_SEM_PER_CAPITA_REGIONAL,
    "Aviso quebras da estimativa": t.AVISO_QUEBRAS,
    "Aviso dupla contagem 2012": t.AVISO_DUPLA_CONTAGEM,
    "Aviso Censo oficial": t.AVISO_CENSO_OFICIAL,
    "Aviso apurações do Censo 2022": t.AVISO_APURACOES,
    "Aviso Laguna": t.AVISO_LAGUNA,
    "Aviso Criciúma": t.AVISO_CRICIUMA,
    "Aviso não instalado": t.AVISO_NAO_INSTALADO,
    "Aviso revisão 2018": t.AVISO_REVISAO_2018,
}


def literal_dax(texto: str) -> str:
    """Texto como literal DAX entre aspas (aspas internas dobradas); sem quebra de linha."""
    if "\n" in texto or "\r" in texto:
        raise ErroTmdl("texto com quebra de linha não cabe na medida de uma linha")
    return '"' + texto.replace('"', '""') + '"'


_SEM = literal_dax(t.SEM_DADO)
# textos.titulo_censos: "pessoas" vai no primeiro valor presente; ausência vira "sem dado".
PER3B_TITULO = (
    "VAR _c10 = [PER1 População (Censo 2010)] VAR _c22 = [PER1 População (Censo 2022)] "
    "VAR _n = [Município selecionado (nome)] RETURN IF ( ISBLANK ( _c10 ), "
    f'"Censo de " & _n & ": {t.SEM_DADO} em 2010 e " & IF ( ISBLANK ( _c22 ), {_SEM}, '
    'FORMAT ( _c22, "#,0" ) & " pessoas" ) & " em 2022", '
    '"Censo de " & _n & ": " & FORMAT ( _c10, "#,0" ) & " pessoas em 2010 e " & '
    f'IF ( ISBLANK ( _c22 ), {_SEM}, FORMAT ( _c22, "#,0" ) ) & " em 2022" )'
)

_MUN = "[Município selecionado (código)]"
_INSTALACAO = f"LOOKUPVALUE ( 'gold dim_municipio'[ano_instalacao], 'gold dim_municipio'[cod_municipio], {_MUN} )"
_REGIAO = "[Região selecionada (nome)]"
# Perfil: textos de textos.py; a GOLD só diz se há motivo/aviso (o texto da view não aparece).
PERFIL = {
    "PER Aviso instalação": (
        f"VAR _inst = {_INSTALACAO} RETURN IF ( NOT ISBLANK ( _inst ), [Aviso não instalado], \"\" )"),
    # textos.motivo_variacao_censo
    "PER1 Motivo": (
        f"VAR _m = {_MUN} VAR _mot = CALCULATE ( SELECTEDVALUE ( 'gold variacao_populacao_censo'[motivo] ), "
        "REMOVEFILTERS ( 'gold dim_municipio' ), 'gold variacao_populacao_censo'[cod_municipio] = _m ) "
        f"VAR _inst = {_INSTALACAO} RETURN IF ( ISBLANK ( _mot ), \"\", IF ( NOT ISBLANK ( _inst ), "
        '"Variação entre os Censos não calculada: sem Censo 2010 (município instalado em " & _inst & ").", '
        '"Variação entre os Censos não calculada: " & _mot & "." ) )'),
    "PER3 Motivo 2012→2013": (
        f"VAR _m = {_MUN} VAR _mot = CALCULATE ( SELECTEDVALUE ( 'gold variacao_anual'[motivo] ), "
        "REMOVEFILTERS ( 'gold variacao_anual' ), REMOVEFILTERS ( 'gold dim_municipio' ), "
        "'gold variacao_anual'[cod_municipio] = _m, 'gold variacao_anual'[codigo_indicador] = \"pop_estimada\", "
        f"'gold variacao_anual'[ano] = 2013 ) RETURN IF ( NOT ISBLANK ( _mot ), {literal_dax(t.MOTIVO_QUEBRA_2013)}, \"\" )"),
    "PER3 Aviso 2012": (
        f"VAR _m = {_MUN} VAR _t = CALCULATETABLE ( VALUES ( 'gold painel_municipio_ano'[aviso] ), "
        "REMOVEFILTERS ( 'gold painel_municipio_ano' ), REMOVEFILTERS ( 'gold dim_municipio' ), "
        "'gold painel_municipio_ano'[cod_municipio] = _m, NOT ISBLANK ( 'gold painel_municipio_ano'[aviso] ) ) "
        f"RETURN IF ( NOT ISEMPTY ( _t ), {literal_dax(t.AVISO_2012_MUNICIPIO)}, \"\" )"),
}
# POP1: legenda dos municípios sem Censo no ano (textos.sem_censo): nomes em ordem alfabética, com
# "e" antes do último, e o ano de instalação só quando é o mesmo para todos.
_PART = "'gold participacao_estadual'"
POPULACAO = {
    "POP1 Sem Censo (texto)": (
        "VAR _a = [Ano Censo selecionado] VAR _r = [Região selecionada (código)] "
        f"VAR _t = FILTER ( CALCULATETABLE ( {_PART}, REMOVEFILTERS ( 'gold dim_municipio' ), "
        "FILTER ( ALL ( 'gold dim_municipio'[cod_regiao_intermediaria] ), ISBLANK ( _r ) || "
        "'gold dim_municipio'[cod_regiao_intermediaria] = _r ), "
        f"{_PART}[codigo_indicador] = \"pop_censo\", {_PART}[ano] = _a ), ISBLANK ( {_PART}[valor] ) ) "
        f"VAR _n = COUNTROWS ( _t ) VAR _ult = MAXX ( _t, {_PART}[nome_municipio] ) "
        f"VAR _resto = FILTER ( _t, {_PART}[nome_municipio] <> _ult ) "
        f"VAR _lista = IF ( ISEMPTY ( _resto ), _ult, CONCATENATEX ( _resto, {_PART}[nome_municipio], "
        f"\", \", {_PART}[nome_municipio], ASC ) & \" e \" & _ult ) "
        "VAR _inst = ADDCOLUMNS ( _t, \"@inst\", LOOKUPVALUE ( 'gold dim_municipio'[ano_instalacao], "
        f"'gold dim_municipio'[cod_municipio], {_PART}[cod_municipio] ) ) "
        "VAR _sem_inst = COUNTROWS ( FILTER ( _inst, ISBLANK ( [@inst] ) ) ) + 0 "
        "VAR _i1 = MINX ( _inst, [@inst] ) VAR _i2 = MAXX ( _inst, [@inst] ) "
        "RETURN IF ( ISEMPTY ( _t ), \"\", \"Sem Censo \" & _a & \": \" & _lista & "
        "IF ( _sem_inst = 0 && _i1 = _i2, \" (\" & IF ( _n = 1, \"município instalado\", "
        "\"municípios instalados\" ) & \" em \" & _i1 & \")\", \"\" ) & \".\" )"),
}
# Títulos (textos.titulo_ganhos_perdas_percentual, titulo_ganhos_perdas_pessoas, titulo_regioes_pib_pop).
TITULOS = {
    "POP2 Título": (
        '"Maiores ganhos e perdas em %: " & [POP2 Perderam população] & " de " & '
        f'[POP2 Municípios comparáveis] & " municípios" & IF ( ISBLANK ( {_REGIAO} ), "", '
        f'" da região de " & {_REGIAO} ) & " perderam população entre os Censos 2010 e 2022"'),
    "POP2 Título (pessoas)": (
        f'"Maiores ganhos e perdas em pessoas" & IF ( ISBLANK ( {_REGIAO} ), "", " na região de " & '
        f'{_REGIAO} ) & " entre os Censos 2010 e 2022"'),
    "VG4 Título": (
        "VAR _t = ADDCOLUMNS ( ALL ( 'gold dim_municipio'[cod_regiao_intermediaria], "
        "'gold dim_municipio'[nome_regiao_intermediaria] ), \"@d\", [VG4 Diferença (p.p.)] ) "
        'RETURN "Em " & COUNTROWS ( FILTER ( _t, [@d] > 0 ) ) + 0 & " das " & COUNTROWS ( _t ) & '
        '" regiões intermediárias, a participação no PIB nominal supera a participação na '
        'população (PIB nominal de " & [Ano Censo selecionado] & " × Censo " & [Ano Censo selecionado] & ")"'),
}

_AGR = "'gold agregado_regiao_ano'"
_TERRITORIO_AGR = (f"{_AGR}[nivel] = IF ( ISBLANK ( _r ), \"estado\", \"regiao_intermediaria\" ), "
                   f"{_AGR}[cod_regiao] = IF ( ISBLANK ( _r ), \"42\", _r ), "
                   f"{_AGR}[codigo_indicador] = \"pop_estimada\"")
_REGIAO_VAR = ("REMOVEFILTERS ( 'gold dim_municipio' ), FILTER ( ALL ( 'gold dim_municipio'[cod_regiao_intermediaria] ), "
               "ISBLANK ( _r ) || 'gold dim_municipio'[cod_regiao_intermediaria] = _r ), "
               "'gold variacao_anual'[codigo_indicador] = \"pop_estimada\"")


def _switch(coluna: str, mapa: dict) -> str:
    """SWITCH do valor da coluna para o texto de textos.py (em branco fora do mapa)."""
    casos = ", ".join(f"{literal_dax(str(k)) if isinstance(k, str) else k}, {literal_dax(v)}"
                      for k, v in mapa.items())
    return f"SWITCH ( SELECTEDVALUE ( {coluna} ), {casos} )"


# Tabelas de dados: códigos da GOLD em texto legível (mesmos textos do Streamlit).
TABELAS = {
    "POP4 Base da estimativa": (
        f"VAR _r = [Região selecionada (código)] VAR _b = CALCULATE ( SELECTEDVALUE ( {_AGR}[base_estimativa] ), "
        f"{_TERRITORIO_AGR} ) RETURN "
        + "SWITCH ( _b, " + ", ".join(f"{literal_dax(k)}, {literal_dax(v)}"
                                       for k, v in t.ROTULOS_BASE_TABELA.items()) + " )"),
    "POP4 Aviso da linha": (
        f"VAR _r = [Região selecionada (código)] VAR _a = CALCULATE ( SELECTEDVALUE ( {_AGR}[aviso] ), "
        f"{_TERRITORIO_AGR} ) RETURN IF ( NOT ISBLANK ( _a ), {literal_dax(t.AVISO_TABELA_2012)} )"),
    "POP4 Estimativa": (
        f"VAR _r = [Região selecionada (código)] RETURN CALCULATE ( SELECTEDVALUE ( {_AGR}[valor] ), "
        f"{_TERRITORIO_AGR} )"),
    "POP4 Pares (linha)": (
        f"VAR _r = [Região selecionada (código)] RETURN CALCULATE ( COUNTROWS ( 'gold variacao_anual' ), "
        f"{_REGIAO_VAR} ) + 0"),
    "POP4 Com variação (linha)": (
        f"VAR _r = [Região selecionada (código)] RETURN CALCULATE ( COUNTROWS ( 'gold variacao_anual' ), "
        f"{_REGIAO_VAR}, NOT ISBLANK ( 'gold variacao_anual'[variacao_percentual] ) ) + 0"),
    "POP4 Motivo (linha)": _switch("'gold variacao_anual'[ano]", t.MOTIVOS_ENTRE_BASES),
    "SOB1 Série (nome)": _switch(f"{GRADE}[cod_serie]", t.NOMES_SERIES),
    "SOB1 Anos": (  # textos.anos_da_serie: um ano só aparece sem o traço
        f"VAR _i = MIN ( {GRADE}[ano] ) VAR _f = MAX ( {GRADE}[ano] ) RETURN "
        'IF ( NOT ISBLANK ( _i ), IF ( _i = _f, _i & "", _i & "–" & _f ) )'),
    "ECO3 Rótulo do cartão": '"PIB per capita " & [Ano selecionado] & ": " & [ECO3 Rótulo da mediana]',
}

# Descrição /// das medidas cujo texto ou lógica mudou na revisão de 01/12/2026 (reescrita junto
# com a expressão, para não ficar com o texto antigo no painel de campos).
DESCRICOES = {
    "Aviso não instalado": "Regras 6, 10 e 13 (AVISO_NAO_INSTALADO).",
    "PER Aviso instalação": ("PER: para 4212650 e 4220000, o [Aviso não instalado] (regras 6, 10 e 13); "
                             "a instalação vem de dim_municipio."),
    "PER1 Motivo": ("PER1: por que a variação entre os Censos não foi calculada "
                    "(textos.motivo_variacao_censo); em branco quando foi."),
    "PER3 Motivo 2012→2013": ("PER3: variação 2012→2013 não calculada, por quebra de série "
                              "(textos.MOTIVO_QUEBRA_2013); em branco se a view não trouxer motivo."),
    "PER3 Aviso 2012": ("PER3: aviso de 2012 nos 2 municípios novos (textos.AVISO_2012_MUNICIPIO, "
                        "regra 13); a view só indica se há aviso."),
    "POP2 Título": "POP2: título do gráfico em % (textos.titulo_ganhos_perdas_percentual).",
    "POP1 Sem Censo (texto)": ("POP1: municípios da região sem Censo no ano escolhido, com o ano de "
                               "instalação (textos.sem_censo; regras 6 e 10)."),
    "POP4 Base da estimativa": ("POP4: base da estimativa do ano da linha, em texto legível "
                                "(textos.ROTULOS_BASE_TABELA)."),
    "POP4 Aviso da linha": ("POP4: aviso curto de 2012 na tabela (textos.AVISO_TABELA_2012, regra 13); "
                            "em branco nos outros anos."),
    "SOB1 Anos": "SOB1: anos cobertos pela série; um ano só aparece sem o traço (textos.anos_da_serie).",
}

DEFINICOES = {  # medida → expressão inteira (a linha da medida é reescrita)
    **{nome: literal_dax(texto) for nome, texto in AVISOS.items()},
    "PER3b Título": PER3B_TITULO,
    **PERFIL,
    **POPULACAO,
    **TITULOS,
    **TABELAS,
}

# Formatos (a linha de formato da medida é reescrita). Os dinâmicos escolhem mil/mi/bi pela
# magnitude, com as mesmas faixas e as mesmas unidades em minúsculas de analise.graficos
# (formatar_reais e formatar_habitantes); diferença registrada na C3 de docs/dashboards.md: no
# Power BI, pessoas em "mi" têm 1 casa (o Streamlit usa 2). Nos visuais, as unidades de exibição
# ficam em "Nenhum".
REAIS_DINAMICO = ('VAR _v = ABS ( SELECTEDMEASURE () ) RETURN SWITCH ( TRUE (), _v >= 1000000000, '
                  '"""R$ ""0,,,.0"" bi""", _v >= 1000000, """R$ ""0,,.0"" mi""", """R$ ""#,0""" )')
# PER2: reais sem o "R$ " no rótulo (o título do eixo diz "R$"), para os 14 rótulos caberem.
REAIS_SEM_SIMBOLO = ('VAR _v = ABS ( SELECTEDMEASURE () ) RETURN SWITCH ( TRUE (), _v >= 1000000000, '
                     '"0,,,.0"" bi""", _v >= 1000000, "0,,.0"" mi""", "#,0" )')
# Pessoas em "mi" com 1 casa (6,5 mi; 7,0 mi), como reais em "mi" e "bi" (revisão de 01/12/2026).
PESSOAS_DINAMICO = ('VAR _v = ABS ( SELECTEDMEASURE () ) RETURN SWITCH ( TRUE (), _v >= 1000000, '
                    '"0,,.0"" mi""", _v >= 1000, "0,.0"" mil""", "#,0" )')
PESSOAS_COM_SINAL = ('VAR _v = ABS ( SELECTEDMEASURE () ) RETURN SWITCH ( TRUE (), _v >= 1000000, '
                     '"0,,.0"" mi"";−0,,.0"" mi""", _v >= 1000, "0,.0"" mil"";−0,.0"" mil""", '
                     '"#,0;−#,0;0" )')
FORMATOS = {  # medida → ("formatString", texto) ou ("formatStringDefinition", expressão DAX)
    # VG2: só o número em bi com 1 casa ("174,1"); "R$ bi" fica no título do eixo. Assim o
    # rótulo cabe acima das 14 colunas e nunca cai para dentro da barra, cortado.
    "VG2 PIB nominal (gráfico)": ("formatString", "0,,,.0"),
    "PER2 PIB nominal (gráfico)": ("formatStringDefinition", REAIS_SEM_SIMBOLO),
    **{m: ("formatStringDefinition", REAIS_DINAMICO) for m in (
        "ECO1 PIB nominal no ano (gráfico)",
        "PER4 PIB per capita", "ECO3 PIB per capita no ano")},
    **{m: ("formatStringDefinition", PESSOAS_DINAMICO) for m in (
        "POP1 População (gráfico)", "PER3b População (Censo)",
        "PER3a Estimativa – Base até 2012", "PER3a Estimativa – Base 2013–2017 (nova projeção)",
        "PER3a Estimativa – Base desde 2018 (revisão)",
        "POP4 Estimativa – Base até 2012", "POP4 Estimativa – Base 2013–2017 (nova projeção)",
        "POP4 Estimativa – Base desde 2018 (revisão)")},
    "POP2 Variação absoluta": ("formatStringDefinition", PESSOAS_COM_SINAL),
    "VG3a Participação dos 10 maiores (Censo 2022)": ("formatString", '0.00"%"'),
    "VG3b Participação dos 10 maiores (PIB nominal no ano)": ("formatString", '0.00"%"'),
}


def nome_tmdl(nome: str) -> str:
    """Nome como o TMDL escreve: entre aspas simples só se tiver espaço ou símbolo."""
    return nome if re.fullmatch(r"\w+", nome) else f"'{nome}'"


def bloco(nome: str, expr: str, pasta: str, formato: str | None, descricao: str) -> str:
    linhas = [f"\t/// {descricao}", f"\tmeasure {nome_tmdl(nome)} = {expr}"]
    if formato:
        linhas.append(f"\t\tformatString: {formato}")
    linhas += [f"\t\tdisplayFolder: {pasta}", f"\t\tlineageTag: {uuid.uuid4()}", ""]
    return "\r\n".join(linhas) + "\r\n"


def _vazia(linha: str) -> bool:
    """Linha só com espaços ou o '\\r' do CRLF."""
    return not linha.strip()


def definir_formato(linhas: list[str], medida: str, propriedade: str, valor: str) -> None:
    """Escreve o formato da medida em `linhas` (o texto do TMDL dividido em '\\n'). Idempotente.

    `formatString` é propriedade (logo abaixo da medida). `formatStringDefinition` é objeto filho
    da medida: no TMDL, vem DEPOIS de todas as propriedades, separado por uma linha em branco e no
    mesmo recuo (2 tabs), como grava o TmdlSerializer da Microsoft. Uma propriedade depois de um
    objeto filho é "Invalid indentation" para o parser do Power BI Desktop.
    """
    alvo = f"\tmeasure {nome_tmdl(medida)} = "
    idx = [i for i, l in enumerate(linhas) if l.startswith(alvo)]
    if len(idx) != 1:
        raise ErroTmdl(f"medida {medida}: {len(idx)} definições (esperada 1)")
    inicio = idx[0]
    fim_linha = "\r" if linhas[inicio].endswith("\r") else ""
    if inicio + 1 < len(linhas) and linhas[inicio + 1].startswith("\t\t\t"):
        raise ErroTmdl(f"medida {medida}: expressão em várias linhas")
    # Bloco da medida: linhas com 2+ tabs ou vazias, até o próximo objeto de nível 1.
    fim = inicio + 1
    while fim < len(linhas) and (linhas[fim].startswith("\t\t") or _vazia(linhas[fim])):
        fim += 1
    while fim > inicio + 1 and _vazia(linhas[fim - 1]):  # a linha vazia final separa objetos
        fim -= 1
    if any(l.startswith("\t\t\t") for l in linhas[inicio + 1:fim]):
        # Ex.: formatStringDefinition editado no Desktop com quebra de linha. Reescrever só a
        # primeira linha deixaria a continuação solta (TMDL inválido): recusar e corrigir à mão.
        raise ErroTmdl(f"medida {medida}: objeto filho em várias linhas; ajuste o formato à mão")
    bloco = [l for l in linhas[inicio + 1:fim]
             if not l.startswith(("\t\tformatString:", "\t\tformatStringDefinition"))]
    propriedades = []
    while bloco and bloco[0].startswith("\t\t") and not _vazia(bloco[0]):
        propriedades.append(bloco.pop(0))
    filhos = [l for l in bloco if not _vazia(l)]  # outros objetos filhos (ex.: annotation)
    if propriedade == "formatString":
        novo = [f"\t\tformatString: {valor}{fim_linha}", *propriedades]
        if filhos:
            novo += [fim_linha, *filhos]
    else:
        novo = [*propriedades, fim_linha, f"\t\tformatStringDefinition = {valor}{fim_linha}"]
        if filhos:
            novo += [fim_linha, *filhos]
    linhas[inicio + 1:fim] = novo


def main(argv: list[str] | None = None) -> int:
    """Linha de comando: <pasta BrasilEmDadosSC.SemanticModel>."""
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        print(__doc__)
        return 2
    arq = Path(args[0]) / "definition" / "tables" / "Medidas.tmdl"
    txt = arq.read_bytes().decode("utf-8")  # mantém CRLF (read_text converteria)
    novos = []
    for m, modelo, pasta in EXIBICAO:
        nome = f"{m} (exibição)"
        if f"measure {nome_tmdl(m)} = " not in txt:
            raise ErroTmdl(f"medida ausente: {m}")
        if f"measure {nome_tmdl(nome)} = " not in txt:
            novos.append(bloco(nome, modelo.format(m=m), pasta, None,
                               f"Exibição em texto de [{m}] para cartão: 'sem dado' quando ausente "
                               "(C4, regra 5), valor exato como no Streamlit."))
    for nome, expr, pasta, formato, desc in NOVAS:
        if f"measure {nome_tmdl(nome)} = " not in txt:
            novos.append(bloco(nome, expr, pasta, formato, desc))
    # insere as medidas novas antes do primeiro 'column' da tabela (fim da lista de medidas);
    # depois, as trocas e as reescritas valem também para elas
    pos = txt.find("\r\n\tcolumn ")
    if pos < 0:
        pos = len(txt)
    if novos:
        txt = txt[:pos].rstrip("\r\n") + "\r\n\r\n" + "".join(novos) + txt[pos:].lstrip("\r\n")
    linhas = txt.split("\n")
    for medida, antigo, novo in TROCAS:
        alvo = f"\tmeasure {nome_tmdl(medida)} = "
        idx = [i for i, l in enumerate(linhas) if l.startswith(alvo)]
        if len(idx) != 1:
            raise ErroTmdl(f"medida {medida}: {len(idx)} definições (esperada 1)")
        l = linhas[idx[0]]
        if novo in l:
            continue
        if l.count(antigo) != 1:
            raise ErroTmdl(f"medida {medida}: trecho a trocar não encontrado uma única vez")
        linhas[idx[0]] = l.replace(antigo, novo)
    for medida, expressao in DEFINICOES.items():
        alvo = f"\tmeasure {nome_tmdl(medida)} = "
        idx = [i for i, l in enumerate(linhas) if l.startswith(alvo)]
        if len(idx) != 1:
            raise ErroTmdl(f"medida {medida}: {len(idx)} definições (esperada 1)")
        seguinte = linhas[idx[0] + 1] if idx[0] + 1 < len(linhas) else ""
        if seguinte.startswith("\t\t\t"):  # continuação da expressão (propriedades têm 2 tabs)
            raise ErroTmdl(f"medida {medida}: expressão em várias linhas")
        fim = "\r" if linhas[idx[0]].endswith("\r") else ""
        linhas[idx[0]] = alvo + expressao + fim
    for medida, descricao in DESCRICOES.items():
        alvo = f"\tmeasure {nome_tmdl(medida)} = "
        idx = [i for i, l in enumerate(linhas) if l.startswith(alvo)]
        if len(idx) != 1:
            raise ErroTmdl(f"medida {medida}: {len(idx)} definições (esperada 1)")
        fim = "\r" if linhas[idx[0]].endswith("\r") else ""
        if linhas[idx[0] - 1].startswith("\t///"):
            linhas[idx[0] - 1] = f"\t/// {descricao}{fim}"
        else:
            linhas.insert(idx[0], f"\t/// {descricao}{fim}")
    for medida, (propriedade, valor) in FORMATOS.items():
        definir_formato(linhas, medida, propriedade, valor)
    txt = "\n".join(linhas)
    arq.write_bytes(txt.encode("utf-8"))
    print(f"{len(novos)} medidas novas; trocas conferidas: {len(TROCAS)}; "
          f"medidas reescritas de textos.py: {len(DEFINICOES)}; formatos: {len(FORMATOS)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
