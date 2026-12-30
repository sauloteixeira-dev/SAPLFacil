// Alfenas em Dados: mapa de acidentes. Só carrega o mapa (Leaflet) e os dados quando a seção aparece na tela.

(function(){
  const sec = document.getElementById("acidentes");
  if(!sec) return;
  const COR = {4:"#FF4D4D", 3:"#FF9F1C", 2:"#FFD84D", 1:"#9AA9B3", 0:"#9AA9B3"};
  const GRAV = {4:"morte", 3:"ferido grave", 2:"ferido leve", 1:"gravidade não informada", 0:"sem lesão aparente"};
  const MES = ["jan","fev","mar","abr","mai","jun","jul","ago","set","out","nov","dez"];
  const MESES_LONGOS = ["janeiro","fevereiro","março","abril","maio","junho","julho","agosto","setembro","outubro","novembro","dezembro"];
  const fmt = x => Number(x).toLocaleString("pt-BR");
  const $ = id => document.getElementById(id);
  let A = null, mapa = null, camada = null, ano = "todos", filtro = "todos", aberta = false;
  const TEXTO_FILTRO = {todos: "", pedestre: "Só atropelamentos. ", grave: "Só acidentes com morte ou ferido grave. "};

  function criticosAtuais(){
    if(Array.isArray(A.criticos)) return filtro === "todos" && ano === "todos" ? A.criticos : [];
    return A.criticos[`${ano}|${filtro}`] || [];
  }
  function ultimoMes(){ const a = A.anos[A.anos.length-1]; return new Date(a, A.totais[a].ultimo_mes-1).toLocaleDateString("pt-BR",{month:"long",year:"numeric"}); }
  function textoPeriodo(){ return ano === "todos" ? `de ${A.anos[0]} até ${ultimoMes()}` : `em ${ano}`; }

  function listar(){
    const lista = criticosAtuais();
    $("acid-lista-sub").textContent = `${TEXTO_FILTRO[filtro]}Num raio de 100 metros, ${textoPeriodo()}. Toque para ver no mapa.`;
    $("acid-criticos").innerHTML = lista.length ? lista.map((c,i) => `<li><button data-i="${i}">
        <span class="ac-num">${fmt(c.acidentes)}</span>
        <span class="ac-txt"><b>${esc(c.rua || "Local sem nome no mapa")}</b>${c.bairro ? `<small>${esc(c.bairro)}</small>` : ""}
        <small>${fmt(c.vitimas)} ${c.vitimas === 1 ? "vítima" : "vítimas"}${c.fatais ? `, ${c.fatais} ${c.fatais === 1 ? "morte" : "mortes"}` : ""}${c.atropelamentos ? `, ${c.atropelamentos} ${c.atropelamentos === 1 ? "atropelamento" : "atropelamentos"}` : ""}</small></span></button></li>`).join("")
      : `<li class="acid-vazio">Nenhum local com acidentes repetidos nesse filtro.</li>`;
    aberta = false; $("acid-lista").classList.remove("aberta");
    ajustarLista();
  }

  // mostra só os itens que cabem na altura do mapa (ou 5 no celular); o botão abre o resto
  function ajustarLista(){
    const itens = [...$("acid-criticos").children].filter(li => !li.classList.contains("acid-vazio"));
    const btn = $("acid-mais");
    itens.forEach(li => li.hidden = false); btn.hidden = true;
    if(aberta){ btn.hidden = itens.length <= 5; btn.textContent = "Mostrar menos"; return; }
    let cabem;
    if(window.innerWidth < 861) cabem = 5;
    else {
      btn.hidden = false; btn.textContent = "Ver mais";
      const caixa = $("acid-lista").getBoundingClientRect(), limite = caixa.top + caixa.height - btn.offsetHeight - 8;
      cabem = itens.filter(li => li.getBoundingClientRect().bottom <= limite).length;
    }
    if(cabem >= itens.length){ btn.hidden = true; return; }
    itens.forEach((li, i) => li.hidden = i >= cabem);
    btn.hidden = false;
    btn.textContent = `Ver mais ${itens.length - cabem} ${itens.length - cabem === 1 ? "ponto" : "pontos"}`;
  }

  function carregarScript(src){ return new Promise((ok, erro) => { const s = document.createElement("script"); s.src = src; s.onload = ok; s.onerror = erro; document.head.appendChild(s); }); }
  function carregarCss(href){ const l = document.createElement("link"); l.rel = "stylesheet"; l.href = href; document.head.appendChild(l); }

  async function iniciar(){
    try{
      carregarCss("https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.css");
      const [dados] = await Promise.all([
        fetch("acidentes.json", {cache:"no-cache"}).then(r => { if(!r.ok) throw 0; return r.json(); }),
        carregarScript("https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.js"),
      ]);
      A = dados;
    }catch(e){
      $("acid-mapa").innerHTML = '<p class="acid-carregando">Não foi possível carregar o mapa agora. Recarregue a página.</p>';
      return;
    }
    const anos = A.anos.map(String);
    const ultimo = anos[anos.length - 1], tUlt = A.totais[ultimo];
    $("acid-anos").innerHTML = anos.map(a => `<button class="af" data-a="${a}">${a}${a === ultimo && tUlt.ultimo_mes < 12 ? ` <small>até ${MESES_LONGOS[tUlt.ultimo_mes - 1]}</small>` : ""}</button>`).join("")
      + `<button class="af" data-a="todos">Todos os anos</button>`;
    $("acid-anos").onclick = e => { const b = e.target.closest("[data-a]"); if(b){ ano = b.dataset.a; desenhar(); } };
    $("acid-filtros").onclick = e => { const b = e.target.closest("[data-f]"); if(b){ filtro = b.dataset.f; desenhar(); } };

    mapa = L.map("acid-mapa", {scrollWheelZoom:false, zoomControl:true, attributionControl:true});
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
      maxZoom: 19,
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">colaboradores do OpenStreetMap</a>'
    }).addTo(mapa);
    $("acid-mapa").querySelector(".acid-carregando")?.remove();
    const pts = A.pontos.map(p => [p[0], p[1]]);
    // abre perto da cidade (onde estão os pontos críticos); dá para afastar e ver as rodovias
    const crit0 = Array.isArray(A.criticos) ? A.criticos : (A.criticos["todos|todos"] || []);
    const foco = crit0.length ? crit0.slice(0, 10).map(c => [c.lat, c.lon]) : pts;
    if(foco.length) mapa.fitBounds(L.latLngBounds(foco).pad(0.35));
    mapa.on("focus", () => mapa.scrollWheelZoom.enable());

    $("acid-criticos").onclick = e => {
      const b = e.target.closest("[data-i]"); if(!b) return;
      const c = criticosAtuais()[+b.dataset.i];
      mapa.flyTo([c.lat, c.lon], 17, {duration: 0.8});
      L.popup().setLatLng([c.lat, c.lon]).setContent(`<b>${esc(c.rua || "Local sem nome no mapa")}</b><br>${fmt(c.acidentes)} ${c.acidentes === 1 ? "acidente" : "acidentes"} com vítima num raio de 100 m, ${textoPeriodo()}`).openOn(mapa);
      if(window.innerWidth < 860) $("acid-mapa").scrollIntoView({behavior:"smooth", block:"center"});
    };
    $("acid-mais").onclick = () => { aberta = !aberta; $("acid-lista").classList.toggle("aberta", aberta); ajustarLista();
      if(!aberta) $("acid-lista").scrollIntoView({behavior:"smooth", block:"nearest"}); };
    addEventListener("resize", ajustarLista);
    const col = A.coletado_em ? new Date(A.coletado_em.replace(/([+-]\d\d)(\d\d)$/, "$1:$2")) : null;
    $("acid-aviso").innerHTML = `<b>Os dados vêm da Sejusp-MG e podem estar atrasados.</b> Os registros publicados vão até ${MESES_LONGOS[tUlt.ultimo_mes - 1]} de ${ultimo}. O site confere todo dia${col && !isNaN(col) ? ` (última conferência em ${col.toLocaleDateString("pt-BR")} às ${col.toLocaleTimeString("pt-BR",{hour:"2-digit",minute:"2-digit"})})` : ""}, mas os números só mudam quando a Sejusp publica meses novos.`;
    $("acid-nota").innerHTML = `<span class="alerta escuro"><b>Só acidentes com vítima registrados pela polícia.</b> Posição e nome da rua são aproximados. O arquivo não diz se era moto ou carro. Nenhum dado pessoal das vítimas aparece aqui.</span><span class="acid-fonte">Fonte: <a href="${A.fonte_url}" target="_blank" rel="noopener">${esc(A.fonte)}</a></span>`;
    desenhar();
  }

  function esc(s){ return String(s ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c])); }

  function desenhar(){
    $("acid-anos").querySelectorAll("[data-a]").forEach(b => b.setAttribute("aria-pressed", b.dataset.a === ano));
    $("acid-filtros").querySelectorAll("[data-f]").forEach(b => b.setAttribute("aria-pressed", b.dataset.f === filtro));
    const anos = ano === "todos" ? A.anos.map(String) : [ano];
    const soma = k => anos.reduce((s,a) => s + (A.totais[a] ? A.totais[a][k] : 0), 0);
    const periodo = ano === "todos" ? `de ${A.anos[0]} até ${ultimoMes()}` : `em ${ano}`;
    $("acid-numeros").innerHTML = [
      [soma("acidentes"), "acidentes com vítima", ""],
      [soma("vitimas"), "pessoas feridas ou mortas", ""],
      [soma("fatais"), soma("fatais") === 1 ? "acidente com morte" : "acidentes com morte", "vermelho"],
      [soma("atropelamentos"), "atropelamentos", ""],
    ].map(([v,t,c]) => `<div class="an ${c}"><b>${fmt(v)}</b><span>${t} ${periodo}</span></div>`).join("");

    if(camada) camada.remove();
    camada = L.layerGroup();
    const lista = A.pontos.filter(p => (ano === "todos" || String(p[2]) === ano)
      && (filtro === "todos" || (filtro === "pedestre" ? p[6] === 1 : p[4] >= 3)));
    lista.sort((a,b) => a[4] - b[4]).forEach(p => {
      L.circleMarker([p[0], p[1]], {radius: p[4] >= 4 ? 8 : p[4] === 3 ? 6.5 : 5, color: "#111B22", weight: 1, fillColor: COR[p[4]], fillOpacity: .85})
        .bindPopup(`<b>${MES[p[3]-1]} de ${p[2]}</b><br>${p[5]} ${p[5] === 1 ? "vítima" : "vítimas"}, ${GRAV[p[4]]}${p[6] ? "<br>atropelamento" : ""}`)
        .addTo(camada);
    });
    camada.addTo(mapa);
    listar();
  }

  const obs = new IntersectionObserver(es => { if(es.some(e => e.isIntersecting)){ obs.disconnect(); iniciar(); } }, {rootMargin: "400px"});
  obs.observe(sec);
})();
