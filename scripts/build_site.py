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
(site / ".nojekyll").touch()
print(f"Site montado em {site} ({sum(1 for _ in site.rglob('*') if _.is_file())} arquivos)")
