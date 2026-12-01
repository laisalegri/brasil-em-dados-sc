"""Leitura dos dados do app: só as funções de brasil_em_dados.analise.consultas, com cache.

- Fonte escolhida por BED_FONTE (variável de ambiente ou secret do Streamlit; D40):
  "postgres" (padrão) ou "parquet", a GOLD exportada em dashboards/streamlit/dados/. No modo
  Parquet, o app não cria engine, não lê o .env e não tenta conectar ao banco.
- Conexão bed_readonly (engine_readonly), cada consulta numa transação READ ONLY.
- st.cache_resource guarda o engine; st.cache_data guarda cada DataFrame (a GOLD só muda com uma
  nova carga; para ver dados novos, limpe o cache no menu do app ou reinicie).
- Falha de conexão ou de configuração vira ErroDados, sem a mensagem original: ela pode trazer
  host, usuário ou banco. O app mostra MENSAGEM_ERRO, e o log registra só o tipo do erro e o
  código SQLSTATE, que ajuda no diagnóstico (ex.: 28P01, senha recusada).
- No modo Parquet (app publicado, lido por visitantes), a falha de leitura mostra
  MENSAGEM_ERRO_PARQUET, sem instruções técnicas; o motivo (arquivo ausente ou ilegível) fica
  só no log.
"""

import logging
import os
from collections.abc import Callable
from typing import Any

import pandas as pd
import streamlit as st
from sqlalchemy import Engine

from brasil_em_dados import db
from brasil_em_dados.analise import consultas
from brasil_em_dados.dashboard import textos
from brasil_em_dados.fonte_parquet import ErroFonteParquet, FonteParquet, ler_metadados

logger = logging.getLogger(__name__)

VARIAVEL_FONTE = "BED_FONTE"
POSTGRES, PARQUET = "postgres", "parquet"
MENSAGEM_ERRO = ("Não foi possível ler os dados do banco. Confira se o PostgreSQL local está no ar "
                 "e se o arquivo .env está configurado (veja o README); depois, recarregue a "
                 "página.")
# Modo Parquet: é o app publicado, lido por visitantes; sem instruções técnicas (o log registra o
# motivo, sem detalhes de conexão). As instruções de MENSAGEM_ERRO ficam para o uso local.
MENSAGEM_ERRO_PARQUET = "Não foi possível carregar os dados do app. Tente novamente mais tarde."
MENSAGEM_FONTE_INVALIDA = (f"{VARIAVEL_FONTE} deve ser \"{POSTGRES}\" ou \"{PARQUET}\"; corrija a "
                           "configuração e recarregue a página.")
ERROS_DE_CONEXAO = db.ERROS_DE_CONEXAO
sqlstate = db.sqlstate  # mantidos aqui pelo nome usado nos testes e no log

# Colunas numéricas: uma coluna toda vazia num recorte chega como object (None); vira float com
# NaN. É conversão de tipo, não de unidade (regra 11).
COLUNAS_NUMERICAS = frozenset({
    "valor", "valor_anterior", "total_estado", "participacao_percentual", "variacao_absoluta",
    "variacao_percentual", "pop_estimada", "pop_censo", "pib_corrente_reais",
    "pib_per_capita_reais", "pop_censo_2010", "pop_censo_2022", "municipios_somados",
    "municipios_sem_valor", "municipios_excluidos", "ano_instalacao", "linhas",
})


class ErroDados(Exception):
    """Falha ao ler a GOLD; a mensagem é uma das MENSAGEM_* (sem detalhes da conexão)."""

    def __init__(self, mensagem: str = MENSAGEM_ERRO) -> None:
        super().__init__(mensagem)


def normalizar_tipos(df: pd.DataFrame) -> pd.DataFrame:
    """Converte as colunas numéricas conhecidas para número (ausente continua ausente)."""
    saida = df.copy()
    for nome in COLUNAS_NUMERICAS.intersection(saida.columns):
        saida[nome] = pd.to_numeric(saida[nome], errors="raise").astype("float64")
    return saida


def fonte_configurada() -> str:
    """POSTGRES ou PARQUET: a variável de ambiente BED_FONTE e, sem ela, o secret de mesmo nome.

    No Streamlit Community Cloud, o valor vem do secret; ele não é credencial.
    """
    valor = os.environ.get(VARIAVEL_FONTE)
    if valor is None:
        try:
            valor = st.secrets.get(VARIAVEL_FONTE)
        except FileNotFoundError:  # sem secrets.toml (uso local): fica o padrão
            valor = None
    valor = (valor or POSTGRES).strip().lower()
    if valor not in (POSTGRES, PARQUET):
        raise ErroDados(MENSAGEM_FONTE_INVALIDA)
    return valor


@st.cache_resource(show_spinner=False)
def _engine() -> Engine:
    return db.engine_readonly()


# Os caches (cache_resource e cache_data) não levam a fonte na chave: trocar BED_FONTE com o app
# rodando exige limpar o cache (menu do app) ou reiniciar. Os testes limpam o cache a cada troca.
@st.cache_resource(show_spinner=False)
def _fonte_parquet() -> FonteParquet:
    return FonteParquet()


def ler(funcao: Callable[..., pd.DataFrame], *args: object) -> pd.DataFrame:
    """Chama uma função de consultas com a fonte configurada; erro de leitura vira ErroDados."""
    if fonte_configurada() == PARQUET:
        try:
            return normalizar_tipos(funcao(_fonte_parquet(), *args))
        except ErroFonteParquet as exc:
            logger.warning("Falha ao ler os Parquet (%s); detalhes omitidos.", exc)
            raise ErroDados(MENSAGEM_ERRO_PARQUET) from None
    try:
        return normalizar_tipos(funcao(_engine(), *args))
    except ERROS_DE_CONEXAO as exc:
        logger.warning("Falha ao ler a GOLD (%s, SQLSTATE %s); detalhes omitidos.",
                       type(exc).__name__, sqlstate(exc))
        raise ErroDados() from None


@st.cache_data(show_spinner=False)
def _metadados_exportacao() -> dict[str, Any]:
    try:
        return ler_metadados()
    except ErroFonteParquet as exc:
        logger.warning("Falha ao ler os metadados da exportação (%s).", exc)
        raise ErroDados(MENSAGEM_ERRO_PARQUET) from None


def nota_exportacao(detalhada: bool = False) -> str:
    """"Dados exportados em <data>" no modo Parquet; texto vazio no modo PostgreSQL."""
    if fonte_configurada() != PARQUET:
        return ""
    return textos.nota_exportacao(_metadados_exportacao(), detalhada)


@st.cache_data(show_spinner="Lendo a camada GOLD…")
def municipios() -> pd.DataFrame:
    """Cadastro dos 295 municípios com as regiões (filtros e rótulos)."""
    return ler(consultas.municipios)


@st.cache_data(show_spinner="Lendo a camada GOLD…")
def agregado(nivel: str, indicador: str) -> pd.DataFrame:
    """Totais prontos de estado ou região (agregado_regiao_ano; regra C1)."""
    return ler(consultas.agregado, nivel, indicador)


@st.cache_data(show_spinner="Lendo a camada GOLD…")
def participacao(indicador: str, ano: int) -> pd.DataFrame:
    """Participação de cada município no total do estado, num ano."""
    return ler(consultas.participacao, indicador, ano)


@st.cache_data(show_spinner="Lendo a camada GOLD…")
def participacao_serie(indicador: str) -> pd.DataFrame:
    """Participação de cada município em todos os anos."""
    return ler(consultas.participacao_serie, indicador)


@st.cache_data(show_spinner="Lendo a camada GOLD…")
def variacao_censo() -> pd.DataFrame:
    """Variação entre os Censos 2010 e 2022 por município."""
    return ler(consultas.variacao_censo)


@st.cache_data(show_spinner="Lendo a camada GOLD…")
def painel(ano: int) -> pd.DataFrame:
    """Painel município × indicadores de um ano."""
    return ler(consultas.painel, ano)


@st.cache_data(show_spinner="Lendo a camada GOLD…")
def painel_serie() -> pd.DataFrame:
    """Painel município × indicadores de todos os anos."""
    return ler(consultas.painel_serie)


@st.cache_data(show_spinner="Lendo a camada GOLD…")
def variacao_anual(indicador: str) -> pd.DataFrame:
    """Variação anual por município, com comparável e motivo (regra 12)."""
    return ler(consultas.variacao_anual, indicador)


@st.cache_data(show_spinner="Lendo a camada GOLD…")
def fontes_series() -> pd.DataFrame:
    """Uma linha por série de origem: fonte, unidade, anos e última coleta."""
    return ler(consultas.fontes_series)


@st.cache_data(show_spinner="Lendo a camada GOLD…")
def cobertura() -> pd.DataFrame:
    """Linhas da grade por indicador e status."""
    return ler(consultas.cobertura)
