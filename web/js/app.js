import { acumulado, acumuladoPorDias, ErroCalculo, parseDataBR, parseMesAno, rotulo, rotuloData } from './calc.js';
import { num, pct, moeda, mesNome, compLonga, dataHora, dataBr, esc } from './format.js';

const CODS = ['ipca', 'icti', 'ist'];
const S = { status: null, docs: {}, falhas: [] };
const $ = (s, r = document) => r.querySelector(s);
const main = $('#principal');
// Endereços reais: /ipca/, /icti/, /ist/ e /calculadora/. BASE = caminho da raiz do site (muda com o domínio).
const BASE = new URL(document.documentElement.dataset.raiz || '', location.href).pathname;
const urlRota = (r) => `${BASE}${r}/`;
function rotaAtual() {
  const seg = location.pathname.startsWith(BASE) ? location.pathname.slice(BASE.length).split('/')[0] : '';
  return CODS.includes(seg) ? { aba: 'indices', cod: seg } : seg === 'calculadora' ? { aba: 'calculadora' } : { aba: 'indices', cod: 'ipca' };
}
// Os hrefs do HTML são relativos (valem sem JavaScript); depois de trocar o endereço precisam ser absolutos.
$('.abas a[data-aba="calculadora"]').setAttribute('href', urlRota('calculadora'));
// Links antigos (#/indices/icti, #/calculadora) levam ao endereço novo.
(() => {
  const m = location.hash.match(/^#\/(indices|calculadora)(?:\/(\w+))?/);
  if (!m) return;
  const dest = m[1] === 'calculadora' ? 'calculadora' : CODS.includes(m[2]) ? m[2] : '';
  location.replace(dest ? urlRota(dest) : BASE);
})();

async function json(url) {
  const r = await fetch(url, { cache: 'no-cache' });
  if (!r.ok) throw new Error(`${url}: HTTP ${r.status}`);
  return r.json();
}
async function carregar() {
  const [status, ...docs] = await Promise.allSettled([json(`${BASE}data/status.json`), ...CODS.map((c) => json(`${BASE}data/${c}.json`))]);
  S.status = status.status === 'fulfilled' ? status.value : null;
  CODS.forEach((c, i) => { if (docs[i].status === 'fulfilled') S.docs[c] = docs[i].value; else S.falhas.push(c); });
}
const sinal = (x, c = 2) => (x == null ? '—' : `<span class="${x < 0 ? 'neg' : ''}">${pct(x, c)}</span>`);

// ------------------------------------------------------------------ tema (claro/escuro): segue o sistema até o usuário escolher
const temaAtual = () => document.documentElement.dataset.tema
  || (matchMedia('(prefers-color-scheme: dark)').matches ? 'escuro' : 'claro');
function pintarTema() {
  const t = temaAtual(); const b = $('#tema');
  b.textContent = t === 'escuro' ? '☀ Tema claro' : '☾ Tema escuro';
  b.setAttribute('aria-label', t === 'escuro' ? 'Mudar para o tema claro' : 'Mudar para o tema escuro');
}
$('#tema').addEventListener('click', () => {
  const novo = temaAtual() === 'escuro' ? 'claro' : 'escuro';
  document.documentElement.dataset.tema = novo;
  try { localStorage.setItem('tema', novo); } catch { /* sem armazenamento: vale só nesta visita */ }
  pintarTema();
});
pintarTema();

// ------------------------------------------------------------------ datas de atualização e de verificação
// "Dados atualizados em": última vez em que o arquivo do índice mudou de fato (competência nova ou revisão).
// "Última verificação": última consulta à fonte concluída com sucesso. Falhas são assunto interno (e-mail/alertas):
// o site nunca as mostra, para ninguém achar que os dados estão desatualizados quando não estão.
const infoInd = (c) => S.status?.indices?.[c];
const atualizadoEm = (c) => infoInd(c)?.ultima_alteracao_dados || S.docs[c]?.atualizado_em;
function verificacao(c) {
  const q = infoInd(c)?.ultima_coleta_ok; return q ? { quando: q } : null;
}
function pintarCabecalho() {
  const v = CODS.map(verificacao).filter(Boolean).sort((a, b) => b.quando.localeCompare(a.quando));
  $('#verificacao').innerHTML = v.length
    ? `Última verificação nas fontes: ${dataHora(v[0].quando)}`
    : '';
}

// ------------------------------------------------------------------ calculadora
function viewCalc() {
  return `<h2>Calculadora de índice acumulado</h2><p class="sub">Variação acumulada de um índice entre dois meses ou entre duas datas, com correção opcional de um valor. O cálculo usa a razão entre os números-índice publicados.</p>
  <form id="f-calc" class="painel" novalidate>
    <fieldset class="tipo"><legend>Como calcular</legend>
      <label class="radio"><input type="radio" name="tipo" value="mes" checked><span>Por mês<small>Usa os meses inteiros, como nos índices oficiais.</small></span></label>
      <label class="radio"><input type="radio" name="tipo" value="dia"><span>Por datas específicas (proporcional aos dias)<small>Útil para reajuste de contrato com data de aniversário no meio do mês. É uma estimativa, não um índice oficial.</small></span></label>
    </fieldset>
    <div class="form" style="margin-top:14px">
      <div><label for="c-ind">Índice</label><select id="c-ind">${CODS.map((c) => `<option value="${c}">${S.docs[c].indice.sigla} — ${esc(S.docs[c].indice.nome)}</option>`).join('')}</select></div>
      <div><label for="c-ini" id="l-ini">Mês inicial</label><input id="c-ini" inputmode="numeric" placeholder="MM/AAAA" maxlength="7" autocomplete="off" required><p class="dica" id="d-ini"></p></div>
      <div><label for="c-fim" id="l-fim">Mês final</label><input id="c-fim" inputmode="numeric" placeholder="MM/AAAA" maxlength="7" autocomplete="off" required><p class="dica" id="d-fim"></p></div>
      <div><label for="c-val">Valor a corrigir (opcional)</label><input id="c-val" inputmode="decimal" placeholder="1.000,00" autocomplete="off"></div>
    </div>
    <fieldset id="fs-modo" style="margin-top:14px"><legend>Meses considerados</legend>
      <label class="radio"><input type="radio" name="modo" value="inclusivo" checked><span>Do mês inicial ao final, inclusive<small>Soma a variação de todos os meses do período. 01/2024 a 12/2024 = variação de 2024.</small></span></label>
      <label class="radio"><input type="radio" name="modo" value="data_base"><span>Entre datas-base (reajuste contratual)<small>Índice do mês final ÷ índice do mês inicial. 01/2024 a 01/2025 = 12 meses; não inclui a variação do mês inicial.</small></span></label>
    </fieldset>
    <div style="margin-top:14px"><button class="btn" type="submit">Calcular</button> <button class="btn sec2" type="reset">Limpar</button></div>
  </form>
  <div id="c-res" aria-live="polite"></div>
  <p class="dica" style="margin-top:12px">Cada índice tem o seu próprio último mês disponível.</p>
  <details class="metodo"><summary>Como o cálculo é feito</summary>
    <p>Fator = índice do mês final ÷ índice do mês anterior ao inicial (modo “do mês inicial ao final”) ou ÷ índice do mês inicial (modo “entre datas-base”). O percentual é o fator menos 1. Variações mensais arredondadas não são compostas, o que evita acumular erro de arredondamento.</p>
    <p><strong>Por datas específicas (proporcional aos dias).</strong> Cada número-índice mensal é tratado como o nível do índice no fim do mês. Para uma data com dia <em>k</em> num mês de <em>n</em> dias, o nível é I(data) = I(mês anterior) × [I(mês) ÷ I(mês anterior)]<sup>k/n</sup>, e o fator é I(data final) ÷ I(data inicial). Contam-se os dias depois da data inicial até a final, inclusive. De um último dia de mês a outro, o resultado é igual ao dos meses inteiros. Esse critério é uma estimativa: confira no seu contrato se ele se aplica.</p>
    <ul>${CODS.filter((c) => S.docs[c]).map((c) => `<li><strong>${S.docs[c].indice.sigla}</strong> (${esc(S.docs[c].indice.orgao)}, base ${esc(S.docs[c].indice.base)}): ${esc(S.docs[c].metodologia.acumulado)} ${S.docs[c].metodologia.observacoes.map(esc).join(' ')} <a href="${esc(S.docs[c].metodologia.url)}" rel="noopener">Metodologia oficial</a></li>`).join('')}</ul></details>`;
}
function bindCalc() {
  const ind = $('#c-ind');
  const tipo = () => document.querySelector('input[name=tipo]:checked').value;
  const mascara = (el) => el.addEventListener('input', () => {
    const dia = tipo() === 'dia';
    let v = el.value.replace(/\D/g, '').slice(0, dia ? 8 : 6);
    if (dia) { if (v.length > 4) v = `${v.slice(0, 2)}/${v.slice(2, 4)}/${v.slice(4)}`; else if (v.length > 2) v = `${v.slice(0, 2)}/${v.slice(2)}`; }
    else if (v.length > 2) v = `${v.slice(0, 2)}/${v.slice(2)}`;
    el.value = v;
  });
  ['#c-ini', '#c-fim'].forEach((s) => mascara($(s)));
  const ultimoDia = (c) => { const [a, m] = c.split('-').map(Number); return `${String(new Date(Date.UTC(a, m, 0)).getUTCDate()).padStart(2, '0')}/${String(m).padStart(2, '0')}/${a}`; };
  const dicas = () => {
    const d = S.docs[ind.value]; const dia = tipo() === 'dia';
    $('#d-ini').textContent = dia ? `Disponível desde ${rotuloData(`${d.primeira_competencia}-01`)}` : `Disponível desde ${rotulo(d.primeira_competencia)}`;
    $('#d-fim').textContent = dia ? `Até ${ultimoDia(d.ultima_competencia)}` : `Até ${rotulo(d.ultima_competencia)}`;
  };
  const ajustarTipo = () => {
    const dia = tipo() === 'dia';
    $('#l-ini').textContent = dia ? 'Data inicial' : 'Mês inicial'; $('#l-fim').textContent = dia ? 'Data final' : 'Mês final';
    for (const s of ['#c-ini', '#c-fim']) { const el = $(s); el.placeholder = dia ? 'DD/MM/AAAA' : 'MM/AAAA'; el.maxLength = dia ? 10 : 7; el.value = ''; }
    $('#fs-modo').hidden = dia; $('#c-res').innerHTML = ''; dicas();
  };
  document.querySelectorAll('input[name=tipo]').forEach((r) => r.addEventListener('change', ajustarTipo));
  ind.addEventListener('change', dicas); dicas();
  $('#f-calc').addEventListener('reset', () => { $('#c-res').innerHTML = ''; setTimeout(() => { ajustarTipo(); }); });
  $('#f-calc').addEventListener('submit', (ev) => {
    ev.preventDefault(); const out = $('#c-res');
    try {
      const d = S.docs[ind.value]; const valor = $('#c-val').value.trim() || null;
      if (tipo() === 'dia') {
        const r = acumuladoPorDias(d, parseDataBR($('#c-ini').value), parseDataBR($('#c-fim').value), valor);
        const nm = Number(r.percentual);
        out.innerHTML = `<div class="res"><div class="rot">${r.indice} acumulado de ${rotuloData(r.inicio)} a ${rotuloData(r.fim)} (${r.dias} ${r.dias === 1 ? 'dia' : 'dias'}, proporcional aos dias)</div>
          <div class="grande ${nm < 0 ? 'neg' : ''}">${pct(nm)}</div>
          <dl><dt>Fator de correção</dt><dd>${num(Number(r.fator), 8)}</dd>
          ${r.valor_corrigido ? `<dt>Valor original</dt><dd>${moeda(r.valor_original)}</dd><dt>Valor corrigido</dt><dd><strong>${moeda(r.valor_corrigido)}</strong></dd>` : ''}
          <dt>Índice na data final</dt><dd>${num(r.numerador.indice, d.indice.casas_indice)} (${rotuloData(r.numerador.data)}, dia ${r.numerador.dia} de ${r.numerador.dias_no_mes} de ${rotulo(r.numerador.competencia)})</dd>
          <dt>Índice na data inicial</dt><dd>${num(r.denominador.indice, d.indice.casas_indice)} (${rotuloData(r.denominador.data)}, dia ${r.denominador.dia} de ${r.denominador.dias_no_mes} de ${rotulo(r.denominador.competencia)})</dd>
          <dt>Metodologia</dt><dd>Interpolação proporcional aos dias entre os números-índice mensais (veja “Como o cálculo é feito”). Fonte: ${esc(d.indice.orgao)}.</dd></dl>
          ${r.avisos.length ? `<ul>${r.avisos.map((a) => `<li>${esc(a)}</li>`).join('')}</ul>` : ''}</div>`;
        return;
      }
      const modo = document.querySelector('input[name=modo]:checked').value;
      const r = acumulado(d, parseMesAno($('#c-ini').value), parseMesAno($('#c-fim').value), modo, valor);
      const nm = Number(r.percentual);
      out.innerHTML = `<div class="res"><div class="rot">${r.indice} acumulado de ${rotulo(r.inicio)} a ${rotulo(r.fim)} (${r.meses} ${r.meses === 1 ? 'mês' : 'meses'} de variação)</div>
        <div class="grande ${nm < 0 ? 'neg' : ''}">${pct(nm)}</div>
        <dl><dt>Fator de correção</dt><dd>${num(Number(r.fator), 8)}</dd>
        ${r.valor_corrigido ? `<dt>Valor original</dt><dd>${moeda(r.valor_original)}</dd><dt>Valor corrigido</dt><dd><strong>${moeda(r.valor_corrigido)}</strong></dd>` : ''}
        <dt>Índice final</dt><dd>${num(r.numerador.indice, d.indice.casas_indice)} (${rotulo(r.numerador.competencia)})</dd>
        <dt>Índice de partida</dt><dd>${num(r.denominador.indice, d.indice.casas_indice)} (${rotulo(r.denominador.competencia)}${r.denominador.origem === 'base' ? ', base do índice' : ''})</dd>
        <dt>Metodologia</dt><dd>${esc(r.metodologia)} Modo: ${modo === 'inclusivo' ? 'meses do início ao fim, inclusive' : 'entre datas-base'}. Fonte: ${esc(d.indice.orgao)}.</dd></dl>
        ${r.avisos.length ? `<ul>${r.avisos.map((a) => `<li>${esc(a)}</li>`).join('')}</ul>` : ''}</div>`;
    } catch (e) {
      if (!(e instanceof ErroCalculo)) throw e;
      out.innerHTML = `<div class="res" data-s="erro" role="alert"><strong>Não foi possível calcular.</strong> ${esc(e.mensagem)}</div>`;
    }
  });
}

// ------------------------------------------------------------------ índices (séries)
function grafico(d, anos) {
  const pts = d.serie.filter((e) => e.var_12m != null);
  const sel = anos ? pts.slice(-anos * 12) : pts;
  const W = 760, H = 280, m = { l: 44, r: 12, t: 12, b: 26 };
  const ys = sel.map((e) => e.var_12m);
  const hi = Math.ceil(Math.max(...ys, 0) / 2) * 2, lo = Math.floor(Math.min(...ys, 0) / 2) * 2;
  const x = (i) => m.l + (i * (W - m.l - m.r)) / Math.max(sel.length - 1, 1);
  const y = (v) => m.t + ((hi - v) * (H - m.t - m.b)) / (hi - lo || 1);
  const passo = Math.max(2, Math.ceil((hi - lo) / 5 / 2) * 2);
  let grade = ''; for (let v = lo; v <= hi; v += passo) grade += `<line class="${v === 0 ? 'zero' : 'grade'}" x1="${m.l}" x2="${W - m.r}" y1="${y(v)}" y2="${y(v)}"/><text class="eixo" x="${m.l - 6}" y="${y(v) + 4}" text-anchor="end">${num(v, 0)}%</text>`;
  const anosEix = sel.filter((e) => e.competencia.endsWith('-01')); const salto = Math.ceil(anosEix.length / 8);
  const eixoX = anosEix.filter((_, i) => i % salto === 0).map((e) => `<text class="eixo" x="${x(sel.indexOf(e))}" y="${H - 6}" text-anchor="middle">${e.competencia.slice(0, 4)}</text>`).join('');
  const linha = sel.map((e, i) => `${i ? 'L' : 'M'}${x(i).toFixed(1)},${y(e.var_12m).toFixed(1)}`).join('');
  const area = `${linha}L${x(sel.length - 1).toFixed(1)},${y(Math.max(lo, 0)).toFixed(1)}L${x(0).toFixed(1)},${y(Math.max(lo, 0)).toFixed(1)}Z`;
  return { sel, W, H, x, svg: `<svg class="grafico" viewBox="0 0 ${W} ${H}" role="img" aria-label="Variação em 12 meses do ${d.indice.sigla}, de ${rotulo(sel[0].competencia)} a ${rotulo(sel.at(-1).competencia)}. Os valores estão na tabela abaixo.">${grade}${eixoX}<path class="area" d="${area}"/><path class="linha" d="${linha}"/><line class="cruz" id="cruz" y1="${m.t}" y2="${H - m.b}" visibility="hidden"/><circle class="ponto" id="pt" r="5" visibility="hidden"/></svg>` };
}
// Destaque da competência mais recente: variação no mês em evidência e a de 12 meses ao lado.
function destaque(d) {
  const u = d.serie[d.serie.length - 1];
  const orig = u.var_12m_origem === 'calculada' ? '<sup title="Calculada a partir dos números-índice; a fonte não publica este valor"> c</sup>' : '';
  return `<div class="destaque" aria-label="Competência mais recente">
    <div class="d-comp"><span class="rot">Competência mais recente</span><strong>${compLonga(d.ultima_competencia)}</strong></div>
    <div class="d-var"><span class="rot">Variação no mês</span><strong class="grande${u.var_mes < 0 ? ' neg' : ''}">${pct(u.var_mes, 2)}</strong></div>
    <div class="d-var"><span class="rot">Variação em 12 meses</span><strong class="med${u.var_12m < 0 ? ' neg' : ''}">${u.var_12m == null ? '—' : pct(u.var_12m, 2)}${u.var_12m == null ? '' : orig}</strong></div>
  </div>`;
}
// Link discreto para a PÁGINA da fonte que contém a planilha/tabela (não o arquivo em si).
function linkFonte(c, d) {
  const f = d.fonte || {};
  let url = f.url_oficial, rot = f.nome;
  if (c === 'ipca') { url = `${f.url_oficial}?=&t=series-historicas`; rot = 'IBGE — IPCA, séries históricas'; }
  else if (c === 'icti') { url = f.post || f.url_oficial; rot = f.post ? 'Ipea — publicação do ICTI (Carta de Conjuntura)' : 'Ipea — Carta de Conjuntura'; }
  else if (c === 'ist') { rot = 'Anatel — Valores do IST'; }
  return url ? `<p class="meta fonte-l">Fonte: <a href="${esc(url)}" rel="noopener" target="_blank">${esc(rot)}</a></p>` : '';
}
let serieEstado = { cod: 'ipca', anos: 10, ano: '' };
function viewSeries(cod) {
  if (CODS.includes(cod)) serieEstado.cod = cod;
  const c = serieEstado.cod; const d = S.docs[c]; if (!d) return '<p class="vazio">Dados indisponíveis.</p>';
  const casas = d.indice.casas_indice; const v = verificacao(c);
  const anos = [...new Set(d.serie.map((e) => e.competencia.slice(0, 4)))].reverse();
  const linhas = [...d.serie].reverse().filter((e) => !serieEstado.ano || e.competencia.startsWith(serieEstado.ano));
  return `<div class="barra"><div class="seg" role="group" aria-label="Índice">${CODS.map((x) => `<button type="button" data-cod="${x}" aria-pressed="${x === c}">${S.docs[x]?.indice.sigla ?? x.toUpperCase()}</button>`).join('')}</div></div>
  <h2>${esc(d.indice.nome)} (${d.indice.sigla})</h2>
  ${destaque(d)}
  <dl class="datas">
    <div><dt>Dados atualizados em</dt><dd>${atualizadoEm(c) ? dataBr(atualizadoEm(c)) : '—'}</dd></div>
    <div><dt>Última verificação na fonte</dt><dd>${v ? `${dataHora(v.quando)}` : '—'}</dd></div></dl>
  <section class="sec"><div class="barra"><div><label for="f-ano">Ano</label><select id="f-ano"><option value="">Todos (${d.serie.length} meses)</option>${anos.map((a) => `<option ${a === serieEstado.ano ? 'selected' : ''}>${a}</option>`).join('')}</select></div><button class="btn sec2" type="button" id="csv">Baixar CSV</button></div>
  <div class="tabela-w" tabindex="0" role="region" aria-label="Tabela de valores do ${d.indice.sigla}"><table><caption class="sr" style="position:absolute;left:-999px">Valores do ${d.indice.sigla}, do mais recente ao mais antigo</caption><thead><tr><th scope="col">Competência</th><th scope="col">Índice</th><th scope="col">Var. no mês</th><th scope="col">Var. em 12 meses</th></tr></thead><tbody>
  ${linhas.map((e) => `<tr><td>${mesNome(e.competencia).slice(0, 3)}/${e.competencia.slice(0, 4)}${e.revisoes ? `<span class="rev" title="${esc(e.revisoes.map((r) => `${dataHora(r.em)}: ${r.campo} ${r.de} → ${r.para}`).join('; '))}">revisado</span>` : ''}</td><td>${num(e.indice, casas)}</td><td>${sinal(e.var_mes)}</td><td>${e.var_12m == null ? '—' : sinal(e.var_12m)}${e.var_12m_origem === 'calculada' ? '<sup title="Calculada a partir dos números-índice; a fonte não publica este valor"> c</sup>' : ''}</td></tr>`).join('')}
  </tbody></table></div><p class="meta">“c”: variação calculada a partir dos números-índice (a fonte não a publica). “revisado”: valor já publicado foi corrigido pela fonte; passe o mouse para ver o histórico.</p>${linkFonte(c, d)}</section>
  <div class="painel sec"><div class="barra" style="margin-bottom:8px"><h3 class="tit-g">Variação em 12 meses (%)</h3>
    <div class="seg" role="group" aria-label="Período do gráfico">${[[5, '5 anos'], [10, '10 anos'], [0, 'Tudo']].map(([a, t]) => `<button type="button" data-anos="${a}" aria-pressed="${serieEstado.anos === a}">${t}</button>`).join('')}</div></div>
    <div class="gwrap" id="gw">${grafico(d, serieEstado.anos).svg}<div class="tip" id="tip" hidden></div></div>
    <p class="meta">Base: ${esc(d.indice.base)}</p></div>`;
}
function bindSeries() {
  const c = serieEstado.cod; const d = S.docs[c];
  document.querySelectorAll('[data-cod]').forEach((b) => b.addEventListener('click', () => navegar(urlRota(b.dataset.cod))));
  document.querySelectorAll('[data-anos]').forEach((b) => b.addEventListener('click', () => { serieEstado.anos = Number(b.dataset.anos); render(); }));
  $('#f-ano').addEventListener('change', (e) => { serieEstado.ano = e.target.value; render(); $('#f-ano').focus(); });
  $('#csv').addEventListener('click', () => {
    const h = 'competencia;indice;var_mes;var_12m\n'; const f = (x) => (x == null ? '' : String(x).replace('.', ','));
    const t = h + d.serie.map((e) => [e.competencia, f(e.indice), f(e.var_mes), f(e.var_12m)].join(';')).join('\n');
    const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob(['﻿' + t], { type: 'text/csv' })); a.download = `${c}.csv`; a.click();
  });
  const g = grafico(d, serieEstado.anos); const svg = $('#gw svg'); const tip = $('#tip');
  const mover = (ev) => {
    const r = svg.getBoundingClientRect(); const px = ((ev.clientX - r.left) / r.width) * g.W;
    let i = Math.round(((px - 44) / (g.W - 56)) * (g.sel.length - 1)); i = Math.max(0, Math.min(g.sel.length - 1, i));
    const e = g.sel[i]; const cx = g.x(i);
    const vals = g.sel.map((s) => s.var_12m); const hi = Math.ceil(Math.max(...vals, 0) / 2) * 2, lo = Math.floor(Math.min(...vals, 0) / 2) * 2;
    const cy = 12 + ((hi - e.var_12m) * (280 - 12 - 26)) / (hi - lo || 1);
    $('#cruz').setAttribute('x1', cx); $('#cruz').setAttribute('x2', cx); $('#cruz').setAttribute('visibility', 'visible');
    $('#pt').setAttribute('cx', cx); $('#pt').setAttribute('cy', cy); $('#pt').setAttribute('visibility', 'visible');
    tip.hidden = false; tip.textContent = `${rotulo(e.competencia)}: ${pct(e.var_12m)}`; tip.style.left = `${(cx / g.W) * r.width}px`; tip.style.top = `${(cy / 280) * r.height}px`;
  };
  svg.addEventListener('pointermove', mover); svg.addEventListener('pointerdown', mover);
  svg.addEventListener('pointerleave', () => { tip.hidden = true; $('#cruz').setAttribute('visibility', 'hidden'); $('#pt').setAttribute('visibility', 'hidden'); });
}


// ------------------------------------------------------------------ roteador (History API, sem recarregar a página)
function render() {
  const { aba, cod } = rotaAtual();
  document.querySelectorAll('.abas a').forEach((a) => (a.dataset.aba === aba ? a.setAttribute('aria-current', 'page') : a.removeAttribute('aria-current')));
  if (S.falhas.length === CODS.length) { main.innerHTML = '<p class="vazio" role="alert">Não foi possível carregar os dados. Tente novamente em instantes.</p>'; return; }
  if (aba === 'calculadora') { main.innerHTML = viewCalc(); bindCalc(); } else { main.innerHTML = viewSeries(cod); bindSeries(); }
  $('.abas a[data-aba="indices"]').setAttribute('href', urlRota(serieEstado.cod));
  document.title = aba === 'calculadora' ? 'Calculadora de índice acumulado — Índices Econômicos'
    : `${S.docs[serieEstado.cod]?.indice.sigla ?? 'Índices'}: variação mensal e em 12 meses — Índices Econômicos`;
}
function navegar(url) {
  if (new URL(url, location.href).pathname === location.pathname) return;
  history.pushState(null, '', url); render(); window.scrollTo(0, 0);
}
document.addEventListener('click', (ev) => {
  const a = ev.target.closest('.abas a');
  if (!a || ev.defaultPrevented || ev.button || ev.metaKey || ev.ctrlKey || ev.shiftKey || ev.altKey) return;
  ev.preventDefault(); navegar(a.getAttribute('href'));
});
window.addEventListener('popstate', () => { render(); window.scrollTo(0, 0); });
carregar().then(() => { pintarCabecalho(); render(); });
