# Roteiro (ideias aprovadas para fazer quando o responsável pedir)

Nada aqui é implementado automaticamente: cada item só começa quando o responsável autorizar.

## Novos índices (ordem sugerida)
1. INPC (IBGE) e IPCA-E (IBGE) — mesma origem do IPCA.
2. Selic e TR (Banco Central, dados abertos).
3. Depois: IGP-M, INCC e IGP-DI (FGV; verificar licença de uso dos dados antes), CDI, Poupança, salário mínimo.

## Domínio próprio
Hospedagem continua no GitHub Pages (grátis). Ao definir o domínio: configurar `SITE_URL` (sitemap, robots e canônico já
são gerados), arquivo `CNAME` e registros DNS no Registro.br (feitos pelo responsável).

## Pendências técnicas
- Repetir o teste de fontes alternativas do ICTI (Ipeadata, feed/REST do WordPress) quando o Ipea voltar a responder; depois
  apagar a branch `diagnostico-fontes`.
- Opcional: renomear internos "DAGGTIC" (nome do pacote em `pyproject.toml` e User-Agent).
