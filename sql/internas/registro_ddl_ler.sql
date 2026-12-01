-- Arquivos já aplicados, com o sha256 e a data (db.aplicar_ddl).
SELECT arquivo, sha256, aplicado_em::text FROM public.ddl_aplicado
