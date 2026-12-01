# CLAUDE.md — Brasil em Dados SC

Contexto, regras e comandos para o Claude Code neste repositório. Leia também `docs/escopo_mvp.md`, `docs/decisoes.md` e `docs/cronograma.md` antes de propor mudanças de escopo ou de modelagem.

## O projeto

Pipeline de dados públicos do IBGE sobre os 295 municípios de Santa Catarina (UF 42), de 2010 a 2023: população (censo e estimativa), PIB nominal e PIB per capita oficial. Arquitetura RAW → SILVER → GOLD em Python + PostgreSQL local, com EDA em Jupyter e dashboards em Power BI e Streamlit.

É um projeto de portfólio e de aprendizado. A autora trabalha 3 horas por dia, seguindo cartões D01–D42 (Trello). Ao começar uma tarefa, pergunte qual é o cartão do dia se não estiver claro.

O cronograma dos cartões está em `docs/cronograma.md`. Ao concluir um cartão, no mesmo commit:

- troque ⬜ por ✅ e preencha a "Data realizada" (DD/MM/AA, a data do commit);
- acrescente em "Detalhes do realizado › Entregas e commits por cartão" a linha do cartão com as principais entregas.

Os hashes entram no commit seguinte, e as datas previstas não mudam. Um cartão absorvido aparece como "Absorvido pelo Dxx".

## Estrutura

- `src/brasil_em_dados/` — pacote Python:
  - `extract/` (coleta das APIs), `transform/` (normalização, sem I/O), `load/` (carga no PostgreSQL);
  - `db/` (conexões, `aplicar_ddl`, `aplicar_gold`, `sqlstate` e erros de conexão);
  - `analise/` (consultas, cálculos e gráficos da EDA), `dashboard/` (dados, cálculos, textos e gráficos do app Streamlit);
  - `verificacao/` (agente de verificação e `referencias.py`, a checagem R01–R15 SQL × Streamlit)
- `sql/ddl/` (banco, usuários, schemas e tabelas da SILVER), `sql/gold/` (views da GOLD)
- `sql/analise/` (consultas da EDA e do app), `sql/verificacao/` (catálogo fechado do agente), `sql/referencias/` (R01–R15, cópia da seção 6 de `docs/dashboards.md`); todas só leem
- `sql/internas/` — SQL fixo que o próprio código usa (carga, aplicadores, exportador e ferramentas do agente), lido por `sql_interno.ler`; as exceções, que ficam no Python, estão em `docs/decisoes.md` (D41/D42)
- `scripts/` — estudos fora do pipeline e `scripts/powerbi/` (gerador e verificador do PBIR)
- `.mcp.json` — Power BI Modeling MCP (versão fixada, D35)
- `data/raw/`, `data/processed/` — gerados pelo pipeline, não versionados
- `data/controle/` — controle de execução das coletas (`execucoes.jsonl`), não versionado
- `logs/` — logs do pipeline, não versionados
- Padrão de coleta e rastreabilidade: `docs/padrao_coleta.md`
- `tests/` — pytest
- `notebooks/` — EDA
- `dashboards/powerbi/` (PBIP: modelo em TMDL e relatório em PBIR), `dashboards/streamlit/` (app e páginas; `requirements.txt` do Streamlit Community Cloud; `dados/`, a GOLD exportada em Parquet por `python -m brasil_em_dados.exportar_gold`, versionada como exceção à D02, decisão D40)
- `docs/` — escopo, decisões, dicionário de dados, metodologia
- `.claude/agents/` — subagents do projeto (versionados)
- `reports/` — relatórios do agente de verificação, não versionados

## Ambiente e comandos (Windows, PowerShell)

```powershell
.venv\Scripts\Activate.ps1        # ativar o ambiente
pip install -r requirements.txt    # dependências
pip install -e .                   # pacote local em modo editável
pytest                             # todos os testes
pytest tests/test_x.py -v          # um arquivo de teste
```

- Python 3.11+. Use sempre o `.venv` da raiz.
- Credenciais ficam em `.env` (modelo em `.env.example`), lidas com `python-dotenv`.
- O agente de verificação (Claude Agent SDK, D28/D29) autentica pelo login do plano Claude Pro, sem chave de API. `ANTHROPIC_API_KEY` não deve ser definida: se estiver no ambiente, tem prioridade sobre a assinatura e a cobrança passa a ser por API (decisão de 2026-11-20).

## Fontes de dados

- API de Localidades: `https://servicodados.ibge.gov.br/api/v1/localidades/estados/42/municipios`
- API SIDRA: `https://apisidra.ibge.gov.br/`. Tabelas candidatas: 6579 (estimativas, var. 9324), 1378 (Censo 2010), 4709 (Censo 2022, var. 93), 5938 (PIB, var. 37). Setores (extensão): tabela 5938, variáveis 498, 513, 517, 6575, 525 e 543; sem abertura em 2022–2023.
- API de Pesquisas: `https://servicodados.ibge.gov.br/api/v1/pesquisas/38/indicadores/47001/resultados/N6[N3[42]]` (PIB per capita oficial, em reais). Devolve o código do município com 6 dígitos; converter para 7 pelo cadastro da API de Localidades, com teste de correspondência 1:1.
- PIB vem em mil reais na fonte e é convertido para reais na SILVER (fator 1000); per capita vem em reais. Todo valor monetário a partir da SILVER está em reais, como `numeric(18,2)`.
- Antes de escrever um extrator, valide metadados, filtros, unidades e anos disponíveis. Tabelas e variáveis só são consideradas confirmadas quando registradas em `docs/`.

## Regras de dados (não negociáveis)

1. Código IBGE do município é texto de 7 dígitos e é a chave em todas as camadas. Nome de município nunca é chave.
2. Censo e estimativa nunca se misturam sem rótulo: o `tipo_medida` (`estimativa`, `censo` ou `nominal`; nunca `NULL`) é atributo da `dim_indicador`, e cada linha da fato o herda pelo indicador. A chave única da fato é (`cod_municipio`, `codigo_indicador`, `ano`).
3. PIB é nominal. Nunca descreva variação de PIB como crescimento econômico real.
4. PIB per capita é o valor publicado pelo IBGE, sem recálculo. Nunca o trate como renda.
5. Ausência é `NULL`, nunca zero. Não interpole nem projete valores.
6. Municípios instalados depois de 2010 têm ausência esperada nos anos anteriores; isso não é erro.
7. RAW é imutável: cada coleta grava arquivo novo com timestamp, URL e parâmetros. Nunca sobrescreva nem apague RAW.
8. Toda linha da tabela fato guarda `cod_serie` (FK para a `dim_serie`, que identifica fonte, tabela/variável SIDRA ou pesquisa/indicador da API de Pesquisas e unidade de origem) e data de coleta.
9. Sinais especiais do SIDRA: `-` e `0` carregam como 0; `...`, `..`, `X` e letras de faixa carregam como `NULL`. O sinal original fica na coluna `sinal_origem` (texto, `NULL` quando o valor veio numérico). Legenda em `docs/fontes/sidra_convencoes.md`. Na API de Pesquisas, `-` indica ausência e carrega como `NULL`, com `sinal_origem` = `-`.
10. Cobertura: ausência de valor só é aceita para Pescaria Brava (4212650) e Balneário Rincão (4220000) antes de 2013, ano de instalação. Qualquer outra ausência faz o teste falhar.
11. A conversão de unidade acontece só na carga para a SILVER, usando o `fator_conversao` da `dim_serie`; nunca converta valores na GOLD, nos dashboards ou em notebooks.
12. `pop_estimada` tem três bases (fonte em `docs/fontes/alertas_qualidade_2026-11.md`):
    - `ate_2012`;
    - `2013_2017`: nova projeção por UF; o IBGE declara comparáveis só 2013–2017;
    - `desde_2018`: revisão da projeção.

    A GOLD marca a base de cada valor e nunca exibe variação entre bases diferentes sem aviso explícito. Na variação de 2012 para 2013, o valor é `NULL` e `comparavel = false`, porque há salto de nível. Na de 2017 para 2018, o valor é calculado, porque não há salto visível em SC, mas fica com `comparavel = false` e motivo próprio.
13. Em 2012, a soma municipal de `pop_estimada` (6579) excede o total de SC exatamente pela população de 4212650 + 4220000 (causa NÃO CONFIRMADA). As agregações e a participação de `pop_estimada` 2012 (estado, região) excluem esses dois municípios, com aviso (D30).

## Como trabalhar comigo

- Mudanças pequenas e incrementais. Explique o que vai fazer antes de editar vários arquivos.
- Eu estou aprendendo: ao introduzir um conceito ou biblioteca nova, explique em poucas linhas o porquê.
- Rode `pytest` depois de qualquer mudança em `src/` ou `tests/` e mostre o resultado.
- Código novo em `src/` vem com teste em `tests/`.
- Não faça `git commit` nem `git push` sem eu pedir. Sugira mensagens de commit em inglês no padrão Conventional Commits (`feat:`, `fix:`, `docs:`, `test:`, `refactor:`, `chore:`), no imperativo e em minúsculas. Não cite o cartão do dia na mensagem.
- Nunca leia, imprima ou versione o conteúdo de `.env`. Nunca coloque credenciais em código, notebook ou log.
- Não adicione dependências sem perguntar; quando aprovadas, atualize `requirements.txt`.
- Não introduza Docker, Airflow, Spark ou serviços de nuvem: estão fora do escopo do MVP.
- Agentes têm acesso somente leitura ao banco; nenhuma alteração de dados sem eu pedir.
- Decisões de modelagem ou de escopo vão para `docs/decisoes.md` (data, decisão, motivo).

## Estilo de código

- Python com type hints e docstrings curtas em português.
- Funções pequenas e testáveis; I/O (HTTP, arquivos, banco) separado da lógica de transformação.
- Logs com `logging`, não `print`, no código do pipeline.
- SQL em arquivos `.sql` em `sql/`, nomes de tabelas e colunas em `snake_case` sem acentos.
