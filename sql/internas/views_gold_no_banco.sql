-- Views existentes no schema gold (db.aplicar_gold avisa as que não estão em sql/gold/).
SELECT 'gold.' || table_name FROM information_schema.views
WHERE table_schema = 'gold'
