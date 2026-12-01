-- Registro dos arquivos de sql/ddl/ já aplicados (db.aplicar_ddl); criado se faltar.
CREATE TABLE IF NOT EXISTS public.ddl_aplicado (
    arquivo     text PRIMARY KEY CHECK (arquivo ~ '^[0-9]{2}_[a-z0-9_]+\.sql$'),
    sha256      text NOT NULL CHECK (sha256 ~ '^[0-9a-f]{64}$'),
    aplicado_em timestamptz NOT NULL DEFAULT now()
);
COMMENT ON TABLE public.ddl_aplicado IS
    'Arquivos de sql/ddl/ já aplicados por brasil_em_dados.db.aplicar_ddl; cada um roda uma vez.';
