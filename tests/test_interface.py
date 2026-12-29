"""Interface no navegador (Chromium/Playwright) sobre o site montado."""
import functools
import os
import http.server
import subprocess
import sys
import threading
import urllib.request
from urllib.parse import urljoin
from pathlib import Path

import pytest

pw = pytest.importorskip("playwright.sync_api")
RAIZ = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def url(tmp_path_factory):
    """Site montado a partir de dados DETERMINÍSTICOS (planilhas originais em tests/fixtures + relógio fixo):
    os testes não dependem dos dados reais que o robô grava em data/."""
    import os
    from datetime import datetime, timedelta
    from indices.config import TZ
    from indices.migracao import coletores_legado
    from indices.orquestrador import executar
    tmp = tmp_path_factory.mktemp("site")
    dados = tmp / "data"
    dados.mkdir()
    t = {"v": datetime(2026, 11, 4, 11, 47, tzinfo=TZ)}

    def relogio():
        t["v"] += timedelta(seconds=1)
        return t["v"]
    fix = RAIZ / "tests" / "fixtures"
    executar(None, base=dados, coletores=coletores_legado(fix), eco=None, relogio=relogio, gatilho="manual")
    t["v"] = datetime(2026, 11, 4, 13, 43, tzinfo=TZ)
    executar(None, base=dados, coletores=coletores_legado(fix), eco=None, relogio=relogio, gatilho="manual")
    env = {**os.environ, "INDICES_DATA_DIR": str(dados), "SITE_DIR": str(tmp / "site")}
    subprocess.run([sys.executable, str(RAIZ / "scripts" / "build_site.py")], check=True, capture_output=True, env=env)
    h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(tmp / "site"))
    h.log_message = lambda *a, **k: None
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), h)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}/"
    srv.shutdown()


@pytest.fixture(scope="module")
def navegador():
    with pw.sync_playwright() as p:
        b = p.chromium.launch()
        yield b
        b.close()


@pytest.fixture
def pagina(navegador, url):
    ctx = navegador.new_context(locale="pt-BR", timezone_id="America/Maceio", viewport={"width": 1280, "height": 900})
    pg = ctx.new_page()
    pg.erros = []
    pg.on("console", lambda m: pg.erros.append(m.text) if m.type == "error" else None)
    pg.on("pageerror", lambda e: pg.erros.append(str(e)))
    pg.goto(url)
    pg.wait_for_selector(".datas")
    yield pg
    ctx.close()


def test_abre_direto_nos_indices_com_duas_abas_e_sem_paineis_ou_logs(pagina):
    assert pagina.locator(".abas a").all_inner_texts() == ["Índices", "Calculadora"]
    assert pagina.locator(".abas a[aria-current=page]").inner_text() == "Índices"
    assert "Preços ao Consumidor Amplo (IPCA)" in pagina.inner_text("main h2")
    txt = (pagina.inner_text(".abas") + pagina.inner_text("main")).lower()
    for termo in ("registros", "painel", "fontes e método", "sobre"):
        assert termo not in txt, termo
    assert pagina.locator("svg.grafico path.linha").count() == 1
    assert pagina.erros == []


def test_duas_datas_separadas_e_cabecalho(pagina):
    txt = pagina.inner_text(".datas")
    assert "Dados atualizados em" in txt and "Última verificação na fonte" in txt
    dst = pagina.inner_text(".destaque")
    assert "Competência mais recente" in dst and "Variação no mês" in dst and "Variação em 12 meses" in dst
    assert "04/11/2026" in txt and "13:43" in txt                         # última consulta (fixture: 13:43)
    assert "Última verificação nas fontes" in pagina.inner_text(".verif")


def test_logs_nao_sao_publicados(navegador, url):
    import urllib.error, urllib.request
    for caminho in ("data/logs/consolidado.json", "data/logs/ipca.json"):
        with pytest.raises(urllib.error.HTTPError):
            urllib.request.urlopen(url + caminho)
    import json
    st = json.load(urllib.request.urlopen(url + "data/status.json"))
    assert "execucao" not in st and set(st["indices"]) == {"ipca", "icti", "ist"}
    assert all(set(i) <= {"ultima_coleta_ok", "ultima_alteracao_dados"} for i in st["indices"].values())   # sem falhas


def test_calculadora_resultado_e_erros(pagina):
    pagina.goto(urljoin(pagina.url, "/calculadora/"))
    pagina.select_option("#c-ind", "ipca")
    pagina.fill("#c-ini", "012025"); pagina.fill("#c-fim", "122025"); pagina.fill("#c-val", "1.000,00")
    assert pagina.input_value("#c-ini") == "01/2025"                       # máscara
    pagina.click("button[type=submit]")
    r = pagina.inner_text("#c-res")
    assert "4,26%" in r and "R$ 1.042,64" in r.replace("\xa0", " ")
    pagina.fill("#c-ini", "12/2025"); pagina.fill("#c-fim", "01/2025"); pagina.click("button[type=submit]")
    assert "posterior" in pagina.inner_text("#c-res")                      # o original devolvia 0,00%
    pagina.select_option("#c-ind", "icti"); pagina.fill("#c-ini", "01/2026"); pagina.fill("#c-fim", "09/2026"); pagina.click("button[type=submit]")
    assert "ainda não foi divulgado" in pagina.inner_text("#c-res")
    pagina.fill("#c-ini", "13/2026"); pagina.click("button[type=submit]")
    assert "Data inválida" in pagina.inner_text("#c-res")
    assert pagina.erros == []


def test_calculadora_modo_data_base(pagina):
    pagina.goto(urljoin(pagina.url, "/calculadora/"))
    pagina.select_option("#c-ind", "ipca"); pagina.fill("#c-ini", "09/2025"); pagina.fill("#c-fim", "09/2026")
    pagina.check("input[value=data_base]"); pagina.click("button[type=submit]")
    assert "4,58%" in pagina.inner_text("#c-res")


def test_series_ordem_decrescente_e_formatacao(pagina):
    pagina.goto(urljoin(pagina.url, "/ist/"))
    pagina.wait_for_selector("tbody tr")
    primeiras = pagina.locator("tbody tr").evaluate_all("rs => rs.slice(0,3).map(r => r.innerText)")
    assert primeiras[0].startswith("set/2026") and "362,701" in primeiras[0] and primeiras[1].startswith("ago/2026")
    assert "-0,37%" in primeiras[1].replace("−", "-")
    assert pagina.locator("tbody tr").count() == 249
    assert pagina.locator("svg.grafico path.linha").count() == 1
    pagina.select_option("#f-ano", "2014")
    assert pagina.locator("tbody tr").count() == 12 and "jun/2014" in pagina.inner_text("tbody")
    assert pagina.erros == []


def test_mobile_sem_rolagem_horizontal(navegador, url):
    ctx = navegador.new_context(viewport={"width": 375, "height": 800}, device_scale_factor=2, locale="pt-BR")
    pg = ctx.new_page(); pg.goto(url); pg.wait_for_selector(".datas")
    for rota in ("", "calculadora/", "icti/", "ist/"):
        pg.goto(url + rota); pg.reload(); pg.wait_for_selector("main h2")
        assert pg.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1"), rota
    ctx.close()


def test_falha_de_dados_mostra_estado_de_erro(navegador, url):
    ctx = navegador.new_context(locale="pt-BR")
    pg = ctx.new_page()
    pg.route("**/data/*.json", lambda r: r.fulfill(status=500))
    pg.goto(url); pg.wait_for_selector("main .vazio")
    assert "Não foi possível carregar" in pg.inner_text("main")
    ctx.close()


def _pagina_com_status(navegador, url, alterar):
    import json, urllib.request
    st = json.load(urllib.request.urlopen(url + "data/status.json"))
    alterar(st)
    ctx = navegador.new_context(locale="pt-BR", timezone_id="America/Maceio")
    pg = ctx.new_page()
    pg.route("**/data/status.json", lambda r: r.fulfill(json=st))
    pg.goto(url); pg.wait_for_selector(".datas")
    return ctx, pg


def test_sem_novidades_atualiza_a_verificacao_mas_nao_a_data_dos_dados(navegador, url):
    def alterar(st):
        st["indices"]["ipca"].update({"ultima_coleta_ok": "2026-11-20T19:03:00-03:00",
                                      "ultima_alteracao_dados": "2026-10-14T09:02:00-03:00"})
    ctx, pg = _pagina_com_status(navegador, url, alterar)
    t = pg.inner_text(".datas")
    assert "14/10/2026" in t and "20/11/2026 19:03" in t and "falhou" not in t
    assert "20/11/2026 19:03" in pg.inner_text(".verif")
    ctx.close()


def test_falha_de_um_indice_nao_aparece_no_site(navegador, url):
    """Falhas são internas (e-mail/alertas). O site só mostra a última coleta bem-sucedida, sem qualquer aviso."""
    def alterar(st):
        st["indices"]["icti"].update({"resultado": "erro", "ultima_tentativa": "2026-11-21T09:05:00-03:00",
                                      "ultima_coleta_ok": "2026-11-20T19:03:00-03:00"})
    ctx, pg = _pagina_com_status(navegador, url, alterar)
    pg.click("[data-cod=icti]"); pg.wait_for_selector("h2:has-text('ICTI')")
    t = pg.inner_text("body").lower()
    assert "falh" not in t and "erro" not in t
    assert "20/11/2026 19:03" in pg.inner_text(".datas") and "Dados atualizados em" in pg.inner_text(".datas")
    ctx.close()


def test_status_ausente_ou_antigo_continua_legivel(navegador, url):
    ctx = navegador.new_context(locale="pt-BR")
    pg = ctx.new_page(); erros = []
    pg.on("pageerror", lambda e: erros.append(str(e)))
    pg.route("**/data/status.json", lambda r: r.fulfill(status=404))
    pg.goto(url); pg.wait_for_selector(".datas")
    assert "Competência mais recente" in pg.inner_text(".destaque") and erros == []
    ctx.close()


def test_metodologia_na_calculadora(pagina):
    pagina.goto(urljoin(pagina.url, "/calculadora/"))
    pagina.click("details.metodo summary")
    assert "Como o cálculo é feito" in pagina.inner_text("details.metodo") and "Metodologia oficial" in pagina.inner_text("details.metodo")


def test_botao_de_tema_alterna_e_lembra_a_escolha(navegador, url):
    ctx = navegador.new_context(locale="pt-BR", color_scheme="dark")
    pg = ctx.new_page(); pg.goto(url); pg.wait_for_selector(".datas")
    assert "Tema claro" in pg.inner_text("#tema")                          # segue o sistema (escuro)
    fundo = lambda: pg.evaluate("getComputedStyle(document.body).backgroundColor")
    escuro = fundo()
    pg.click("#tema")
    assert pg.evaluate("document.documentElement.dataset.tema") == "claro" and fundo() != escuro
    pg.reload(); pg.wait_for_selector(".datas")
    assert "Tema escuro" in pg.inner_text("#tema") and fundo() != escuro   # escolha lembrada
    pg.click("#tema")
    assert fundo() == escuro
    ctx.close()
    ctx = navegador.new_context(locale="pt-BR", color_scheme="light")
    pg = ctx.new_page(); pg.goto(url); pg.wait_for_selector(".datas")
    claro = fundo(); pg.click("#tema")
    assert pg.evaluate("document.documentElement.dataset.tema") == "escuro" and fundo() != claro
    ctx.close()


def test_destaque_mostra_a_variacao_do_mes_mais_recente_igual_a_tabela(pagina):
    pagina.wait_for_selector(".destaque")
    grande = pagina.inner_text(".destaque .grande").strip()
    primeira = pagina.locator("tbody tr").first.locator("td").nth(2).inner_text().strip()
    assert grande == primeira and grande.endswith("%")
    assert pagina.locator("tbody tr").first.locator("td").nth(0).inner_text().lower().startswith(
        pagina.inner_text(".d-comp strong").lower()[:3])


def test_link_da_fonte_logo_apos_a_tabela_aponta_para_a_pagina(pagina):
    hrefs = {}
    for cod in ("ipca", "icti", "ist"):
        pagina.click(f"[data-cod={cod}]"); pagina.wait_for_selector(f"h2:has-text('({cod.upper()})')"); pagina.wait_for_selector(".fonte-l a")
        a = pagina.locator(".fonte-l a")
        assert a.count() == 1 and a.get_attribute("target") == "_blank"
        hrefs[cod] = a.get_attribute("href")
        ordem = pagina.evaluate("""() => { const t = document.querySelector('.tabela-w'), f = document.querySelector('.fonte-l');
            return !!(t.compareDocumentPosition(f) & Node.DOCUMENT_POSITION_FOLLOWING); }""")
        assert ordem, cod                                        # o link vem depois da tabela
    assert "ibge.gov.br" in hrefs["ipca"] and not hrefs["ipca"].endswith((".zip", ".xls", ".xlsx"))
    assert "ipea.gov.br" in hrefs["icti"] and not hrefs["icti"].endswith(".xlsx")
    assert "anatel" in hrefs["ist"]


# ------------------------------------------------------------------ endereços reais (subpáginas)
def test_cada_indice_tem_endereco_proprio_com_conteudo_ja_no_html(url):
    for cod, sigla in (("ipca", "IPCA"), ("icti", "ICTI"), ("ist", "IST")):
        h = urllib.request.urlopen(f"{url}{cod}/").read().decode("utf-8")      # sem JavaScript
        assert f"<title>{sigla}: variação mensal e em 12 meses" in h and f"({sigla})</h2>" in h
        assert "Competência mais recente:" in h and "Variação em 12 meses:" in h
        assert 'content="' + sigla + " de " in h
    h = urllib.request.urlopen(f"{url}calculadora/").read().decode("utf-8")
    assert "Calculadora de índice acumulado" in h
    assert "<h2>" in urllib.request.urlopen(url).read().decode("utf-8")           # a raiz também abre no IPCA


def test_trocar_de_indice_muda_o_endereco_sem_recarregar_e_o_voltar_funciona(pagina, url):
    pagina.evaluate("window.__marca = 1")
    pagina.click("button[data-cod=icti]")
    pagina.wait_for_selector("h2:has-text('(ICTI)')")
    assert pagina.url == url + "icti/" and pagina.evaluate("window.__marca") == 1       # mesma página, sem reload
    assert "ICTI" in pagina.title()
    pagina.click(".abas a[data-aba=calculadora]")
    pagina.wait_for_selector("h2:has-text('Calculadora')")
    assert pagina.url == url + "calculadora/"
    assert pagina.get_attribute(".abas a[data-aba=indices]", "href").endswith("/icti/")   # a aba lembra o índice
    pagina.go_back()
    pagina.wait_for_selector("h2:has-text('(ICTI)')")
    assert pagina.url == url + "icti/"
    pagina.go_back()
    pagina.wait_for_selector("h2:has-text('(IPCA)')")
    assert pagina.evaluate("window.__marca") == 1 and pagina.erros == []


def test_link_direto_e_recarregar_funcionam_em_cada_endereco(navegador, url):
    ctx = navegador.new_context(locale="pt-BR")
    pg = ctx.new_page()
    for rota, texto in (("ist/", "(IST)"), ("icti/", "(ICTI)"), ("calculadora/", "Calculadora")):
        pg.goto(url + rota); pg.wait_for_selector(f"main h2:has-text('{texto}')")
        pg.reload(); pg.wait_for_selector(f"main h2:has-text('{texto}')")
        assert pg.url == url + rota
    ctx.close()


def test_links_antigos_com_hash_levam_ao_endereco_novo(navegador, url):
    ctx = navegador.new_context(locale="pt-BR")
    pg = ctx.new_page()
    for antigo, novo, texto in (("#/indices/icti", "icti/", "(ICTI)"), ("#/calculadora", "calculadora/", "Calculadora"),
                                ("#/indices", "", "(IPCA)")):
        pg.goto(url + antigo); pg.wait_for_url(url + novo); pg.wait_for_selector(f"main h2:has-text('{texto}')")
    ctx.close()


def test_sitemap_e_canonico_so_com_endereco_definitivo(tmp_path):
    env = {**os.environ, "SITE_DIR": str(tmp_path / "s"), "INDICES_DATA_DIR": str(RAIZ / "data"), "SITE_URL": "https://exemplo.com.br/"}
    subprocess.run([sys.executable, str(RAIZ / "scripts" / "build_site.py")], check=True, capture_output=True, env=env)
    sm = (tmp_path / "s" / "sitemap.xml").read_text(encoding="utf-8")
    for u in ("https://exemplo.com.br/ipca/", "https://exemplo.com.br/calculadora/"):
        assert f"<loc>{u}</loc>" in sm
    assert 'rel="canonical" href="https://exemplo.com.br/icti/"' in (tmp_path / "s" / "icti" / "index.html").read_text(encoding="utf-8")
    assert "Sitemap: https://exemplo.com.br/sitemap.xml" in (tmp_path / "s" / "robots.txt").read_text(encoding="utf-8")


def test_calculadora_por_datas_especificas(pagina):
    pagina.goto(urljoin(pagina.url, "/calculadora/"))
    pagina.select_option("#c-ind", "ipca")
    assert pagina.is_visible("#fs-modo")                                      # por mês: opções de antes
    pagina.check("input[name=tipo][value=dia]")
    assert not pagina.is_visible("#fs-modo") and pagina.inner_text("#l-ini") == "Data inicial"
    pagina.fill("#c-ini", "31122024"); pagina.fill("#c-fim", "31122025"); pagina.fill("#c-val", "1.000,00")
    assert pagina.input_value("#c-ini") == "31/12/2024"                       # máscara DD/MM/AAAA
    pagina.click("button[type=submit]")
    r = pagina.inner_text("#c-res").replace("\xa0", " ")
    assert "4,26%" in r and "R$ 1.042,64" in r and "365 dias" in r and "estimativa" in r   # = jan–dez/2025 cheio
    pagina.fill("#c-ini", "15/03/2025"); pagina.fill("#c-fim", "15/03/2026"); pagina.click("button[type=submit]")
    assert "3,97%" in pagina.inner_text("#c-res")                             # difere do modo por mês (4,14%)
    pagina.fill("#c-ini", "31/02/2025"); pagina.click("button[type=submit]")
    assert "não existe" in pagina.inner_text("#c-res")
    pagina.fill("#c-ini", "20/05/2026"); pagina.fill("#c-fim", "01/01/2026"); pagina.click("button[type=submit]")
    assert "posterior" in pagina.inner_text("#c-res")
    pagina.check("input[name=tipo][value=mes]")                               # voltar ao modo mensal sem resíduos
    assert pagina.is_visible("#fs-modo") and pagina.input_value("#c-ini") == "" and pagina.get_attribute("#c-ini", "placeholder") == "MM/AAAA"
    assert pagina.erros == []
