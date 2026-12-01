"""Power BI (D35/D38): textos iguais aos do Streamlit e os scripts de scripts/powerbi/.

- Os avisos (medidas 'Aviso ...' e 'Rodapé' do Medidas.tmdl, escritas por ajustar_medidas_tmdl a
  partir de dashboard/textos.py), as caixas de aviso do PBIR e os textos da página Sobre os dados
  são idênticos às constantes de textos.py; o limite de 50% das medidas é LIMITE_SALTO_PERCENTUAL.
- verificar_pbir roda sobre o PBIP do repositório sem rede (--sem-schema) e pega os erros que deve.
- gerar_pbir recusa apagar as páginas sem --sobrescrever ou com mudanças não commitadas.
- ajustar_medidas_tmdl é idempotente sobre o Medidas.tmdl atual; baixar_schemas sai com 1 em falha.
"""

import importlib.util
import json
import re
import shutil
import sys
from pathlib import Path
from types import ModuleType

import pytest

from brasil_em_dados.analise.calculos import LIMITE_SALTO_PERCENTUAL
from brasil_em_dados.config import RAIZ_PROJETO
from brasil_em_dados.dashboard import textos as t

PASTA_SCRIPTS = RAIZ_PROJETO / "scripts" / "powerbi"
REPORT = RAIZ_PROJETO / "dashboards" / "powerbi" / "BrasilEmDadosSC.Report"
MODELO = RAIZ_PROJETO / "dashboards" / "powerbi" / "BrasilEmDadosSC.SemanticModel"
PAGINAS = REPORT / "definition" / "pages"



def _script(nome: str) -> ModuleType:
    """Importa um script de scripts/powerbi/ pelo caminho (eles não leem sys.argv no import)."""
    spec = importlib.util.spec_from_file_location(f"powerbi_{nome}", PASTA_SCRIPTS / f"{nome}.py")
    modulo = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = modulo  # dataclasses com anotações adiadas procuram o módulo aqui
    spec.loader.exec_module(modulo)
    return modulo


def _paragrafos(visual: str, pagina: str = "sobre") -> list[str]:
    dado = json.loads((PAGINAS / pagina / "visuals" / visual / "visual.json").read_text(encoding="utf-8"))
    paragrafos = dado["visual"]["objects"]["general"][0]["properties"]["paragraphs"]
    return ["".join(r["value"] for r in p["textRuns"]) for p in paragrafos]


# -- textos iguais nos dois dashboards ------------------------------------------------------------

def test_avisos_do_power_bi_sao_iguais_aos_do_streamlit():
    avisos = _script("ajustar_medidas_tmdl").AVISOS  # medida → constante de textos.py
    no_tmdl = _script("gerar_pbir").textos_aviso(MODELO)
    medidas_de_aviso = {n for n in no_tmdl if n.startswith("Aviso ") or n == "Rodapé"}
    assert medidas_de_aviso == set(avisos), "medida de aviso nova ou removida: atualize o mapa"
    for medida, texto in avisos.items():
        assert no_tmdl[medida] == texto, f"{medida} difere de textos.py"


def _caixas_de_aviso() -> list[tuple[str, str]]:
    """(visual, texto) de cada parágrafo "Aviso: ..." das caixas de texto do PBIR."""
    caixas = []
    for arquivo in sorted(PAGINAS.glob("*/visuals/*/visual.json")):
        dado = json.loads(arquivo.read_text(encoding="utf-8"))
        if dado["visual"]["visualType"] != "textbox":
            continue
        for p in dado["visual"]["objects"]["general"][0]["properties"]["paragraphs"]:
            texto = "".join(r["value"] for r in p["textRuns"])
            if texto.startswith("Aviso: "):
                caixas.append((arquivo.parent.name, texto.removeprefix("Aviso: ")))
    return caixas


def test_caixas_de_aviso_do_pbir_repetem_os_textos_do_streamlit():
    # O gerador copiou os avisos nas caixas de texto; uma edição em textos.py exige editar a caixa.
    avisos = set(_script("ajustar_medidas_tmdl").AVISOS.values())
    caixas = _caixas_de_aviso()
    assert len(caixas) > 20
    diferentes = [(visual, texto[:60]) for visual, texto in caixas if texto not in avisos]
    assert not diferentes


def test_limite_dos_saltos_nas_medidas_e_o_da_analise():
    tmdl = (MODELO / "definition" / "tables" / "Medidas.tmdl").read_text(encoding="utf-8-sig")
    cortes = re.findall(r"ABS \( (?:'gold variacao_anual'\[variacao_percentual\]|_v) \) > (\d+(?:\.\d+)?)\b", tmdl)
    textos = re.findall(r"(?:acima de|passaram de|\| >) (\d+)%", tmdl)
    assert len(cortes) == 6 and len(textos) >= 10
    assert set(cortes) | set(textos) == {f"{LIMITE_SALTO_PERCENTUAL:g}"}
    assert f"'ECO4 {t.ROTULO_SALTOS}'" in tmdl  # nome da medida = rótulo do app


def test_textos_do_perfil_e_titulos_vem_de_textos_py():
    tmdl = (MODELO / "definition" / "tables" / "Medidas.tmdl").read_text(encoding="utf-8-sig")
    for medida, constante in [("PER3 Aviso 2012", t.AVISO_2012_MUNICIPIO),
                              ("PER3 Motivo 2012→2013", t.MOTIVO_QUEBRA_2013)]:
        linha = next(l for l in tmdl.splitlines() if l.startswith(f"\tmeasure '{medida}' = "))
        assert f'"{constante}"' in linha
    assert "[Aviso não instalado]" in next(
        l for l in tmdl.splitlines() if l.startswith("\tmeasure 'PER Aviso instalação' = "))
    assert "Maiores ganhos e perdas em %: " in tmdl and "Maiores ganhos e perdas em pessoas" in tmdl
    assert "(PIB nominal de \" & [Ano Censo selecionado] & \" × Censo \"" in tmdl
    assert "Variação entre os Censos não calculada: sem Censo 2010 (município instalado em " in tmdl


def test_jargao_interno_fora_das_paginas():
    for arquivo in PAGINAS.glob("*/visuals/*/visual.json"):
        texto = arquivo.read_text(encoding="utf-8")
        assert "(C8)" not in texto and "decisão D35" not in texto, arquivo.parent.name


def test_titulo_do_per3b_segue_titulo_censos():
    # Sem Desktop não há DAX: confere que a expressão monta as frases de textos.titulo_censos.
    ajustar = _script("ajustar_medidas_tmdl")
    tmdl = (MODELO / "definition" / "tables" / "Medidas.tmdl").read_text(encoding="utf-8-sig")
    assert f"\tmeasure 'PER3b Título' = {ajustar.PER3B_TITULO}\n" in tmdl  # read_text: CRLF vira \n
    sem_2010 = t.titulo_censos("X", None, 1000)
    com_2010 = t.titulo_censos("X", 900, None)
    assert sem_2010 == "Censo de X: sem dado em 2010 e 1.000 pessoas em 2022"
    assert com_2010 == "Censo de X: 900 pessoas em 2010 e sem dado em 2022"
    assert '": sem dado em 2010 e "' in ajustar.PER3B_TITULO
    assert '& " pessoas" ) & " em 2022"' in ajustar.PER3B_TITULO
    assert '"sem dado", FORMAT ( _c10' not in ajustar.PER3B_TITULO  # "sem dado pessoas" (D38)


def test_regras_do_sobre_no_power_bi_sao_iguais_as_do_streamlit():
    esperado = [f"• {regra}" for regra in t.REGRAS_DE_LEITURA]
    esperado.append(f"• {t.DETALHES_REGRAS}")
    assert _paragrafos("sobre_sob3") == esperado


def test_legenda_da_cobertura_no_power_bi_e_igual_a_do_streamlit():
    assert _paragrafos("sobre_sob2_legenda") == [t.LEGENDA_COBERTURA]


# -- verificar_pbir -------------------------------------------------------------------------------

def test_pbip_do_repositorio_passa_no_verificador_sem_rede():
    verificar = _script("verificar_pbir")
    res = verificar.verificar(REPORT, MODELO, None)
    assert res.erros == []
    assert res.arquivos > 100 and res.referencias > 200 and res.medidas > 100
    assert "validação de schema pulada" in verificar.resumo(res)


def test_pasta_de_schemas_vazia_e_erro_e_nao_ok(tmp_path):
    verificar = _script("verificar_pbir")
    res = verificar.verificar(REPORT, MODELO, tmp_path / "schemas")
    assert any("pasta de schemas inexistente ou vazia" in e for e in res.erros)
    assert verificar.main([str(REPORT), str(MODELO), str(tmp_path / "schemas")]) == 1


def _copia_do_report(tmp_path: Path) -> Path:
    destino = tmp_path / "Report"
    shutil.copytree(REPORT, destino)
    return destino


def test_cartao_com_medida_numerica_e_erro(tmp_path):
    verificar = _script("verificar_pbir")
    report = _copia_do_report(tmp_path)
    arquivo = report / "definition/pages/economia/visuals/economia_eco4_k1/visual.json"
    dado = json.loads(arquivo.read_text(encoding="utf-8"))
    proj = dado["visual"]["query"]["queryState"]["Values"]["projections"][0]
    proj["field"]["Measure"]["Property"] = "ECO4 Variações acima de 50% em módulo"  # numérica
    arquivo.write_text(json.dumps(dado, ensure_ascii=False), encoding="utf-8")
    res = verificar.verificar(report, MODELO, None)
    assert any(e.startswith("cartão com medida numérica") for e in res.erros)


def test_medida_inexistente_e_erro(tmp_path):
    verificar = _script("verificar_pbir")
    report = _copia_do_report(tmp_path)
    arquivo = report / "definition/pages/economia/visuals/economia_eco4_k1/visual.json"
    arquivo.write_text(arquivo.read_text(encoding="utf-8").replace(
        "ECO4 Variações acima de 50% em módulo (exibição)", "Medida que não existe"), encoding="utf-8")
    assert any("medida inexistente" in e for e in verificar.verificar(report, MODELO, None).erros)


def test_verificador_sem_argumentos_mostra_o_uso(capsys):
    assert _script("verificar_pbir").main([]) == 2
    assert "Uso" in capsys.readouterr().out


# -- gerar_pbir: trava contra sobrescrita ---------------------------------------------------------

def test_gerador_recusa_sem_sobrescrever(capsys):
    gerar = _script("gerar_pbir")
    assert gerar.main([str(REPORT), str(MODELO)]) == 2
    assert "Passe --sobrescrever" in capsys.readouterr().out


def test_gerador_recusa_com_mudancas_nao_commitadas(monkeypatch, capsys):
    gerar = _script("gerar_pbir")
    monkeypatch.setattr(gerar, "pasta_limpa_no_git", lambda pasta: False)
    monkeypatch.setattr(gerar.shutil, "rmtree", lambda *a, **k: pytest.fail("apagou páginas"))
    assert gerar.main([str(REPORT), str(MODELO), "--sobrescrever"]) == 2
    assert "mudanças não commitadas" in capsys.readouterr().out


# -- ajustar_medidas_tmdl e baixar_schemas --------------------------------------------------------

def test_ajuste_de_medidas_e_idempotente_sobre_o_tmdl_atual(tmp_path):
    ajustar = _script("ajustar_medidas_tmdl")
    modelo = tmp_path / "Modelo"
    (modelo / "definition" / "tables").mkdir(parents=True)
    original = MODELO / "definition" / "tables" / "Medidas.tmdl"
    copia = modelo / "definition" / "tables" / "Medidas.tmdl"
    shutil.copyfile(original, copia)
    assert ajustar.main([str(modelo)]) == 0
    assert copia.read_bytes() == original.read_bytes()


def test_ajuste_sem_argumentos_mostra_o_uso():
    assert _script("ajustar_medidas_tmdl").main([]) == 2


def test_baixar_schemas_sai_com_1_quando_um_download_falha(monkeypatch, tmp_path, capsys):
    baixar = _script("baixar_schemas")

    def falhar(url, timeout):
        raise OSError("HTTP Error 404: Not Found")

    monkeypatch.setattr(baixar.urllib.request, "urlopen", falhar)
    assert baixar.main([str(tmp_path), "fabric/x/2.15.0/schema.json"]) == 1
    assert "FALHOU fabric/x/2.15.0/schema.json" in capsys.readouterr().out


def test_baixar_schemas_resolve_refs_relativos_e_absolutos():
    baixar = _script("baixar_schemas")
    base = "fabric/item/report/definition/page/2.1.0/schema.json"
    assert baixar.relativo("../../a/1.0.0/schema.json", base) == \
        "fabric/item/report/definition/a/1.0.0/schema.json"
    assert baixar.relativo(baixar.BASE_ID + "fabric/b.json", base) == "fabric/b.json"
    assert list(baixar.refs({"x": {"$ref": "y.json#/d"}, "z": [{"$ref": "#/local"}]})) == ["y.json"]


# -- formato e leitura (revisão de 01/12/2026) ---------------------------------------------------

GRAFICOS_ABREVIADOS = {  # visual → medida do eixo Y (formato dinâmico com mil/mi/bi)
    "economia/economia_eco1": "ECO1 PIB nominal no ano (gráfico)",
    "perfil/perfil_per2": "PER2 PIB nominal (gráfico)",
    "populacao/populacao_pop1": "POP1 População (gráfico)",
    "perfil/perfil_per4": "PER4 PIB per capita",
    "economia/economia_eco3": "ECO3 PIB per capita no ano",
}


def _visual(caminho: str) -> dict:
    pagina, nome = caminho.split("/")
    return json.loads((PAGINAS / pagina / "visuals" / nome / "visual.json").read_text(encoding="utf-8"))


def _propriedades_da_medida(medida: str) -> list[str]:
    linhas = (MODELO / "definition" / "tables" / "Medidas.tmdl").read_text(encoding="utf-8-sig").splitlines()
    i = next(i for i, l in enumerate(linhas) if l.startswith(f"\tmeasure '{medida}' = "))
    props = []  # propriedades e objetos filhos (formatStringDefinition vem depois de uma linha vazia)
    for linha in linhas[i + 1:]:
        if linha.strip() and not linha.startswith("\t\t"):
            break
        props.append(linha.strip())
    return props


@pytest.mark.parametrize("caminho, medida", GRAFICOS_ABREVIADOS.items())
def test_graficos_usam_mil_mi_bi_em_minusculas(caminho, medida):
    visual = _visual(caminho)
    y = [p["field"]["Measure"]["Property"] for p in visual["visual"]["query"]["queryState"]["Y"]["projections"]]
    assert y == [medida]
    assert any(p.startswith("formatStringDefinition = ") for p in _propriedades_da_medida(medida))
    for objeto in ("labels", "valueAxis"):
        unidades = visual["visual"]["objects"][objeto][0]["properties"]["labelDisplayUnits"]
        assert unidades["expr"]["Literal"]["Value"] == "1D", objeto  # "Nenhum"


def test_tabelas_de_dados_continuam_com_valor_exato():
    for caminho, medida in [("visao_geral/visao_geral_vg2_dados", "VG2 PIB nominal (valores correntes)"),
                            ("economia/economia_eco1_dados", "ECO1 PIB nominal no ano"),
                            ("perfil/perfil_per2_dados", "PER2 PIB nominal (valores correntes)"),
                            ("populacao/populacao_pop1_dados", "POP1 População (Censo)")]:
        medidas = [p["field"].get("Measure", {}).get("Property")
                   for p in _visual(caminho)["visual"]["query"]["queryState"]["Values"]["projections"]]
        assert medida in medidas, caminho
        assert any(p.startswith("formatString: ") for p in _propriedades_da_medida(medida))


def test_formato_dinamico_usa_mil_mi_bi_em_minusculas():
    ajustar = _script("ajustar_medidas_tmdl")
    assert '"" bi""' in ajustar.REAIS_DINAMICO and '"" mi""' in ajustar.REAIS_DINAMICO
    assert '"" mil""' in ajustar.PESSOAS_DINAMICO and '"" mi""' in ajustar.PESSOAS_DINAMICO
    assert "Mi" not in ajustar.REAIS_DINAMICO + ajustar.PESSOAS_DINAMICO  # minúsculas


def test_tabelas_do_pop4_e_do_sob1_sao_legiveis():
    tmdl = (MODELO / "definition" / "tables" / "Medidas.tmdl").read_text(encoding="utf-8-sig")
    for texto in [*t.ROTULOS_BASE_TABELA.values(), t.AVISO_TABELA_2012,
                  *t.MOTIVOS_ENTRE_BASES.values(), *t.NOMES_SERIES.values()]:
        assert f'"{texto}"' in tmdl, texto
    bases = _visual("populacao/populacao_pop4_bases")
    campos = [next(iter(p["field"].values()))["Property"]
              for p in bases["visual"]["query"]["queryState"]["Values"]["projections"]]
    assert campos == ["ano_anterior", "ano", "POP4 Pares (linha)", "POP4 Com variação (linha)",
                      "POP4 Motivo (linha)"]
    dados = _visual("populacao/populacao_pop4_dados")
    medidas = [p["field"].get("Measure", {}).get("Property")
               for p in dados["visual"]["query"]["queryState"]["Values"]["projections"]]
    assert "POP4 Estimativa" in medidas and not any("Base até" in (m or "") for m in medidas)


def test_filtro_de_regiao_com_o_mesmo_titulo_e_municipio_oculto_na_visao_geral():
    for pagina in ["visao_geral", "populacao", "economia", "perfil"]:
        slicer = _visual(f"{pagina}/{pagina}_seg_regiao")
        texto = slicer["visual"]["objects"]["header"][0]["properties"]["text"]["expr"]["Literal"]["Value"]
        assert texto == "'Região intermediária (Todos = SC)'", pagina
    assert _visual("visao_geral/visao_geral_seg_municipio").get("isHidden") is True
    assert _visual("perfil/perfil_seg_municipio").get("isHidden") is not True


# -- estrutura do TMDL (o Desktop recusou o formatStringDefinition antes das propriedades) ------

MEDIDA_QUEBRADA = (  # como o ajuste gravava em 01/12/2026: "Invalid indentation" na linha 5
    "table Medidas\r\n\r\n"
    "\tmeasure 'Medida X' = 1\r\n"
    "\t\tformatStringDefinition = \"#,0\"\r\n"
    "\t\tdisplayFolder: 2 População\r\n"
    "\t\tlineageTag: 228ec4cf-2991-4f8a-95e2-cad11c9852ab\r\n")
MEDIDA_CORRIGIDA = (  # como o TmdlSerializer da Microsoft grava (conferido pelo MCP)
    "table Medidas\r\n\r\n"
    "\tmeasure 'Medida X' = 1\r\n"
    "\t\tdisplayFolder: 2 População\r\n"
    "\t\tlineageTag: 228ec4cf-2991-4f8a-95e2-cad11c9852ab\r\n\r\n"
    "\t\tformatStringDefinition = \"#,0\"\r\n")


def _modelo_com(tmp_path: Path, medidas: str) -> Path:
    modelo = tmp_path / "Modelo"
    (modelo / "definition" / "tables").mkdir(parents=True)
    (modelo / "definition" / "tables" / "Medidas.tmdl").write_bytes(medidas.encode("utf-8"))
    return modelo


def test_checagem_de_tmdl_pega_propriedade_depois_de_objeto_filho(tmp_path):
    verificar = _script("verificar_pbir")
    erros = verificar.checar_tmdl(_modelo_com(tmp_path, MEDIDA_QUEBRADA))
    assert len(erros) == 2 and "Medidas.tmdl:5" in erros[0] and "displayFolder" in erros[0]
    assert "formatStringDefinition" in erros[0]


def test_checagem_de_tmdl_aceita_a_forma_do_serializador(tmp_path):
    assert _script("verificar_pbir").checar_tmdl(_modelo_com(tmp_path, MEDIDA_CORRIGIDA)) == []


def test_tmdl_do_repositorio_passa_na_checagem_de_estrutura():
    assert _script("verificar_pbir").checar_tmdl(MODELO) == []


def test_ajuste_grava_o_formato_dinamico_depois_das_propriedades(tmp_path):
    ajustar = _script("ajustar_medidas_tmdl")
    linhas = MEDIDA_QUEBRADA.split("\n")
    ajustar.definir_formato(linhas, "Medida X", "formatStringDefinition", '"#,0"')
    assert "\n".join(linhas) == MEDIDA_CORRIGIDA
    ajustar.definir_formato(linhas, "Medida X", "formatStringDefinition", '"#,0"')  # idempotente
    assert "\n".join(linhas).count("formatStringDefinition") == 1
    assert _script("verificar_pbir").checar_tmdl(_modelo_com(tmp_path, "\n".join(linhas))) == []


def test_vg2_rotula_so_o_numero_em_bi_e_o_eixo_diz_r_bi():
    visual = _visual("visao_geral/visao_geral_vg2")
    assert _propriedades_da_medida("VG2 PIB nominal (gráfico)")[0] == "formatString: 0,,,.0"
    eixo = visual["visual"]["objects"]["valueAxis"][0]["properties"]
    assert eixo["titleText"]["expr"]["Literal"]["Value"] == "'PIB nominal (R$ bi, valores correntes)'"
    assert eixo["labelDisplayUnits"]["expr"]["Literal"]["Value"] == "1D"


GRAFICOS_DE_BARRAS = [
    "visao_geral/visao_geral_vg2", "visao_geral/visao_geral_vg3", "visao_geral/visao_geral_vg4",
    "populacao/populacao_pop1", "populacao/populacao_pop2_pct", "populacao/populacao_pop2_abs",
    "populacao/populacao_pop3", "economia/economia_eco1", "economia/economia_eco3",
    "perfil/perfil_per2", "perfil/perfil_per3b"]


def test_todo_grafico_de_barras_com_rotulo_esta_na_lista():
    com_rotulo = set()
    for arquivo in PAGINAS.glob("*/visuals/*/visual.json"):
        dado = json.loads(arquivo.read_text(encoding="utf-8"))
        tipo = dado["visual"]["visualType"]
        rotulos = dado["visual"].get("objects", {}).get("labels", [{}])[0].get("properties", {})
        mostra = rotulos.get("show", {}).get("expr", {}).get("Literal", {}).get("Value") == "true"
        if tipo in ("clusteredBarChart", "clusteredColumnChart") and mostra:
            com_rotulo.add(f"{arquivo.parent.parent.parent.name}/{arquivo.parent.name}")
    assert com_rotulo == set(GRAFICOS_DE_BARRAS)


@pytest.mark.parametrize("caminho", GRAFICOS_DE_BARRAS)
def test_rotulo_de_barra_fica_por_fora_e_escuro(caminho):
    rotulos = _visual(caminho)["visual"]["objects"]["labels"][0]["properties"]
    assert rotulos["labelPosition"]["expr"]["Literal"]["Value"] == "'OutsideEnd'"
    cor = rotulos["color"]["solid"]["color"]["expr"]["Literal"]["Value"]
    assert cor == "'#0b0b0b'"  # nunca a cor automática (branca dentro da barra)


@pytest.mark.parametrize("pagina", ["visao_geral", "populacao", "economia", "perfil"])
def test_filtros_na_ordem_municipio_regiao_ano_alinhados_a_direita(pagina):
    pos = {nome: _visual(f"{pagina}/{pagina}_seg_{nome}")["position"]
           for nome in ("municipio", "regiao", "ano")}
    assert pos["municipio"]["x"] < pos["regiao"]["x"] < pos["ano"]["x"]
    assert pos["ano"]["x"] + pos["ano"]["width"] == 1256  # margem direita (1280 − 24)
    espacos = {pos["regiao"]["x"] - (pos["municipio"]["x"] + pos["municipio"]["width"]),
               pos["ano"]["x"] - (pos["regiao"]["x"] + pos["regiao"]["width"])}
    assert espacos == {8}
    titulo = _visual(f"{pagina}/{pagina}_titulo")["position"]
    assert titulo["x"] + titulo["width"] <= pos["municipio"]["x"]  # título não encosta


def test_mi_e_bi_com_uma_casa_no_formato_dinamico():
    ajustar = _script("ajustar_medidas_tmdl")
    for formato in (ajustar.REAIS_DINAMICO, ajustar.PESSOAS_DINAMICO, ajustar.PESSOAS_COM_SINAL):
        assert '0,,.0"" mi""' in formato and '0,,.00' not in formato


@pytest.mark.parametrize("caminho", ["populacao/populacao_pop4", "perfil/perfil_per3a"])
def test_eixo_de_linha_de_pessoas_tem_uma_casa_fixa(caminho):
    # Sem isso, a precisão automática do eixo (pelo intervalo bruto, 500.000) mostra "7 mi" duas vezes.
    eixo = _visual(caminho)["visual"]["objects"]["valueAxis"][0]["properties"]
    assert eixo["labelPrecision"]["expr"]["Literal"]["Value"] == "1L"


def test_cartao_do_pop4_com_titulo_curto():
    titulo = _visual("populacao/populacao_pop4_ano")["visual"]["visualContainerObjects"]["title"][0]
    assert titulo["properties"]["text"]["expr"]["Literal"]["Value"] == "'Estimativa no ano (SC ou região)'"


def test_per2_rotula_sem_o_simbolo_e_com_fonte_menor():
    ajustar = _script("ajustar_medidas_tmdl")
    assert ajustar.FORMATOS["PER2 PIB nominal (gráfico)"] == ("formatStringDefinition",
                                                             ajustar.REAIS_SEM_SIMBOLO)
    assert "R$" not in ajustar.REAIS_SEM_SIMBOLO and '"" bi""' in ajustar.REAIS_SEM_SIMBOLO
    visual = _visual("perfil/perfil_per2")["visual"]["objects"]
    assert visual["labels"][0]["properties"]["fontSize"]["expr"]["Literal"]["Value"] == "8D"
    titulo = visual["valueAxis"][0]["properties"]["titleText"]["expr"]["Literal"]["Value"]
    assert "R$" in titulo  # o símbolo continua no eixo


def test_nota_do_inicio_cita_a_ordem_dos_filtros_e_o_municipio_oculto():
    texto = json.dumps(_visual("inicio/inicio_navegacao"), ensure_ascii=False)
    assert ("Os filtros Município, Região e Ano ficam no topo de cada página e valem para todas "
            "elas (na Visão geral, o Município não se aplica e fica oculto).") in texto


# -- definir_formato: os outros ramos (revisor-de-codigo, 01/12/2026) ------------------------------

def _medida(*propriedades: str, filhos: tuple[str, ...] = ()) -> list[str]:
    """Linhas (CRLF, divididas em '\\n') de uma medida 'Medida X' com propriedades e filhos."""
    linhas = ["table Medidas\r", "\r", "\tmeasure 'Medida X' = 1\r",
              *(f"\t\t{p}\r" for p in propriedades)]
    if filhos:
        linhas += ["\r", *(f"\t\t{f}\r" for f in filhos)]
    return [*linhas, "\r", "\tmeasure 'Outra' = 2\r", "\t\tlineageTag: b\r", ""]


def _sem_erro_de_tmdl(tmp_path: Path, linhas: list[str]) -> None:
    assert _script("verificar_pbir").checar_tmdl(_modelo_com(tmp_path, "\n".join(linhas))) == []


def test_formato_estatico_vira_dinamico_depois_das_propriedades(tmp_path):
    ajustar = _script("ajustar_medidas_tmdl")
    linhas = _medida("formatString: #,0", "displayFolder: 2 População", "lineageTag: a")
    for _ in range(2):  # idempotente
        ajustar.definir_formato(linhas, "Medida X", "formatStringDefinition", '"0,.0"" mil"""')
    assert linhas[3:8] == ["\t\tdisplayFolder: 2 População\r", "\t\tlineageTag: a\r", "\r",
                           '\t\tformatStringDefinition = "0,.0"" mil"""\r', "\r"]
    assert linhas[8] == "\tmeasure 'Outra' = 2\r"  # a medida seguinte não muda
    _sem_erro_de_tmdl(tmp_path, linhas)


def test_formato_dinamico_volta_a_estatico_como_propriedade(tmp_path):
    ajustar = _script("ajustar_medidas_tmdl")
    linhas = _medida("displayFolder: 1 Visão geral", "lineageTag: a",
                     filhos=('formatStringDefinition = "0"',))
    for _ in range(2):
        ajustar.definir_formato(linhas, "Medida X", "formatString", "0,,,.0")
    assert linhas[3:7] == ["\t\tformatString: 0,,,.0\r", "\t\tdisplayFolder: 1 Visão geral\r",
                           "\t\tlineageTag: a\r", "\r"]
    assert "formatStringDefinition" not in "\n".join(linhas)
    _sem_erro_de_tmdl(tmp_path, linhas)


def test_formato_dinamico_com_annotation_existente(tmp_path):
    ajustar = _script("ajustar_medidas_tmdl")
    linhas = _medida("formatString: #,0", "lineageTag: a", filhos=("annotation Nota = sim",))
    for _ in range(2):
        ajustar.definir_formato(linhas, "Medida X", "formatStringDefinition", '"#,0"')
    texto = "\n".join(linhas)
    assert texto.index("lineageTag: a") < texto.index("formatStringDefinition") < texto.index(
        "annotation Nota")
    assert texto.count("formatStringDefinition") == 1 and texto.count("annotation") == 1
    _sem_erro_de_tmdl(tmp_path, linhas)


def test_formato_em_varias_linhas_e_recusado_sem_mexer_no_arquivo():
    ajustar = _script("ajustar_medidas_tmdl")
    linhas = _medida("lineageTag: a", filhos=("formatStringDefinition =",))
    linhas.insert(6, '\t\t\t"#,0"\r')  # continuação da expressão do formato
    antes = list(linhas)
    with pytest.raises(ajustar.ErroTmdl, match="várias linhas"):
        ajustar.definir_formato(linhas, "Medida X", "formatStringDefinition", '"#,0"')
    assert linhas == antes


def test_checagem_de_tmdl_pega_propriedade_booleana_depois_de_objeto_filho(tmp_path):
    medidas = ("table Medidas\r\n\r\n\tmeasure 'X 1' = 1\r\n\t\tlineageTag: a\r\n\r\n"
               "\t\tformatStringDefinition = \"0\"\r\n\t\tisHidden\r\n")
    erros = _script("verificar_pbir").checar_tmdl(_modelo_com(tmp_path, medidas))
    assert len(erros) == 1 and "isHidden" in erros[0]


def test_descricoes_das_medidas_reescritas_estao_atualizadas():
    ajustar = _script("ajustar_medidas_tmdl")
    linhas = (MODELO / "definition" / "tables" / "Medidas.tmdl").read_text(encoding="utf-8-sig").splitlines()
    for medida, descricao in ajustar.DESCRICOES.items():
        i = next(i for i, l in enumerate(linhas) if l.startswith(f"\tmeasure '{medida}' = "))
        assert linhas[i - 1] == f"\t/// {descricao}", medida
    texto = "\n".join(linhas)
    assert "titulo_variacao_censo" not in texto  # função removida em 01/12/2026


def test_legenda_do_pop1_no_power_bi_segue_sem_censo():
    linhas = (MODELO / "definition" / "tables" / "Medidas.tmdl").read_text(encoding="utf-8-sig").splitlines()
    medida = next(l for l in linhas if l.startswith("\tmeasure 'POP1 Sem Censo (texto)' = "))
    assert '" e " & _ult' in medida and '"municípios instalados"' in medida
    assert "[Aviso não instalado]" not in medida  # o aviso genérico ficou só no Perfil
