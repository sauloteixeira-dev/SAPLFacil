// Alfenas em Dados: abas da cidade (Trânsito, Segurança, Incêndios) e os gráficos de segurança e incêndios.
// Os dados (cidade.json) só são baixados quando a pessoa abre a aba de Segurança ou de Incêndios.

(function(){
  const $ = id => document.getElementById(id);
  if(!$("aba-transito")) return;
  const MES = ["jan","fev","mar","abr","mai","jun","jul","ago","set","out","nov","dez"];
  const MESES = ["janeiro","fevereiro","março","abril","maio","junho","julho","agosto","setembro","outubro","novembro","dezembro"];
  const fmt = x => Number(x).toLocaleString("pt-BR");
  const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
  let C = null, carregando = null;

  // ---------- abas ----------
  const abas = ["transito", "seguranca", "incendios"];
  function abrirAba(nome, foco){
    abas.forEach(a => {
      const on = a === nome;
      $("aba-" + a).setAttribute("aria-selected", on);
      $("aba-" + a).tabIndex = on ? 0 : -1;
      $("painel-" + a).hidden = !on;
    });
    if(foco) $("aba-" + nome).focus();
    if(nome !== "transito") carregar().then(() => nome === "seguranca" ? montar("seg") : montar("fogo"));
    else dispatchEvent(new Event("resize"));   // a lista do mapa recalcula a altura
  }
  abas.forEach((a, i) => {
    $("aba-" + a).onclick = () => abrirAba(a);
    $("aba-" + a).onkeydown = e => {
      if(e.key === "ArrowRight" || e.key === "ArrowLeft"){
        e.preventDefault();
        abrirAba(abas[(i + (e.key === "ArrowRight" ? 1 : abas.length - 1)) % abas.length], true);
      }
    };
  });
  abrirAba("transito");

  function carregar(){
    if(C) return Promise.resolve();
    if(!carregando) carregando = fetch("cidade.json", {cache:"no-cache"})
      .then(r => { if(!r.ok) throw 0; return r.json(); })
      .then(d => { C = d; })
      .catch(() => {
        ["seg-conteudo","fogo-conteudo"].forEach(id => $(id).innerHTML = '<p class="acid-carregando">Não foi possível carregar os dados agora. Recarregue a página.</p>');
        carregando = null;
      });
    return carregando;
  }

  // ---------- gráficos ----------
  const estado = {seg: {serie: "furtos", ano: null}, fogo: {serie: "todos", ano: null}};
  const montados = {};

  function bloco(qual){ return qual === "seg" ? C.seguranca : C.incendios; }

  function series(qual){
    const b = bloco(qual);
    if(qual === "seg") return b.series;
    // incêndios: "Todos" soma os grupos
    const todos = {};
    b.series.forEach(s => Object.entries(s.dados).forEach(([a, m]) => {
      todos[a] = (todos[a] || Array(12).fill(0)).map((v, i) => v + (m[i] || 0));
    }));
    return [{chave: "todos", nome: "Todos", mensal: true, dados: todos}, ...b.series.map(s => ({...s, mensal: true}))];
  }

  function montar(qual){
    if(!C) return;
    const b = bloco(qual), alvo = $(qual + "-conteudo");
    const coletado = C.coletado_em ? new Date(C.coletado_em.replace(/([+-]\d\d)(\d\d)$/, "$1:$2")) : null;
    $(qual + "-aviso").innerHTML = `<b>Os dados vêm ${qual === "seg" ? "da Sejusp-MG" : "do Corpo de Bombeiros de MG"} e podem estar atrasados.</b> Os registros publicados vão até ${MESES[b.ate.mes - 1]} de ${b.ate.ano}. O site confere todo dia${coletado && !isNaN(coletado) ? ` (última conferência em ${coletado.toLocaleDateString("pt-BR")})` : ""}, mas os números só mudam quando o órgão publica meses novos.`;
    if(!montados[qual]){
      alvo.innerHTML = `
        <div class="cid-chips" role="group" aria-label="O que mostrar"></div>
        <div class="cid-destaque"></div>
        <div class="cid-grafico cid-anos-graf"></div>
        <div class="cid-meses-caixa"></div>
        <details class="cid-tabela"><summary>Ver os números em tabela</summary><div></div></details>
        <div class="cid-extra"></div>
        <p class="acid-nota">Fonte: <a href="${b.fonte_url}" target="_blank" rel="noopener">${esc(b.fonte)}</a></p>`;
      alvo.querySelector(".cid-chips").onclick = e => {
        const x = e.target.closest("[data-s]"); if(!x) return;
        estado[qual].serie = x.dataset.s; estado[qual].ano = null; desenhar(qual);
      };
      alvo.onclick = e => {
        const x = e.target.closest("[data-ano]"); if(!x) return;
        estado[qual].ano = x.dataset.ano; desenhar(qual);
      };
      montarDica(alvo);
      montados[qual] = true;
    }
    desenhar(qual);
  }

  function desenhar(qual){
    const b = bloco(qual), alvo = $(qual + "-conteudo"), lista = series(qual);
    const s = lista.find(x => x.chave === estado[qual].serie) || lista[0];
    const anos = Object.keys(s.dados).sort();
    const parcial = a => +a === b.ate.ano && b.ate.mes < 12;
    const total = a => (s.dados[a] || []).reduce((x, y) => x + y, 0);
    const fechados = anos.filter(a => !parcial(a));
    const ano = estado[qual].ano || fechados[fechados.length - 1] || anos[anos.length - 1];
    const palavra = s.nome.toLowerCase();

    alvo.querySelector(".cid-chips").innerHTML = lista.map(x =>
      `<button class="af" data-s="${x.chave}" aria-pressed="${x.chave === s.chave}">${esc(x.nome)}</button>`).join("");

    // destaque: o ano escolhido e o anterior, só os números
    const ant = anos[anos.indexOf(ano) - 1];
    alvo.querySelector(".cid-destaque").innerHTML = `
      <div class="an"><b>${fmt(total(ano))}</b><span>${qual === "fogo" && s.chave === "todos" ? "incêndios" : esc(palavra)} em ${ano}${parcial(ano) ? ` (até ${MESES[b.ate.mes - 1]})` : ""}</span></div>
      ${ant ? `<div class="an fraco"><b>${fmt(total(ant))}</b><span>em ${ant}</span></div>` : ""}
      <p class="cid-o-que">${esc(s.detalhe || (qual === "fogo" ? "Ocorrências atendidas pelos Bombeiros" : ""))}.${s.mensal ? "" : " Só o total do ano aparece, para não expor as vítimas."}</p>`;

    // gráfico por ano (toque numa barra para ver os meses daquele ano)
    const maxA = Math.max(1, ...anos.map(total));
    alvo.querySelector(".cid-anos-graf").innerHTML = `
      <h3>Por ano${s.mensal ? " <small>toque num ano para ver os meses</small>" : ""}</h3>
      <div class="barras" role="group" aria-label="Total por ano">${anos.map(a => `
        <button class="barra ${parcial(a) ? "parcial" : ""}" data-ano="${a}" aria-pressed="${a === ano}"
          aria-label="${a}${parcial(a) ? ` até ${MESES[b.ate.mes - 1]}` : ""}: ${fmt(total(a))} ${esc(palavra)}"
          data-dica="${a}${parcial(a) ? ` (até ${MESES[b.ate.mes - 1]})` : ""}: ${fmt(total(a))}" ${s.mensal ? "" : "tabindex='-1'"}>
          <span class="area"><span class="valor">${fmt(total(a))}</span>
          <span class="coluna" style="height:${alt(total(a) / maxA, 2)}"></span></span>
          <span class="rotulo">${a}${parcial(a) ? `<small>até ${MES[b.ate.mes - 1]}</small>` : ""}</span>
        </button>`).join("")}</div>`;

    // gráfico por mês do ano escolhido
    const caixa = alvo.querySelector(".cid-meses-caixa");
    if(s.mensal){
      const meses = s.dados[ano] || Array(12).fill(0);
      const ate = +ano === b.ate.ano ? b.ate.mes : 12;
      const maxM = Math.max(1, ...meses);
      caixa.innerHTML = `<div class="cid-grafico">
        <h3>Mês a mês em ${ano}</h3>
        <div class="barras meses" role="list">${meses.map((v, i) => i < ate ? `
          <div class="barra" role="listitem" tabindex="0" aria-label="${MESES[i]} de ${ano}: ${fmt(v)}" data-dica="${MESES[i]} de ${ano}: ${fmt(v)}">
            <span class="area"><span class="valor">${fmt(v)}</span>
            <span class="coluna" style="height:${alt(v / maxM, v ? 2 : 0)}"></span></span>
            <span class="rotulo">${MES[i]}</span>
          </div>` : `
          <div class="barra vazio" role="listitem" aria-label="${MESES[i]}: ainda não publicado"><span class="area"><span class="valor">–</span></span><span class="rotulo">${MES[i]}</span></div>`).join("")}</div>
        ${ate < 12 ? `<p class="cid-legenda">Os meses depois de ${MESES[ate - 1]} ainda não foram publicados.</p>` : ""}
      </div>`;
    } else caixa.innerHTML = "";

    // tabela com os mesmos números (para quem não enxerga bem o gráfico)
    alvo.querySelector(".cid-tabela div").innerHTML = `<table><thead><tr><th>Ano</th>${s.mensal ? MES.map(m => `<th>${m}</th>`).join("") : ""}<th>Total</th></tr></thead><tbody>${anos.map(a =>
      `<tr><th>${a}</th>${s.mensal ? s.dados[a].map((v, i) => `<td>${+a === b.ate.ano && i >= b.ate.mes ? "–" : fmt(v)}</td>`).join("") : ""}<td><b>${fmt(total(a))}</b></td></tr>`).join("")}</tbody></table>`;

    // incêndios: os tipos mais comuns
    if(qual === "fogo" && b.tipos){
      const tmax = b.tipos[0][1];
      alvo.querySelector(".cid-extra").innerHTML = `<div class="cid-grafico"><h3>Os tipos mais comuns desde ${anos[0]}</h3>
        <ul class="cid-tipos">${b.tipos.slice(0, 8).map(([t, n]) => `<li><span>${esc(tipoLegivel(t))}</span><b>${fmt(n)}</b><i style="width:${n / tmax * 100}%"></i></li>`).join("")}</ul></div>`;
    }
  }

  // altura da coluna: fração do espaço que sobra depois do número em cima dela
  function alt(fracao, minimo){ return `max(${minimo}px, calc(${(fracao * 100).toFixed(2)}% - ${(fracao * 22).toFixed(1)}px))`; }

  function tipoLegivel(t){
    const s = t.toLowerCase().replace(/^incendio (em |as )?/, "").replace(/\bveic\.\s*/, "veículo ").replace(/\bnao\b/g, "não")
      .replace(/area/g, "área").replace(/residencia/g, "residência").replace(/habitacao/g, "habitação").replace(/margens/g, "margens")
      .replace(/cacamba/g, "caçamba").replace(/eletrica/g, "elétrica").replace(/producao agricola/g, "produção agrícola")
      .replace(/orgao publico/g, "órgão público").replace(/edificacao/g, "edificação").replace(/onibus/g, "ônibus");
    return s.charAt(0).toUpperCase() + s.slice(1);
  }

  // dica ao passar o dedo/mouse sobre uma barra
  function montarDica(alvo){
    const dica = document.createElement("div"); dica.className = "cid-dica"; dica.hidden = true; alvo.appendChild(dica);
    const mostrar = e => {
      const x = e.target.closest("[data-dica]"); if(!x){ dica.hidden = true; return; }
      dica.textContent = x.dataset.dica; dica.hidden = false;
      const r = x.getBoundingClientRect(), p = alvo.getBoundingClientRect();
      dica.style.left = Math.min(Math.max(0, r.left - p.left + r.width / 2 - dica.offsetWidth / 2), p.width - dica.offsetWidth) + "px";
      dica.style.top = (r.top - p.top - dica.offsetHeight - 6) + "px";
    };
    alvo.addEventListener("pointerover", mostrar);
    alvo.addEventListener("focusin", mostrar);
    alvo.addEventListener("pointerleave", () => dica.hidden = true);
    alvo.addEventListener("focusout", () => dica.hidden = true);
  }
})();
