-- Registra um arquivo aplicado (db.aplicar_ddl).
INSERT INTO public.ddl_aplicado (arquivo, sha256) VALUES (:arquivo, :sha256)
