-- Anos esperados por série (D41/D42): a grade da GOLD passa a ler os anos daqui, e não da fato.
-- Roda uma vez só (registro em public.ddl_aplicado). Carregada por python -m brasil_em_dados.load
-- dimensoes a partir de extract/conteudo.py (os mesmos anos que a coleta exige da fonte).

CREATE TABLE IF NOT EXISTS silver.ano_esperado_serie (
    cod_serie text NOT NULL REFERENCES silver.dim_serie (cod_serie),
    ano       smallint NOT NULL
              CONSTRAINT ck_ano_esperado_serie_ano CHECK (ano BETWEEN 2010 AND 2023),
    PRIMARY KEY (cod_serie, ano)
);

COMMENT ON TABLE silver.ano_esperado_serie IS
    'Anos que cada série deve ter na fato, de brasil_em_dados.extract.conteudo (fonte única). '
    'Define os anos da grade da GOLD: um ano esperado sem nenhuma linha na fato aparece como '
    'sem_dado, em vez de sumir da grade.';
COMMENT ON COLUMN silver.ano_esperado_serie.ano IS
    'Ano publicado esperado; mesma faixa da fato (ck_fato_ano).';
