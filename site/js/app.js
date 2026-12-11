// Alfenas em Dados: carrega dados.json e monta a página
const CORRECAO = "https://tally.so/r/o9AyjX";   // formulário de pedido de correção
const CORRECOES = [];   // correções já feitas: {data:"dd/mm/aaaa", texto:"o que mudou"}

const SAPL = "https://sapl.alfenas.mg.leg.br";
const PLURAL = {IND:"Indicações",REQ:"Requerimentos",MOC:"Moções",PLO:"Projetos de lei",PLC:"Projetos de lei complementar",PDL:"Projetos de decreto legislativo",PR:"Projetos de resolução",PELO:"Emendas à Lei Orgânica",EME:"Emendas",SUBE:"Subemendas",SUBS:"Substitutivos",RESP:"Respostas",MSG:"Mensagens",VETO:"Vetos"};
const SING = {IND:"Indicação",REQ:"Requerimento",MOC:"Moção",PLO:"Projeto de lei",PLC:"Projeto de lei complementar",PDL:"Projeto de decreto legislativo",PR:"Projeto de resolução",PELO:"Emenda à Lei Orgânica",EME:"Emenda",SUBE:"Subemenda",SUBS:"Substitutivo",RESP:"Resposta",MSG:"Mensagem",VETO:"Veto"};
const EXPLICA = {IND:"Pedido ou sugestão enviado à Prefeitura: tapar buraco, trocar lâmpada, limpar terreno. A Prefeitura decide se faz.",REQ:"Pedido de informação ou de providência a órgãos públicos.",MOC:"Manifestação da Câmara: aplauso, pesar, apoio ou repúdio.",PLO:"Proposta que pode virar lei municipal.",PLC:"Proposta de lei complementar, que regula temas previstos na Lei Orgânica.",PDL:"Usado, por exemplo, para títulos de cidadania e honrarias.",PR:"Regras e assuntos internos da Câmara.",PELO:"Mudança na Lei Orgânica, a 'constituição' da cidade.",EME:"Mudança proposta em outro projeto."};
const CHIPS = [["IND","Indicações"],["REQ","Requerimentos"],["MOC","Moções"],["PLO","Projetos de lei"],["","Tudo"]];
const PASTEIS = ["#E3F1F2","#FDEFE0","#ECEEFB","#E6F4EA","#FBEAF1","#F2EFE4","#E8F1FB","#F6ECE6"];
const TINTAS = ["#0F5E6B","#9A5414","#3D4BA8","#2C7A47","#9A3A64","#6B5E2E","#1F5F9E","#8A4B2C"];

const $ = id => document.getElementById(id);
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const dataBR = d => d ? d.slice(0,10).split("-").reverse().join("/") : "";
const MESES = ["jan","fev","mar","abr","mai","jun","jul","ago","set","out","nov","dez"];
const dataCurta = d => d ? `${+d.slice(8,10)} ${MESES[+d.slice(5,7)-1]} ${d.slice(0,4)}` : "";
const n = x => Number(x).toLocaleString("pt-BR");
const norm = s => s.normalize("NFD").replace(/[̀-ͯ]/g,"").toLowerCase();
const cor = t => `var(--${["IND","REQ","MOC","PLO","PLC","PDL","PR","PELO","EME","MSG","RESP","VETO"].includes(t) ? t : "outro"})`;
const iniciais = nome => nome.split(/\s+/).filter(p => /^[A-ZÁÉÍÓÚÂÊÔÃÕ]/.test(p)).slice(0,2).map(p => p[0]).join("") || nome[0].toUpperCase();

let D, IDX, tipo = "", autor = "", limite = 8;

// ---------- tema claro / escuro ----------
(function(){
  const btn = document.getElementById("tema-btn"); if(!btn) return;
  const aplicar = t => {
    document.documentElement.setAttribute("data-tema", t);
    btn.setAttribute("aria-checked", t === "escuro");
    document.getElementById("theme-color").setAttribute("content", t === "escuro" ? "#0F171C" : "#ffffff");
  };
  aplicar(document.documentElement.getAttribute("data-tema") || "claro");
  btn.onclick = () => {
    const t = document.documentElement.getAttribute("data-tema") === "escuro" ? "claro" : "escuro";
    aplicar(t);
    try{ localStorage.setItem("tema", t); }catch(e){}
  };
})();

let STATUS = null;
fetch("status.json", {cache:"no-cache"}).then(r => r.ok ? r.json() : null).catch(() => null)
  .then(st => { STATUS = st; return fetch("dados.json", {cache:"no-cache"}); })
  .then(r => { if(!r.ok) throw 0; return r.json(); })
  .then(d => { D = d; D.materias.forEach(m => m._t = norm(m.ementa + " " + (m.resumo || "") + " " + m.autores.join(" "))); IDX = Object.fromEntries(D.materias.map(m => [m.id, m])); iniciar(); })
  .catch(err => { console.error(err); $("pilula").textContent = "Os dados não carregaram"; $("qres").innerHTML = '<p class="falha">Recarregue a página. Se você abriu o arquivo direto do computador, rode um servidor local (veja o README).</p>'; });

function contar(t){ return D.materias.filter(m => m.tipo === t).length; }

function iniciar(){
  const coleta = (STATUS && STATUS.conferido_em) || (D.coleta && D.coleta.coletado_em) || D.gerado_em;
  const hora = coleta.slice(11,16);
  $("pilula").textContent = `Dados conferidos em ${dataBR(coleta)}${hora ? " às " + hora : ""}`;
  const dias = Math.floor((Date.now() - new Date(coleta.slice(0,10) + "T12:00:00")) / 864e5);
  if(dias >= 3){
    $("pilula").parentElement.classList.add("velho");
    $("pilula").textContent = `Dados de ${dataBR(coleta)}. O robô não conseguiu atualizar desde então; os números podem estar desatualizados.`;
  }
  $("coleta").textContent = `Desde a posse, em ${dataBR(D.legislatura.inicio)}. O robô volta ao sistema da Câmara duas vezes por dia. Toque em um número para ver a lista.`;
  $("rodape-coleta").textContent = `Coleta de ${dataCurta(coleta)}.`;

  const tiles = [["", D.materias.length, "documentos na Câmara desde a posse"],["IND", contar("IND"), "indicações"],["MOC", contar("MOC"), "moções"],["PLO", contar("PLO"), "projetos de lei"]];
  $("tiles").innerHTML = tiles.map(([t,v,txt]) => `<button class="tile" data-t="${t}"><b style="--c:${t ? cor(t) : "var(--ink)"}">${n(v)}</b><span>${txt}</span></button>`).join("");
  $("tiles").onclick = e => { const b = e.target.closest(".tile"); if(b) irParaBusca(b.dataset.t); };

  $("chips").innerHTML = CHIPS.map(([k,t]) => `<button class="chip" data-t="${k}">${t}</button>`).join("")
    + `<select id="qautor" aria-label="Vereador"><option value="">Todos os vereadores</option>${D.fichas.map(f => f.nome).sort((a,b)=>a.localeCompare(b,"pt")).map(x => `<option>${esc(x)}</option>`).join("")}</select>`;
  $("chips").onclick = e => { const b = e.target.closest(".chip"); if(!b) return; tipo = b.dataset.t; limite = 8; buscar(); };
  $("qautor").onchange = e => { autor = e.target.value; limite = 8; buscar(); };
  let tm; $("q").oninput = () => { clearTimeout(tm); tm = setTimeout(() => { limite = 8; buscar(); }, 120); };
  $("qmais").onclick = () => { limite += 12; buscar(); };
  buscar();

  const cont = {}; D.materias.forEach(m => cont[m.tipo] = (cont[m.tipo]||0) + 1);
  const principais = ["IND","REQ","MOC","PLO","PLC","PDL","PR","PELO","EME"].filter(t => cont[t]);
  const soma = principais.reduce((s,t) => s + cont[t], 0);
  $("tipos-sub").textContent = `${n(soma)} propostas apresentadas na Câmara desde ${dataBR(D.legislatura.inicio)}, por vereadores e pela Prefeitura. Usamos a classificação oficial da Câmara. Toque em um tipo para ler uma por uma.`;
  $("barra").innerHTML = principais.map(t => `<i style="flex:${cont[t]};background:${cor(t)}"></i>`).join("");
  $("tipos-cards").innerHTML = principais.map(t => `<button class="tipo-card" data-t="${t}" style="--c:${cor(t)};background:color-mix(in srgb, ${cor(t)} 12%, var(--card))">
      <b>${n(cont[t])}</b><strong>${PLURAL[t]}</strong><span>${EXPLICA[t] || ""}</span><em>Ver todas</em></button>`).join("");
  $("tipos-cards").onclick = e => { const b = e.target.closest(".tipo-card"); if(b) irParaBusca(b.dataset.t); };

  const emEx = D.fichas.filter(f => f.em_exercicio).length;
  $("ver-titulo").textContent = `Os ${emEx} vereadores`;
  const partidos = [...new Set(D.fichas.map(f => f.partido).filter(Boolean))].sort();
  $("vpartido").innerHTML += partidos.map(p => `<option>${esc(p)}</option>`).join("");
  $("vnome").oninput = crachas; $("vpartido").onchange = crachas;
  $("crachas").onclick = cliqueCracha;
  repetidos();
  $("resumo-cidade").onclick = cliqueResumo;
  crachas();
  metodo();

  $("dlg-fechar").onclick = () => $("dlg").close();
  $("dlg").addEventListener("click", e => { if(e.target === $("dlg")) $("dlg").close(); });
}

function irParaBusca(t){
  tipo = t; autor = ""; $("qautor").value = ""; $("q").value = ""; limite = 8; buscar();
  $("busca").scrollIntoView();
}

function destacar(texto, termos){
  if(!termos.length) return esc(texto);
  const base = norm(texto);
  if(base.length !== texto.length) return esc(texto);
  const marcas = [];
  termos.forEach(t => { let i = base.indexOf(t); while(i >= 0){ marcas.push([i, i + t.length]); i = base.indexOf(t, i + t.length); } });
  marcas.sort((a,b)=>a[0]-b[0]);
  let out = "", pos = 0;
  for(const [a,b] of marcas){ if(a < pos) continue; out += esc(texto.slice(pos,a)) + "<mark>" + esc(texto.slice(a,b)) + "</mark>"; pos = b; }
  return out + esc(texto.slice(pos));
}

function localTxt(m){
  const l = m.local; if(!l) return "";
  if(l.bairros) return `<span class="local">Bairro: ${esc(l.bairros.join(", "))}</span>`;
  if(l.referencia) return `<span class="local">Referência: ${esc(l.referencia)}</span>`;
  if(l.rua) return `<span class="local">${esc(l.rua)}</span>`;
  return "";
}

// ---------- glossário: explica termos técnicos sem mudar o texto ----------
const LETRAS = "A-Za-zÀ-ÖØ-öø-ÿ";
const GLOSS = (typeof GLOSSARIO !== "undefined" ? GLOSSARIO : []).slice().sort((a,b) => b[0].length - a[0].length);
const GLOSS_MAPA = new Map(GLOSS.map(([t,d]) => [norm(t), d]));
const GLOSS_RE = GLOSS.length ? new RegExp(`(?<![${LETRAS}])(${GLOSS.map(([t]) => t.replace(/[.*+?^${}()|[\]\\]/g, "\\$&").replace(/-/g, "[-\\s]?")).join("|")})(?![${LETRAS}])`, "gi") : null;

function glossar(html){
  if(!GLOSS_RE) return html;
  const usados = new Set();
  return html.split(/(<[^>]+>)/).map(parte => {
    if(parte.startsWith("<")) return parte;
    return parte.replace(GLOSS_RE, achado => {
      const chave = norm(achado).replace(/\s+/g, " ");
      const def = GLOSS_MAPA.get(chave) || GLOSS_MAPA.get(chave.replace(" ", "-"));
      if(!def || usados.has(def)) return achado;
      usados.add(def);
      return `<span class="termo" tabindex="0" data-def="${esc(def)}">${achado}</span>`;
    });
  }).join("");
}

// resposta da Prefeitura registrada no sistema da Câmara (ligada pelo número citado na resposta)
function respostaTxt(m){
  const rs = (m.resp || []);
  const resp = rs.filter(r => r.k === "resposta"), prazo = rs.filter(r => r.k === "prazo");
  if(resp.length){
    const r = resp[resp.length - 1];
    return `<p class="resposta ok"><b>A Prefeitura respondeu</b> em ${dataCurta(r.data)}. <a href="${SAPL}/materia/${r.id}" target="_blank" rel="noopener">Ler a resposta</a></p>`;
  }
  if(prazo.length) return `<p class="resposta prazo"><b>A Prefeitura pediu mais prazo</b> em ${dataCurta(prazo[prazo.length - 1].data)}. <a href="${SAPL}/materia/${prazo[prazo.length - 1].id}" target="_blank" rel="noopener">Ver o pedido</a></p>`;
  if(m.tipo === "REQ") return `<p class="resposta nada">Nenhuma resposta da Prefeitura registrada no sistema da Câmara até agora.</p>`;
  return "";
}

function cartao(m, termos){
  return `<article class="prop"><i class="bolinha" style="background:${cor(m.tipo)}"></i>
    <p>${m.ementa ? glossar(destacar(m.ementa, termos || [])) : "<em>Sem resumo no sistema</em>"}</p>
    ${m.resumo ? `<div class="simples"><b>Em palavras simples:</b> ${glossar(destacar(m.resumo, termos || []))} <span class="simples-aviso">Resumo nosso. Vale o texto oficial.</span></div>` : ""}
    ${respostaTxt(m)}
    <div class="meta"><span class="etq" style="background:color-mix(in srgb, ${cor(m.tipo)} 68%, #000)">${esc(SING[m.tipo] || m.tipo)}</span><span>${dataCurta(m.data)}${m.data_futura ? ` <span class="data-suspeita" title="Esta data ainda não chegou. Provável erro de digitação no sistema da Câmara; mostramos como está registrado.">(data futura, provável erro no sistema da Câmara)</span>` : ""}</span><span>nº ${m.numero}/${m.ano}</span><span>${esc(m.autores.join(", "))}</span>${localTxt(m)}
    <a href="${SAPL}/materia/${m.id}" target="_blank" rel="noopener">Abrir na Câmara</a></div></article>`;
}

const CORES_TEMA = ["#1F6FB2","#D9822B","#B8457A","#2E8B57","#8A6BC4","#3E9E8A","#6C7A89","#9A5414"];

function linhaRanking(acao, chave, nome, extra, qtd, max, cor){
  return `<li><button data-acao="${acao}" data-chave="${esc(chave)}"><span class="nome">${cor && acao !== "quem" ? `<i class="pino" style="background:${cor}"></i>` : ""}${esc(nome)}${extra ? ` <small>· ${esc(extra)}</small>` : ""}</span><span class="qtd">${n(qtd)}</span>
    <span class="barrinha"><i style="width:${Math.max(3, Math.round(100 * qtd / max))}%;background:${cor}"></i></span></button></li>`;
}

function resumoCidade(autorSel){
  const r = D.resumo; if(!r) return "";
  const doAutor = ids => autorSel ? ids.filter(i => IDX[i] && IDX[i].autores.includes(autorSel)) : ids;
  const temasF = r.temas.map(t => ({nome: t.nome, ids: doAutor(t.ids)})).filter(t => t.ids.length).sort((x,y) => y.ids.length - x.ids.length);
  const bairrosF = r.bairros.map(b => ({nome: b.nome, ids: doAutor(b.ids)})).filter(b => b.ids.length).sort((x,y) => y.ids.length - x.ids.length || x.nome.localeCompare(y.nome, "pt"));
  const semTema = doAutor(r.sem_tema), soRef = doAutor(r.so_referencia), semBairro = doAutor(r.sem_bairro), cidadeToda = doAutor(r.cidade_toda);
  const totalInd = autorSel ? D.materias.filter(m => m.tipo === "IND" && m.autores.includes(autorSel)).length : r.total_indicacoes;
  const comBairro = totalInd - soRef.length - semBairro.length - cidadeToda.length;
  RESUMO_ATUAL = {temas: temasF, bairros: bairrosF, semTema, soRef, semBairro, autorSel};
  const temas = temasF.slice(0,5), maxT = temas[0] ? temas[0].ids.length : 1;
  const bairros = bairrosF.slice(0,5), maxB = bairros[0] ? bairros[0].ids.length : 1;
  const de = autorSel ? ` de ${esc(autorSel)}` : "";
  let quemCol = "";
  if(!autorSel){
    const quem = r.quem.slice(0,5), maxQ = quem[0] ? quem[0].total : 1;
    quemCol = `<div><h3>Quem mais propôs</h3><ul class="ranking">${quem.map(q => linhaRanking("quem", q.id, q.nome, q.partido, q.total, maxQ, "var(--brand)")).join("")}</ul>
      <p class="alerta mini"><b>Quantidade, não qualidade.</b> Trocar uma lâmpada conta igual a um projeto de lei.</p><p class="rodape-col">Os outros ${D.fichas.length - quem.length} estão nos crachás, mais abaixo.</p></div>`;
  }
  $("resumo-cidade").style.setProperty("--cols", autorSel ? 2 : 3);
  if(!totalInd) return `<p class="rodape-col">Nenhuma indicação${de} desde a posse.</p>`;
  return quemCol + `<div><h3>O que mais aparece nos pedidos${de}</h3><ul class="ranking">${temas.map((t,i) => linhaRanking("tema", t.nome, t.nome, "", t.ids.length, maxT, CORES_TEMA[i])).join("") || "<li class='rodape-col'>Nenhum tema identificado.</li>"}</ul>
      <p class="alerta mini"><b>Separado por palavras do texto: pode errar.</b></p><p class="rodape-col">${n(totalInd)} indicações${de}; uma pode estar em mais de um tema.${semTema.length ? ` <button class="linkbtn" data-acao="semtema">${n(semTema.length)} não se encaixam em nenhum</button>.` : ""}</p></div>
    <div><h3>Bairros mais citados${de}</h3><ul class="ranking">${bairros.map(b => linhaRanking("bairro", b.nome, b.nome, "", b.ids.length, maxB, "#0B5FA5")).join("") || "<li class='rodape-col'>Nenhum bairro identificado.</li>"}</ul>
      <p class="alerta mini"><b>Bairro do texto ou achado pela rua no CEP: pode errar.</b></p><p class="rodape-col">${n(comBairro)} indicações têm bairro${soRef.length ? `; <button class="linkbtn" data-acao="soref">${n(soRef.length)} só citam um ponto de referência</button>` : ""}${semBairro.length ? `; <button class="linkbtn" data-acao="sembairro">${n(semBairro.length)} citam uma rua sem bairro identificado</button>` : ""}; ${n(cidadeToda.length)} são para a cidade toda.</p></div>`;
}

let RESUMO_ATUAL = null;

function cliqueResumo(e){
  const b = e.target.closest("[data-acao]"); if(!b) return;
  const r = RESUMO_ATUAL, porIds = ids => ids.map(i => IDX[i]).filter(Boolean);
  const a = b.dataset.acao, k = b.dataset.chave, de = r.autorSel ? ` de ${r.autorSel}` : "";
  if(a === "quem"){
    const f = D.fichas.find(x => x.id === +k);
    const ids = [...new Set(Object.values(f.materias).flat())].sort((x,y) => y - x);
    abrir(`Propostas de ${f.nome}`, `${n(ids.length)} desde a posse, de todos os tipos`, porIds(ids));
  } else if(a === "tema"){
    const t = r.temas.find(x => x.nome === k);
    abrir(`Indicações${de}: ${t.nome}`, `${n(t.ids.length)} indicações com palavras desse tema. A separação é automática e pode errar.`, porIds(t.ids));
  } else if(a === "bairro"){
    const x = r.bairros.find(y => y.nome === k);
    abrir(`Indicações${de} no bairro ${x.nome}`, `${n(x.ids.length)} indicações. Pedido não é obra feita.`, porIds(x.ids));
  } else if(a === "semtema"){
    abrir(`Indicações${de} sem tema identificado`, `${n(r.semTema.length)} indicações que não citam nenhuma das palavras dos temas.`, porIds(r.semTema));
  } else if(a === "soref"){
    abrir(`Indicações${de} com só um ponto de referência`, "O texto cita um lugar (escola, igreja, praça) mas não a rua ou o bairro.", porIds(r.soRef));
  } else if(a === "sembairro"){
    abrir(`Indicações${de} sem bairro identificado`, "O texto cita uma rua, mas ela passa por vários bairros ou não foi achada no cadastro de CEP.", porIds(r.semBairro));
  }
}

function buscar(){
  $("chips").querySelectorAll(".chip").forEach(c => c.setAttribute("aria-pressed", c.dataset.t === tipo));
  const termos = norm($("q").value).split(/\s+/).filter(Boolean);
  const achados = D.materias.filter(m => (!tipo || m.tipo === tipo) && (!autor || m.autores.includes(autor)) && termos.every(t => m._t.includes(t)));
  $("qnum").textContent = n(achados.length);
  const oque = tipo ? (PLURAL[tipo] || tipo).toLowerCase() : "propostas";
  const onde = termos.length ? ` com “${esc($("q").value.trim())}”` : (autor ? "" : " para <b>Alfenas-MG</b>");
  // com um vereador escolhido: "80 Requerimentos apresentados por: Fulano desde a posse em 01/01/2025"
  $("qnome").hidden = true;
  $("qtxt").classList.add("autor");
  const fem = /(ões|as)$/.test(oque);
  const Oque = oque.charAt(0).toUpperCase() + oque.slice(1);
  const apres = fem ? "apresentadas" : "apresentados";
  const comBusca = termos.length ? ` com “${esc($("q").value.trim())}”` : "";
  if(autor){
    const f = D.fichas.find(x => x.nome === autor);
    const ini = f && (f.inicio_ajustado || (f.periodo_api || [])[0]);
    const data = ini ? ini.split("-").reverse().join("/") : "";
    $("qtxt").innerHTML = `${Oque}${comBusca} ${apres} por <b class="cidade">${esc(autor)}</b> desde a posse${data ? ` em ${data}` : ""}`;
  } else {
    const ini = D.legislatura && D.legislatura.inicio ? D.legislatura.inicio.split("-").reverse().join("/") : "";
    $("qtxt").innerHTML = `${Oque}${comBusca} ${apres} para <b class="cidade">Alfenas-MG</b> desde a posse${ini ? ` em ${ini}` : ""}`;
  }
  const mostrarResumo = !termos.length && (tipo === "" || tipo === "IND");
  $("resumo-cidade").hidden = !mostrarResumo; $("rotulo-lista").hidden = !mostrarResumo;
  if(mostrarResumo && $("resumo-cidade").dataset.autor !== (autor || "*")){ $("resumo-cidade").innerHTML = resumoCidade(autor); $("resumo-cidade").dataset.autor = autor || "*"; }
  $("rotulo-lista").textContent = autor ? `As propostas mais recentes de ${autor}` : "As propostas mais recentes da cidade";
  $("qres").innerHTML = achados.slice(0, limite).map(m => cartao(m, termos)).join("")
    || `<p>Nada encontrado. Tente só o nome do bairro, sem "rua" ou "bairro", ou escolha "Tudo".</p>`;
  $("qmais").hidden = achados.length <= limite;
  if(!$("qmais").hidden) $("qmais").textContent = `Mostrar mais ${Math.min(12, achados.length - limite)} de ${n(achados.length - limite)}`;
}

function anel(pct, c){
  return `<div class="anel" style="background:radial-gradient(closest-side,var(--card) 76%,transparent 77% 100%),conic-gradient(${c} ${pct}%, var(--track) 0)"><span>${pct}<small>%</small></span></div>`;
}

function crachas(){
  const nome = norm($("vnome").value), partido = $("vpartido").value;
  const fs = D.fichas.filter(f => (!nome || norm(f.nome + " " + f.nome_completo).includes(nome)) && (!partido || f.partido === partido));
  $("mostrando").textContent = `Mostrando ${fs.length} de ${D.fichas.length}. Quem não está mais em exercício aparece no fim.`;
  $("crachas").innerHTML = fs.map(cracha).join("") || "<p>Nenhum vereador encontrado.</p>";
}

function cracha(f){
  const i = D.fichas.indexOf(f) % PASTEIS.length, p = f.presenca, v = f.votos;
  let pres;
  if(p.periodo_confiavel && p.sessoes_no_periodo){
    const pct = Math.round(100 * p.presente / p.sessoes_no_periodo);
    const sem = p.sem_presenca.length;
    pres = `<div class="presenca">${anel(pct, TINTAS[i])}<div><p><b>${n(p.presente)} de ${n(p.sessoes_no_periodo)}</b> sessões com presença${f.inicio_ajustado ? ` desde que entrou, em ${dataBR(f.inicio_ajustado)}` : ""}</p>
      <small>${sem ? `<button class="linkbtn" data-acao="sem" data-id="${f.id}">${sem} sem presença registrada</button>` : "presença em todas as sessões"}</small></div></div>`;
  } else {
    pres = `<div class="presenca"><div><p><b>Presença registrada em ${n(p.presente)} sessões</b></p>
      <small>${p.primeira ? `Entre ${dataBR(p.primeira)} e ${dataBR(p.ultima)}. ` : ""}</small><p class="alerta mini"><b>Sem porcentagem:</b> o sistema não confirma o período no cargo.</p></div></div>`;
  }
  const mats = Object.entries(f.materias).sort((a,b)=>b[1].length-a[1].length);
  const total = mats.reduce((s,[,ids]) => s + ids.length, 0);
  return `<article class="cracha">
    <div class="cab" style="background:color-mix(in srgb, ${TINTAS[i]} 13%, var(--card))">
      <div class="pessoa"><div class="avatar" style="color:color-mix(in srgb, ${TINTAS[i]} 70%, var(--ink))" aria-hidden="true">${esc(iniciais(f.nome))}</div>
        <div><h3>${esc(f.nome)}</h3><small>${esc(f.nome_completo)}</small></div></div>
      <div class="selos">${f.partido ? `<span class="selo">${esc(f.partido)}</span>` : ""}${f.selo ? `<span class="selo claro">${esc(f.selo)}</span>` : ""}${f.em_exercicio ? '<span class="selo claro">Em exercício</span>' : '<span class="selo fora">Fora de exercício</span>'}</div>
    </div>
    <div class="corpo">
      ${f.nota ? `<div class="explica">${esc(f.nota)}</div>` : ""}
      ${pres}
      ${f.ocultar_votos ? "" : f.votos_presidente ? `<div class="caixas">
        <div><b>${n(v.votou + v.nao_votou)}</b><span>votações nas sessões em que esteve</span></div>
        <div><b>${n(v.votou)}</b><span>vezes que votou</span></div>
      </div>
      <p class="explica-votos">Ele preside as sessões. Em regra, quem preside comanda a votação e só vota em casos como desempate. Por isso o número é baixo.</p>` : `<div class="caixas">
        <div><b>${n(v.votou + v.nao_votou)}</b><span>votações nas sessões em que esteve</span></div>
        <div><b>${n(v.votou)}</b><span>vezes que votou</span></div>
      </div>`}
      <p class="titulo-bloco">O que propôs desde a posse (${n(total)})</p>
      <div class="barra" aria-hidden="true">${mats.map(([t,ids]) => `<i style="flex:${ids.length};background:${cor(t)}"></i>`).join("")}</div>
      <ul class="lista-tipos">${mats.map(([t,ids]) => `<li><button data-acao="tipo" data-id="${f.id}" data-t="${t}"><i style="background:${cor(t)}"></i><span>${esc(PLURAL[t] || t)}</span><b>${n(ids.length)}</b><span class="seta">›</span></button></li>`).join("") || "<li>Nenhuma proposta</li>"}</ul>
      <div class="rodape-cracha"><a href="${f.link}" target="_blank" rel="noopener">Ficha oficial na Câmara, com foto e contato ↗</a>
        <a class="pedir-correcao" href="${CORRECAO}?sobre=${encodeURIComponent("Crachá de " + f.nome)}" target="_blank" rel="noopener">Pedir correção</a></div>
    </div>
  </article>`;
}

const ORDEM_PREF = ["PLO","PLC","VETO","MSG","RESP"];

let limiteRep = 9;
let temaRep = "";
function graficoRepetidos(todos){
  const por = {};
  todos.forEach(r => { const t = por[r.tema] || (por[r.tema] = {pedidos:0, ruas:0}); t.pedidos += r.vezes; t.ruas++; });
  const temas = Object.entries(por).sort((a,b) => b[1].pedidos - a[1].pedidos);
  const max = temas[0][1].pedidos;
  $("repetidos-grafico").innerHTML = `<h3>Que tipo de problema mais se repete</h3>
    <p class="rodape-col">Pedidos repetidos somados por tipo. Toque em um tipo para ver só as ruas dele.</p>
    <ul class="ranking">${temas.map(([nome, t]) => linhaRanking("reptema", nome, nome, `em ${t.ruas} ${t.ruas === 1 ? "rua" : "ruas"}`, t.pedidos, max, nome === temaRep || !temaRep ? "var(--brand)" : "var(--muted)")).join("")}</ul>
    ${temaRep ? `<button class="linkbtn" data-acao="reptodos">Mostrar todos os tipos</button>` : ""}`;
  // em duas colunas (telas grandes), a ordem segue de cima para baixo: 1º a 4º na esquerda, depois a direita
  $("repetidos-grafico").querySelector(".ranking").style.setProperty("--linhas", Math.ceil(temas.length / 2));
  $("repetidos-grafico").onclick = e => {
    const b = e.target.closest("[data-acao]"); if(!b) return;
    temaRep = b.dataset.acao === "reptema" && temaRep !== b.dataset.chave ? b.dataset.chave : "";
    limiteRep = 9; repetidos();
    $("repetidos-lista").scrollIntoView({behavior:"smooth", block:"start"});
  };
  $("repetidos-grafico").querySelectorAll("[data-acao=reptema]").forEach(b => b.setAttribute("aria-pressed", b.dataset.chave === temaRep));
}

function repetidos(){
  const todos = (D.resumo && D.resumo.repetidos) || [];
  if(!todos.length){ $("repetidos").hidden = true; return; }
  graficoRepetidos(todos);
  const lista = temaRep ? todos.filter(r => r.tema === temaRep) : todos;
  const mesAno2 = d => d ? `${MESES[+d.slice(5,7)-1]} ${d.slice(0,4)}` : "";
  $("repetidos-lista").innerHTML = lista.slice(0, limiteRep).map((r,i) => `<article class="rep">
      <div class="rep-num"><b>${n(r.vezes)}</b><span>vezes</span></div>
      <div class="rep-txt"><h3>${esc(r.rua)}</h3>${r.bairro ? `<small>${esc(r.bairro)}</small>` : ""}
        <p class="rep-meta"><span class="etq-tema">${esc(r.tema)}</span> ${r.vereadores === 1 ? "1 vereador pediu" : `${n(r.vereadores)} vereadores pediram`}, ${r.de.slice(0,7) === r.ate.slice(0,7) ? `em ${mesAno2(r.de)}` : `de ${mesAno2(r.de)} a ${mesAno2(r.ate)}`}</p>
        <button class="linkbtn" data-i="${i}">Ver os pedidos</button></div></article>`).join("");
  $("repetidos-mais").hidden = lista.length <= limiteRep;
  $("repetidos-mais").textContent = `Mostrar mais ruas (${n(lista.length - limiteRep)} na fila)`;
  $("repetidos-mais").onclick = () => { limiteRep += 9; repetidos(); };
  $("repetidos-lista").onclick = e => {
    const b = e.target.closest("[data-i]"); if(!b) return;
    const r = lista[+b.dataset.i];
    abrir(`${r.rua}: ${r.tema}`, `${n(r.vezes)} indicações com esse tipo de pedido. Repetir não prova descaso.`, r.ids.map(id => IDX[id]).filter(Boolean));
  };
}


function cliqueCracha(e){
  const b = e.target.closest("[data-acao]"); if(!b) return;
  const f = D.fichas.find(x => x.id === +b.dataset.id);
  if(b.dataset.acao === "tipo"){
    const t = b.dataset.t, itens = f.materias[t].map(id => IDX[id]).filter(Boolean);
    abrir(`${PLURAL[t] || t} de ${f.nome}`, `${n(itens.length)} desde a posse${EXPLICA[t] ? ". " + EXPLICA[t] : ""}`, itens);
  } else if(b.dataset.acao === "sem"){
    $("dlg-titulo").innerHTML = `Sessões sem presença registrada<small>${esc(f.nome)}</small>`;
    $("dlg-corpo").innerHTML = `<p class="alerta"><b>Sem registro não é falta.</b> A Câmara não informa se houve justificativa.</p>` + f.presenca.sem_presenca.map(s => `<article class="prop"><i class="bolinha" style="background:#9AA5AE"></i><p>${esc(s.sessao)}</p><div class="meta"><span>${dataCurta(s.data)}</span><a href="${s.link}" target="_blank" rel="noopener">Abrir na Câmara</a></div></article>`).join("");
    $("dlg").showModal();
  }
}

function abrir(titulo, sub, itens){
  $("dlg-titulo").innerHTML = `${esc(titulo)}<small>${esc(sub)}</small>`;
  $("dlg-corpo").innerHTML = `<input type="search" id="dlg-q" placeholder="Filtrar esta lista" aria-label="Filtrar esta lista"><div id="dlg-lista"></div>`;
  const desenhar = () => {
    const termos = norm($("dlg-q").value).split(/\s+/).filter(Boolean);
    const lista = itens.filter(m => termos.every(t => m._t.includes(t)));
    $("dlg-lista").innerHTML = lista.map(m => cartao(m, termos)).join("") || "<p>Nada encontrado nesta lista.</p>";
  };
  $("dlg-q").oninput = desenhar; desenhar();
  $("dlg").showModal(); $("dlg").scrollTop = 0;
}

function metodo(){
  const s = D.sessoes;
  const mesa = Object.entries(D.mesa).map(([a,l]) => l.length ? `Em ${a}, presidente: ${esc((l.find(x => x.cargo === "Presidente") || {}).nome || "não informado")}.` : `Em ${a}, a mesa diretora não está cadastrada no sistema.`).join(" ");
  const itens = [
    ["Presença", `Conta a presença registrada em cada sessão. Foram ${n(s.total)} sessões desde a posse; ${s.sem_lancamento.length ? `${s.sem_lancamento.length} ficaram de fora porque o sistema não registrou a presença de ninguém nelas.` : "todas têm presença registrada."}`],
    ["Sem registro não é falta", `O sistema tem um campo para justificar ausências, mas ${D.justificativas_registradas === 0 ? "nenhuma justificativa está registrada nele" : n(D.justificativas_registradas) + " estão registradas"}. Por isso mostramos "sem presença registrada", e não "falta".`],
    ["Quem entrou ou saiu no meio", "Cada vereador é contado a partir de quando assumiu. Quando o sistema não informa a data de entrada, usamos uma fonte pública, registrada no código aberto. Sem fonte, mostramos só o número de presenças, sem porcentagem."],
    ["Votos", `Mostramos quantas votações aconteceram nas sessões em que cada vereador estava presente e em quantas ele votou, sem separar sim e não. São ${n(D.votacoes.total)} votações desde a posse. O sistema não informa por que alguém deixou de votar (licença, saída da sessão, impedimento), então o site não mostra essa diferença como falta. No crachá do presidente da Câmara há uma explicação: quem preside as sessões em regra só vota em casos como desempate. ${mesa}`],
    ["Propostas", "Usamos a classificação oficial da Câmara. Uma proposta com mais de um autor conta para cada um. O texto aparece exatamente como está no sistema."],
    ["Bairros e temas", `O bairro vem do texto da indicação. Quando o texto só cita a rua, buscamos a rua no cadastro de CEP dos Correios; nas ruas que passam por vários bairros, usamos o número da casa, se houver. Conferimos esse método com indicações que trazem rua e bairro: ele erra em cerca de 1 a cada 8. Os temas são separados por palavras do texto e também podem errar.`],
    ["Palavras simples e glossário", "Em projetos de lei, vetos e resoluções, escrevemos abaixo do texto oficial um resumo \"em palavras simples\". Cada resumo foi conferido para não trazer número, nome ou valor que não esteja no texto oficial. Termos técnicos sublinhados mostram uma explicação ao tocar. Na dúvida, vale sempre o texto oficial."],
    ["O problema que não some", "Agrupamos indicações que citam a mesma rua e caem no mesmo tipo de pedido. Só aparecem ruas com 3 ou mais. O bairro só aparece quando todos os pedidos apontam o mesmo bairro. Pedido repetido não prova que a Prefeitura ignorou."],
    ["Acidentes", "Dados abertos da Sejusp-MG, tirados dos boletins de ocorrência (REDS). Só entram acidentes com vítima registrados pela polícia. Juntamos as vítimas de cada ocorrência num ponto e não mostramos nenhum dado pessoal. Os pontos com mais acidentes contam tudo num raio de 100 metros. O arquivo oficial não informa se era moto ou carro."],
    ["Pedido não é obra feita", "Uma indicação é um pedido. O sistema da Câmara não informa se a Prefeitura atendeu."],
    ["Só esta legislatura", `Os dados começam na posse dos eleitos em 2024, em ${dataBR(D.legislatura.inicio)}. O robô consulta o sistema duas vezes por dia e não publica se a coleta vier incompleta.`],
    ["Achou um erro?", `Use o botão <a href="${CORRECAO}?sobre=Geral" target="_blank" rel="noopener">Pedir correção</a>, que também está em cada crachá. Se o erro for do site, a correção sai em até 7 dias. Se o dado estiver assim no sistema da Câmara, o site mantém o registro oficial e acrescenta uma nota dizendo que ele foi contestado.`],
    ["Respostas da Prefeitura", "Quando a Prefeitura responde um requerimento, a resposta entra no sistema da Câmara como um documento próprio que cita o número do pedido. O site liga os dois por esse número. Se a resposta cita outro vereador, a ligação não é feita. Respostas enviadas só por ofício, fora do sistema, não aparecem aqui."],
    ["Correções feitas", CORRECOES.length ? CORRECOES.map(c => `${c.data}: ${esc(c.texto)}`).join("<br>") : "Nenhuma até agora."],
  ];
  $("metodo-lista").innerHTML = itens.map(([t,x]) => `<div><strong>${t}</strong>${x}</div>`).join("");
}

// menu: marca a seção que está na tela (a última cujo topo já passou do menu)
(function(){
  const links = [...document.querySelectorAll(".menu-links a")];
  const secs = links.map(a => document.querySelector(a.getAttribute("href"))).filter(Boolean);
  if(!secs.length) return;
  let atual = null, pendente = false;
  function marcar(){
    pendente = false;
    let id = secs[0].id;
    for(const s of secs){ if(s.getBoundingClientRect().top <= 90) id = s.id; }
    if(innerHeight + scrollY >= document.documentElement.scrollHeight - 4) id = secs[secs.length-1].id;
    if(id === atual) return; atual = id;
    links.forEach(a => {
      const on = a.getAttribute("href") === "#" + id;
      a.classList.toggle("ativo", on);
      if(on){ const box = a.parentElement, l = a.offsetLeft, r = l + a.offsetWidth;
        if(l < box.scrollLeft || r > box.scrollLeft + box.clientWidth) box.scrollTo({left: l - 20, behavior: "smooth"}); }
    });
  }
  addEventListener("scroll", () => { if(!pendente){ pendente = true; requestAnimationFrame(marcar); } }, {passive:true});
  addEventListener("resize", marcar); marcar();
})();
