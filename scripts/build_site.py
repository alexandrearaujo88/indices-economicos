"""Monta site/ (interface + dados) para publicação no GitHub Pages ou qualquer hospedagem estática."""
import json
import os
import shutil
from pathlib import Path

raiz = Path(__file__).resolve().parents[1]
site = Path(os.environ.get("SITE_DIR", raiz / "site"))            # saída (testes usam uma pasta temporária)
dados = Path(os.environ.get("INDICES_DATA_DIR", raiz / "data"))   # dados (testes usam uma cópia determinística)
if site.exists():
    shutil.rmtree(site)
shutil.copytree(raiz / "web", site)
# Registros (logs) ficam só no repositório; o site publica apenas séries e o status resumido.
shutil.copytree(dados, site / "data", ignore=shutil.ignore_patterns("*.jsonl", "*.lock", "*.tmp", "logs"))
_st = site / "data" / "status.json"
if _st.exists():
    _d = json.loads(_st.read_text(encoding="utf-8"))
    _pub = {"indices": {}}
    for _c, _i in (_d.get("indices") or {}).items():
        _pub["indices"][_c] = {k: _i.get(k) for k in ("resultado", "ultima_tentativa", "ultima_alteracao_dados") if k in _i}
    _st.write_text(json.dumps(_pub, ensure_ascii=False, indent=1), encoding="utf-8")

# ---------------------------------------------------------------- páginas por endereço (/ipca/, /icti/, /ist/, /calculadora/)
# Cada página já traz título, descrição e o resumo da competência mais recente em HTML (útil para buscadores e
# para quem abre sem JavaScript); o JavaScript assume em seguida e a navegação continua sem recarregar.
import html
from datetime import datetime

MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro",
         "novembro", "dezembro"]
SITE_URL = os.environ.get("SITE_URL", "").rstrip("/")             # ex.: https://exemplo.com.br (opcional)
modelo = (raiz / "web" / "index.html").read_text(encoding="utf-8")
esc = lambda t: html.escape(str(t), quote=True)
pct = lambda v: "—" if v is None else f"{v:.2f}".replace(".", ",") + "%"
comp = lambda c: f"{MESES[int(c[5:7]) - 1]} de {c[:4]}"
docs = {}
for _c in ("ipca", "icti", "ist"):
    _f = site / "data" / f"{_c}.json"
    if _f.exists():
        docs[_c] = json.loads(_f.read_text(encoding="utf-8"))


def pagina(rota: str, titulo: str, descricao: str, conteudo: str, profundidade: int) -> None:
    raiz_rel = "../" * profundidade
    alvo = rota or "ipca"                                           # a raiz repete o IPCA: o canônico é /ipca/
    canon = f'\n  <link rel="canonical" href="{esc(SITE_URL + "/" + alvo + "/")}">' if SITE_URL else ""
    t = (modelo.replace("{{raiz}}", raiz_rel).replace("{{titulo}}", esc(titulo)).replace("{{descricao}}", esc(descricao))
         .replace("{{canonical}}", canon).replace("{{conteudo}}", conteudo))
    destino = site / rota / "index.html" if rota else site / "index.html"
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(t, encoding="utf-8")


def resumo_indice(c: str) -> tuple[str, str, str]:
    d = docs.get(c)
    if not d or not d.get("serie"):
        return (f"{c.upper()} — Índices Econômicos", "Consulta e cálculo de índices econômicos (IPCA, ICTI e IST).",
                '<p class="carregando">Carregando dados…</p>')
    i, u = d["indice"], d["serie"][-1]
    frase = (f"Competência mais recente: {comp(d['ultima_competencia'])}. Variação no mês: {pct(u.get('var_mes'))}. "
             f"Variação em 12 meses: {pct(u.get('var_12m'))}.")
    titulo = f"{i['sigla']}: variação mensal e em 12 meses — Índices Econômicos"
    desc = (f"{i['sigla']} de {comp(d['ultima_competencia'])}: {pct(u.get('var_mes'))} no mês e {pct(u.get('var_12m'))} "
            f"em 12 meses. Série histórica, tabela, gráfico e calculadora de variação acumulada. Fonte: {i['orgao']}.")
    corpo = (f"<h2>{esc(i['nome'])} ({esc(i['sigla'])})</h2>\n<p>{esc(frase)}</p>\n<p>{esc(i['natureza'])} "
             f"Fonte oficial: {esc(i['orgao'])}.</p>\n<p class=\"carregando\">Carregando dados…</p>")
    return titulo, desc, corpo


urls = []
for _c in ("ipca", "icti", "ist"):
    _t, _d, _b = resumo_indice(_c)
    pagina(_c, _t, _d, _b, 1)
    urls.append(_c + "/")
    if _c == "ipca":                                                # a raiz abre no IPCA (mesmo conteúdo)
        pagina("", _t, _d, _b, 0)
pagina("calculadora", "Calculadora de índice acumulado — Índices Econômicos",
       "Calculadora de variação acumulada entre dois meses para IPCA, ICTI e IST, com correção opcional de valores.",
       "<h2>Calculadora de índice acumulado</h2>\n<p>Variação acumulada de um índice entre dois meses, com correção "
       "opcional de um valor. O cálculo usa a razão entre os números-índice publicados.</p>\n"
       '<p class="carregando">Carregando dados…</p>', 1)
urls.append("calculadora/")
if SITE_URL:                                                        # sitemap só com o endereço definitivo conhecido
    hoje = datetime.now().strftime("%Y-%m-%d")
    (site / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "".join(f"  <url><loc>{esc(SITE_URL + '/' + u)}</loc><lastmod>{hoje}</lastmod></url>\n" for u in urls)
        + "</urlset>\n", encoding="utf-8")
    (site / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {SITE_URL}/sitemap.xml\n", encoding="utf-8")
(site / ".nojekyll").touch()
print(f"Site montado em {site} ({sum(1 for _ in site.rglob('*') if _.is_file())} arquivos)")
