// Formatação pt-BR (números, percentuais, datas no fuso de Maceió).
const FUSO = 'America/Maceio';
const nf = {};
export function num(x, casas = 2) {
  if (x === null || x === undefined || Number.isNaN(x)) return '—';
  nf[casas] ??= new Intl.NumberFormat('pt-BR', { minimumFractionDigits: casas, maximumFractionDigits: casas });
  return nf[casas].format(x);
}
export const pct = (x, casas = 2) => (x === null || x === undefined ? '—' : `${num(x, casas)}%`);
export const moeda = (s) => new Intl.NumberFormat('pt-BR', { style: 'currency', currency: 'BRL' }).format(Number(s));
export const MESES = ['janeiro', 'fevereiro', 'março', 'abril', 'maio', 'junho', 'julho', 'agosto', 'setembro', 'outubro', 'novembro', 'dezembro'];
export const mesNome = (c) => MESES[Number(c.slice(5)) - 1];
export const compLonga = (c) => `${mesNome(c)} de ${c.slice(0, 4)}`;
const dh = new Intl.DateTimeFormat('pt-BR', { timeZone: FUSO, day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit' });
export function dataHora(iso) {
  if (!iso) return '—';
  return dh.format(new Date(iso)).replace(',', '');
}
const d0 = new Intl.DateTimeFormat('pt-BR', { timeZone: FUSO, day: '2-digit', month: '2-digit', year: 'numeric' });
export const dataBr = (iso) => (iso ? d0.format(new Date(iso)) : '—');
export const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
