-- Última execução de cada série no controle (ferramenta controle_execucao do agente).
SELECT DISTINCT ON (cod_serie) cod_serie, inicio, fim, status, n_registros, erro
FROM silver.controle_execucao
ORDER BY cod_serie, inicio DESC
