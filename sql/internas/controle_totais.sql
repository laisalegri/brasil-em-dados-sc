-- Totais do controle de execução (ferramenta controle_execucao do agente).
SELECT count(*) AS execucoes,
       count(*) FILTER (WHERE status = 'falha') AS falhas,
       max(inicio) AS ultima_execucao
FROM silver.controle_execucao
