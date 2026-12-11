"""Organiza os dados brutos do SAPL em um único arquivo para o site.

Uso: python scripts/processar.py raw/ site/dados.json [url_da_versao_publicada]

Nada aqui cria dado novo: só conta, agrupa e liga cada número ao registro oficial.
Regras de prudência (veja a página "De onde vêm os números"):
- Presença é mostrada como "presente em X de Y sessões com presença lançada".
  Nunca "faltas". Só conta sessões que têm pelo menos uma presença lançada.
- Se o período no cargo informado pela API parecer não bater com os registros,
  o site mostra só o número de presenças, sem calcular sessões sem presença.
- Antes de publicar, confere se os totais não caíram de forma estranha em relação
  à versão já publicada. Se caíram, para com erro e o site fica como está.
"""
import unicodedata
import json
import os
import re
import sys
import time
import urllib.request
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import locais  # noqa: E402

SAPL = "https://sapl.alfenas.mg.leg.br"
SEQUENCIA_SUSPEITA = 10

# Temas por palavra-chave (só indicações). Uma indicação pode cair em mais de um tema.
TEMAS = [
    ("Asfalto e buracos", ["asfalt", "pavimenta", "buraco", "recape", "patrolamento", "cascalh", "calcamento", "bloquete", "meio-fio", "meio fio"]),
    ("Limpeza e roçada", ["limpeza", "capina", "poda", "rocad", "rocag", "entulho", "lixo", "mato ", "varricao", "desobstru"]),
    ("Trânsito e sinalização", ["transito", "sinaliz", "faixa de pedestre", "lombada", "redutor de velocidade", "semaforo", "estacionamento", "mao unica", "quebra-mola", "quebra mola", "placa de"]),
    ("Iluminação", ["ilumina", "lampada", "luminaria"]),
    ("Água, esgoto e drenagem", ["esgoto", "drenagem", "bueiro", "boca de lobo", "pluvia", "galeria", "agua", "enchente", "alagamento"]),
    ("Praças, esporte e lazer", ["praca", "pracinha", "academia ao ar livre", "quadra", "playground", "parquinho", "campo de futebol", "lazer", "esporte"]),
    ("Saúde", ["saude", "ubs", "psf", "medic", "posto de saude", "vacina"]),
    ("Educação", ["escola", "cemei", "creche", "educacao", "ensino"]),
]  # sessões seguidas sem presença no início ou fim do período


def carregar(pasta, nome):
    return json.load(open(os.path.join(pasta, nome + ".json"), encoding="utf-8"))



# ---------- respostas da Prefeitura ----------
# A Prefeitura responde requerimentos (e às vezes indicações) com uma matéria do tipo RESP cuja ementa
# cita o número: "Resposta ao requerimento de n.º 103/2026 ...". Ligamos as duas pelo número citado.
# Se a resposta cita um vereador que não é autor do pedido, a ligação é descartada (número errado no texto).
PADRAO_RESP = re.compile(r"(requerimento|req\.?|indicac\w*)s?\b[^0-9]{0,40}?(\d{1,4})(?:\s*[/.\-]\s*(\d{4}))?")


def _sem_acento(t):
    return unicodedata.normalize("NFKD", t or "").encode("ascii", "ignore").decode().lower()


def ligar_respostas(busca, fichas):
    alvo = {"REQ": {}, "IND": {}}
    for m in busca:
        if m["tipo"] in alvo:
            alvo[m["tipo"]][(int(m["numero"]), int(m["ano"]))] = m
    # como cada vereador pode aparecer escrito na resposta: nome parlamentar ou nome + sobrenome
    jeitos = {}
    for f in fichas:
        partes = _sem_acento(f.get("nome_completo") or "").split()
        jeitos[f["nome"]] = [_sem_acento(f["nome"])] + ([f"{partes[0]} {partes[1]}"] if len(partes) > 1 else [])
    ligados = 0
    for r in busca:
        if r["tipo"] != "RESP":
            continue
        e = _sem_acento(r["ementa"])
        citados = {nome for nome, js in jeitos.items() if any(j and j in e for j in js)}
        for pal, num, ano in PADRAO_RESP.findall(e):
            tipo = "REQ" if pal.startswith("req") else "IND"
            for a in ([int(ano)] if ano else [int(r["ano"]), int(r["ano"]) - 1]):
                m = alvo[tipo].get((int(num), a))
                if not m:
                    continue
                if citados and not (citados & set(m["autores"])):
                    break  # cita outro vereador: provável número errado, melhor não ligar
                m.setdefault("resp", []).append({"id": r["id"], "data": r["data"],
                                                 "k": "prazo" if ("prorroga" in e or "dilacao" in e) else "resposta"})
                r["de"] = m["id"]
                ligados += 1
                break
    for m in busca:
        if "resp" in m:
            m["resp"].sort(key=lambda x: x["data"] or "")
    print(f"respostas da Prefeitura ligadas a pedidos: {ligados}")

def main():
    pasta = sys.argv[1] if len(sys.argv) > 1 else "raw"
    saida = sys.argv[2] if len(sys.argv) > 2 else "site/dados.json"
    publicado = sys.argv[3] if len(sys.argv) > 3 else None

    hoje = time.strftime("%Y-%m-%d")
    caminho_ajustes = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "ajustes.json")
    ajustes = json.load(open(caminho_ajustes, encoding="utf-8"))["parlamentares"] if os.path.exists(caminho_ajustes) else {}
    legs = carregar(pasta, "legislaturas")
    leg = [l for l in legs if l["data_inicio"] <= hoje <= l["data_fim"]][0]

    parl = {p["id"]: p for p in carregar(pasta, "parlamentares")}
    partidos = {p["id"]: p for p in carregar(pasta, "partidos")}
    filiacoes = carregar(pasta, "filiacoes")
    mandatos = [m for m in carregar(pasta, "mandatos") if m["legislatura"] == leg["id"]]
    tipos_sessao = {t["id"]: t["nome"] for t in carregar(pasta, "tipos_sessao")}
    sessoes = {s["id"]: s for s in carregar(pasta, "sessoes")
               if s["legislatura"] == leg["id"] and s["data_inicio"] <= hoje}
    justificativas = carregar(pasta, "justificativas")

    # ---------- presença ----------
    presentes = defaultdict(set)
    for r in carregar(pasta, "presencas"):
        if r["sessao_plenaria"] in sessoes:
            presentes[r["sessao_plenaria"]].add(r["parlamentar"])
    com_presenca = sorted([s for s in sessoes.values() if presentes.get(s["id"])],
                          key=lambda s: (s["data_inicio"], s["id"]))
    sem_lancamento = sorted([s for s in sessoes.values() if not presentes.get(s["id"])],
                            key=lambda s: s["data_inicio"])

    # ---------- votos ----------
    registros = {r["id"]: r for r in carregar(pasta, "registros_votacao")}
    votos_leg = [v for v in carregar(pasta, "votos") if (v.get("data_hora") or "") >= leg["data_inicio"]]
    por_votacao = defaultdict(Counter)
    for v in votos_leg:
        por_votacao[v["votacao"]][v["voto"]] += 1
    divergentes = []
    for vid, c in por_votacao.items():
        r = registros.get(vid)
        if r and (r["numero_votos_sim"] != c["Sim"] or r["numero_votos_nao"] != c["Não"]):
            divergentes.append({"descricao": limpar_votacao(r["__str__"]),
                                "link": f"{SAPL}/materia/{r['materia']}",
                                "registro": f"Sim {r['numero_votos_sim']}, Não {r['numero_votos_nao']}",
                                "individuais": f"Sim {c['Sim']}, Não {c['Não']}"})

    # ---------- mesa diretora ----------
    sls = {s["id"]: s for s in carregar(pasta, "sessoes_legislativas")}
    mesas = {m["id"]: m for m in carregar(pasta, "mesas")}
    cargos = {c["id"]: c["descricao"] for c in carregar(pasta, "cargos_mesa")}
    mesa_por_ano = defaultdict(list)
    for c in carregar(pasta, "composicao_mesa"):
        sl = sls.get(mesas.get(c["mesa_diretora"], {}).get("sessao_legislativa"))
        if sl and sl["legislatura"] == leg["id"]:
            mesa_por_ano[sl["data_inicio"][:4]].append(
                {"cargo": cargos.get(c["cargo"], ""), "parlamentar": c["parlamentar"]})
    anos_leg = [str(a) for a in range(int(leg["data_inicio"][:4]), int(hoje[:4]) + 1)]

    # ---------- matérias ----------
    autores = {a["id"]: a for a in carregar(pasta, "autores")}
    tipos_mat = {t["id"]: t for t in carregar(pasta, "tipos_materia")}
    materias = carregar(pasta, "materias")

    def nome_autor(aid):
        a = autores.get(aid)
        if not a:
            return "?"
        if a["tipo"] == 2 and a["object_id"] in parl:
            return parl[a["object_id"]]["nome_parlamentar"]
        return a["nome"]

    caminho_resumos = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "dados_fixos", "resumos.json")
    resumos = json.load(open(caminho_resumos, encoding="utf-8")) if os.path.exists(caminho_resumos) else {}
    busca = []
    mat_por_parl = defaultdict(lambda: defaultdict(list))
    for m in materias:
        t = tipos_mat[m["tipo"]]
        item = {"id": m["id"], "tipo": t["sigla"], "numero": m["numero"], "ano": m["ano"],
                "data": m["data_apresentacao"], "ementa": (m["ementa"] or "").strip(),
                "autores": [nome_autor(a) for a in m["autores"]]}
        if resumos.get(str(m["id"])):
            item["resumo"] = resumos[str(m["id"])]
        if (m["data_apresentacao"] or "") > hoje:
            item["data_futura"] = True  # data registrada pela Câmara ainda não chegou: provável erro de digitação
        busca.append(item)
        for a in m["autores"]:
            au = autores.get(a)
            if au and au["tipo"] == 2:
                mat_por_parl[au["object_id"]][t["sigla"]].append(m["id"])

    # ---------- fichas ----------
    fichas = []
    for m in mandatos:
        p = parl[m["parlamentar"]]
        pid = p["id"]
        aj = ajustes.get(str(pid), {})
        inicio = aj.get("inicio") or m["data_inicio_mandato"] or leg["data_inicio"]
        fim = min(aj.get("fim") or m["data_fim_mandato"] or leg["data_fim"], hoje)
        no_periodo = [s for s in com_presenca if inicio <= s["data_inicio"] <= fim]
        presente_em = [s for s in com_presenca if pid in presentes[s["id"]]]
        sem = [s for s in no_periodo if pid not in presentes[s["id"]]]

        motivos = []
        if not p.get("ativo") and not aj.get("fim"):
            motivos.append("não consta como em exercício no sistema da Câmara")
        if m.get("tipo_afastamento") and p.get("ativo") and not aj.get("inicio"):
            motivos.append("o período no cargo informado pelo sistema tem alteração registrada")
        flags = [pid in presentes[s["id"]] for s in no_periodo]
        if flags and (not any(flags[:SEQUENCIA_SUSPEITA]) or not any(flags[-SEQUENCIA_SUSPEITA:])):
            motivos.append("há uma sequência longa sem presença no início ou no fim do período informado")
        confiavel = not motivos

        fil = [f for f in filiacoes if f["parlamentar"] == pid and not f.get("data_desfiliacao")]
        partido = partidos.get(fil[-1]["partido"], {}).get("sigla", "") if fil else ""

        cont = Counter(v["voto"] for v in votos_leg if v["parlamentar"] == pid)

        mats = {sig: sorted(ids, key=lambda i: -i) for sig, ids in mat_por_parl[pid].items()}

        fichas.append({
            "id": pid,
            "nome": p["nome_parlamentar"],
            "nome_completo": p["nome_completo"],
            "partido": partido,
            "em_exercicio": bool(p.get("ativo")),
            "titular": bool(m.get("titular")),
            "periodo_api": [m["data_inicio_mandato"], m["data_fim_mandato"]],
            "telefone_gabinete": p.get("telefone") or "",
            "email": p.get("email") or "",
            "link": f"{SAPL}/parlamentar/{pid}",
            "selo": aj.get("selo", ""),
            "nota": aj.get("nota", ""),
            "nota_votos": aj.get("nota_votos", ""),
            "ocultar_votos": bool(aj.get("ocultar_votos")),
            "votos_presidente": bool(aj.get("votos_presidente")),
            "fonte": aj.get("fonte", ""),
            "fonte_nome": aj.get("fonte_nome", ""),
            "inicio_ajustado": aj.get("inicio", ""),
            "cargos_mesa": [{"ano": ano, "cargo": c["cargo"]} for ano in anos_leg
                            for c in mesa_por_ano.get(ano, []) if c["parlamentar"] == pid],
            "presenca": {
                "presente": len(presente_em),
                "primeira": presente_em[0]["data_inicio"] if presente_em else None,
                "ultima": presente_em[-1]["data_inicio"] if presente_em else None,
                "periodo_confiavel": confiavel,
                "motivos": motivos,
                "sessoes_no_periodo": len(no_periodo) if confiavel else None,
                # um caractere por sessão com presença (ordem de data): 1 presente, 0 sem registro, - fora do período
                "mapa": "".join("1" if pid in presentes[s["id"]] else
                                ("0" if inicio <= s["data_inicio"] <= fim else "-")
                                for s in com_presenca) if confiavel else None,
                "sem_presenca": [{"data": s["data_inicio"], "sessao": s["__str__"],
                                  "link": f"{SAPL}/sessao/{s['id']}"} for s in sem] if confiavel else None,
            },
            # só participação: votou (sim, não ou abstenção) e "não votou"
            "votos": {"votou": cont.get("Sim", 0) + cont.get("Não", 0) + cont.get("Abstenção", 0),
                      "nao_votou": cont.get("Não Votou", 0)},
            "materias": mats,
        })
    fichas.sort(key=lambda f: (not f["em_exercicio"], f["nome"]))

    # ---------- resumo da cidade: quem mais propôs, o que mais pedem, bairros ----------
    quem = sorted(({"id": f["id"], "nome": f["nome"], "partido": f["partido"],
                    "total": sum(len(v) for v in f["materias"].values())} for f in fichas),
                  key=lambda x: -x["total"])
    indicacoes = [m for m in busca if m["tipo"] == "IND"]
    temas = {nome: [] for nome, _ in TEMAS}
    temas_do = defaultdict(list)  # id da indicação -> temas
    sem_tema = []
    for m in indicacoes:
        t = locais.norm(m["ementa"]) + " "
        t_bruto = locais.unicodedata.normalize("NFD", m["ementa"].lower()).encode("ascii", "ignore").decode() + " "
        achou = False
        for nome, palavras in TEMAS:
            if any(w in t_bruto or w in t for w in palavras):
                temas[nome].append(m["id"])
                temas_do[m["id"]].append(nome)
                achou = True
        if not achou:
            sem_tema.append(m["id"])

    cache_ruas_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "dados_fixos", "ruas_viacep.json")
    cache_ruas = json.load(open(cache_ruas_path, encoding="utf-8")) if os.path.exists(cache_ruas_path) else {}
    nomes_bairros = {}  # nome normalizado -> nome dos Correios
    for lista in cache_ruas.values():
        for r in lista:
            if r.get("bairro"):
                nomes_bairros.setdefault(locais.norm(r["bairro"]), r["bairro"])

    import difflib

    def bairro_oficial(texto):
        n = re.sub(r"\s+(de )?alfenas$", "", locais.norm(texto))
        if n in nomes_bairros:
            return nomes_bairros[n]
        parecido = difflib.get_close_matches(n, list(nomes_bairros), n=1, cutoff=0.9)
        if parecido:
            return nomes_bairros[parecido[0]]
        sem_prefixo = re.sub(r"^(jardim|vila|residencial|parque|conjunto habitacional|bairro)\s+", "", n)
        candidatos = [v for k, v in nomes_bairros.items()
                      if re.sub(r"^(jardim|vila|residencial|parque|conjunto habitacional)\s+", "", k) == sem_prefixo]
        if len(candidatos) == 1:
            return candidatos[0]
        return texto  # fica como está escrito no texto

    por_bairro = defaultdict(list)
    so_referencia, sem_local, cidade_toda = [], [], []
    como_cont = Counter()
    for m in indicacoes:
        ex = locais.extrair(m["ementa"])
        bairros_m, como = [], ""
        if ex["bairros"]:
            bairros_m = list(dict.fromkeys(bairro_oficial(b) for b in ex["bairros"]))
            como = "texto"
        else:
            for tipo_r, nome_r, num in ex["ruas"]:
                b, motivo = locais.bairro_por_rua(tipo_r, nome_r, num, cache_ruas)
                if b and b not in bairros_m:
                    bairros_m.append(b)
                    como = motivo
        local = {}
        if bairros_m:
            local["bairros"] = bairros_m
            local["como"] = como
            for b in bairros_m:
                por_bairro[b].append(m["id"])
            como_cont[como] += 1
        elif ex["referencias"]:
            local["referencia"] = ex["referencias"][0]
            so_referencia.append(m["id"])
        elif ex["ruas"]:
            local["rua"] = f"{ex['ruas'][0][0]} {ex['ruas'][0][1]}"
            sem_local.append(m["id"])
        else:
            cidade_toda.append(m["id"])
        if ex["ruas"] and "rua" not in local:
            local["rua"] = f"{ex['ruas'][0][0]} {ex['ruas'][0][1]}"
        if local:
            m["local"] = local

    # ---------- o problema que não some: mesmo tipo de pedido, mesma rua ----------
    por_rua_tema = defaultdict(list)
    nome_rua = {}
    for m in indicacoes:
        ruas_m = {}
        for tipo_r, nome_r, _ in locais.extrair(m["ementa"])["ruas"]:
            chave = (tipo_r, locais.norm(nome_r))
            ruas_m.setdefault(chave, f"{tipo_r} {nome_r}")
        for chave, rotulo in ruas_m.items():
            nome_rua.setdefault(chave, rotulo)
            for tema in temas_do.get(m["id"], []):
                por_rua_tema[(chave, tema)].append(m)
    repetidos = []
    for (chave, tema), ms in por_rua_tema.items():
        if len(ms) < 3:
            continue
        ms = sorted(ms, key=lambda x: (x["data"] or "", x["id"]))
        bairros_r = Counter(b for x in ms for b in x.get("local", {}).get("bairros", []))
        vereadores = {a for x in ms for a in x["autores"]}
        repetidos.append({
            "rua": nome_rua[chave], "tema": tema, "vezes": len(ms),
            # só mostra bairro se todos os pedidos apontam o mesmo (avenida longa passa por vários)
            "bairro": next(iter(bairros_r)) if len(bairros_r) == 1 else "",
            "vereadores": len(vereadores),
            "de": ms[0]["data"], "ate": ms[-1]["data"],
            "ids": [x["id"] for x in reversed(ms)],
        })
    repetidos.sort(key=lambda r: (-r["vezes"], r["rua"]))

    resumo = {
        "repetidos": repetidos,
        "quem": quem,
        "temas": [{"nome": nome, "ids": ids} for nome, ids in sorted(temas.items(), key=lambda x: -len(x[1]))],
        "sem_tema": sem_tema,
        "total_indicacoes": len(indicacoes),
        "bairros": [{"nome": b, "ids": ids} for b, ids in sorted(por_bairro.items(), key=lambda x: (-len(x[1]), x[0]))],
        "so_referencia": so_referencia,
        "sem_bairro": sem_local,
        "cidade_toda": cidade_toda,
        "como": dict(como_cont),
        "ruas_consultadas": len(cache_ruas),
    }

    # ---------- Prefeitura: o que o prefeito enviou à Câmara ----------
    executivo = [a for a in autores.values() if a["tipo"] == 7 or "prefeitura" in a["nome"].lower()]
    ids_exec = {a["id"] for a in executivo}
    pref_mats = defaultdict(list)
    for m in materias:
        if ids_exec & set(m["autores"]):
            pref_mats[tipos_mat[m["tipo"]]["sigla"]].append(m["id"])
    prefeitura = {
        "nomes": [a["nome"] for a in executivo if any(a["id"] in mm["autores"] for mm in materias)],
        "materias": {k: sorted(v, key=lambda i: -i) for k, v in pref_mats.items()},
    }

    ligar_respostas(busca, fichas)
    dados = {
        "resumo": resumo,
        "gerado_em": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "coleta": carregar(pasta, "coleta"),
        "fonte": SAPL,
        "legislatura": {"numero": leg["numero"], "inicio": leg["data_inicio"], "fim": leg["data_fim"]},
        "sessoes": {
            "total": len(sessoes),
            "com_presenca": len(com_presenca),
            "datas": [s["data_inicio"] for s in com_presenca],
            "sem_lancamento": [{"data": s["data_inicio"], "sessao": s["__str__"],
                                "tipo": tipos_sessao.get(s["tipo"], ""),
                                "link": f"{SAPL}/sessao/{s['id']}"} for s in sem_lancamento],
            "por_tipo": dict(Counter(tipos_sessao.get(s["tipo"], "") for s in com_presenca)),
        },
        "justificativas_registradas": len(justificativas),
        "mesa": {ano: [{"cargo": c["cargo"], "nome": parl[c["parlamentar"]]["nome_parlamentar"]}
                       for c in mesa_por_ano.get(ano, [])] for ano in anos_leg},
        "votacoes": {"total": len(por_votacao), "votos": len(votos_leg), "divergentes": divergentes},
        "tipos_materia": {t["sigla"]: t["descricao"] for t in tipos_mat.values()},
        "fichas": fichas,
        # data futura (erro da Câmara) não pode ficar no topo: ordena como se fosse de hoje
        "materias": sorted(busca, key=lambda x: (min(x["data"] or "", hoje), x["id"]), reverse=True),
    }

    validar(dados, publicado)
    os.makedirs(os.path.dirname(saida) or ".", exist_ok=True)
    json.dump(dados, open(saida, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    print(f"ok: {len(fichas)} fichas, {len(busca)} matérias, {len(com_presenca)} sessões com presença, "
          f"{len(por_votacao)} votações")


def limpar_votacao(s):
    # "Ordem: Ordem do Dia/Expediente: 36 - Projeto de Lei ... - Votação: Aprovada por todos"
    s = s.split(" - Parlamentar:")[0]
    if " - " in s:
        s = s.split(" - ", 1)[1]
    return s


def validar(dados, url_publicado):
    """Bloqueia a publicação se os dados vierem incompletos ou estranhos."""
    erros = []
    em_ex = [f for f in dados["fichas"] if f["em_exercicio"]]
    if len(em_ex) < 9:
        erros.append(f"só {len(em_ex)} vereadores em exercício")
    if dados["sessoes"]["com_presenca"] < 1:
        erros.append("nenhuma sessão com presença")
    if not dados["materias"]:
        erros.append("nenhuma matéria")
    if url_publicado:
        try:
            if os.path.exists(url_publicado):
                antigo = json.load(open(url_publicado, encoding="utf-8"))
            else:
                with urllib.request.urlopen(url_publicado, timeout=60) as r:
                    antigo = json.loads(r.read().decode("utf-8"))
            for nome, novo, velho in [
                ("matérias", len(dados["materias"]), len(antigo["materias"])),
                ("sessões com presença", dados["sessoes"]["com_presenca"], antigo["sessoes"]["com_presenca"]),
                ("votos", dados["votacoes"]["votos"], antigo["votacoes"]["votos"]),
            ]:
                if novo < velho * 0.95:
                    erros.append(f"{nome} caiu de {velho} para {novo}")
        except Exception as e:
            print(f"aviso: não consegui ler a versão publicada ({e}); seguindo só com as outras checagens")
    if erros:
        raise SystemExit("NÃO PUBLICAR: " + "; ".join(erros))


if __name__ == "__main__":
    main()
