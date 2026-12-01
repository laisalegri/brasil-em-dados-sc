# Brasil em Dados — Santa Catarina

**App publicado:** [brasil-em-dados-sc.streamlit.app](https://brasil-em-dados-sc.streamlit.app/). A versão na nuvem lê uma exportação da camada GOLD em Parquet, feita em 30/11/2026 com os dados coletados do IBGE em 14/11/2026; a data aparece no rodapé do app (decisão D40).

## Sobre o projeto

Criei este projeto para colocar em prática, de ponta a ponta, o que estou estudando nos cursos: **IA para Quem Programa de Verdade** do Curso.dev (Filipe Deschamps) e **Carreira Tech - Trilha Análise de Dados** do Programa SCTEC (programa do Governo de Santa Catarina, realizado por meio da SCTI, em parceria com o SENAI/SC). 

Os dados vêm das APIs públicas do IBGE (API de Localidades, API SIDRA e API de Pesquisas), coletados por um pipeline ETL próprio e organizados numa arquitetura medalhão (RAW → SILVER → GOLD) em Python e PostgreSQL. Os resultados aparecem em notebooks de análise exploratória e em dois dashboards, um em Streamlit e outro em Power BI, que mostram os mesmos números.

O projeto foi um teste de desenvolvimento com IA. O plano previa 39 dias de trabalho de 3 horas para o MVP, de 11/11 a 26/12/2026; o MVP foi concluído em 30/11/2026, em 10 dias de trabalho: 74% menos dias de trabalho e 57% menos tempo de calendário. A duração de cada dia variou e as horas não foram medidas, por isso a comparação é em dias. No caminho, quatro cartões foram absorvidos por outros e o escopo foi ajustado (decisões em docs/decisoes.md). O resultado tem mais de 1.000 testes automatizados e todas as decisões documentadas.

**Pergunta central** ([docs/escopo_mvp.md](docs/escopo_mvp.md)): como os municípios de Santa Catarina se diferenciam em população e dimensão econômica, e como esses indicadores evoluíram entre 2010 e 2023?

**Principais achados**, todos lidos da camada GOLD ([R01–R15](docs/dashboards.md#6-números-de-referência-para-o-d37) e [narrativa da EDA](docs/dashboards.md#1-narrativa)):

- **População (Censo):** SC passou de 6.248.436 habitantes no Censo 2010 para 7.610.361 no Censo 2022 (+21,8%). Dos 293 municípios comparáveis entre os dois Censos, 70 perderam população.
- **Concentração:** no Censo 2022 e no PIB de 2023, nenhum município passa de 10% do total estadual. Joinville é o maior nos dois (8,1% da população e 9,7% do PIB nominal; em 2010, tinha 11,9% do PIB). Os dez maiores somam 40,6% da população e 46,1% do PIB.
- **PIB nominal:** o PIB de SC foi de R$ 153,7 bilhões em 2010 para R$ 513,4 bilhões em 2023, em valores correntes. A variação inclui inflação e não é crescimento econômico real. No mesmo período, a participação de Itajaí no PIB do estado foi de 6,5% para 9,4%.
- **PIB per capita (valor publicado pelo IBGE, não é renda):** em 2023, a mediana entre os municípios foi de R$ 52.591. O maior valor é o de Araquari (R$ 218.626), e o menor, o de Pescaria Brava (R$ 16.142): o maior é 13,5 vezes o menor.
- **Saltos de PIB:** entre 2010 e 2023 houve 61 variações anuais de PIB nominal acima de 50%, em 51 municípios. Em municípios pequenos, um único estabelecimento pode explicar o salto, mas a causa de cada caso não foi confirmada (alerta A1, [docs/limitacoes.md](docs/limitacoes.md#6-pib-municipal-é-uma-distribuição-do-pib-estadual)).

![Visão geral no app Streamlit: cartões com a população do Censo 2022, o PIB nominal de 2023 e o número de municípios, e gráfico de colunas do PIB nominal de SC de 2010 a 2023](docs/img/streamlit_visao_geral.png)

## Situação

O pipeline roda num comando, de ponta a ponta, e os dois dashboards mostram os mesmos números de referência. Os critérios de sucesso do MVP estão em [docs/escopo_mvp.md](docs/escopo_mvp.md#critérios-de-sucesso-checklist-do-d39). O histórico por cartão, com datas previstas e realizadas, está em [docs/cronograma.md](docs/cronograma.md).

| Entrega | Situação |
|---|---|
| Coleta das APIs do IBGE para a RAW, com validação e controle de execução | Pronto |
| Banco PostgreSQL com schemas `silver` e `gold` e usuários de escrita (`bed_app`) e de leitura (`bed_readonly`) | Pronto |
| Carga da SILVER: 295 municípios, 4 indicadores, 5 séries, 12.093 linhas na fato | Pronto |
| Camada GOLD: 7 views | Pronto |
| Testes automatizados (pytest), incluindo testes de qualidade sobre o banco | Pronto |
| Notebooks de EDA (população, PIB e conclusões), lendo só a GOLD | Pronto |
| App Streamlit (7 páginas) e relatório Power BI (6 páginas, sem a Comparação), lendo só a GOLD | Pronto |
| Validação R01–R15 entre SQL, Streamlit e Power BI | Pronto |
| Agente de verificação com o Claude Agent SDK | Pronto |
| Pipeline completo num comando (`python -m brasil_em_dados.pipeline`) | Pronto |
| Streamlit publicado no Community Cloud, lendo a GOLD exportada em Parquet | Pronto ([app](https://brasil-em-dados-sc.streamlit.app/), extensão D40) |
| Composição setorial do PIB, deflação do PIB, outros estados e temas | Fora do MVP ([docs/escopo_mvp.md](docs/escopo_mvp.md#fora-de-escopo)) |

## Arquitetura

```mermaid
flowchart TD
    subgraph IBGE["APIs públicas do IBGE"]
        LOC["API de Localidades"]
        SIDRA["API SIDRA"]
        PESQ["API de Pesquisas"]
    end

    EXT["extract<br/>python -m brasil_em_dados.extract todas"]
    RAW[("RAW: data/raw/<br/>JSON original + .meta.json, imutável<br/>controle: data/controle/execucoes.jsonl")]
    TL["transform + load<br/>python -m brasil_em_dados.load tudo"]
    SILVER[("SILVER: PostgreSQL, schema silver<br/>dim_municipio, dim_indicador, dim_serie,<br/>fato_indicador_municipio, controle_execucao")]
    GOLD[("GOLD: PostgreSQL, schema gold<br/>7 views de sql/gold/")]
    EDA["EDA<br/>notebooks/"]
    ST["App Streamlit<br/>dashboards/streamlit/"]
    PBI["Power BI<br/>dashboards/powerbi/"]
    AG["Agente de verificação<br/>Claude Agent SDK"]

    LOC --> EXT
    SIDRA --> EXT
    PESQ --> EXT
    EXT --> RAW
    RAW --> TL
    TL --> SILVER
    SILVER -->|"python -m brasil_em_dados.db.aplicar_gold"| GOLD
    GOLD -->|bed_readonly| EDA
    GOLD -->|bed_readonly| ST
    GOLD -->|bed_readonly| PBI
    SILVER -.->|"bed_readonly, só leitura"| AG
    GOLD -.->|"bed_readonly, só leitura"| AG
```

Detalhes de cada etapa em [docs/metodologia.md](docs/metodologia.md).

## Análise exploratória

Três notebooks em [notebooks/](notebooks/) leem só a GOLD, como `bed_readonly`, e estão versionados com as saídas: [01_populacao](notebooks/01_populacao.ipynb), [02_pib](notebooks/02_pib.ipynb) e [03_conclusoes](notebooks/03_conclusoes.ipynb). Os gráficos seguem um padrão único (título com a conclusão, unidade no eixo e fonte no rodapé), que o app Streamlit reaproveita.

![Gráfico de barras do notebook 01_populacao: participação dos dez maiores municípios na população de SC no Censo 2022, de Joinville (8,1%) a Lages (2,2%), somando 40,6%](docs/img/notebook_da_eda_grafico.png)

*Notebook 01_populacao: os dez maiores municípios reúnem 40,6% da população de SC no Censo 2022.*

## Dashboards

Os dois dashboards seguem a mesma especificação ([docs/dashboards.md](docs/dashboards.md)) e leem só as views da GOLD, como `bed_readonly`. As diferenças aprovadas no Power BI estão na decisão D35 ([docs/decisoes.md](docs/decisoes.md)).

**Streamlit**

![Página População do Streamlit: linhas da estimativa de população de SC de 2011 a 2021, uma por base, com marcações da quebra de série em 2013 e da revisão em 2018](docs/img/streamlit_populacao.png)

*POP4: estimativa anual de população de SC em três bases, sem ligar pontos de bases diferentes.*

![Página Perfil do Streamlit para Florianópolis: cartões com Censo 2010 e 2022, variação, PIB nominal e PIB per capita de 2023, e colunas do PIB nominal do município de 2010 a 2023](docs/img/streamlit_perfil.png)

*PER1 e PER2: perfil de Florianópolis, com Censos, PIB nominal, PIB per capita e posições no ranking.*

![Página Economia do Streamlit: barras dos 10 maiores e 10 menores PIB per capita de 2023, com linha da mediana entre os municípios](docs/img/streamlit_economia.png)

*ECO3: os 10 maiores e os 10 menores PIB per capita de 2023, com a mediana entre os municípios.*

**Power BI**

![Página Visão geral do Power BI: cartões de população do Censo 2022, PIB nominal de 2023 e municípios, colunas do PIB nominal de 2010 a 2023 e tabela com a variação nominal anual](docs/img/power_bi_visao_geral.png)

*Visão geral no Power BI: VG1 e VG2, com os mesmos números do Streamlit.*

![Página Economia do Power BI: barras dos 10 maiores e 10 menores PIB per capita de 2023, com a mediana entre os municípios](docs/img/power_bi_economia.png)

*ECO3 no Power BI: o mesmo ranking de PIB per capita de 2023.*

## Destaques técnicos

| Tema | O que o projeto faz | Documento |
|---|---|---|
| RAW imutável | Cada coleta grava um arquivo novo com timestamp, a resposta original e um `.meta.json` com URL, parâmetros, status HTTP e `sha256`. A gravação usa `os.link`, que falha se o destino existir: nada é sobrescrito nem apagado. Se a validação da resposta falha, nada é gravado. | [docs/padrao_coleta.md](docs/padrao_coleta.md) |
| Regras no banco | Código IBGE do município como texto de 7 dígitos (`CHECK '^42[0-9]{5}$'`), chave em todas as camadas. `tipo_medida` (`censo`, `estimativa`, `nominal`) obrigatório na `dim_indicador`. Ausência é `NULL`, nunca zero, e o sinal original do SIDRA fica em `sinal_origem`. Conversão de unidade só na carga da SILVER (PIB de mil reais para reais, com `Decimal`). As três bases da estimativa de população ficam marcadas na GOLD. | [docs/dicionario_dados.md](docs/dicionario_dados.md), [docs/metodologia.md](docs/metodologia.md#4-banco-e-ddl) |
| PIB / população ≈ PIB per capita | O PIB em reais dividido pela população reproduz o PIB per capita publicado nos 3.534 pares comparados, com tolerância de `500 / população + R$ 0,01` (o SIDRA arredonda o PIB para mil reais). O projeto não recalcula o per capita: só confere a coerência entre as fontes. Teste T11. | [docs/metodologia.md](docs/metodologia.md#62-validação-pib--população--per-capita) |
| Mesmos números em três ferramentas | Os 15 números de referência (R01–R15) são iguais na consulta SQL, no Streamlit e no Power BI: 44 componentes, comparados pelo valor e não pelo texto formatado. SQL × Streamlit é automático; o Power BI é conferido à parte, com o Desktop aberto. | [docs/validacao_dashboards.md](docs/validacao_dashboards.md) |
| Agentes de IA no desenvolvimento | Seis subagents do Claude Code em `.claude/agents/`: pesquisador de fontes, revisor de código, escritor de testes, revisor de qualidade de dados, documentador e especialista em Power BI. O revisor de qualidade de dados audita o banco como `bed_readonly`, numa transação somente leitura. O agente de verificação, feito com o Claude Agent SDK, só tem ferramentas próprias de leitura e lê o banco como `bed_readonly`, com `SET TRANSACTION READ ONLY`. | [Agente de verificação](#agente-de-verificação), [docs/estudo_agent_sdk.md](docs/estudo_agent_sdk.md) |

## Estrutura do repositório

| Pasta | Conteúdo |
| --- | --- |
| `src/brasil_em_dados/` | Pacote Python: `extract` (coleta), `transform` (interpretação e conversão, sem I/O), `load` (carga), `db` (conexões e aplicadores de DDL e da GOLD), `pipeline.py` (comando único), `exportar_gold.py` e `fonte_parquet.py` (GOLD em Parquet para o app publicado), `analise` (EDA), `dashboard` (app Streamlit), `verificacao` (agente de verificação e checagem R01–R15) |
| `sql/ddl/`, `sql/gold/` | Banco, usuários, schemas e tabelas da SILVER; views da GOLD |
| `sql/analise/`, `sql/referencias/`, `sql/verificacao/` | Consultas da EDA e do app, R01–R15 e catálogo fechado do agente; todas só leem |
| `sql/internas/` | SQL fixo usado pelo próprio código: carga, aplicadores, exportador e ferramentas do agente |
| `tests/` | Testes automatizados (pytest) |
| `notebooks/` | EDA: população, PIB e conclusões, versionados com as saídas |
| `dashboards/` | `streamlit/` (app, páginas, `requirements.txt` da nuvem e `dados/`, a GOLD exportada em Parquet) e `powerbi/` (PBIP, com modelo em TMDL e relatório em PBIR) |
| `scripts/` | Estudos fora do pipeline e `powerbi/` (gerador e verificador do PBIR) |
| `.claude/agents/`, `.mcp.json` | Subagents do Claude Code e configuração do Power BI Modeling MCP (versão `1.0.1`, D35) |
| `docs/` | Escopo, decisões, dicionário de dados, padrão de coleta, metodologia, limitações, dashboards e fontes |
| `data/`, `logs/`, `reports/` | Gerados localmente, não versionados |

## Como rodar

Pré-requisitos: Windows com PowerShell, Python 3.11+ e PostgreSQL local. Os comandos rodam na raiz do repositório.

**1. Ambiente Python**

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pip install -e .
```

**2. Banco e usuários** (uma vez, como superusuário do PostgreSQL)

```powershell
psql -U postgres -f sql/ddl/00_banco_e_usuarios.sql
psql -U postgres
```

O banco se chama `brasil_em_dados`. Para criar um banco com outro nome, passe `-v banco=<nome>` no primeiro comando e use o mesmo nome em `PG_DATABASE` no passo 3.

No psql, defina as senhas dos dois usuários:

```
\password bed_app
\password bed_readonly
```

**3. Credenciais**

```powershell
Copy-Item .env.example .env
```

Preencha `PG_PASSWORD` (`bed_app`) e `PG_READONLY_PASSWORD` (`bed_readonly`) no `.env`. O `.env` nunca é versionado.

**4. Pipeline completo**

```powershell
python -m brasil_em_dados.pipeline
```

Roda, em ordem, as quatro etapas abaixo: schemas e tabelas (`aplicar_ddl`), coleta de todas as fontes (`extract todas`), carga de tudo na SILVER (`load tudo`) e GOLD (`aplicar_gold`). Para na primeira etapa que falhar e termina com um resumo da situação e do tempo de cada etapa. Sai com código 0 se todas deram certo e 1 se alguma falhou. Exige os passos 2 e 3 feitos antes. O pipeline foi executado do zero num clone limpo: ver [docs/pipeline_do_zero.md](docs/pipeline_do_zero.md).

**5. Etapas separadas** (alternativa ao passo 4)

```powershell
python -m brasil_em_dados.db.aplicar_ddl    # schemas e tabelas (sql/ddl/01_* em diante)
python -m brasil_em_dados.extract todas     # coleta todas as fontes para data/raw/
python -m brasil_em_dados.load tudo         # carrega dimensões, fato e controle na SILVER
python -m brasil_em_dados.db.aplicar_gold   # recria as views de sql/gold/ numa transação
```

O `aplicar_ddl` aplica cada arquivo uma vez, numa transação só; rodar de novo não reaplica nada. Também é possível coletar uma série (`python -m brasil_em_dados.extract sidra_5938_v37`) ou carregar só uma parte (`python -m brasil_em_dados.load dimensoes` ou `fato`).

**6. Testes**

```powershell
pytest                          # todos os testes
pytest -m "not integracao"      # só os testes que não precisam do banco
```

Os testes marcados `integracao` são pulados quando o banco não aceita conexão. Os testes de qualidade também são pulados se a fato estiver vazia.

Rode o pytest com o banco livre: os testes de integração recriam as views da GOLD; uma sessão lendo a GOLD ao mesmo tempo (Streamlit, refresh do Power BI, notebooks, auditoria) pode causar deadlock. O teste da GOLD tem `lock_timeout` de 10 s e falha com mensagem clara em vez de travar.

**7. Notebooks de EDA**

Os três notebooks de `notebooks/` leem só a GOLD, como `bed_readonly`, e estão versionados com as saídas.

**8. App Streamlit**

```powershell
streamlit run dashboards/streamlit/app.py
```

Abre o app no navegador (por padrão, em http://localhost:8501). O app lê só as views da GOLD, como `bed_readonly`; para lê-las da exportação em Parquet, sem banco, veja o passo 10. Os filtros de região, município e ano ficam na barra lateral. Os dados ficam em cache: depois de uma nova carga, use "Clear cache" no menu do app ou reinicie o comando. Se o banco não estiver no ar, o app mostra uma mensagem de erro, sem detalhes da conexão. O `.streamlit/config.toml` fixa o tema claro, para os gráficos continuarem legíveis com o sistema em modo escuro, e desliga o envio de estatísticas de uso ao Streamlit (`gatherUsageStats = false`); ele só vale com o comando rodado da raiz do repositório.

**9. Power BI**

Abra `dashboards/powerbi/BrasilEmDadosSC.pbip` no Power BI Desktop, com a conexão ao PostgreSQL como `bed_readonly` (as credenciais ficam no Desktop, não no projeto). O PBIP salvo no Desktop é a versão de referência; no uso normal, basta abri-lo.

Regenerar as páginas apaga os ajustes manuais. Só faça isso depois de passá-los para o gerador (decisão D35). Nesse caso, com o Desktop fechado, rode, nesta ordem, `ajustar_medidas_tmdl.py`, `gerar_pbir.py` (exige `--sobrescrever` e recusa se a pasta do Report tiver mudanças não commitadas), `baixar_schemas.py` (uma vez) e `verificar_pbir.py`, todos em `scripts/powerbi/`. O uso de cada um está no início do arquivo. O `verificar_pbir.py` também serve sozinho, depois de salvar no Desktop: diz "OK com avisos" quando alguma versão de schema ainda não foi publicada pela Microsoft.

**10. App publicado (Streamlit Community Cloud)**

O app publicado não tem banco: lê a GOLD exportada em Parquet em `dashboards/streamlit/dados/`, que é versionada (decisão D40). Para atualizar os dados do app depois de uma nova carga, faça o commit do código, rode o exportador com a árvore limpa e faça o commit só da pasta de dados:

```powershell
python -m brasil_em_dados.exportar_gold
```

Para rodar o app localmente no modo Parquet, sem o PostgreSQL:

```powershell
$env:BED_FONTE = "parquet"; streamlit run dashboards/streamlit/app.py
```

No modo Parquet, se os arquivos não puderem ser lidos, o app mostra só "Não foi possível carregar os dados do app. Tente novamente mais tarde.", porque quem vê o app publicado é visitante. O motivo da falha fica no log.

Para publicar uma cópia do app em [share.streamlit.io](https://share.streamlit.io/):

1. Entre com a conta do GitHub e escolha **Create app** e depois **Deploy a public app from GitHub**.
2. Informe o repositório, a branch `main` e o arquivo principal `dashboards/streamlit/app.py`.
3. Em **Advanced settings**, escolha Python 3.12.
4. **Não esqueça este passo:** em **Advanced settings › Secrets**, cole a linha abaixo. Sem ela, o app sobe no modo PostgreSQL e mostra a mensagem de erro do uso local, como aconteceu no primeiro deploy. Não é credencial, e nada mais entra nos secrets.

   ```toml
   BED_FONTE = "parquet"
   ```

5. Clique em **Deploy**. O Community Cloud usa o `dashboards/streamlit/requirements.txt` e o `.streamlit/config.toml` da raiz. Cada push na `main` atualiza o app.

## Agente de verificação

Um executor determinístico roda os passos e guarda as saídas; depois, um agente feito com o [Claude Agent SDK](https://code.claude.com/docs/en/agent-sdk/overview) lê os resultados e escreve a análise.

```powershell
python -m brasil_em_dados.verificacao                          # só o pytest
python -m brasil_em_dados.verificacao --coleta --carga --gold  # roda também coleta, carga e GOLD
```

- **Executor:** roda sempre o pytest. Coleta, carga e GOLD só rodam com a flag correspondente, e o agente nunca dispara um passo. Se um passo do pipeline falhar, os seguintes não rodam, mas o pytest roda.
- **Agente:** usa o modelo Sonnet, com limite de turnos. Só tem ferramentas próprias de leitura: resultado dos testes, saída dos passos, controle de execução, consultas do catálogo fechado em `sql/verificacao/`, números de referência R01–R15 (SQL × Streamlit, também disponíveis por `python -m brasil_em_dados.verificacao.referencias`) e relatório anterior. O banco é lido como `bed_readonly`, com `SET TRANSACTION READ ONLY`. O agente não tem Bash nem edição de arquivos, e os conectores da conta do claude.ai são negados. Se a sessão não usar o login do plano, usar outro modelo ou receber qualquer ferramenta além das próprias, o agente é interrompido.
- **Relatório:** `reports/verificacao_AAAAMMDDTHHMMSS.md` (UTC), que nunca é sobrescrito. A parte de execução é escrita pelo código (flags, usuário do banco de cada passo, consumo do agente e origem da chave da sessão); só a análise vem do modelo. Nenhuma URL de conexão ou senha entra no texto nem nos logs.
- **Autenticação:** pelo login do plano Claude Pro, sem chave de API. Se `ANTHROPIC_API_KEY`, `ANTHROPIC_AUTH_TOKEN` ou uma variável de provedor de nuvem estiver definida, o agente para antes de rodar qualquer passo.
- **Códigos de saída:** 0, tudo certo; 1, um passo falhou, não houve análise, o relatório já existia ou o catálogo de consultas é inválido; 2, a trava de credenciais parou a execução ou a sessão não usou o login do plano; 3, o agente recebeu ferramentas inesperadas ou outro modelo.

Desenho e motivos: decisão D29 em [docs/decisoes.md](docs/decisoes.md) e estudo em [docs/estudo_agent_sdk.md](docs/estudo_agent_sdk.md).

## Limitações e decisões

Regras de leitura que valem para todo o projeto:

- **PIB é nominal.** Variação de PIB entre anos não é crescimento econômico real.
- **PIB per capita não é renda.** É o valor publicado pelo IBGE, sem recálculo, e o denominador muda conforme o ano.
- **Censo e estimativa não são uma série única.** Cada valor é rotulado pelo tipo de medida.
- **A estimativa tem três bases** (até 2012, 2013–2017 e desde 2018). A variação de 2012 para 2013 não é calculada, e a de 2017 para 2018 aparece marcada como não comparável.
- **Ausência não é zero.** Pescaria Brava (4212650) e Balneário Rincão (4220000) não têm dados antes de 2013, ano de instalação. Em 2012, a soma municipal da estimativa excede o total de SC exatamente pela população dos dois (causa não confirmada); os totais desse ano os excluem, com aviso ([docs/limitacoes.md](docs/limitacoes.md#2-dupla-contagem-na-soma-de-2012)).

As 11 limitações, com evidência e tratamento, estão em [docs/limitacoes.md](docs/limitacoes.md). As decisões de modelagem e de escopo, com data e motivo, estão em [docs/decisoes.md](docs/decisoes.md).

## Como a IA foi usada no desenvolvimento

Usei o Claude Code como assistente principal e criei agentes especializados para cada fase. Os agentes propõem e verificam; as decisões e as aprovações foram minhas, registradas em [docs/decisoes.md](docs/decisoes.md).

| Agente | Função |
| --- | --- |
| `pesquisador-de-fontes` | Investiga as tabelas e as APIs do IBGE e documenta variáveis, unidades, anos e sinais antes de qualquer extrator |
| `revisor-de-codigo` | Revisa cada mudança contra as regras do projeto antes do commit, sem editar arquivos |
| `escritor-de-testes` | Escreve testes de falha e de regras de dados, só na pasta de testes |
| `revisor-de-qualidade-de-dados` | Audita o banco com um usuário somente leitura e propõe testes de qualidade |
| `documentador` | Mantém README, metodologia, limitações e dicionário coerentes com o código |
| `especialista-power-bi` | Constrói o relatório Power BI a partir da especificação e do app Streamlit |
| Agente de verificação (Claude Agent SDK) | O executor roda o pipeline e os testes; o agente lê os resultados, consulta o banco só para leitura e escreve um relatório |

Integrações via MCP (Model Context Protocol):

- **Power BI Modeling MCP (Microsoft):** o agente criou o modelo semântico e as medidas DAX no Power BI Desktop; as páginas foram geradas nos arquivos PBIR, um formato de texto que permite versionar o relatório no Git.
- **Chrome DevTools MCP (Google):** deu "olhos" aos agentes. Eles abriram o app no navegador, tiraram os prints do app Streamlit deste README e encontraram um defeito que nenhum teste pegava: os gráficos ficavam ilegíveis com o sistema em modo escuro.

## O que aprendi

- **Conhecer a fonte antes de codificar:** investigar as APIs revelou uma quebra de série nas estimativas de população em 2013, uma soma municipal de 2012 que excede o total do estado (causa não confirmada) e a falta de dados setoriais em 2022–2023. Tudo isso virou regra e está documentado nas limitações.
- **Arquitetura medalhão com responsabilidades claras:** RAW imutável e rastreável (bytes originais, hash e metadados de cada coleta), SILVER com as regras de dados e GOLD com as visões para consumo.
- **Deixar o banco garantir as regras:** restrições e chaves no PostgreSQL recusam dados inválidos na carga, e o esquema é versionado por scripts aplicados uma única vez.
- **Censo e estimativa são medidas diferentes**, e ausência não é zero: os sinais especiais do SIDRA são tratados por fonte, guardando o sinal original.
- **Valores monetários com `Decimal`, nunca `float`**, e PIB sempre tratado como nominal.
- **Validar de ponta a ponta:** o PIB dividido pela população reproduz o PIB per capita publicado em 3.534 pares; os 15 números de referência são iguais em SQL, Streamlit e Power BI; e o pipeline reconstrói o banco do zero em cerca de 17 segundos, com a tabela fato idêntica.
- **Segurança desde o início:** credenciais fora do Git e dos logs, usuários do banco com privilégio mínimo, e agentes que só leem dados.
- **IA acelera, mas não decide sozinha:** os agentes encontraram problemas que eu não teria visto, mas cada mudança passou por revisão e aprovação. Registrar cada decisão com data e motivo foi o que manteve o projeto coerente.
- **Histórico que conta a história:** commits no padrão Conventional Commits deixam claro o que mudou e por quê.

## Fonte dos dados e licença

Os dados são do IBGE, obtidos pelas APIs públicas:

| Fonte | Uso |
|---|---|
| [API de Localidades](https://servicodados.ibge.gov.br/api/docs/localidades) | Cadastro dos 295 municípios e divisões regionais |
| [API SIDRA](https://apisidra.ibge.gov.br/) | População estimada (tabela 6579), Censo 2010 (1378), Censo 2022 (4709) e PIB (5938) |
| [API de Pesquisas](https://servicodados.ibge.gov.br/api/v1/pesquisas/38/indicadores/47001) | PIB per capita oficial (pesquisa 38, indicador 47001) |

URLs completas, unidades e cobertura: [docs/dicionario_dados.md](docs/dicionario_dados.md) e [docs/fontes/](docs/fontes/).

O repositório não redistribui os dados brutos: a pasta `data/` não é versionada (decisão D02), e o pipeline coleta os dados direto das APIs. A exceção é a GOLD exportada em Parquet para o app publicado, em `dashboards/streamlit/dados/` (decisão D40).

O código está sob a licença MIT ([LICENSE](LICENSE)), © 2026 Laís Alegri.

## Documentação

- [Escopo do MVP](docs/escopo_mvp.md)
- [Metodologia](docs/metodologia.md)
- [Limitações](docs/limitacoes.md)
- [Dicionário de dados](docs/dicionario_dados.md)
- [Padrão de coleta](docs/padrao_coleta.md)
- [Dashboards: narrativa e KPIs](docs/dashboards.md)
- [Validação entre dashboards](docs/validacao_dashboards.md)
- [Registro de decisões](docs/decisoes.md)
- [Cronograma](docs/cronograma.md)
