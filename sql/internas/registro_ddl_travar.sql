-- Trava o registro contra duas execuções simultâneas do aplicar_ddl.
LOCK TABLE public.ddl_aplicado IN SHARE ROW EXCLUSIVE MODE
