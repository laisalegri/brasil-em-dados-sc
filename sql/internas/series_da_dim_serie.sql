-- Séries da silver.dim_serie, na ordem do código (load.fato, carga da fato).
SELECT cod_serie, codigo_indicador, fonte, variavel_ou_indicador, fator_conversao
FROM silver.dim_serie
ORDER BY cod_serie
