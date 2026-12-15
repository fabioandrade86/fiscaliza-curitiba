{
const D = {};
const ARQ = ['meta', 'politicos', 'proposicoes', 'bairros', 'gastos', 'votacoes', 'prefeitura', 'historico', 'emendas', 'status'];
const app = document.getElementById('app');
const dica = document.getElementById('dica');

/* ------------------------------------------------------------ utilidades */
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const nf = new Intl.NumberFormat('pt-BR');
const nf1 = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 1, minimumFractionDigits: 1 });
const brl = v => {
  v = Number(v) || 0; const a = Math.abs(v);
  if (a >= 1e9) return `R$ ${nf1.format(v / 1e9)} bi`;
  if (a >= 1e6) return `R$ ${nf1.format(v / 1e6)} mi`;
  if (a >= 1e3) return `R$ ${nf1.format(v / 1e3)} mil`;
  return `R$ ${nf.format(Math.round(v))}`;
};
const brlCheio = v => (Number(v) || 0).toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' });
const pct = (a, b) => b ? `${nf1.format(100 * a / b)}%` : '–';
const slug = s => String(s).normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');
const dataBR = d => d ? d.slice(0, 10).split('-').reverse().join('/') : '';
const guardar = (k, v) => { try { localStorage.setItem('olho-' + k, v); } catch (e) { /* sem armazenamento */ } };
const lembrar = (k, p) => { try { return localStorage.getItem('olho-' + k) || p; } catch (e) { return p; } };

const ESFERA_COR = { vereador: 'var(--cwb)', prefeito: 'var(--cwb)', estadual: 'var(--pr)', governador: 'var(--pr)', federal: 'var(--br)', senado: 'var(--br)' };
const CARGO_NOME = { vereador: 'Vereadores (2024)', prefeito: 'Prefeito (2024)', deputado_estadual: 'Deputados estaduais (2022)',
  deputado_federal: 'Deputados federais (2022)', senador: 'Senador (2022)', governador: 'Governador (2022)' };

const vazio = txt => `<div class="vazio">${txt}</div>`;
const iniciais = n => String(n).split(/\s+/).filter(w => w.length > 2 || /^[A-Z]/.test(w)).slice(0, 2).map(w => w[0]).join('').toUpperCase();
const avatar = p => `<span class="ava" style="--c:${ESFERA_COR[p.esfera] || '#555'};color:${['federal', 'senado'].includes(p.esfera) ? '#2b2200' : '#fff'}">${p.foto ? `<img src="${esc(p.foto)}" alt="" loading="lazy" onerror="this.remove()">` : ''}${esc(iniciais(p.nome))}</span>`;
const pol = id => D.porId[id];
const linkPol = id => { const p = pol(id); return p ? `<a href="#p-${esc(p.id)}">${esc(p.nome)}</a> <small class="meta">${esc(p.partido)}</small>` : esc(id); };

/* barras horizontais: itens [{r, v, s?, h?, d?, tip?}] */
function barras(itens, fmt = brl, max) {
  if (!itens.length) return vazio('Sem dados para mostrar.');
  max = max || Math.max(...itens.map(i => Math.max(...[].concat(i.v)))) || 1;
  return itens.map(i => {
    const vs = [].concat(i.v);
    const rot = i.h ? `<a href="${esc(i.h)}">${esc(i.r)}</a>` : esc(i.r);
    const tr = vs.map((v, k) => `<i class="${vs.length > 1 ? 's' + (k + 4 - vs.length) : (i.d ? 'd' : '')}" style="width:${(100 * v / max).toFixed(2)}%" data-tip="${esc(i.r)}: ${esc((i.nomes ? i.nomes[k] + ' ' : '') + fmt(v))}"></i>`).join('');
    return `<div class="bar"><span class="r" title="${esc(i.r)}">${rot}${i.s ? ` <small class="meta">${esc(i.s)}</small>` : ''}</span><span class="t">${tr}</span><span class="v">${esc(fmt(vs[vs.length - 1]))}</span></div>`;
  }).join('');
}
const legenda = nomes => `<div class="leg">${nomes.map((n, k) => `<span style="--c:var(--b${k + 4 - nomes.length})">${esc(n)}</span>`).join('')}</div>`;

/* linha em SVG, desenhada na largura real; pontos [{x: rótulo, y: valor}] */
const linhas = [];
function linha(id, pontos, fmt = brl) {
  linhas.push({ id, pontos, fmt });
  return `<svg class="linha" id="${id}" role="img" aria-label="Gráfico de linha"></svg>`;
}
function desenharLinhas() {
  for (const l of linhas) {
    const svg = document.getElementById(l.id); if (!svg) continue;
    const W = svg.clientWidth, H = 220, m = { l: 8, r: 8, t: 16, b: 26 };
    const ys = l.pontos.map(p => p.y), max = Math.max(...ys, 1);
    const x = i => m.l + (W - m.l - m.r) * (l.pontos.length > 1 ? i / (l.pontos.length - 1) : .5);
    const y = v => H - m.b - (H - m.t - m.b) * v / max;
    const d = l.pontos.map((p, i) => `${i ? 'L' : 'M'}${x(i).toFixed(1)},${y(p.y).toFixed(1)}`).join('');
    const passo = Math.ceil(l.pontos.length / Math.max(2, Math.floor(W / 70)));
    svg.setAttribute('viewBox', `0 0 ${W} ${H}`);
    svg.innerHTML = `<line x1="${m.l}" x2="${W - m.r}" y1="${H - m.b}" y2="${H - m.b}" stroke="var(--line)"/>` +
      `<path d="${d}" fill="none" stroke="var(--pr)" stroke-width="2"/>` +
      l.pontos.map((p, i) => `<circle cx="${x(i)}" cy="${y(p.y)}" r="4" fill="var(--pr)" stroke="var(--bg)" stroke-width="2"/>` +
        `<rect x="${x(i) - 14}" y="0" width="28" height="${H}" fill="transparent" data-tip="${esc(p.x)}: ${esc(l.fmt(p.y))}"/>` +
        (i % passo === 0 || i === l.pontos.length - 1 ? `<text x="${x(i)}" y="${H - 6}" text-anchor="${i === 0 ? 'start' : i === l.pontos.length - 1 ? 'end' : 'middle'}">${esc(p.x)}</text>` : '')).join('') +
      `<text x="${W - m.r}" y="${y(ys[ys.length - 1]) - 10}" text-anchor="end" style="fill:var(--ink);font-weight:700">${esc(l.fmt(ys[ys.length - 1]))}</text>`;
  }
}
const ro = new ResizeObserver(() => desenharLinhas());
ro.observe(document.body);

document.addEventListener('click', e => {
  const t = e.target.closest && e.target.closest('[data-tip]');
  if (!t || matchMedia('(hover: hover)').matches) return;
  dica.textContent = t.dataset.tip; dica.style.display = 'block';
  const r = t.getBoundingClientRect();
  dica.style.left = Math.max(8, Math.min(r.left, innerWidth - dica.offsetWidth - 8)) + 'px';
  dica.style.top = (r.bottom + 8) + 'px';
  clearTimeout(dica.t); dica.t = setTimeout(() => { dica.style.display = 'none'; }, 2500);
});
document.addEventListener('mousemove', e => {
  const t = e.target.closest && e.target.closest('[data-tip]');
  if (!t) { dica.style.display = 'none'; return; }
  dica.textContent = t.dataset.tip; dica.style.display = 'block';
  dica.style.left = Math.min(e.clientX + 14, innerWidth - dica.offsetWidth - 8) + 'px';
  dica.style.top = (e.clientY + 16) + 'px';
});

/* ------------------------------------------------------------ dados derivados */
function preparar() {
  D.politicos = D.politicos || [];
  D.proposicoes = D.proposicoes || [];
  D.porId = Object.fromEntries(D.politicos.map(p => [p.id, p]));
  D.bairrosLista = (D.meta && D.meta.bairros) || [];
  D.temas = (D.meta && D.meta.temas) || {};
  D.esferas = (D.meta && D.meta.esferas) || {};
  D.partidos = [...new Set(D.politicos.map(p => p.partido).filter(Boolean))].sort();
  D.hist = D.historico || {};
}
function bairroDados(b) { return ((D.bairros || {}).bairros || {})[b] || {}; }
function candidato(sq) { return ((D.bairros || {}).candidatos || {})[sq] || {}; }
function maisVotados(bairro, n = 5) {
  const ids = new Set();
  for (const cargo of Object.values(bairroDados(bairro))) {
    cargo.top.slice(0, n).forEach(t => { const c = candidato(t.sq); if (c.pid) ids.add(c.pid); });
  }
  return ids;
}
const temVotos = () => D.bairros && Object.keys(D.bairros.anos || {}).length > 0;

/* ------------------------------------------------------------ telas */
function mapaLinhas() {
  const est = [['curitiba', 'Dinheiro de Curitiba', 'Prefeitura e Câmara', 'var(--cwb)'], ['bairros', 'Seu bairro', 'os 75 bairros', 'var(--cwb)'],
    ['projetos', 'Projetos', 'por tema e autor', 'var(--pr)'], ['politicos', 'Políticos', 'um a um', 'var(--pr)'],
    ['estado', 'Paraná e Brasília', 'Estado, Câmara e Senado', 'var(--br)'], ['fontes', 'Fontes', 'de onde vem cada número', 'var(--br)']];
  return `<ol class="mapa" aria-label="Seções do painel">${est.map(e => `<li style="--c:${e[3]}"><a href="#${e[0]}">${esc(e[1])}<small>${esc(e[2])}</small></a></li>`).join('')}</ol>`;
}

function avisos() {
  const a = (D.status && D.status.avisos) || [];
  return a.length ? `<div class="aviso">${a.map(esc).join('<br>')}</div>` : '';
}

function telaInicio() {
  const cwb = D.hist.curitiba || {};
  const anos = Object.keys(cwb).sort();
  const ult = anos[anos.length - 1], pri = anos[0];
  const soma = a => Object.values(cwb[a] || {}).reduce((s, f) => s + (f.empenhado || 0), 0);
  let titulo = 'Acompanhe o dinheiro e os políticos de Curitiba';
  let kpis = '', grafico = vazio('O histórico de gastos aparece depois da primeira coleta do Tesouro Nacional.');
  const pc = (D.hist.parcial || {}).curitiba;
  const kpiParcial = pc && pc.total ? `<div class="kpi g"><big>${brl(pc.total.empenhado)}</big><small>empenhado em ${esc(pc.ano)} até ${esc(pc.ate)} (${pct(pc.total.empenhado, pc.total.dotacao)} do orçamento)</small></div>` : '';
  if (ult) {
    const tot = soma(ult), sau = (cwb[ult]['Saúde'] || {}).empenhado || 0, edu = (cwb[ult]['Educação'] || {}).empenhado || 0;
    titulo = `Curitiba empenhou ${brl(tot)} em ${ult}, e a saúde ficou com ${pct(sau, tot)}`;
    kpis = `<div class="kpis">
      <div class="kpi r"><big>${brl(tot)}</big><small>despesa empenhada em ${ult}${pri !== ult ? `, ${soma(pri) ? (tot > soma(pri) ? '+' : '') + pct(tot - soma(pri), soma(pri)) : ''} desde ${pri}` : ''}</small></div>
      <div class="kpi b"><big>${brl(sau)}</big><small>saúde em ${ult}</small></div>
      <div class="kpi a"><big>${brl(edu)}</big><small>educação em ${ult}</small></div>
      ${kpiParcial || `<div class="kpi g"><big>${nf.format(D.politicos.length)}</big><small>políticos acompanhados, da Câmara Municipal ao Senado</small></div>`}</div>`;
    const top = Object.keys(cwb[ult]).slice(0, 8);
    grafico = `<h2>Onde a Prefeitura mais gasta</h2><p class="meta">Despesa empenhada por área (função de governo), valores de cada ano. Fonte: Tesouro Nacional, SICONFI, Declaração de Contas Anuais.</p>
      ${legenda(anos)}${barras(top.map(f => ({ r: f, v: anos.map(a => (cwb[a][f] || {}).empenhado || 0), nomes: anos })))}
      <p><a href="#curitiba">Ver todas as áreas e o dinheiro do ano atual</a></p>`;
  }
  const b = lembrar('bairro', 'Barreirinha');
  return `<section class="hero"><div class="w"><h1>${esc(titulo)}</h1>
    <p>Prefeitura, Câmara Municipal, Assembleia, deputados federais e senadores do Paraná num só lugar, com destaque para Curitiba e seus 75 bairros.</p>
    ${mapaLinhas()}</div></section>
  <div class="w">${avisos()}${kpis}
  <div class="lado"><div>${grafico}</div><div><h2>Seu bairro</h2><p>Veja quem foi mais votado, o que se propõe e quais obras citam o bairro.</p>
  <div class="filtros"><label>Bairro<select id="irBairro">${D.bairrosLista.map(x => `<option ${x === b ? 'selected' : ''}>${esc(x)}</option>`).join('')}</select></label>
   <button id="btBairro">Abrir bairro</button></div></div></div></div>`;
}

function telaCuritiba() {
  const cwb = D.hist.curitiba || {}, anos = Object.keys(cwb).sort();
  const pf = D.prefeitura || {}, anosP = Object.keys(pf.anos || {}).sort(), atual = anosP[anosP.length - 1];
  const vereadores = D.politicos.filter(p => p.esfera === 'vereador').sort((a, b) => (b.votos2024 || 0) - (a.votos2024 || 0));
  const prefeito = D.politicos.find(p => p.esfera === 'prefeito');
  let h = `<div class="w"><h1>Curitiba</h1>`;
  if (prefeito) h += `<p>${avatar(prefeito)} Prefeito <a href="#p-${esc(prefeito.id)}"><b>${esc(prefeito.nome)}</b></a> (${esc(prefeito.partido)}), mandato ${esc(prefeito.mandato || '')}.</p>`;
  h += `<h2>Dinheiro do ano em curso</h2>`;
  if (atual) {
    const a = pf.anos[atual], t = a.total || {};
    h += `<p class="meta">Posição em ${dataBR(a.data)}. Fonte: Prefeitura de Curitiba, saldos orçamentários (dados abertos).</p>
    <div class="kpis"><div class="kpi"><big>${brl(t.orcadoAtualizado)}</big><small>orçamento atualizado</small></div>
    <div class="kpi b"><big>${brl(t.empenhado)}</big><small>empenhado (${pct(t.empenhado, t.orcadoAtualizado)} do orçamento)</small></div>
    <div class="kpi g"><big>${brl(t.pago)}</big><small>pago</small></div>
    ${a.camaraMunicipal && a.camaraMunicipal.empenhado ? `<div class="kpi r"><big>${brl(a.camaraMunicipal.empenhado)}</big><small>empenhado pela Câmara Municipal</small></div>` : ''}</div>`;
    const mens = (pf.mensal || {})[atual] || [];
    if (mens.length > 1) h += `<h3>Quanto já foi pago no ano, mês a mês</h3>${linha('lnPago', mens.map(m => ({ x: dataBR(m.data).slice(3), y: m.pago })))}`;
    h += `<div class="cols"><div><h3>Por área</h3>${barras(Object.entries(a.porFuncao || {}).slice(0, 12).map(([r, v]) => ({ r, v: v.empenhado })))}</div>
      <div><h3>Por secretaria ou órgão</h3>${barras(Object.entries(a.porOrgao || {}).slice(0, 12).map(([r, v]) => ({ r, v: v.empenhado })))}</div></div>`;
    const inv = a.investimentos || [];
    const bsel = lembrar('bairroObras', '');
    const lista = bsel ? inv.filter(o => o.bairros.includes(bsel)) : inv;
    h += `<h3>Obras e investimentos</h3><p class="meta">Ações do grupo "investimentos". Quando o nome da ação cita um bairro, ele aparece aqui.</p>
    <div class="filtros"><label>Bairro citado<select id="selObras"><option value="">Todos</option>${D.bairrosLista.map(x => `<option ${x === bsel ? 'selected' : ''}>${esc(x)}</option>`).join('')}</select></label></div>
    ${lista.length ? `<div class="scroll"><table class="stack"><thead><tr><th>Ação</th><th>Órgão</th><th>Orçado</th><th>Empenhado</th><th>Pago</th></tr></thead><tbody>
    ${lista.slice(0, 60).map(o => `<tr><td>${esc(o.acao)}${o.bairros.map(b => ` <span class="tag">${esc(b)}</span>`).join('')}</td><td>${esc(o.orgao)}</td><td class="n">${brl(o.orcadoAtualizado)}</td><td class="n">${brl(o.empenhado)}</td><td class="n">${brl(o.pago)}</td></tr>`).join('')}
    </tbody></table></div>` : vazio(bsel ? `Nenhuma ação de investimento cita ${esc(bsel)} no nome.` : 'Sem ações de investimento na última posição.')}`;
  } else if ((D.hist.parcial || {}).curitiba) {
    const pc = D.hist.parcial.curitiba, t = pc.total || {}, fs = Object.entries(pc.porFuncao || {});
    h += `<p class="meta">Acumulado de ${esc(pc.ano)} até ${esc(pc.ate)} (${pc.bimestre}º bimestre), sem as despesas entre órgãos da própria Prefeitura. Fonte: Tesouro Nacional, SICONFI, Relatório Resumido da Execução Orçamentária.</p>
    <div class="kpis"><div class="kpi"><big>${brl(t.dotacao)}</big><small>orçamento atualizado de ${esc(pc.ano)}</small></div>
    <div class="kpi b"><big>${brl(t.empenhado)}</big><small>empenhado até ${esc(pc.ate)} (${pct(t.empenhado, t.dotacao)} do orçamento)</small></div>
    <div class="kpi g"><big>${brl(t.liquidado)}</big><small>liquidado até ${esc(pc.ate)}, serviço ou compra já entregue</small></div></div>
    ${fs.length ? `<h3>Por área</h3>${barras(fs.slice(0, 14).map(([r, v]) => ({ r, v: v.empenhado || 0 })))}` : vazio('A divisão por área, órgão e obra de ' + esc(pc.ano) + ' chega na primeira coleta automática.')}`;
  } else {
    h += vazio('Os saldos do orçamento deste ano (orçado, empenhado e pago, por área, órgão e obra) chegam na primeira coleta automática, que lê os arquivos mensais da Prefeitura.');
  }
  if (anos.length) {
    const funcs = Object.keys(cwb[anos[anos.length - 1]]);
    h += `<h2>Histórico por área</h2><p class="meta">Despesa empenhada por função de governo. Fonte: Tesouro Nacional, SICONFI (DCA Anexo I-E).</p>
    ${legenda(anos)}${barras(funcs.map(f => ({ r: f, v: anos.map(a => (cwb[a][f] || {}).empenhado || 0), nomes: anos })))}`;
    const tabAnos = anos.map(a => [a, Object.values(cwb[a]).reduce((s, f) => s + (f.empenhado || 0), 0), Object.values(cwb[a]).reduce((s, f) => s + (f.pago || 0), 0)]);
    h += `<details><summary>Ver em tabela</summary><table><thead><tr><th>Ano</th><th>Empenhado</th><th>Pago</th></tr></thead><tbody>${tabAnos.map(t => `<tr><td>${t[0]}</td><td class="n">${brlCheio(t[1])}</td><td class="n">${brlCheio(t[2])}</td></tr>`).join('')}</tbody></table></details>`;
  }
  h += `<h2>Vereadores</h2><p class="aviso">${esc((D.status || {}).avisoVereadores || '')}</p>
  <p class="meta">Votos de 2024 na cidade inteira. Os projetos e indicações de cada vereador dependem da Câmara Municipal, que hoje bloqueia leitura automática; veja <a href="#fontes">Fontes</a>.</p>
  <div class="grid">${vereadores.map(cartao).join('')}</div></div>`;
  return h;
}

function cartao(p) {
  const extra = p.esfera === 'vereador' ? `${nf.format(p.votos2024 || 0)} votos em 2024` : (p.nProposicoes ? `${nf.format(p.nProposicoes)} proposições` : esc(p.cargo));
  return `<a class="card" href="#p-${esc(p.id)}">${avatar(p)}<span><b>${esc(p.nome)}</b><br><small>${esc(p.partido)} · ${extra}${p.situacao ? ' · ' + esc(p.situacao.split('(')[0]) : ''}</small></span></a>`;
}

function telaBairros(sel) {
  const b = sel || lembrar('bairro', 'Barreirinha');
  guardar('bairro', b);
  const dados = bairroDados(b);
  const props = D.proposicoes.filter(p => p.b.includes(b));
  const obras = (((D.prefeitura || {}).anos || {})[Object.keys((D.prefeitura || {}).anos || {}).sort().pop()] || {}).investimentos || [];
  const obrasB = obras.filter(o => o.bairros.includes(b));
  let h = `<div class="w"><h1>${esc(b)}</h1>
  <div class="filtros"><label>Bairro<select id="selBairro">${D.bairrosLista.map(x => `<option ${x === b ? 'selected' : ''}>${esc(x)}</option>`).join('')}</select></label></div>
  <p>Vereadores e deputados são eleitos pela cidade ou pelo estado inteiro, não por bairro. Por isso o painel soma os votos de cada seção eleitoral pelo bairro do local de votação (a escola onde se vota) e mostra quem foi mais votado aqui.</p>`;
  if (!temVotos()) {
    h += vazio('Os votos por bairro chegam quando a coleta do TSE rodar (é um arquivo grande, roda sob demanda no GitHub). Depois disso esta página mostra os mais votados para vereador, prefeito, deputados e senador, com partido e situação.');
  } else {
    const cargos = ['vereador', 'prefeito', 'deputado_estadual', 'deputado_federal', 'senador', 'governador'].filter(c => dados[c]);
    if (!cargos.length) h += vazio('Nenhum local de votação deste bairro foi identificado nos dados do TSE.');
    h += `<div class="cols">${cargos.map(c => {
      const d = dados[c];
      return `<div><h3>${esc(CARGO_NOME[c] || c)}</h3><p class="meta">${nf.format(d.total)} votos válidos nominais no bairro</p>${barras(d.top.slice(0, c === 'vereador' || c.startsWith('deputado') ? 10 : 4).map(t => {
        const cd = candidato(t.sq);
        return { r: cd.nome || t.sq, s: `${cd.partido || ''}${cd.eleito ? ' · eleito' : ''}`, v: t.votos, h: cd.pid ? `#p-${cd.pid}` : '', d: cd.eleito, tip: '' };
      }), v => `${nf.format(v)} votos`)}</div>`;
    }).join('')}</div><p class="meta">Barra verde: candidato eleito. Fonte: TSE, votação por seção e locais de votação.</p>`;
  }
  h += `<h2>Projetos que citam ${esc(b)}</h2>`;
  h += props.length ? `${props.slice(0, 15).map(itemProp).join('')}<p><a href="#projetos" data-bairro="${esc(b)}" class="irProj">Ver todos e filtrar por tema</a></p>`
    : vazio(D.proposicoes.length ? `Nenhuma proposição coletada cita ${esc(b)} no texto.` : 'As proposições chegam na primeira coleta. Indicações de vereadores dependem da Câmara Municipal (veja Fontes).');
  h += `<h2>Obras da Prefeitura que citam ${esc(b)}</h2>` + (obrasB.length ? barras(obrasB.slice(0, 15).map(o => ({ r: o.acao, s: o.orgao, v: o.empenhado })))
    : vazio(obras.length ? 'Nenhuma ação de investimento deste ano cita o bairro no nome.' : 'As obras chegam na primeira coleta dos saldos da Prefeitura.'));
  return h + '</div>';
}

function itemProp(p) {
  const aut = p.a.length ? p.a.map(linkPol).join(', ') : esc(p.at || '');
  return `<div class="item"><span class="tag dot" style="--c:${ESFERA_COR[p.e] || '#777'}">${esc(D.esferas[p.e] || p.e)}</span>
   <b>${esc(p.t)} ${esc(p.n)}</b> <small class="meta">${dataBR(p.d)}${p.s ? ' · ' + esc(p.s) : ''}</small>
   <p>${esc(p.em)}</p><small class="meta">${aut}</small> ${p.tm.map(t => `<span class="tag">${esc(D.temas[t] || t)}</span>`).join('')}${p.b.map(x => `<span class="tag">${esc(x)}</span>`).join('')}
   ${p.u ? ` <a href="${esc(p.u)}" rel="noopener">fonte</a>` : ''}</div>`;
}

const F = { q: '', tema: '', esfera: '', partido: '', politico: '', bairro: '', votadoEm: '', cwb: false, n: 40 };
function filtrar() {
  const votados = F.votadoEm ? maisVotados(F.votadoEm) : null;
  const q = slug(F.q);
  return D.proposicoes.filter(p => (!F.tema || p.tm.includes(F.tema)) && (!F.esfera || p.e === F.esfera) && (!F.bairro || p.b.includes(F.bairro)) &&
    (!F.cwb || p.cwb) && (!F.politico || p.a.includes(F.politico)) && (!F.partido || p.a.some(a => (pol(a) || {}).partido === F.partido)) &&
    (!votados || p.a.some(a => votados.has(a))) && (!q || slug(`${p.em} ${p.t} ${p.n}`).includes(q)));
}
function telaProjetos() {
  const opt = (lista, v) => lista.map(([k, n]) => `<option value="${esc(k)}" ${k === v ? 'selected' : ''}>${esc(n)}</option>`).join('');
  const pols = D.politicos.filter(p => p.esfera !== 'prefeito' && p.esfera !== 'governador').sort((a, b) => a.nome.localeCompare(b.nome));
  return `<div class="w"><h1>Projetos e propostas</h1>
  <p>Projetos de lei, emendas à constituição, decretos legislativos e outras proposições dos deputados federais e senadores do Paraná e da Assembleia Legislativa, com o tema detectado pelo texto da ementa.</p>
  <form class="filtros" id="fProj" onsubmit="return false">
   <label>Buscar no texto<input type="search" id="fq" value="${esc(F.q)}" placeholder="ex.: creche, ônibus, UPA"></label>
   <label>Tema<select id="ftema"><option value="">Todos</option>${opt(Object.entries(D.temas), F.tema)}</select></label>
   <label>Esfera<select id="fesfera"><option value="">Todas</option>${opt(Object.entries(D.esferas).filter(([k]) => !['prefeito', 'governador'].includes(k)), F.esfera)}</select></label>
   <label>Partido<select id="fpartido"><option value="">Todos</option>${opt(D.partidos.map(x => [x, x]), F.partido)}</select></label>
   <label>Político<select id="fpolitico"><option value="">Todos</option>${opt(pols.map(p => [p.id, `${p.nome} (${p.partido})`]), F.politico)}</select></label>
   <label>Bairro citado<select id="fbairro"><option value="">Qualquer</option>${opt(D.bairrosLista.map(x => [x, x]), F.bairro)}</select></label>
   <label>Autor entre os mais votados no bairro<select id="fvotado"><option value="">Não filtrar</option>${opt(D.bairrosLista.map(x => [x, x]), F.votadoEm)}</select></label>
   <label class="ck"><input type="checkbox" id="fcwb" ${F.cwb ? 'checked' : ''}> Só o que cita Curitiba</label>
  </form><div id="resProj"></div></div>`;
}
function resultadoProjetos() {
  const el = document.getElementById('resProj'); if (!el) return;
  if (!D.proposicoes.length) { el.innerHTML = vazio('As proposições chegam na primeira coleta automática (Câmara dos Deputados, Senado e Assembleia). Os filtros já funcionam e vão se encher sozinhos.'); return; }
  const r = filtrar();
  const cont = {}; r.forEach(p => p.tm.forEach(t => { cont[t] = (cont[t] || 0) + 1; }));
  let aviso = '';
  if (F.votadoEm && !temVotos()) aviso = `<div class="aviso">O filtro "mais votados no bairro" precisa dos votos do TSE, que ainda não foram coletados.</div>`;
  else if (F.votadoEm) aviso = `<div class="aviso">Autores entre os 5 mais votados em ${esc(F.votadoEm)} em cada cargo: ${[...maisVotados(F.votadoEm)].map(linkPol).join(', ') || 'nenhum ligado a um mandato atual'}.</div>`;
  el.innerHTML = `${aviso}<p><b>${nf.format(r.length)}</b> proposições encontradas.</p>
   <div class="cols"><div><h3>Por tema</h3>${barras(Object.entries(cont).sort((a, b) => b[1] - a[1]).map(([t, n]) => ({ r: D.temas[t] || t, v: n })), v => nf.format(v))}</div><div></div></div>
   ${r.slice(0, F.n).map(itemProp).join('')}${r.length > F.n ? `<p><button id="maisProj">Mostrar mais ${Math.min(40, r.length - F.n)}</button></p>` : ''}`;
}

const P = { esfera: '', partido: '', q: '' };
function telaPoliticos() {
  const chips = [['', 'Todos'], ...Object.entries(D.esferas)];
  return `<div class="w"><h1>Políticos</h1>
  <div class="chips">${chips.map(([k, n]) => `<button class="chipEsf ${P.esfera === k ? 'on' : ''}" data-k="${esc(k)}">${esc(n)}</button>`).join('')}</div>
  <form class="filtros" onsubmit="return false"><label>Nome<input type="search" id="pq" value="${esc(P.q)}"></label>
  <label>Partido<select id="ppart"><option value="">Todos</option>${D.partidos.map(x => `<option ${x === P.partido ? 'selected' : ''}>${esc(x)}</option>`).join('')}</select></label></form>
  <div id="resPol"></div></div>`;
}
function resultadoPoliticos() {
  const el = document.getElementById('resPol'); if (!el) return;
  const q = slug(P.q);
  const r = D.politicos.filter(p => (!P.esfera || p.esfera === P.esfera) && (!P.partido || p.partido === P.partido) && (!q || slug(p.nome).includes(q)));
  const part = {}; r.forEach(p => { part[p.partido] = (part[p.partido] || 0) + 1; });
  el.innerHTML = `<p>${nf.format(r.length)} políticos</p><div class="cols"><div><h3>Por partido</h3>${barras(Object.entries(part).sort((a, b) => b[1] - a[1]).slice(0, 12).map(([k, v]) => ({ r: k, v })), v => nf.format(v))}</div><div></div></div>
   <div class="grid">${r.map(cartao).join('')}</div>`;
}

function telaPolitico(id) {
  const p = pol(id);
  if (!p) return `<div class="w"><h1>Político não encontrado</h1><p><a href="#politicos">Voltar à lista</a></p></div>`;
  const props = D.proposicoes.filter(x => x.a.includes(id));
  const g = (D.gastos || {})[id];
  const vots = (D.votacoes || []).filter(v => v.votos[id]);
  let h = `<div class="w"><p><a href="#politicos">Políticos</a></p><h1>${avatar(p)} ${esc(p.nome)}</h1>
  <p>${esc(p.cargo)} · ${esc(p.partido)}${p.esfera === 'vereador' ? ' (partido na eleição de 2024)' : ''}${p.mandato ? ' · mandato ' + esc(p.mandato) : ''}${p.observacao ? ' · ' + esc(p.observacao) : ''}
  ${p.fonte ? ` · <a href="${esc(p.fonte)}" rel="noopener">página oficial</a>` : ''}</p>
  ${p.situacao ? `<div class="aviso">${esc(p.situacao)}</div>` : ''}
  <div class="kpis">${p.votos2024 ? `<div class="kpi r"><big>${nf.format(p.votos2024)}</big><small>votos em 2024</small></div>` : ''}
  <div class="kpi b"><big>${nf.format(props.length)}</big><small>proposições de autoria coletadas</small></div>
  ${p.gastoUltimoAno ? `<div class="kpi a"><big>${brl(p.gastoUltimoAno.total)}</big><small>${esc(g ? g.tipo : 'gastos')} em ${esc(p.gastoUltimoAno.ano)}</small></div>` : ''}
  ${vots.length ? `<div class="kpi g"><big>${nf.format(vots.length)}</big><small>votações nominais no plenário</small></div>` : ''}</div>`;
  if (p.esfera === 'vereador') h += `<div class="aviso">Projetos, indicações e votos de vereadores dependem da Câmara Municipal de Curitiba, que hoje bloqueia a leitura automática do site. Dá para importar uma planilha manualmente (veja Fontes).</div>`;
  h += `<div class="cols"><div><h3>Temas das proposições</h3>${p.temas && Object.keys(p.temas).length ? barras(Object.entries(p.temas).map(([t, n]) => ({ r: D.temas[t] || t, v: n })), v => nf.format(v)) : vazio('Sem proposições coletadas ainda.')}</div>
  <div><h3>Bairros onde foi mais votado</h3>${p.bairrosFortes && p.bairrosFortes.length ? barras(p.bairrosFortes.map(([b, v]) => ({ r: b, v: v.votos, h: '#b-' + slug(b), s: `${v.posicao}º no bairro` })), v => `${nf.format(v)} votos`) : vazio(temVotos() ? 'Não aparece entre os mais votados de nenhum bairro de Curitiba.' : 'Aparece quando os votos do TSE forem coletados.')}</div></div>`;
  if (g) {
    const anos = Object.keys(g.anos).sort();
    const ult = g.anos[anos[anos.length - 1]];
    h += `<h2>${esc(g.tipo)}</h2><div class="cols"><div><h3>Por ano</h3>${barras(anos.map(a => ({ r: a, v: g.anos[a].total })))}</div>
    <div>${ult.porTipo ? `<h3>Por tipo em ${esc(anos[anos.length - 1])}</h3>${barras(Object.entries(ult.porTipo).slice(0, 8).map(([r, v]) => ({ r, v })))}` : ''}</div></div>
    ${ult.fornecedores ? `<h3>Fornecedores que mais receberam em ${esc(anos[anos.length - 1])}</h3>${barras(ult.fornecedores.map(([r, v]) => ({ r, v })))}` : ''}`;
  }
  if (vots.length) {
    h += `<h2>Como votou no plenário</h2><div class="scroll"><table class="stack"><thead><tr><th>Data</th><th>Votação</th><th>Voto</th><th>Resultado</th></tr></thead><tbody>
    ${vots.slice(0, 30).map(v => `<tr><td>${dataBR(v.data)}</td><td>${esc(v.proposicao || v.descricao)}</td><td><b>${esc(v.votos[id])}</b></td><td>${v.aprovada ? 'Aprovada' : 'Rejeitada'}</td></tr>`).join('')}</tbody></table></div>`;
  }
  h += `<h2>Proposições</h2>${props.length ? props.slice(0, 25).map(itemProp).join('') + (props.length > 25 ? `<p><a href="#projetos" class="irProj" data-politico="${esc(id)}">Ver as ${nf.format(props.length)} e filtrar</a></p>` : '') : vazio('Nenhuma proposição coletada para este nome.')}`;
  return h + '</div>';
}

function telaEstado() {
  const pr = D.hist.parana || {}, anos = Object.keys(pr).sort(), ult = anos[anos.length - 1];
  const gov = D.politicos.find(p => p.esfera === 'governador');
  const grupo = e => D.politicos.filter(p => p.esfera === e);
  const emendas = (D.emendas || []).filter(e => e.curitiba);
  let h = `<div class="w"><h1>Paraná e Brasília</h1>`;
  if (gov) h += `<p>${avatar(gov)} Governador <a href="#p-${esc(gov.id)}"><b>${esc(gov.nome)}</b></a> (${esc(gov.partido)}), mandato ${esc(gov.mandato || '')}.</p>`;
  if (ult) {
    const tot = Object.values(pr[ult]).reduce((s, f) => s + (f.empenhado || 0), 0);
    h += `<h2>O Estado empenhou ${brl(tot)} em ${ult}</h2><p class="meta">Despesa por área. Fonte: Tesouro Nacional, SICONFI (DCA Anexo I-E).</p>
    ${legenda(['Pago', 'Empenhado'])}${barras(Object.entries(pr[ult]).slice(0, 14).map(([r, v]) => ({ r, v: [v.pago || 0, v.empenhado], nomes: ['pago', 'empenhado'] })))}`;
  } else h += vazio('O gasto do Estado por área chega na primeira coleta.');
  const pp = (D.hist.parcial || {}).parana;
  if (pp && pp.total) h += `<p>Em ${esc(pp.ano)}, até ${esc(pp.ate)}, o Estado empenhou <b>${brl(pp.total.empenhado)}</b>, ${pct(pp.total.empenhado, pp.total.dotacao)} do orçamento atualizado. Fonte: SICONFI, RREO.</p>`;
  h += `<h2>Emendas federais com destino a Curitiba</h2>`;
  if (emendas.length) {
    const por = {}; emendas.forEach(e => { por[e.autor] = (por[e.autor] || 0) + e.pago; });
    h += barras(Object.entries(por).sort((a, b) => b[1] - a[1]).slice(0, 15).map(([r, v]) => ({ r, v })));
  } else h += vazio('Precisa de uma chave gratuita da API do Portal da Transparência. Quando ela estiver configurada, aparecem aqui as emendas pagas em Curitiba, por parlamentar e área.');
  for (const [e, t] of [['estadual', 'Deputados estaduais'], ['federal', 'Deputados federais do Paraná'], ['senado', 'Senadores do Paraná']]) {
    h += `<h2>${t} <small class="meta">${grupo(e).length}</small></h2><div class="grid">${grupo(e).sort((a, b) => a.nome.localeCompare(b.nome)).map(cartao).join('')}</div>`;
  }
  return h + '</div>';
}

function telaFontes() {
  const f = (D.status || {}).fontes || {};
  const NOMES = { camara_deputados: 'Câmara dos Deputados: deputados', camara_despesas: 'Câmara: cota parlamentar', camara_proposicoes: 'Câmara: proposições',
    camara_votacoes: 'Câmara: votações', senado_senadores: 'Senado: senadores', senado_materias: 'Senado: matérias', senado_ceaps: 'Senado: cota parlamentar',
    alep_deputados: 'ALEP: deputados', alep_proposicoes: 'ALEP: proposições', alep_diarias: 'ALEP: diárias', alep_verba: 'ALEP: verba de ressarcimento',
    prefeitura_saldos: 'Prefeitura: saldos orçamentários', siconfi_dca: 'Tesouro: contas anuais', siconfi_rreo: 'Tesouro: acumulado do ano (RREO)', tse_2024: 'TSE: votos de 2024', tse_2022: 'TSE: votos de 2022', emendas: 'Portal da Transparência: emendas' };
  const linhasT = Object.entries(f).map(([k, v]) => `<tr><td>${esc(NOMES[k] || k)}</td><td class="${v.ok ? 'ok' : 'erro'}">${v.ok ? 'Funcionou' : 'Não leu'}</td><td>${esc(v.mensagem)}</td><td class="n">${nf.format(v.registros || 0)}</td><td>${dataBR(v.sucesso || '') || '–'}</td></tr>`).join('');
  return `<div class="w"><h1>De onde vêm os dados</h1>${avisos()}
  <p>Atualizado em ${dataBR((D.status || {}).gerado || '')}. A coleta roda sozinha no GitHub todo dia; os votos do TSE rodam sob demanda.</p>
  ${linhasT ? `<div class="scroll"><table class="stack"><thead><tr><th>Fonte</th><th>Situação</th><th>Detalhe</th><th>Registros</th><th>Último sucesso</th></tr></thead><tbody>${linhasT}</tbody></table></div>` : vazio('A primeira coleta ainda não rodou.')}
  <h2>O que já se sabe que falta</h2>
  <div class="item"><b>Câmara Municipal de Curitiba</b><p>O portal da Câmara recusa leitura automática, o sistema de proposições (SPL) pede um código de imagem (CAPTCHA) e o portal financeiro (Eloweb) só abre com navegador. Sem isso, faltam projetos, indicações e votos dos vereadores. Dá para colocar uma planilha em <code>dados/manual/cmc_proposicoes.csv</code> (colunas data; tipo; numero; ementa; autores; situacao; url) e o painel incorpora na próxima atualização.</p></div>
  <div class="item"><b>Emendas federais</b><p>O Portal da Transparência exige uma chave gratuita, criada com conta gov.br.</p></div>
  <div class="item"><b>Verba da Assembleia</b><p>A ALEP não publica a verba de ressarcimento por deputado; o painel mostra diárias quando a API responde.</p></div>
  <h2>Como os temas são definidos</h2><p>O tema vem de palavras da ementa (por exemplo "UPA", "creche", "pavimentação"). Uma proposição pode ter mais de um tema. É uma classificação automática e pode errar em textos ambíguos.</p>
  <h2>Fontes oficiais</h2><ul>
  <li><a href="https://dadosabertos.camara.leg.br" rel="noopener">Dados abertos da Câmara dos Deputados</a></li>
  <li><a href="https://legis.senado.leg.br/dadosabertos" rel="noopener">Dados abertos do Senado</a></li>
  <li><a href="https://www.assembleia.pr.leg.br" rel="noopener">Assembleia Legislativa do Paraná</a></li>
  <li><a href="https://dadosabertos.curitiba.pr.gov.br/" rel="noopener">Dados abertos da Prefeitura de Curitiba</a> (lidos pelo <a href="http://dadosabertos.c3sl.ufpr.br/curitiba/" rel="noopener">espelho da UFPR</a>)</li>
  <li><a href="https://www.cmc.pr.gov.br/" rel="noopener">Câmara Municipal de Curitiba</a></li>
  <li><a href="https://apidatalake.tesouro.gov.br" rel="noopener">Tesouro Nacional, SICONFI</a></li>
  <li><a href="https://dadosabertos.tse.jus.br" rel="noopener">Dados abertos do TSE</a></li>
  <li><a href="https://portaldatransparencia.gov.br" rel="noopener">Portal da Transparência</a></li></ul></div>`;
}

/* ------------------------------------------------------------ roteamento */
function rota() {
  const h = (location.hash || '#inicio').slice(1);
  linhas.length = 0;
  let base = h;
  if (h.startsWith('p-')) { app.innerHTML = telaPolitico(h.slice(2)); base = 'politicos'; }
  else if (h.startsWith('b-')) { const b = D.bairrosLista.find(x => slug(x) === h.slice(2)); app.innerHTML = telaBairros(b); base = 'bairros'; }
  else {
    const T = { inicio: telaInicio, curitiba: telaCuritiba, bairros: () => telaBairros(), projetos: telaProjetos, politicos: telaPoliticos, estado: telaEstado, fontes: telaFontes };
    base = T[h] ? h : 'inicio';
    app.innerHTML = T[base]();
  }
  document.querySelectorAll('#nav a').forEach(a => a.toggleAttribute('aria-current', a.getAttribute('href') === '#' + base));
  if (base === 'projetos') resultadoProjetos();
  if (base === 'politicos' && !h.startsWith('p-')) resultadoPoliticos();
  requestAnimationFrame(desenharLinhas);
  window.scrollTo(0, 0);
}

app.addEventListener('change', e => {
  const id = e.target.id;
  if (id === 'selBairro') location.hash = 'b-' + slug(e.target.value);
  if (id === 'irBairro') guardar('bairro', e.target.value);
  if (id === 'selObras') { guardar('bairroObras', e.target.value); rota(); }
  const mapa = { ftema: 'tema', fesfera: 'esfera', fpartido: 'partido', fpolitico: 'politico', fbairro: 'bairro', fvotado: 'votadoEm' };
  if (mapa[id]) { F[mapa[id]] = e.target.value; F.n = 40; resultadoProjetos(); }
  if (id === 'fcwb') { F.cwb = e.target.checked; resultadoProjetos(); }
  if (id === 'ppart') { P.partido = e.target.value; resultadoPoliticos(); }
});
app.addEventListener('input', e => {
  if (e.target.id === 'fq') { F.q = e.target.value; F.n = 40; resultadoProjetos(); }
  if (e.target.id === 'pq') { P.q = e.target.value; resultadoPoliticos(); }
});
app.addEventListener('click', e => {
  const t = e.target;
  if (t.id === 'btBairro') location.hash = 'b-' + slug(document.getElementById('irBairro').value);
  if (t.id === 'maisProj') { F.n += 40; resultadoProjetos(); }
  if (t.classList.contains('chipEsf')) { P.esfera = t.dataset.k; document.querySelectorAll('.chipEsf').forEach(c => c.classList.toggle('on', c === t)); resultadoPoliticos(); }
  if (t.classList.contains('irProj')) { Object.assign(F, { q: '', tema: '', esfera: '', partido: '', politico: t.dataset.politico || '', bairro: t.dataset.bairro || '', votadoEm: '', cwb: false, n: 40 }); }
});
addEventListener('hashchange', rota);

(async () => {
  let feitos = 0;
  await Promise.all(ARQ.map(async n => {
    try { const r = await fetch(`data/${n}.json`); D[n] = r.ok ? await r.json() : null; } catch (e) { D[n] = null; }
    feitos++; app.innerHTML = `<div class="w"><p>Carregando os dados… ${feitos} de ${ARQ.length}</p></div>`;
  }));
  preparar();
  rota();
})();
}
