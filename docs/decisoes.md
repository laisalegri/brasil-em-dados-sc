# Registro de decisões

Decisões de projeto, da mais recente para a mais antiga. Cada entrada registra o que foi decidido, por quê e o que fica de fora.

## 2026-12-01 — Revisão dos textos e do formato dos dashboards

- **Decisão:** depois da revisão das seis páginas do Power BI publicado e do app, os textos para o visitante e o formato dos rótulos foram ajustados, sem mudar dados, regras nem R01–R15.
  - **Textos (Power BI e Streamlit, de `dashboard/textos.py`):** o aviso dos municípios instalados em 2013 deixa de dizer "sem dado antes disso", que contradizia a estimativa de 2012; os avisos da GOLD de 2012 e da quebra 2012→2013 aparecem reescritos para o visitante (o texto das views não muda); os dois gráficos do POP2 têm títulos próprios; o título do VG4 diz os dois anos (o PIB é o do mesmo ano do Censo, como na especificação); as regras de leitura ficam com uma frase por item e o link do repositório; as tabelas mostram as bases, o aviso de 2012, os motivos e os nomes das séries em texto legível.
  - **Formato (Power BI):** os rótulos dos gráficos usam "mil", "mi" e "bi" em minúsculas por format string dinâmica (nível de compatibilidade 1606), com as unidades de exibição em "Nenhum". Onde o gráfico e a tabela usavam a mesma medida, o gráfico ganhou uma cópia "(gráfico)", e a tabela continua com o valor exato.
  - **Cor do município escolhido:** laranja em todo o relatório; no POP2, onde o laranja é perda, o município escolhido fica verde. Cada visual tem a nota das cores (`docs/dashboards.md`, C11).
  - **Jargão interno:** "(C8)" e "(decisão D35)" saem das páginas.
- **Por quê:** textos com código interno, avisos que se contradiziam e unidades com maiúscula ("Mi", "Bi") atrapalhavam a leitura de quem não conhece o projeto.
- **Consequência:** as edições do PBIR seguiram a D35 (Desktop fechado, só os visuais envolvidos, sem rodar o `gerar_pbir.py`). As medidas de texto e os formatos são escritos pelo `ajustar_medidas_tmdl.py` a partir de `textos.py`, e os testes conferem que os dois dashboards dizem o mesmo. O verificador do PBIR passou a tratar `formatStringDefinition` como medida numérica.
  - **TMDL:** `formatStringDefinition` é objeto filho da medida e vem depois de todas as propriedades, separado por uma linha em branco. A primeira versão o gravava antes de `displayFolder`, e o Desktop recusou o PBIP ("Invalid indentation"). A forma corrigida é idêntica à que o serializador da Microsoft grava (conferido pelo Power BI Modeling MCP, que carrega a pasta TMDL sem o Desktop), e o verificador do PBIR passou a acusar propriedade depois de objeto filho.

## 2026-12-01 — D41/D42: tabela de anos esperados por série

- **Decisão:** a tabela `silver.ano_esperado_serie` (`cod_serie`, `ano`) guarda os anos que cada série deve ter. Ela é criada por `sql/ddl/05_ano_esperado_serie.sql` e preenchida pelo `python -m brasil_em_dados.load dimensoes`.
  - **Origem dos anos:** `extract/conteudo.py` (`ANOS_ESPERADOS`), a partir das mesmas regras que a coleta usa para validar a fonte (`REGRAS_SIDRA` e `ANOS_PESQUISAS`). São 41 pares: estimativa 2011–2021, Censos 2010 e 2022, PIB e per capita 2010–2023.
  - **Grade da GOLD:** a CTE `anos` de `gold.grade_indicador_municipio_ano` passa a ler essa tabela, juntada à `dim_serie` para obter o indicador, e não mais a fato.
  - **Carga:** a tabela só tem chave, então o upsert genérico usa `ON CONFLICT DO NOTHING`. Como nas outras tabelas, nada é apagado: um ano retirado de `conteudo.py` continua no banco, com aviso no log, e segue na grade (como `sem_dado`, se a fato não o tiver). Para tirá-lo, é preciso um `DELETE` manual, feito a pedido da autora.
  - **Ordem dos comandos:** `aplicar_ddl`, depois `load dimensoes` (ou `tudo`), depois `aplicar_gold`. Com a tabela vazia, a grade e as views que dependem dela ficam vazias; os testes pegam esse caso.
- **Por quê:** antes, um ano que sumisse inteiro da fato sumia também da grade, sem status `sem_dado`, e só o teste de tamanho percebia (pendência do D30). Agora esse ano aparece como `sem_dado` nos 295 municípios. Com isso, o teste de cobertura falha (regra 10), as variações ficam `NULL` e os agregados ficam `NULL`, com `municipios_sem_valor` = 295.
- **Consequência:**
  - Com os dados atuais, nada mudou: as 7 views da GOLD têm as mesmas linhas e o mesmo conteúdo (md5 conferido antes e depois), a grade continua com 12.095 linhas, os Parquet reexportados saíram idênticos, R01–R15 seguem iguais e o Power BI não precisou de mudança.
  - Uma linha da fato fora dos anos esperados não entra na grade; o teste T19 (grade igual à fato) pega esse caso.
  - Os testes simulam um ano esperado sem linha na fato, numa transação desfeita.

## 2026-11-30 — D41/D42: SQL fixo em arquivos e exceções

- **Decisão:** o SQL fixo que o próprio código usa sai do Python para `sql/internas/`, um arquivo por consulta, com a descrição na primeira linha, lido por `brasil_em_dados.sql_interno.ler`. Os arquivos são:
  - séries e cadastro da carga da fato;
  - controle de execução das ferramentas do agente;
  - views existentes na GOLD;
  - colunas e última coleta do exportador;
  - criação, trava, leitura e inserção do registro do `aplicar_ddl`.
- **Exceções, que ficam no Python:**
  - **SQL montado com nome de tabela ou de view:** os nomes vêm de constantes do código (`EspecTabela`, `VIEWS_GOLD`, a lista de `sql/gold/`), nunca da entrada do usuário.
    - `SELECT`, `LOCK` e `INSERT ... ON CONFLICT` do upsert genérico (`load/upsert.py`);
    - `DROP VIEW` de cada view (`aplicar_gold`);
    - `SELECT *` de cada view no exportador.
  - **Comando de sessão:** `SET TRANSACTION READ ONLY` em `db.transacao_somente_leitura`. É uma linha, que faz parte da proteção de leitura e não é consulta.
  - **SQL do DuckDB** (`exportar_gold` e `fonte_parquet`): `COPY ... TO`, `count(*)` de conferência, `SET default_collation`, `CREATE SCHEMA gold` e `CREATE VIEW` sobre os Parquet. Rodam num banco em memória, sem dados do PostgreSQL, e levam o caminho dos arquivos (com a aspa escapada) ou uma collation de uma lista fixa (`COLLATIONS`).
- **Por quê:** a regra do projeto é SQL em arquivos `.sql`. As exceções são modelos, um por tabela ou view, comandos de sessão ou de arquivo; um `.sql` por nome repetiria o mesmo texto.
- **Consequência:** um teste confere que cada `sql_interno.ler("...")` do código tem o seu arquivo e que todo arquivo é usado. A tabela `public.ddl_aplicado` não mudou. Na mesma revisão, o `sql/ddl/00_banco_e_usuarios.sql` passou a aceitar o nome do banco pela variável `banco` do psql (`-v banco=...`), com `brasil_em_dados` como padrão.

## 2026-11-30 — D40: app Streamlit publicado no Community Cloud

- **Decisão:**
  - **Publicação:** o app Streamlit está publicado em https://brasil-em-dados-sc.streamlit.app/, no Streamlit Community Cloud, a partir da branch `main`, com o arquivo `dashboards/streamlit/app.py` e Python 3.12. O agente de verificação não é publicado.
  - **Exportação da GOLD:** a nuvem não tem PostgreSQL. `python -m brasil_em_dados.exportar_gold` lê as 7 views da GOLD que o app usa, como `bed_readonly` e numa transação READ ONLY, e grava um Parquet por view e um `metadados.json` em `dashboards/streamlit/dados/`. O `metadados.json` registra a data da exportação, o commit do código, se havia mudanças locais e a data da última coleta. Os tipos vêm do `information_schema`: `numeric(18,2)` continua `DECIMAL(18,2)`, sem passar por float, e um valor que não caiba no tipo do Parquet interrompe a exportação. A mesma GOLD gera os mesmos bytes, então o Git só registra mudança quando os dados mudam.
  - **DuckDB:** no modo Parquet, um DuckDB em memória cria o schema `gold` com uma view sobre cada arquivo e roda os mesmos arquivos de `sql/analise/`. Só a marcação dos parâmetros muda (`:nome` vira `$nome`). Os resultados são alinhados aos do PostgreSQL: tipos como o pandas os lê e ordem de texto pela collation `pt`, com `nocase.noaccent` como alternativa sem o ICU. `duckdb==2.0.1` é a única dependência nova.
  - **`BED_FONTE`:** o app escolhe a fonte pela variável de ambiente ou pelo secret `BED_FONTE`, com `postgres` (padrão, uso local) ou `parquet` (app publicado). No modo Parquet, o app não cria engine, não lê o `.env` e não tenta conectar ao banco. A nuvem não tem nenhuma credencial, e `BED_FONTE` não é credencial.
  - **Exceção à D02:** os Parquet e o `metadados.json` de `dashboards/streamlit/dados/` são versionados, cerca de 364 KiB. A D02 continua valendo para `data/raw/` e `data/processed/`. A exceção cobre só a GOLD derivada, que o Community Cloud precisa ler do repositório.
  - **Mensagens de erro por modo:** no modo Parquet, quem vê o app é visitante; a falha de leitura mostra "Não foi possível carregar os dados do app. Tente novamente mais tarde." As instruções técnicas (PostgreSQL, `.env`, README) ficam só no modo PostgreSQL. Nos dois modos, o log registra o motivo sem detalhes de conexão.
  - **Rastro dos dados publicados:** o app mostra "Dados exportados em <data>" no rodapé e, na página Sobre os dados, o commit e a data da última coleta. A exportação publicada é feita com a árvore limpa, depois do commit do código, e vai num commit próprio. A primeira exportação veio do commit `488eda1`, sem mudanças locais, e foi commitada em `55bf7f3`.
- **Por quê:** publicar o app sem expor o banco nem credenciais, com os mesmos números do uso local. Ler os mesmos SQL nas duas fontes evita uma segunda implementação das consultas.
- **Consequência:**
  - **Testes nas duas fontes:** cada consulta do app devolve o mesmo DataFrame no PostgreSQL e no Parquet. R01–R15 (44 componentes) dos Parquet publicados batem com o SQL, e um Parquet desatualizado faz esse teste falhar. Os testes de tela rodam nos dois modos, e no modo Parquet o uso do banco ou do `.env` faz o teste falhar. O app foi testado num `.venv` novo, só com `dashboards/streamlit/requirements.txt` e sem o `.env`, e o app publicado foi conferido no navegador (R01, R03, R08, R12 e o rodapé).
  - **Dependências da nuvem:** o Community Cloud usa o `requirements.txt` da pasta do app, que tem as mesmas versões fixadas do requirements da raiz. O matplotlib entra porque as páginas usam a paleta de `analise.graficos`. Lá o pacote não é instalado, e o `app.py` põe `src/` no `sys.path`.
  - **Dados novos:** o app publicado só muda com uma nova exportação commitada. Depois de uma carga, rode o exportador e faça o commit da pasta de dados; o push atualiza o app.
- **Secret no primeiro deploy:** no primeiro deploy, o secret `BED_FONTE = "parquet"` não foi configurado. O app subiu no modo PostgreSQL e mostrou a mensagem de erro do uso local. Depois de configurar o secret, o app funcionou. Esse passo aparece destacado nas instruções de deploy do README.

## 2026-11-30 — D39: pipeline do zero e fechamento do MVP

- **Decisão:**
  - **Comando único:** o pipeline completo roda com `python -m brasil_em_dados.pipeline` (DDL, coleta, carga na SILVER e GOLD). Ele reaproveita a linha de comando de cada etapa, para na primeira falha e termina com o tempo de cada etapa. A criação do banco e dos usuários continua fora dele, como postgres (`sql/ddl/00_banco_e_usuarios.sql`), porque o pipeline roda como `bed_app`.
  - **Pipeline do zero:** a execução num clone limpo do GitHub, com `.venv` novo e banco vazio, fecha os critérios 5 e 11 do escopo. Resultado em `docs/pipeline_do_zero.md`.
  - **Repositório público:** o repositório no GitHub foi público durante todo o desenvolvimento, não só a partir do fechamento do MVP. As varreduras do D38 (histórico inteiro até `edf6d2c`) e do D39 (commits seguintes e mudanças do commit de fechamento) confirmaram que nenhuma credencial foi versionada: o `.env` nunca entrou no histórico, o `.env.example` não tem senhas e o PBIP não guarda usuário nem senha (D35). Isso fecha o critério 13.
- **Por quê:** o escopo pedia um comando documentado para rodar do zero, e as etapas separadas exigiam quatro comandos na ordem certa. Ter sido público desde o início torna a ausência de credenciais no histórico uma exigência de todo o projeto, não só do fechamento.
- **Consequência:**
  - O teste de conexão deixou de exigir o nome `brasil_em_dados`: confere o `PG_DATABASE` configurado e que o dono do banco é `bed_app`.
  - A partir do D39, os commits deste repositório usam o e-mail `noreply` do GitHub (`git config` local). Os commits anteriores continuam com o e-mail usado até então, sem reescrever o histórico.
  - O nome fixo do banco no `00` fica como pendência para o D41/D42 (`docs/cronograma.md`).

## 2026-11-30 — Tema claro fixo no Streamlit

- **Decisão:** o app usa sempre o tema claro (`.streamlit/config.toml`, `[theme] base = "light"`), mesmo com o sistema em modo escuro.
- **Por quê:** as cores dos gráficos plotly (fundo, texto e paleta de `dashboard/figuras.py`, as mesmas dos notebooks) foram escolhidas para fundo claro. No modo escuro, o Streamlit trocava o texto para claro e título, eixos e anos quase sumiam. Conferido com o Chrome DevTools MCP emulando o modo escuro: o app fica claro e os gráficos legíveis.
- **Consequência:** a configuração vale quando o app é iniciado da raiz do repositório (`streamlit run dashboards/streamlit/app.py`), que é o comando documentado. Na mesma revisão, a nota de fonte dos gráficos desceu (`RECUO_RODAPE`), porque colava no título do eixo X (ECO3).
- **Console do navegador:** cada página, exceto a inicial, registra dois 404, em `/<página>/_stcore/health` e `/<página>/_stcore/host-config`. O frontend do Streamlit testa primeiro esses endereços relativos à página e, em seguida, os da raiz (`/_stcore/health` e `/_stcore/host-config`), que respondem 200. É comportamento do próprio Streamlit, sem efeito no app; não exige correção.
- **Estatísticas de uso:** a mesma conferência mostrou a página do app enviando estatísticas de uso a `data.streamlit.io` e `webhooks.fivetran.com`, a coleta padrão do Streamlit. O `config.toml` passou a ter `[browser] gatherUsageStats = false`, porque o app roda local e não deve chamar serviços externos.

## 2026-11-26 — D38: revisão final

- **Decisão:**
  - **Dependências:** as dependências diretas (importadas pelo projeto ou usadas por comando) ficam com a versão fixada no `requirements.txt`, igual à instalada em 26/11/2026; o pip resolve as dependências delas. Entraram `nbclient` e `nbformat`, que os testes dos notebooks importam diretamente. O D39 testa exatamente essas versões.
  - **Teste da GOLD:** a recriação das views usa `lock_timeout` de 10 s; se outra sessão estiver lendo a GOLD, o teste falha com mensagem clara (SQLSTATE 55P03 ou 40P01) em vez de travar. O pytest deve rodar com o banco livre (README).
  - **Avisos iguais nos dois dashboards:** `tests/test_powerbi.py` confere que as medidas de aviso do Power BI e os textos da página Sobre os dados no PBIR são idênticos aos de `dashboard/textos.py`. A centralização fica para o D41/D42.
  - **Scripts do Power BI:** `gerar_pbir.py` exige `--sobrescrever` e recusa se a pasta do Report tiver mudanças não commitadas; `verificar_pbir.py` falha com a pasta de schemas vazia e diz "OK com avisos" quando falta alguma versão de schema.
  - **Para depois:** a lista de pendências não bloqueantes está em `docs/cronograma.md`, seção "Pendências para o D41/D42".
- **Motivo:** fechar o MVP com o código e a documentação coerentes, sem mudar dados nem números de referência.

## 2026-11-26 — D37: validação entre dashboards

- **Decisão:**
  - os 15 números de referência (R01–R15) são comparados pelo valor, não pelo texto formatado: inteiros exatos, reais em centavos, participações com 4 casas e a variação entre os Censos com 2 casas; ausência nunca confere, nem com outra ausência, porque nenhuma referência admite falta de dado;
  - as consultas da seção 6 de `docs/dashboards.md` ficam também em `sql/referencias/`, e um teste garante que são iguais às do documento; R06, R07 e R11 passaram a ordenar com `NULLS LAST, cod_municipio`, para o resultado não depender de nulos nem de empates (os valores não mudaram);
  - o lado Streamlit é lido pelo mesmo caminho de dados das páginas (consultas, tipos e cálculos do app, sem o cache), com o filtro padrão;
  - o agente de verificação ganha a ferramenta de leitura `referencias_dashboards` (SQL × Streamlit), e uma divergência é ERRO no relatório.
- **Motivo:** a mesma checagem roda no pytest, no agente e na linha de comando, sem depender de interface.
- **Fora:** o Power BI fica fora da checagem automática, porque ler as medidas exige o Power BI Desktop aberto com o MCP conectado. A conferência dele é manual, descrita em `docs/validacao_dashboards.md`.

## 2026-11-26 — D35: relatório Power BI com escopo reduzido

- **Decisão:**
  - **Páginas no Power BI:** Início, Visão geral, População, Economia, Perfil do município e Sobre os dados (seções 4.1 a 4.4 e 4.6 de `docs/dashboards.md`, mais a página inicial do Streamlit). Comparação (4.5) fica só no Streamlit.
    - Versão inicial (26/11): só as quatro páginas de análise. Na revisão da autora, entraram Início e Sobre os dados.
    - Sobre os dados usa só a `gold.grade_indicador_municipio_ano`, que já está no modelo (fonte, série, unidade, anos, status e última coleta), como as consultas `fontes_series` e `cobertura` do Streamlit. O Power BI não se conecta à SILVER.
  - **Formato:** projeto PBIP em `dashboards/powerbi/`, com o relatório em PBIR e o modelo em TMDL, importando as views do schema `gold` como `bed_readonly`.
  - **Ferramentas:**
    - o modelo (relacionamentos e medidas DAX) é feito pelo Power BI Modeling MCP, configurado no `.mcp.json` da raiz, com a versão fixada em `1.0.1` (a que funcionou; o EULA foi aceito pela autora em 26/11);
    - as páginas são geradas nos arquivos JSON do PBIR por `scripts/powerbi/` (gerador e verificador de JSON, schema oficial e referências ao modelo);
    - o trabalho é feito pelo subagent `especialista-power-bi`.
  - **Cartões:** usam medidas de texto "… (exibição)", com o valor exato e "sem dado" na ausência (C4, regra 5). As medidas numéricas não mudam, e o verificador falha se um cartão usar medida numérica (o Power BI mostraria "(Em branco)").
  - **Diferenças em relação ao Streamlit,** por falta de visual nativo:
    - ECO2 em barras agrupadas, em vez de halteres;
    - POP2 com os gráficos percentual e absoluto lado a lado, em vez de seletor;
    - as marcações de 2013 e 2018 (C8) em texto ao lado do gráfico;
    - sem destaque do ano nos gráficos de linha;
    - "Santa Catarina" é a segmentação de região sem seleção;
    - ECO4 ordenado pela variação, não pelo módulo, porque o Power BI só ordena por campo exibido.
  - **Versão de referência:** depois da geração inicial, o PBIP salvo no Power BI Desktop é a versão de referência. Os ajustes visuais da autora e as correções pontuais nos `visual.json` (ECO4, POP2 e o preenchimento dos cartões de texto) não estão no `gerar_pbir.py`. Ele não roda sobre o PBIP sem antes passar esses ajustes para o código; o aviso está no início do script. Edições nos arquivos só com o Desktop fechado, e depois `verificar_pbir.py`.
  - **Power BI Service:** a publicação num workspace pessoal, sem "Publicar na Web", serviu só para a revisão por prints. Ela não faz parte do MVP, que continua local (CLAUDE.md: serviços de nuvem fora do escopo).
  - **Dependências do verificador:** `jsonschema==4.26.0` e `referencing==0.37.0`, fixadas no `requirements.txt` com o OK da autora. Já vinham instaladas por outros pacotes, mas o verificador importa as duas diretamente.
  - **Arquivos locais fora do Git:** `.pbi/localSettings.json` (assinatura das credenciais desta máquina) e `.pbi/cache.abf` (dados importados). O PBIP versionado tem só servidor e banco (`localhost:5432`, `brasil_em_dados`), sem usuário nem senha.
- **Motivo:**
  - terminar o D35 mais rápido, com o Streamlit já completo como referência;
  - as páginas mantidas cobrem os 15 números de referência R01–R15: só R08 e R09 também aparecem na Comparação, e ambos têm visual no Perfil (PER1 e PER5) e na Economia (ECO2);
  - Sobre os dados voltou porque um relatório publicado precisa mostrar as fontes e a cobertura sem depender do Streamlit, e os dados dela já estão no modelo.
- **Fora:** página CMP no Power BI. Se voltar, segue a mesma especificação de `docs/dashboards.md`.

## 2026-11-24 — D36: app Streamlit

- **Decisão:**
  - **Dependências:** `streamlit==1.67.0` e `plotly==7.1.0`, fixadas no `requirements.txt` com o OK da autora.
  - **Estrutura:** `dashboards/streamlit/app.py` é o ponto de entrada e a página inicial. Ele monta os três filtros globais na barra lateral e a navegação com `st.navigation`. Cada seção de `docs/dashboards.md` tem uma página em `dashboards/streamlit/paginas/`.
  - **Filtros no ponto de entrada:** widgets montados no ponto de entrada do `st.navigation` mantêm o valor ao trocar de página. Montados em cada página, o Streamlit poderia descartar o estado na troca.
  - **Pacote `brasil_em_dados.dashboard`:**
    - `textos`, `calculos` e `figuras` não importam o Streamlit e são testados sem banco;
    - `dados` lê só pelas funções de `brasil_em_dados.analise.consultas` (views gold, `bed_readonly`, transação `READ ONLY`), com `st.cache_data`;
    - as páginas não têm SQL nem conexão própria (testado).
  - **Consultas novas em `sql/analise/`:** cadastro de municípios, painel de todos os anos, participação de todos os anos, fontes e cobertura.
  - **Gráficos em plotly,** com a paleta, as fontes e os formatadores do `analise.graficos` dos notebooks.
  - **Tabela de dados por visual:** cada visual tem um expansor "Dados — ID" com os números formatados. Os testes leem essas tabelas para conferir R01–R15, e o D37 pode compará-las com o Power BI.
  - **Erro de conexão:** vira `ErroDados`, sem a mensagem original. A tela mostra uma mensagem fixa. O log guarda só o tipo do erro e o código SQLSTATE: por exemplo, `28P01` (senha recusada), `3D000` (banco inexistente) ou "sem código" (falha de rede, como servidor fora do ar). O código tem 5 caracteres e não traz host, usuário nem banco; um valor fora desse formato nunca vai para o log.
  - **Log do engine:** `db._criar_engine` passou a registrar só o nome do perfil, sem usuário, host ou banco (achado M1 da revisão).
- **Por quê:**
  - o plotly dá interação (dica de ferramenta, zoom) sem perder o padrão dos notebooks;
  - o AppTest (`streamlit.testing`) roda o app em processo, sem navegador, e permite testar páginas, filtros e números no pytest.
- **Nota de diagnóstico (24/11/2026): o app falhava ao conectar só quando rodado no terminal do VS Code.**
  - **Sintoma:** a tela mostrava a mensagem de erro, e o log, `Falha ao ler a GOLD (OperationalError, SQLSTATE sem código)`. "Sem código" quer dizer que o PostgreSQL nem chegou a responder: o processo não alcançou o host e a porta que recebeu. Fora do VS Code, a mesma conexão funcionava, e os testes com AppTest passavam.
  - **Causa:** o `.vscode/settings.json` local tinha `"python.terminal.useEnvFile": true`. Com isso, a extensão Python do VS Code lê o `.env` com o parser dela e injeta as variáveis `PG_*` no terminal. Esse parser não lê o arquivo do mesmo jeito que o `python-dotenv`. Como `db.ler_ambiente` dá prioridade às variáveis do processo, os valores injetados venciam os do `.env`, e a conexão apontava para um endereço errado. A causa foi confirmada assim: com as variáveis `PG_*` removidas da janela (`Get-ChildItem env:PG_* | Remove-Item`), o app abriu. A linha exata do `.env` que o VS Code interpretou diferente não foi identificada, porque o arquivo não é lido por agentes.
  - **Solução:** `"python.terminal.useEnvFile": false` no `.vscode/settings.json`. O projeto lê o `.env` só pelo `python-dotenv` (`db.ler_ambiente`), então a injeção do VS Code era desnecessária. Esse arquivo está no `.gitignore`, portanto a mudança é local e precisa ser repetida em outra máquina. Terminais abertos antes da mudança continuam com as variáveis: é preciso abrir um terminal novo ou rodar o mesmo `Remove-Item`.
  - **Diagnóstico daqui em diante:** o log do app traz o SQLSTATE. "Sem código" aponta para servidor fora do ar, host ou porta errados ou variáveis do processo que sobrepõem o `.env`; `28P01` indica senha recusada e `3D000`, banco inexistente.
- **Revisão:** o revisor-de-codigo não achou bloqueantes. Os achados I1–I5 e M1–M9 foram corrigidos antes do commit:
  - "de a região" nos títulos com região;
  - maiores e menores no ECO3 em regiões com até 20 municípios;
  - "sem dado" nas barras ausentes;
  - testes com região, anos-limite, municípios de 2013 e persistência dos filtros.

## 2026-11-24 — D34: especificação única dos dashboards e Streamlit antes do Power BI

- **Decisão:**
  - **Ordem:** o app Streamlit (D36) é construído antes do dashboard Power BI (D35). As datas previstas dos dois cartões não mudam; só a ordem de execução.
  - **Especificação única:** `docs/dashboards.md` vale para os dois dashboards (narrativa, páginas, visuais, filtros, proibições e números de referência). Uma diferença entre eles é defeito.
  - **Totais só da GOLD:** totais de estado e de região vêm de `gold.agregado_regiao_ano`, e participação no estado de `gold.participacao_estadual`. Os dashboards não somam municípios.
  - **Filtro de ano:** age sobre PIB, PIB per capita e `pop_estimada`. Os visuais de Censo têm anos fixos (2010 e 2022). Num ano sem estimativa, o visual diz "sem estimativa publicada", sem usar o Censo no lugar.
  - **Mediana do per capita:** a mediana dos valores publicados de um mesmo ano é a única estatística permitida sobre o per capita. Ela aparece sempre com o rótulo "mediana entre os municípios", em todo lugar onde for exibida, e nunca como per capita do estado ou da região. Soma, média e per capita regional continuam proibidos (regra 4).
- **Por quê:**
  - **Streamlit primeiro:** no Streamlit, as consultas e os cálculos ficam em código Python e SQL versionado e testável, como na EDA (D31). O app vira a referência de layout, textos e números para o Power BI, cujo arquivo `.pbix` é binário e mais difícil de revisar. Assim, no D37, a comparação parte de uma implementação já conferida. *(Nota do D35: o formato adotado foi PBIP, com modelo em TMDL e relatório em PBIR, em texto.)*
  - **Totais da GOLD:** a soma de `pop_estimada` 2012 por município teria a dupla contagem da regra 13. Ler o total pronto também garante o mesmo número nos dois dashboards.
  - **Censo com anos fixos:** um filtro de ano que mostrasse Censo em 2010 e 2022 e estimativa nos outros anos montaria, na prática, uma série mista (regra 2).
  - **Mediana:** descreve a distribuição dos valores publicados sem criar um per capita novo; o notebook `02_pib` já a usa.
- **Fica de fora:** mapa municipal, que exige a malha do IBGE como fonte nova (extensão).

## 2026-11-23 — D31: análise exploratória em notebooks finos (D31–D33)

- **Decisão:** a EDA fica em três notebooks (`notebooks/01_populacao.ipynb`, `02_pib.ipynb`, `03_conclusoes.ipynb`) que só chamam funções do pacote `brasil_em_dados.analise` e comentam os resultados.
  - **`consultas`:** cada função lê um arquivo de `sql/analise/` e devolve um DataFrame. O carregador recusa SQL que leia fora do schema `gold`. A conexão é `bed_readonly`, em transação `READ ONLY`. A função `transacao_somente_leitura` foi para `brasil_em_dados.db` e é usada também pelo agente de verificação.
  - **`calculos`:** funções puras sobre DataFrames (rankings, variações, resumos, participação, segmentos por base).
  - **`graficos`:** funções que devolvem `matplotlib.figure.Figure`, sem `pyplot`, para cada gráfico aparecer uma vez no notebook.
- **Padrão dos gráficos:**
  - título que afirma o achado, montado a partir dos dados;
  - unidade no rótulo do eixo;
  - rodapé "Fonte: IBGE (...), elaboração própria.";
  - paleta fixa: os três primeiros tons da paleta categórica de referência, validados para daltonismo, mais um cinza neutro;
  - o `$` é escapado em todo texto, porque no matplotlib dois `$` viram fórmula.
- **Regra 11:** os valores são desenhados como vêm da GOLD (R$, habitantes, %). Os formatadores só abreviam o texto dos rótulos, por exemplo "R$ 513,4 bi". Um teste recusa multiplicação ou divisão por potências de 10 no código dos notebooks.
- **Regras de leitura aplicadas:**
  - **Estimativa:** a série estadual tem uma linha por base, sem ligar pontos de bases diferentes, e quebras marcadas em 2013 e 2018 (regra 12). O Censo nunca entra na mesma linha (regra 2). A soma de 2012 exclui os dois municípios novos (regra 13).
  - **PIB:** sempre rotulado como nominal (regra 3). A mudança relativa é lida pela participação no total do estado, que é uma razão no mesmo ano e por isso não depende da inflação. O notebook explica que ela ainda reflete diferenças de preços entre atividades.
  - **PIB per capita:** o publicado, com o aviso de que não é renda (regra 4). Por região intermediária, só somas e participações de PIB e de população, nunca per capita agregado.
- **Correção na GOLD:** a view `gold.variacao_anual` deixava `NULL` a variação de todo o `pib_corrente` e marcava 3.829 pares como comparáveis.
  - **Causa:** para o PIB, a `base_estimativa` é `NULL`, então a comparação que define a quebra dava `NULL`, e o `CASE WHEN NOT quebra_nivel` nunca calculava.
  - **Correção:** `COALESCE(..., false)` só nos marcadores booleanos de quebra. A conta `valor - valor_anterior` continua propagando `NULL` (regra 5).
  - **Aplicação:** reaplicada com `aplicar_gold` em 23/11/2026, com o OK da autora.
  - **Testes de regressão:**
    - variação do PIB calculada em todo par com valores;
    - os 293 municípios antigos com os 13 pares preenchidos;
    - 4212650 e 4220000 com variação `NULL` até 2012→2013.
- **Reprodutibilidade:** os notebooks são versionados já executados, com as saídas. O `tests/test_notebooks.py` executa cópias dos três com `nbclient` (marcador `integracao`) e confere:
  - que não há erro;
  - que nenhuma saída tem URL de conexão nem as senhas do banco;
  - que o código das células não converte unidade nem acessa o banco por conta própria.

  O `nbclient` e o `nbconvert` vêm com o pacote `jupyter`, que já está no `requirements.txt`, então não há dependência nova.
- **Critério de texto (revisão de 23/11):** toda afirmação dos notebooks vem de uma saída da própria célula ou de `docs/`.
  - Não há comparação com outros estados nem com o Brasil, porque o projeto não tem esses dados (D01).
  - Não há rótulos geográficos que o banco não tem, como "litoral", "Oeste" ou "balneários". Os textos usam as regiões intermediárias, ou critério explícito, como "com 'Balneário' no nome".
  - Não há adjetivos sem número.
  - O que `docs/limitacoes.md` marca como **NÃO CONFIRMADO** aparece como hipótese: a origem de Pescaria Brava e Balneário Rincão, e a causa dos saltos do PIB em municípios pequenos.
- **Proteções no código:**
  - as somas da análise usam `min_count=1`, e a participação no total recusa valor ausente, para que ausência nunca vire zero (regra 5);
  - o carregador de `sql/analise/` recusa tabela sem schema, que seria resolvida pelo `search_path`;
  - o teste dos notebooks confere que o kernel usa o Python do `.venv`.
- **Fica de fora:**
  - composição setorial, que segue como extensão (D10);
  - recálculo de per capita;
  - qualquer série que ligue estimativa e Censo.

## 2026-11-20 — D29: agente de verificação do pipeline

- **Decisão:** a verificação tem duas partes, executadas com `python -m brasil_em_dados.verificacao [--coleta] [--carga] [--gold]`:
  - um executor determinístico roda os passos e guarda as saídas;
  - um agente do Claude Agent SDK lê os resultados com ferramentas próprias de leitura e escreve a análise.
- **Executor (`verificacao/executor.py`):**
  - roda sempre o pytest;
  - coleta, carga e `aplicar_gold` só rodam com a flag correspondente, que só a autora passa (regra "nenhuma alteração de dados sem eu pedir");
  - se um passo do pipeline falha, os seguintes não rodam, mas o pytest roda;
  - quem decide se cada passo passou é o executor, pelo código de retorno; o agente só explica.
- **Modelo:** `claude-sonnet-5-5` fixo, o Sonnet mais recente disponível no SDK, com `max_turns = 20`. Motivos:
  - o relatório parte de números prontos (código de retorno, consultas fixas), sem decisão difícil para o modelo;
  - economiza o limite do plano Pro, já que um modelo menor consome menos por execução.

  Na execução real, foram 11 turnos e uma estimativa de US$ 0,06–0,08 a preço de API. O limite começou em 15 e subiu para 20 na revisão, para deixar margem: sem análise, a saída é 1.
- **Ferramentas (`verificacao/ferramentas.py`):**
  - `resultado_testes`, `saida_passo`, `controle_execucao`, `consulta_qualidade` e `relatorio_anterior`, todas de leitura;
  - `entregar_relatorio`, que só guarda a análise na memória. O arquivo é gravado pelo código depois que o agente termina.
- **Banco:** `controle_execucao` e `consulta_qualidade` usam `bed_readonly`, com `SET TRANSACTION READ ONLY` e a transação sempre desfeita, como o revisor-de-qualidade-de-dados. As consultas vêm de um catálogo fechado em `sql/verificacao/`, cujas regras são verificadas ao carregar:
  - um `SELECT` ou `WITH` por arquivo;
  - descrição na primeira linha;
  - nome em `snake_case`.

  O modelo só escolhe o nome da consulta, e o esquema da ferramenta lista os nomes válidos.
- **Isolamento do agente:**
  - `tools=[]`, `disallowed_tools=["mcp__claude_ai_*"]` (os conectores da conta, achado do D28), `allowed_tools` com a lista explícita das seis ferramentas, `permission_mode="dontAsk"` e `setting_sources=[]`;
  - a mensagem `init` da sessão é conferida em três pontos. Se algum não conferir, o agente é interrompido com `interrupt()` e as ferramentas passam a recusar chamadas:
    - `apiKeySource` tem de ser `none`, que é o login do plano. É a única prova, vinda da própria sessão, de que não houve chave de API (por exemplo, um `apiKeyHelper`). Se não for, a saída é 2;
    - o modelo tem de ser `claude-sonnet-5-5`. Se não for, a saída é 3;
    - a lista de ferramentas tem de ser exatamente a das seis próprias. Se não for, a saída é 3 e o relatório lista os nomes.

    A origem da chave aparece no relatório.

    *(Nota do D37: entrou `referencias_dashboards`; a lista conferida no `init` passou a ter sete ferramentas.)*
- **Credenciais:** a trava do D28 roda antes de qualquer passo. Se `ANTHROPIC_API_KEY`, `ANTHROPIC_AUTH_TOKEN` ou uma variável `CLAUDE_CODE_USE_*` estiver definida, a execução para com código 2, mostrando só o nome, e nada roda.
- **Segredos:** saídas dos passos, respostas das ferramentas, erros e relatório passam por `limpar_texto`, que troca URLs `postgres…://` e as senhas dos dois perfis por marcadores. Os logs (console e `logs/`) passam pelo mesmo filtro, aplicado nos handlers do logger do projeto, inclusive nos tracebacks.
- **Relatório:** `reports/verificacao_AAAAMMDDTHHMMSS.md` (UTC), gravado com o modo `x`, então nunca sobrescreve; o caminho é montado a partir do carimbo validado. Se o relatório ou a pasta `execucao_<carimbo>/` já existirem, nada roda. A parte de execução é escrita pelo código:
  - flags recebidas;
  - comando e usuário do banco de cada passo (`bed_app` na carga e na GOLD, `bed_app` e `bed_readonly` no pytest, nenhum na coleta);
  - usuário das ferramentas;
  - consumo (turnos, tokens, uso por modelo e estimativa de custo rotulada como estimativa).

  Só a seção de análise vem do modelo. As saídas completas ficam em `reports/execucao_<carimbo>/`.
- **Diferenças em relação ao plano do D28:**
  - `gravar_relatorio` virou `entregar_relatorio`, porque a gravação do arquivo ficou com o código; assim o consumo, que só se conhece no fim, entra no mesmo arquivo;
  - entrou `saida_passo`, para ler as saídas de coleta, carga e GOLD.
- **Ajuste após a primeira execução real:** o prompt passou a citar as regras 12 e 13 como casos conhecidos. Sem isso, o agente marcou a dupla contagem de 2012 como ALERTA.
- **Limites:**
  - cada execução consome o limite do plano;
  - o login do Claude Code expira, e uma execução sem supervisão falharia;
  - a classificação ERRO, ALERTA ou OBSERVAÇÃO é do modelo e deve ser lida como sugestão, e não como teste.

## 2026-11-20 — Autenticação do agente de verificação pelo plano Pro (antes do D28)

- **Decisão:** o agente de verificação (D28/D29), feito com o Claude Agent SDK, autentica pelo login do plano Claude Pro (o mesmo do Claude Code). Não usa chave de API.
- **Por quê:**
  - o agente é uma ferramenta pessoal de desenvolvimento, rodada localmente;
  - logado com o plano, o Agent SDK consome dos limites da assinatura, sem cobrança extra;
  - não é preciso definir teto de gasto.
- **Fonte:** https://support.claude.com/en/articles/15036540-use-the-claude-agent-sdk-with-your-claude-plan. A política mudou algumas vezes em 2026, então a fonte deve ser reconferida no início do D28.
- **Cuidado:** se `ANTHROPIC_API_KEY` estiver definida no ambiente, ela tem prioridade sobre a assinatura, e a cobrança passa a ser por uso da API. Por isso:
  - `ANTHROPIC_API_KEY` saiu do `.env.example`, que agora explica que a variável não deve ser definida;
  - a autora confere pessoalmente que ela não está preenchida no `.env`, que não é lido pelos agentes;
  - no D28, o agente verifica ao iniciar se `ANTHROPIC_API_KEY` está definida e, se estiver, para com uma mensagem clara, sem mostrar o valor.
- **Consequência:** o cartão D28 deixa de prever "autenticação por chave de API" e "teto de gasto".

## 2026-11-18 — D30: camada GOLD em views

- **Decisão:**
  - **Views no schema `gold`:** versionadas em `sql/gold/NN_*.sql`. Os arquivos trazem só `CREATE VIEW gold.*` e `COMMENT ON`.
  - **`python -m brasil_em_dados.db.aplicar_gold`:** recria todas as views numa transação, como `bed_app`. Faz `DROP VIEW IF EXISTS` em ordem inversa, sem `CASCADE`, e `CREATE` em ordem direta.
  - **Exceção ao controle `public.ddl_aplicado`:** a GOLD fica fora dele. Views não guardam dados e são derivadas por inteiro da SILVER e dos arquivos versionados, então recriá-las a cada execução é seguro e mantém o banco igual aos arquivos. Por isso, os arquivos de `sql/gold/` podem ser editados, ao contrário dos de `sql/ddl/`, que rodam uma vez só (D18/D19).
  - **Leitura pelo `bed_readonly`:** vem dos privilégios padrão do schema `gold` (`01_schemas.sql`). No PostgreSQL, `ON TABLES` também vale para views, então uma view recriada recebe o `SELECT` de novo. Há teste para isso.
  - **Views:**
    - `dim_municipio`: as duas hierarquias, mais `ano_instalacao`, que é a fonte única dos municípios novos;
    - `grade_indicador_municipio_ano`: 12.095 linhas, com `status` (`com_valor`, `municipio_nao_instalado`, `sem_dado`) e `aviso`;
    - `painel_municipio_ano`: colunas `pop_estimada`, `pop_censo`, `pib_corrente_reais` e `pib_per_capita_reais`, sem população mista, e `base_estimativa`;
    - `variacao_populacao_censo`: 2010 × 2022;
    - `variacao_anual`: com `comparavel` e `motivo`;
    - `agregado_regiao_ano`: estado, região intermediária e região imediata;
    - `participacao_estadual`.
  - **Sem per capita agregado** (regra 4).
  - **Quebras da estimativa (regra 12, ampliada):** três bases (`ate_2012`, `2013_2017`, `desde_2018`).
    - Na variação de 2012 para 2013, o valor é `NULL` e `comparavel = false`.
    - Na de 2017 para 2018, o valor é calculado, com `comparavel = false` e motivo próprio.
  - **Dupla contagem de 2012 (regra 13, escolha do D26):** nas agregações e na participação, `pop_estimada` 2012 exclui 4212650 e 4220000. Há aviso na agregação, na grade e no painel (`dupla contagem 2012 (regra 13)`).
  - **Fonte única dentro da GOLD:**
    - a `base_estimativa` é calculada uma vez, na grade, a partir do ano, e as outras views herdam a coluna;
    - a grade junta a fato também por `cod_serie`, então uma segunda série num mesmo (indicador, ano) apareceria como chave repetida (testado), e não como valor trocado;
    - em `variacao_anual`, `comparavel` é `NULL` quando falta um dos valores;
    - divisões por zero viram `NULL`, com motivo.
  - **Validação do `aplicar_gold`:**
    - lê cada arquivo num único passe (literais e comentários `--` na ordem em que aparecem);
    - recusa `/* */`, `$` fora de literal, `--` dentro de literal e arquivos `00_*`;
    - aceita só `CREATE VIEW gold.<nome> AS` e `COMMENT ON VIEW`/`COLUMN` sobre views do próprio arquivo;
    - valida tudo antes de abrir a conexão.
  - **Operação:**
    - depois de editar um arquivo de `sql/gold/`, é preciso rodar o `aplicar_gold` de novo, porque o banco não se atualiza sozinho;
    - uma view removida ou renomeada nos arquivos continua no banco (o aplicador só avisa no log). A remoção é um `DROP VIEW` manual, feito a pedido da autora.
  - **Pendência para a reserva (D41/D42):** uma tabela versionada de anos esperados por série. Na época, a grade derivava os anos da própria fato, e um ano que sumisse inteiro sumia da grade sem status `sem_dado`. Resolvida em 01/12/2026 com `silver.ano_esperado_serie` (decisão "D41/D42: tabela de anos esperados por série").
- **Por quê:**
  - **2013 e 2018 tratados de forma diferente:**
    - Em 2013, a nova projeção muda o nível da série: SC já fica 2,80% acima da estimativa publicada para 2012, e o salto aparece em todos os municípios. Uma variação calculada seria lida como crescimento, então fica `NULL`.
    - Em 2018, o IBGE também troca a base (declara comparáveis só 2013–2017), mas não há salto visível em SC (+1,06% no estado). A variação é informativa e fica calculada, marcada como não comparável.
  - **Exclusão em 2012:** os dois municípios novos estão na mesma região imediata e intermediária do município de origem (Pescaria Brava e Laguna em 420003; Balneário Rincão e Içara em 420002). Por isso, excluí-los dá totais consistentes em todos os níveis, e o total do estado fica igual ao total de SC publicado (6.362.734). Se um município novo estivesse em outra região, a região de origem continuaria com dupla contagem e a região do novo perderia população. Há um teste que confere que os dois continuam na mesma região.
- **Consequência:**
  - as views foram aplicadas no banco real em 2026-11-18;
  - os testes de integração recriam as views numa transação desfeita, para testar os arquivos atuais sem mudar o banco, e conferem a leitura pelo `bed_readonly` nas views aplicadas.

## 2026-11-18 — D26: quebra de série e dupla contagem em pop_estimada

- **Decisão:**
  - **Quebra entre 2012 e 2013 (regra 12):**
    - a GOLD não calcula nem exibe variação de `pop_estimada` entre anos de bases diferentes (≤2012 contra ≥2013) sem aviso explícito;
    - a série vem com a quebra marcada.
  - **Dupla contagem em 2012 (regra 13):**
    - agregações de `pop_estimada` 2012 (estado, região) excluem 4212650 e 4220000 ou levam aviso;
    - a escolha entre as duas opções fica para o D30;
    - um teste de qualidade (`test_t16_dupla_contagem_2012_...`, marcador `integracao`) confere que soma municipal de 2012 − total de SC = população dos dois municípios. O total de SC, que não está no banco, vem do valor de referência do dicionário (`TOTAL_SC_6579_2012`).
- **Por quê:**
  - **Quebra:** a auditoria de qualidade (alerta A3) achou um salto de +2,55% em média por município em 2013. Os documentos oficiais confirmam a causa: a partir de 2013, as estimativas usam a nova Projeção da População por UF, e o IBGE declara comparáveis só as de 2013 a 2017. O salto é mudança de base, não crescimento populacional.
  - **Dupla contagem:** em 2012, a soma municipal da 6579 excede o total de SC exatamente pela população dos dois municípios ainda não instalados. Em 2011 e 2013, a soma fecha. A causa é NÃO CONFIRMADA. Somar 2012 sem cuidado contaria essas 20.552 pessoas duas vezes.
  - O teste avisa se uma revisão do IBGE mudar essa diferença.
- **Fonte:** `docs/fontes/alertas_qualidade_2026-11.md` (A3 e achado 6).
- **Nota (2026-11-18, D30):** a regra 12 foi ampliada. Ela passa a cobrir também a revisão de 2018, com três bases: `ate_2012`, `2013_2017` e `desde_2018`. A escolha deixada para o D30 na regra 13 foi feita: excluir os dois municípios das agregações de 2012, com coluna de aviso. Ver D30.
- **Consequência:**
  - as regras 12 e 13 entram no CLAUDE.md;
  - o dicionário (observações de `pop_estimada`) e `docs/limitacoes.md` (D27) descrevem as duas limitações;
  - a revisão de 2018 da projeção, sem salto visível em SC, fica documentada como limitação, sem regra própria.

## 2026-11-18 — D21: carga da fato e do controle de execução

- **Decisão:**
  - **Origem:**
    - para cada série da `dim_serie` (lida do banco), a última coleta válida na RAW;
    - a coleta é revalidada com as mesmas regras da coleta (`validar_conteudo`), usando como cadastro a `dim_municipio` do banco.
  - **Parsers (`transform/fato.py`, sem I/O):**
    - **SIDRA:** campos pelo cabeçalho. Pela regra 9, `-` vira 0 com sinal, número (inclusive `0`) vira valor sem sinal, e `...`, `..`, `X` e letras de faixa viram `NULL` com o sinal.
    - **API de Pesquisas:** código de 6 para 7 dígitos pelo cadastro (1:1), recorte 2010–2023 na carga, e `-` vira `NULL` com sinal `-`.
    - Um valor fora da legenda ou um `null` dentro do recorte é erro.
  - **Regra 10 na API de Pesquisas:** a validação de conteúdo, na coleta e na revalidação da carga, exige os anos de 2010 a 2023 em cada localidade, com um número em cada um, e só aceita `-` para 4212650 e 4220000 em 2010–2012. Antes, só as localidades eram conferidas, e um `-` fora do previsto viraria `NULL` em silêncio.
  - **Conversão (regra 11):** `Decimal(valor) × fator_conversao`, com 2 casas. Nunca `float`. Se o resultado exato tiver mais de 2 casas, a carga é recusada: arredondar mudaria o valor publicado em silêncio (regra 4).
  - **`data_coleta`:** significa "a coleta que trouxe este valor (valor e sinal)". O comentário da coluna no banco foi atualizado por `sql/ddl/04_comentario_data_coleta.sql`. Só `valor` e `sinal_origem` definem se uma linha mudou; a `data_coleta` é gravada junto quando eles mudam. Uma coleta nova com os mesmos valores não reescreve nada. A coleta mais recente de cada série está em `silver.controle_execucao`.
  - **Upsert em lote** (`load/upsert.py`, compartilhado com o D20):
    - só as linhas novas ou alteradas vão ao `INSERT`, então uma linha inalterada não gasta número da sequência nem ida ao banco;
    - `INSERT` com até 1.000 linhas por comando, limitado pelo número máximo de parâmetros, e `ON CONFLICT ... WHERE ROW(valor, sinal_origem) IS DISTINCT FROM ...`;
    - o `RETURNING` devolve as chaves, e a conferência compara chave a chave o que o banco gravou com o que a classificação previu;
    - um valor revisado é atualizado e aparece no log com a chave, o valor antigo e o novo;
    - uma linha que existe só no banco gera aviso e nunca é apagada;
    - `cod_serie` é imutável numa linha existente (`ErroCarga`), porque cada (indicador, ano) vem de uma única série.
  - **Controle:** `data/controle/execucoes.jsonl` é carregado em `silver.controle_execucao` pela chave (`cod_serie`, `inicio`). Uma execução já carregada com conteúdo diferente é recusada, porque o arquivo só recebe acréscimos.
  - **Sem tabela de estágio:** o parse é em memória e grava direto na fato. O texto do D21 no cronograma foi ajustado. D23, D24 e D25 foram absorvidos.
  - **Comandos:** `python -m brasil_em_dados.load fato` carrega a fato e o controle; `tudo` carrega dimensões, fato e controle. Cada comando roda numa transação só e mostra o resumo por série.
- **Por quê:**
  - comparar a `data_coleta` faria cada coleta nova reescrever as 12.093 linhas, mesmo sem nenhuma mudança de valor;
  - `Decimal` evita o erro binário do `float` em valores monetários;
  - a revalidação na carga protege contra uma RAW incompleta ou alterada desde a coleta.
- **Consequência:**
  - a primeira carga real (2026-11-18) gravou 12.093 linhas: 3.245 da 6579, 293 da 1378, 295 da 4709, 4.130 da 5938 e 4.130 da API de Pesquisas. Também gravou 24 execuções no controle;
  - na conferência:
    - os 14 `NULL` são todos de 4212650 ou 4220000 antes de 2013 (6 com `-`, da API de Pesquisas, e 8 com `...`, do SIDRA);
    - cada (indicador, ano) vem de uma única série;
    - não há PIB nem per capita negativo;
  - a segunda carga (`tudo`) deu tudo inalterado.

## 2026-11-17 — D20: carga das dimensões

- **Decisão:**
  - **Origem:** a `dim_municipio` vem da última coleta válida de `ibge_localidades_sc` na RAW, revalidada antes da carga (295 municípios, códigos únicos no padrão 42xxxxx). A `dim_indicador` e a `dim_serie` vêm do catálogo `brasil_em_dados.extract.catalogo`, que passou a guardar também os indicadores (`INDICADORES`). Testes conferem as tabelas 1.1 e 1.2 do dicionário contra o catálogo.
  - **Organização do código:** a transformação fica em `transform/dimensoes.py`, sem I/O. A leitura da RAW e a gravação ficam em `load/dimensoes.py`. O comando é `python -m brasil_em_dados.load dimensoes`, rodado como `bed_app` numa transação.
  - **Idempotência:** upsert com `INSERT ... ON CONFLICT DO UPDATE ... WHERE (colunas) IS DISTINCT FROM (novos valores)`. Uma linha igual não é reescrita, e a segunda carga não toca no banco.
  - **Resumo:** o resumo traz linhas inseridas, atualizadas e inalteradas por tabela. As contagens vêm da comparação com o que já estava no banco e são conferidas contra o número de linhas que o PostgreSQL gravou de fato.
  - **Nada é apagado:** uma linha no banco que não está na fonte é mantida e gera aviso no log.
  - **Atributos imutáveis:** numa linha que já existe, a carga recusa com `ErroCarga` qualquer mudança em:
    - `dim_serie`: `fator_conversao`, `unidade_origem` e `codigo_indicador`;
    - `dim_indicador`: `tipo_medida` e `unidade_armazenada`.

    A mensagem mostra o valor antigo e o novo e orienta: se a série (ou o indicador) mudou de fato, crie um novo `cod_serie` (ou `codigo_indicador`) no catálogo, em vez de alterar o existente. Os campos descritivos (`nome`, `descricao`, `url_extrator`, `data_referencia` e os nomes de municípios e regiões) continuam atualizáveis, e cada linha atualizada aparece no log com o valor antigo e o novo.
  - **Preparação fora da transação:** as linhas são montadas antes de abrir a transação. Cada tabela é travada (`SHARE ROW EXCLUSIVE`) entre a leitura e a gravação. As contagens de inseridas e de atualizadas são conferidas separadamente contra o que o banco devolve (`RETURNING (xmax = 0)`).
- **Por quê:**
  - um catálogo único evita que dicionário, extrator e banco divirjam;
  - mudar o fator, a unidade ou o indicador de uma série já carregada deixaria a fato com valores convertidos pelo fator antigo, ou com outro rótulo de censo ou estimativa, sem nenhum erro (regras 2 e 11). Uma série nova preserva a rastreabilidade;
  - o `WHERE ... IS DISTINCT FROM` deixa a reexecução sem efeito no banco (sem novas versões de linha);
  - apagar dimensão quebraria as FKs da fato e a rastreabilidade.
- **Consequência:** a primeira carga real (2026-11-17) gravou 4 indicadores, 5 séries e 295 municípios. A segunda carga deu 0 inseridas e 0 atualizadas, e todas as linhas de cada tabela têm o mesmo `xmin`, ou seja, foram gravadas por uma só transação.

## 2026-11-17 — D18/D19: schemas por camada e regras de dados no banco

- **Decisão:**
  - **Schemas por camada:** `silver` e `gold`, com dono `bed_app`. A RAW continua em arquivos (`data/raw/`), fora do banco. O `bed_readonly` tem `USAGE` nos dois schemas e `SELECT` nas tabelas atuais e futuras (`ALTER DEFAULT PRIVILEGES`), sem escrita.
  - **Tabelas na SILVER:** `dim_municipio`, `dim_indicador`, `dim_serie`, `fato_indicador_municipio` e `controle_execucao`, conforme o dicionário (seção 1.4).
  - **Regras de dados como restrições no banco, além dos testes:**
    - código do município `^42[0-9]{5}$` e códigos regionais com o tamanho verificado na RAW;
    - ano de 2010 a 2023;
    - `valor numeric(18,2)` com `CHECK (valor IS NOT NULL OR sinal_origem IS NOT NULL)`;
    - regra 9 inteira: `sinal_origem` só aceita `-`, `...`, `..` ou uma letra de `A` a `Z` (inclui `X`), e valor numérico não tem sinal, exceto o `-` do SIDRA com valor 0;
    - chave primária (`cod_municipio`, `codigo_indicador`, `ano`) na fato;
    - `tipo_medida` `NOT NULL` com `CHECK` e `fator_conversao > 0`.
  - **Série coerente com o indicador:** a fato tem FK composta (`cod_serie`, `codigo_indicador`) para `dim_serie (cod_serie, codigo_indicador)`, que é `UNIQUE`. Assim, uma linha de `pop_censo` não pode apontar para uma série do PIB.
  - **`controle_execucao`:**
    - não tem FK para a `dim_serie`, porque recebe também as fontes de dimensão (`ibge_localidades_sc`);
    - um `CHECK` exige o mesmo contrato do `registrar_execucao`: sucesso tem arquivo e contagem, falha tem erro;
    - `UNIQUE (cod_serie, inicio)` permite recarregar o `execucoes.jsonl` (D21) sem duplicar.
  - **DDL:** arquivos numerados em `sql/ddl/` (`01_schemas`, `02_dimensoes`, `03_fato_e_controle`). São aplicados por `python -m brasil_em_dados.db.aplicar_ddl` como `bed_app`, em ordem e numa única transação: no primeiro erro, nada fica aplicado. O `00_banco_e_usuarios.sql` fica de fora, porque precisa de superusuário e roda no psql.
  - **Registro de DDL aplicado:** `public.ddl_aplicado` (`arquivo`, `sha256`, `aplicado_em`).
    - Cada arquivo roda uma vez só; rodar o aplicador de novo não reaplica nada.
    - Um arquivo já aplicado e editado depois (sha256 diferente) é erro, e a mensagem pede um arquivo novo numerado.
    - Também são erro: um arquivo registrado que sumiu da pasta, e um arquivo novo com número menor que o do último aplicado.
    - O sha256 é calculado com as quebras de linha normalizadas, porque o Git troca CRLF por LF.
    - O aplicador recusa comandos do psql e de transação (`BEGIN`, `COMMIT`...) nos scripts.
    - `IF NOT EXISTS` continua nos scripts como defesa extra.
  - **Pacote `db`:** o módulo `brasil_em_dados.db` virou pacote (`db/__init__.py`) para permitir `python -m brasil_em_dados.db.aplicar_ddl`. A interface (`engine_app`, `engine_readonly`) não mudou.
- **Por quê:**
  - uma regra que só existe em teste pode ser violada por uma carga com bug, ou por um `INSERT` manual, e só ser percebida depois. No banco, ela barra a linha na hora;
  - os schemas por camada deixam explícito o que é dado tratado (SILVER) e o que é analítico (GOLD), e permitem dar privilégios por camada;
  - a transação única evita um banco com metade do DDL aplicado.
- **Consequência:**
  - os arquivos `01` a `03` foram aplicados em 2026-11-17 e não podem mais ser editados. Qualquer mudança de estrutura vai num arquivo novo (`04_...sql`), que roda uma vez só;
  - os testes de integração aplicam o DDL numa transação sempre desfeita, com dados fictícios (município `4299990`, indicadores `teste_*`), e confirmam pelo SQLSTATE qual restrição barrou cada caso inválido;
  - os testes do `bed_readonly` nas tabelas reais executam `SET TRANSACTION READ WRITE` antes de tentar escrever, para provar que é a permissão da tabela (ACL) que barra (`42501`), e não só o `default_transaction_read_only`, que o próprio usuário pode desligar.

## 2026-11-17 — D17: banco, usuários e conexões

- **Decisão:**
  - banco `brasil_em_dados` no PostgreSQL local (15.5, porta 5432), com dono `bed_app`, usado pelo pipeline para criar tabelas e carregar dados;
  - `bed_readonly`, usado pelos agentes: só `CONNECT` no banco, `USAGE` no schema `public` e `SELECT` nas tabelas, inclusive as que o `bed_app` criar depois (`ALTER DEFAULT PRIVILEGES`). Não cria tabelas nem tabelas temporárias. Além disso, tem `default_transaction_read_only = on`, uma segunda barreira caso um privilégio de escrita seja concedido por engano;
  - os privilégios padrão valem só para objetos criados pelo `bed_app`; tabela criada por outro usuário precisa de `GRANT SELECT` explícito;
  - `PUBLIC` perde o acesso ao banco e o `CREATE` no schema `public`;
  - o script de criação fica em `sql/ddl/00_banco_e_usuarios.sql`. É idempotente e não tem senhas, que são definidas com `\password` e guardadas só no `.env`;
  - as conexões são montadas em `brasil_em_dados.db`, com `URL.create` do SQLAlchemy, driver `psycopg`, `hide_parameters=True` e tempo limite de conexão de 10 s;
  - o `.env` é lido com `dotenv_values` num dicionário local, e as variáveis do processo têm precedência. Os segredos não vão para `os.environ`, nem são herdados por subprocessos;
  - os testes que precisam do banco levam o marcador `integracao`.
- **Por quê:**
  - o CLAUDE.md exige acesso somente leitura para os agentes, e o próprio banco garante isso, não só a instrução;
  - `URL.create` mascara a senha em `str`/`repr`, então ela não vaza em log ou erro;
  - variável ausente gera erro que cita só o nome dela;
  - o tempo limite evita que um servidor parado trave o pipeline.
- **Consequência:**
  - os testes de integração são pulados quando a porta do banco não aceita conexão, e falham quando o servidor está no ar mas recusa a conexão (senha errada, banco inexistente), para não esconder configuração quebrada;
  - `pytest -m "not integracao"` roda só os testes sem banco;
  - a carga (D20 em diante) usa `engine_app()`, e os agentes usam `engine_readonly()`.

## 2026-11-14 — D16: códigos conferidos no cadastro e aviso de zero no SIDRA

- **Decisão:**
  - nas séries do SIDRA e da API de Pesquisas, todo código de município precisa existir no cadastro (`ibge_localidades_sc`); código desconhecido é falha de validação e nada é gravado na RAW;
  - no SIDRA, valor `0` em população ou PIB municipal gera aviso no log, sem reprovar a resposta.
  - no SIDRA, o único sinal aceito para os municípios novos é `...`, que é o que as tabelas 6579 e 5938 devolvem; um `-` nesses casos reprova a resposta.
- **Por quê:** o padrão `42xxxxx` sozinho aceitaria um código inexistente. O zero pode ser arredondamento (regra 9) e, para população e PIB de um município, é suspeito; mas reprovar a coleta inteira por isso bloquearia dados válidos da fonte. Já o `-` viraria zero na carga (regra 9) para município que ainda não existia, o que contraria as regras 5 e 10.
- **Consequência:** todas as séries passam a depender de uma coleta válida de `ibge_localidades_sc` na RAW. Se o cadastro mudar (município novo), as séries falham até que ele seja coletado de novo, o que é o comportamento desejado.

## 2026-11-14 — D11: padrão de coleta e rastreabilidade

- **Decisão:** todas as coletas seguem `docs/padrao_coleta.md`. Os pontos principais:
  - **RAW:** `data/raw/{cod_serie}/{AAAAMMDDTHHMMSSfffZ}.json`, em UTC com milissegundos, com os bytes originais da resposta. Os metadados ficam em `.meta.json` com o mesmo nome, incluindo `url`, `parametros`, `sha256`, `versao_extrator` e `igual_a_anterior`.
  - **Imutabilidade:** gravação em arquivo temporário seguida de `os.link`, que falha se o destino existir. Se o sistema de arquivos não suportar `os.link`, a coleta falha com erro claro; nunca se usa um caminho que possa sobrescrever. O `.meta.json` é gravado por último.
  - **Coleta válida:** só a que tem o par completo (dados + `.meta.json`). `igual_a_anterior` compara apenas com a última coleta válida da série, e a carga usa a coleta válida mais recente.
  - **Falha:** nada é gravado na RAW; o erro vai para o log e para o controle de execução.
  - **Controle de execução:** `data/controle/execucoes.jsonl`, fora da RAW. O D15 foi absorvido pelo D11.
  - **Catálogo de séries:** o módulo `brasil_em_dados.extract.catalogo` é a fonte única, usada pelos extratores e pela carga da `dim_serie` (D20), com teste que o confere contra o dicionário de dados.
  - **HTTP:** `requests.Session`, timeout de 10 s e 60 s, até 3 tentativas com backoff para 429, 5xx e timeout, respeitando `Retry-After`; User-Agent sem dados pessoais.
- **Por quê:**
  - um arquivo de controle alterado a cada execução dentro da RAW contrariaria a regra 7;
  - gravar os bytes originais mantém o `sha256` estável e a RAW fiel à resposta;
  - `os.rename` sobrescreve no Linux, e `os.link` impede a sobrescrita em qualquer sistema;
  - o par completo evita carregar coletas interrompidas;
  - o carimbo com milissegundos evita colisão de nomes;
  - o catálogo único evita três fontes da verdade (dicionário, extrator e banco);
  - o controle de execução é compartilhado por todos os extratores, por isso foi adiantado do D15.
- **Consequência:** os extratores do D12 ao D14 usam os módulos compartilhados. No D16, o escritor-de-testes amplia os testes de falha. A tabela `controle_execucao` é criada no D19 e carregada no D21.

## 2026-11-12 — D10: setores do PIB fora do MVP

- **Decisão:** o valor adicionado bruto por setor e os impostos ficam fora do MVP, como extensão. Na extensão, a fonte é a tabela 5938, variáveis 498 (VAB total), 513 (agropecuária), 517 (indústria), 6575 (serviços, exceto administração pública), 525 (administração pública) e 543 (impostos líquidos de subsídios). A tabela 5964 foi descartada: ela é da Pesquisa Nacional de Saúde do Escolar (PeNSE) 2015 e não tem relação com o PIB.
- **Por quê:**
  - a pergunta central do projeto não inclui a estrutura produtiva;
  - a série setorial termina em 2021: em 2022–2023, todas as variáveis setoriais vêm com `...` para os 295 municípios (nota técnica 02/2024 do IBGE);
  - a abertura setorial pode mudar com a nova base 2021 das Contas Nacionais;
  - a extensão é barata: usa a mesma URL e o mesmo extrator do PIB, só acrescentando variáveis (`v/37,498,513,517,6575,525,543`).
- **Consequência:** o dicionário de dados mantém os setores numa seção "EXTENSÃO (fora do MVP)". Testes previstos para a extensão: VAB total + impostos = PIB, e soma dos 4 setores = VAB total, com tolerância de arredondamento. Detalhes em `docs/fontes/sidra_5938.md` (seção "Setores (D10)") e `docs/fontes/sidra_5964.md`.
- **Ajustes aprovados na revisão do dicionário de dados:**
  1. **`tipo_medida`** sai da tabela fato e passa a ser atributo da `dim_indicador`, com valores `estimativa`, `censo` ou `nominal` e nunca `NULL`. A chave única da fato é (`cod_municipio`, `codigo_indicador`, `ano`). Motivo: o tipo depende só do indicador, e `NULL` em chave única no PostgreSQL permitiria duplicatas.
  2. **Códigos de indicador:** `pop_estimada`, `pop_censo` (único para 1378 e 4709), `pib_corrente` e `pib_per_capita`. Os nomes de colunas da `dim_municipio` estão aprovados; o código é convertido com `str(id).zfill(7)`.
  3. **Valor:** a fato tem uma coluna de valor única, em `numeric(18,2)`, para todos os indicadores.
  4. **Indicador separado da série de origem:**
     - `dim_indicador` (conceito de negócio): `codigo_indicador`, `nome`, `unidade_armazenada`, `tipo_medida`, `descricao`.
     - `dim_serie` (origem técnica, uma linha por tabela/variável ou pesquisa/indicador): `cod_serie`, `codigo_indicador` (FK), `fonte`, `tabela_ou_pesquisa`, `variavel_ou_indicador`, `unidade_origem`, `fator_conversao`, `data_referencia`, `url_extrator`. Séries do MVP: `sidra_6579_v9324`, `sidra_1378_v93`, `sidra_4709_v93`, `sidra_5938_v37` e `pesquisas_38_i47001`.
     - Fato: `cod_municipio`, `codigo_indicador`, `ano`, `cod_serie` (FK), `valor` (`numeric(18,2)`), `sinal_origem`, `data_coleta`. Chave única: (`cod_municipio`, `codigo_indicador`, `ano`).
     - A conversão de unidade usa o `fator_conversao` da `dim_serie`. A regra 8 é atendida pelo `cod_serie`: cada linha da fato identifica sua série, e a série identifica tabela/variável ou pesquisa/indicador.
     - Motivo: atributos que dependem da fonte (tabela, data de referência, unidade de origem, fator) ficam na série; o indicador guarda só o conceito. Isso permite um `pop_censo` único com duas origens (1378 em 2010 e 4709 em 2022) e facilita incluir os setores depois, como novas séries da 5938.
  5. **Extrator do SIDRA:** localiza os campos pelo cabeçalho da resposta (primeira linha), nunca pela posição das colunas `D*`, porque a ordem varia por tabela.
  6. **Testes previstos para o D26:**
     - validação do D09: PIB (R$) / população ≈ PIB per capita, usando a 6579 em 2011–2021 e a 4709 em 2023, excluindo 2010, 2022 e Içara e Laguna em 2012;
     - cada combinação (`codigo_indicador`, `ano`) vem de exatamente uma série.

## 2026-11-12 — D09: PIB, PIB per capita e API de Pesquisas

- **Decisão:**
  1. **PIB e unidades monetárias:** valores monetários são convertidos para reais (R$) na camada SILVER. A RAW continua guardando a resposta original da API, sem alteração.
     - O PIB da tabela 5938 (variável 37), publicado em "Mil Reais", é multiplicado por 1000 na carga para a SILVER. O PIB per capita (indicador 47001) já vem em reais (fator 1).
     - Tipo no PostgreSQL: `numeric(18,2)` para valores monetários; nunca `float`/`double`.
     - Rastreabilidade: a `dim_serie` registra `unidade_origem` e `fator_conversao`, e a `dim_indicador` registra `unidade_armazenada`; a RAW preserva o valor original. *(Ajustado no D10. O texto anterior dizia que a `dim_indicador` registrava as três colunas; elas foram divididas com a criação da `dim_serie`.)*
     - *(Revisado em 2026-11-12. O texto anterior dizia: "PIB em mil reais (unidade da fonte: 'Mil Reais'). A unidade é guardada como veio; a conversão para reais, quando necessária, acontece na GOLD." Motivo da mudança: padronizar unidades é papel da SILVER; isso elimina o risco de misturar mil reais e reais nas camadas seguintes e permite validações diretas como PIB / população ≈ PIB per capita.)*
  2. **PIB per capita:** API de Pesquisas do IBGE, pesquisa 38, indicador 47001 ("PIB per capita" → "Série revisada"), em **reais** (unidade R$ com multiplicador 1; "R$ 1,00" no layout da base oficial). Fica diferente da unidade do PIB, e as duas unidades são registradas em cada linha da tabela fato. O valor é o publicado, sem recálculo.
  3. **Nova fonte:** a API de Pesquisas passa a ser fonte oficial do projeto. Na tabela fato, a identificação da série guarda tabela/variável para o SIDRA e pesquisa/indicador para a API de Pesquisas.
  4. **Código de 6 dígitos:** a API de Pesquisas devolve o código do município sem o dígito verificador. O extrator converte para 7 dígitos pelo cadastro da API de Localidades. Um teste garante correspondência 1:1: cada código de 6 dígitos corresponde a exatamente um código de 7 dígitos do cadastro, e nenhum código fica sem par.
  5. **Sinal `-` na API de Pesquisas:** carrega como `NULL`, com `sinal_origem` = `-`. Nessa API, o `-` marca municípios que não existiam no ano (Pescaria Brava e Balneário Rincão em 2010–2012). A regra de `-` como zero absoluto vale só para o SIDRA.
  6. **Cobertura (ajuste da D08):** ausência ou sinal é aceito para 4212650 e 4220000 em anos anteriores a 2013, o ano de instalação.
- **Por quê:** nenhuma tabela SIDRA traz o PIB per capita no nível municipal. O indicador 47001 é idêntico à base oficial do PIB dos Municípios nas 4.124 linhas de SC. Na 5938, os dois municípios vêm com `...` até 2012, porque o PIB deles começa em 2013. Carregar o `-` da API de Pesquisas como 0 criaria um valor falso para municípios inexistentes.
  Converter na SILVER padroniza as unidades na camada certa, elimina o risco de misturar mil reais e reais nas camadas seguintes e permite validar PIB / população ≈ PIB per capita diretamente.
- **Consequência:** a população usada pelo IBGE no per capita está documentada em `docs/fontes/ibge_pesquisas_pib_per_capita.md`: estimativa TCU em 2010–2021, 1ª apuração do Censo 2022 em 2022 e população enviada ao TCU em 2023. Os valores de 2022 e 2023 podem ser revisados pelo IBGE.
  - Testes previstos para o D26: (1) cada indicador tem exatamente uma `unidade_armazenada` na tabela fato; (2) para uma amostra de municípios e anos, PIB (R$) / população usada pelo IBGE ≈ PIB per capita publicado, dentro de uma tolerância de arredondamento.
  - O catálogo de indicadores em `docs/dicionario_dados.md` (D10) deve incluir as colunas `unidade_origem`, `fator_conversao` e `unidade_armazenada`.

## 2026-11-12 — D08: filtro por UF e cobertura das tabelas SIDRA

- **Decisão:** todas as tabelas SIDRA são extraídas com o filtro por UF (`n6/in n3 42`). A tabela fato guarda apenas o que a fonte devolveu: valores numéricos e sinais, estes com `sinal_origem`. Combinações município × ano ausentes na fonte não geram linha. A grade completa (295 municípios × anos) é montada na camada GOLD a partir da `dim_municipio`, exibindo "sem dado" onde não há valor.
- **Por quê:** a consulta por UF omite municípios sem valor no período. Na tabela 1378 (Censo 2010), Pescaria Brava (4212650) e Balneário Rincão (4220000) não aparecem, embora venham com `...` quando consultados pelo código. Guardar só o que a fonte devolveu mantém a tabela fato fiel ao RAW e evita criar linhas que a fonte não publicou. A grade completa é uma necessidade de apresentação e por isso fica na GOLD.
- **Consequência:** a cobertura é garantida por teste. Ausência de linha ou `...` só é aceita para 4212650 e 4220000 em anos anteriores a 2013; qualquer outro município ou ano sem valor faz o teste falhar. *(Ajustado no D09: o texto original dizia "anteriores a 2012", mas a tabela 5938 traz `...` para os dois municípios também em 2012.)* As URLs de extração estão em `docs/fontes/sidra_6579.md`, `docs/fontes/sidra_1378.md` e `docs/fontes/sidra_4709.md`.

## 2026-11-12 — D06: hierarquia territorial na `dim_municipio`

- **Decisão:** a `dim_municipio` guarda as duas divisões regionais do IBGE, com códigos em texto e nomes de coluna explícitos por divisão:
  - divisão nova: `cod_regiao_imediata`, `nome_regiao_imediata`, `cod_regiao_intermediaria`, `nome_regiao_intermediaria`;
  - divisão antiga: `cod_microrregiao`, `nome_microrregiao`, `cod_mesorregiao`, `nome_mesorregiao`.

  Os dashboards usam a divisão nova, com a região intermediária como filtro principal. As duas divisões nunca se relacionam pelo id.
- **Por quê:** a API de Localidades entrega as duas hierarquias completas, e a divisão nova substitui a antiga. Manter a antiga permite comparar com análises e publicações anteriores. Os ids de mesorregião e de região intermediária usam a mesma faixa (4201–4207) para entidades diferentes; por exemplo, a mesorregião 4201 é o Oeste Catarinense e a intermediária 4201 é Florianópolis. Nomes de coluna genéricos (como `cod_regiao`) permitiriam junções erradas.
- **Consequência:** a carga converte todos os ids para texto. Detalhes da fonte estão em `docs/fontes/ibge_localidades.md`.

## 2026-11-12 — D07: sinais especiais do SIDRA e coluna `sinal_origem`

- **Decisão:** a tabela fato terá a coluna `sinal_origem` (texto), com o sinal SIDRA original. Ela fica `NULL` quando o valor veio numérico. Os sinais `-` (zero absoluto) e `0` (zero por arredondamento) carregam como 0. Os demais (`...`, `..`, `X` e letras de faixa) carregam como `NULL`.
- **Por quê:** a regra "ausência é `NULL`, nunca zero" não deve apagar a informação de *por que* o valor falta. Guardar o sinal mantém a rastreabilidade até a fonte e distingue zero verdadeiro de ausência. Exemplo: Pescaria Brava e Balneário Rincão vêm com `...` em 2011 na tabela 6579.
- **Consequência:** o significado de cada sinal está em `docs/fontes/sidra_convencoes.md`. Os testes de carga devem verificar que nenhum sinal vira zero indevidamente.

## 2026-11-11 — D02: dados brutos fora do Git

- **Decisão:** `data/raw/`, `data/processed/` e `reports/` não são versionados. O pipeline recria esses arquivos.
- **Por quê:** manter o repositório leve e garantir que os dados venham sempre da fonte oficial, de forma reproduzível.
- **Consequência:** amostras pequenas usadas em testes ou na documentação ficam em `tests/` ou `docs/`.

## 2026-11-11 — D01: escopo do MVP

| Decisão | Motivo |
| --- | --- |
| Indicadores do MVP: população (censo e estimativa), PIB nominal e PIB per capita | São as fontes com tabelas identificadas; a estrutura setorial ainda depende de validação (D10) |
| Estrutura setorial fica como extensão | Setores (extensão): tabela 5938, variáveis 498, 513, 517, 6575, 525 e 543; sem abertura em 2022–2023. *(Corrigido no D10. O texto anterior dizia: "Tabela candidata 5964 e códigos setoriais não confirmados". A 5964 é da PeNSE 2015 e foi descartada.)* |
| Período 2010–2023 e cadastro atual de 295 municípios | Mantém o Censo 2010; municípios instalados depois de 2010 têm ausência esperada e documentada |
| PIB per capita: valor publicado pelo IBGE, sem recálculo | Usa a referência oficial; a população usada como denominador será documentada |
| Variação populacional oficial: Censo 2010 × Censo 2022 | Estimativas aparecem só como série complementar |
| MVP roda localmente; publicar o Streamlit (sem agente) é a primeira extensão | Evita custo e infraestrutura no MVP |
| Agentes de IA servem ao desenvolvimento; agente de perguntas de negócio é extensão | Prioriza entregar mais rápido e com qualidade |
