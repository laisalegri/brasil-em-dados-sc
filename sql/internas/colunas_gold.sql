-- Colunas e tipos das views da GOLD, na ordem de cada view (exportar_gold, D40).
SELECT table_name, column_name, data_type, numeric_precision, numeric_scale
FROM information_schema.columns
WHERE table_schema = 'gold'
ORDER BY table_name, ordinal_position
