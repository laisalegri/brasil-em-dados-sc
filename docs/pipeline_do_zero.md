# Pipeline do zero (D39)

Confere se o projeto roda do zero a partir do GitHub: clone limpo, ambiente novo, banco vazio e um comando para o pipeline completo (critérios 5 e 11 de [escopo_mvp.md](escopo_mvp.md)). O banco principal (`brasil_em_dados`) não foi alterado: só foi lido, como `bed_readonly`, na comparação final.

## Resultado

**O pipeline rodou do zero sem erro, e o banco novo ficou idêntico ao principal.**

- Pipeline completo em 17,0 s, com saída 0.
- Pytest completo no clone: 1070 passed, depois de corrigir 2 testes que tinham o nome do banco fixo no código (abaixo).
- Agente de verificação com `--coleta --carga --gold`: saída 0, sem ERRO nem ALERTA.
- R01–R15: 44 componentes iguais nos dois bancos.
- A tabela fato também é igual: 12.093 linhas, com o mesmo md5 do conteúdo.

## Ambiente

| Item | Valor |
|---|---|
| Data | 30/11/2026 |
| Código | clone do GitHub no commit `051eef5`, mais três arquivos ainda não commitados que entraram no commit do D39: `src/brasil_em_dados/pipeline.py`, `tests/test_pipeline.py` e a correção de `tests/test_db_integracao.py`. Depois da execução, a revisão de código acrescentou ao pipeline o tratamento de `.env` incompleto (log de uma linha) e 4 testes unitários, sem mudar etapas nem dados; por isso o commit tem 1074 testes, e os 1070 abaixo são os desta execução |
| Pasta | temporária, fora do repositório principal, com `.venv` novo |
| Python | 3.12.0 |
| PostgreSQL | 15.5, banco novo `brasil_em_dados_zero` |
| Instalação | `pip install -r requirements.txt` e `pip install -e .` em 5 min 42 s; `pip check` sem conflitos |

## Preparação do banco

O `.env` do clone foi copiado pela autora, com `PG_DATABASE=brasil_em_dados_zero`. Na época, o `sql/ddl/00_banco_e_usuarios.sql` tinha o nome `brasil_em_dados` fixo, e o pipeline roda como `bed_app`, que não cria bancos. Por isso o banco novo foi criado como postgres, com os mesmos comandos do `00` e só o nome trocado. Desde o D41/D42, o `00` aceita o nome do banco pela variável `banco` do psql (`psql -U postgres -v banco=brasil_em_dados_zero -f sql/ddl/00_banco_e_usuarios.sql`), e os comandos abaixo ficam como registro desta execução. Os usuários `bed_app` e `bed_readonly` valem para o servidor inteiro e já existiam.

```sql
CREATE DATABASE brasil_em_dados_zero OWNER bed_app ENCODING 'UTF8' TEMPLATE template0;
REVOKE ALL ON DATABASE brasil_em_dados_zero FROM PUBLIC;
GRANT CONNECT, TEMPORARY ON DATABASE brasil_em_dados_zero TO bed_app;
GRANT CONNECT ON DATABASE brasil_em_dados_zero TO bed_readonly;
\connect brasil_em_dados_zero
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
GRANT USAGE, CREATE ON SCHEMA public TO bed_app;
GRANT USAGE ON SCHEMA public TO bed_readonly;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO bed_readonly;
ALTER DEFAULT PRIVILEGES FOR ROLE bed_app IN SCHEMA public GRANT SELECT ON TABLES TO bed_readonly;
```

## Etapas e tempos

### 1. Pipeline completo

```powershell
python -m brasil_em_dados.pipeline
```

| Etapa | Comando equivalente | Situação | Tempo |
|---|---|---|---|
| ddl | `python -m brasil_em_dados.db.aplicar_ddl` | OK | 2,8 s |
| coleta | `python -m brasil_em_dados.extract todas` | OK (6 coletas, 0 falhas) | 11,1 s |
| carga | `python -m brasil_em_dados.load tudo` | OK | 2,8 s |
| gold | `python -m brasil_em_dados.db.aplicar_gold` | OK (7 views) | 0,2 s |
| **Total** | | **concluído** | **17,0 s** |

A carga inseriu 4 linhas na `dim_indicador`, 5 na `dim_serie`, 295 na `dim_municipio` e 12.093 na fato:

| Série | Linhas |
|---|---|
| `sidra_6579_v9324` | 3.245 |
| `sidra_1378_v93` | 293 |
| `sidra_4709_v93` | 295 |
| `sidra_5938_v37` | 4.130 |
| `pesquisas_38_i47001` | 4.130 |

### 2. Pytest completo

| Execução | Resultado | Tempo |
|---|---|---|
| Primeira | 2 failed, 1068 passed | 1 min 43 s |
| Depois da correção | 1070 passed, 1 warning | 3 min 32 s |

**As 2 falhas não eram do pipeline.** Os dois testes de conexão de `tests/test_db_integracao.py` comparavam `current_database()` com o texto fixo `brasil_em_dados`. Agora comparam com o `PG_DATABASE` configurado (`.env` ou processo) e conferem que o dono do banco é `bed_app`, como o `00_banco_e_usuarios.sql` cria. A correção passa nos dois bancos.

O aviso que sobra é o `RuntimeWarning` do zmq no Windows, que já aparecia no banco principal.

### 3. Agente de verificação

```powershell
python -m brasil_em_dados.verificacao --coleta --carga --gold
```

| Passo | Situação | Tempo |
|---|---|---|
| coleta | ok | 10,2 s |
| carga | ok | 1,5 s |
| gold | ok | 1,5 s |
| pytest | ok (1070 testes) | 176,4 s |
| análise do agente | success, modelo `claude-sonnet-5-5`, login do plano (`apiKeySource: none`) | ~44 s |

A execução inteira levou 3 min 55 s.

O relatório do agente (`reports/`, não versionado) trouxe:

- **ERRO e ALERTA:** nenhum.
- **Referências:** 15 de 15 (44 componentes) conferem entre SQL e Streamlit.
- **Cobertura:** está dentro da regra 10. As ausências são só de Pescaria Brava e Balneário Rincão, marcadas como `municipio_nao_instalado`.
- **Segunda coleta:** veio igual à primeira (`igual_a_anterior=True`), e a carga não inseriu nem atualizou linhas.

## Banco novo × banco principal

| Comparação | `brasil_em_dados` | `brasil_em_dados_zero` |
|---|---|---|
| R01–R15, lado SQL, normalizado como na [validação entre dashboards](validacao_dashboards.md) | 44 componentes | 44 componentes, **0 diferenças** |
| Fato: linhas | 12.093 | 12.093 |
| Fato: md5 de (`cod_municipio`, `codigo_indicador`, `ano`, `valor`, `sinal_origem`, `cod_serie`), ordenado | `dee8f28d…893ea8c3` | `dee8f28d…893ea8c3` |

**Nenhum valor mudou.** As APIs do IBGE devolveram, em 30/11/2026, os mesmos valores carregados no banco principal. Não houve revisão de PIB nem de população desde a carga anterior. A única diferença esperada entre os bancos é a data de coleta, que ficou de fora da comparação.

## Como repetir

1. Clone o repositório numa pasta nova, crie o `.venv` e instale `requirements.txt` e `pip install -e .`.
2. Crie o banco como postgres. Para um banco com outro nome: `psql -U postgres -v banco=<nome> -f sql/ddl/00_banco_e_usuarios.sql`. Depois crie o `.env` a partir do `.env.example` (README, passo 3) e ajuste `PG_DATABASE`.
3. Rode `python -m brasil_em_dados.pipeline`, depois `pytest` e, por último, `python -m brasil_em_dados.verificacao --coleta --carga --gold`.
4. Não rode o pytest e o agente ao mesmo tempo no mesmo banco: o teste da GOLD recria as views e pode esperar por bloqueio (README, aviso do `lock_timeout`).
