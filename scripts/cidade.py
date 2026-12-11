"""
Segurança e incêndios em Alfenas, a partir dos dados abertos de Minas Gerais (dados.mg.gov.br).

- Sejusp-MG: crimes violentos, homicídios, lesão corporal, furtos e violência contra a mulher.
- Corpo de Bombeiros (CBMMG): explosões e incêndios.

Esses arquivos NÃO têm endereço nem coordenada: só quantos casos houve no município em cada mês.
Por isso o site mostra gráficos, não mapa. Nada pessoal é guardado.
Crimes em que poucos casos poderiam ajudar a identificar a vítima (estupro, violência contra a mulher)
ficam só com o total do ano.

Se um ano já fechado cair muito em relação ao arquivo anterior, para sem salvar.
"""
import csv, io, json, os, sys, time, unicodedata, urllib.request

PORTAL = "https://dados.mg.gov.br/api/3/action/package_show?id="
UA = "AlfenasEmDados/1.0 (projeto civico independente de Alfenas-MG)"
ALFENAS = "310160"
ANO_INICIO = 2019


def abrir(url, timeout=600):
    return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=timeout)


def arquivos(pacote):
    with abrir(PORTAL + pacote, 60) as r:
        res = json.load(r)["result"]["resources"]
    return [x for x in res if (x.get("format") or "").upper() == "CSV"]


def linhas(url):
    """Lê o CSV aos poucos (alguns têm mais de 10 MB) e devolve dicionários."""
    with abrir(url) as r:
        texto = io.TextIOWrapper(r, encoding="utf-8-sig", errors="replace", newline="")
        for linha in csv.DictReader(texto, delimiter=";"):
            yield {k.strip().lower(): (v or "").strip() for k, v in linha.items() if k}


def norma(t):
    """Maiúsculas e sem acento: os arquivos de anos diferentes escrevem os nomes de jeitos diferentes."""
    return unicodedata.normalize("NFKD", t or "").encode("ascii", "ignore").decode().upper().strip()


def inteiro(x):
    try:
        return int(float(str(x).replace(",", ".")))
    except ValueError:
        return 0


# séries mensais (aparecem mês a mês) e anuais (só total do ano, para não expor vítimas)
SERIES = {
    "homicidios":     {"nome": "Homicídios", "detalhe": "Vítimas de homicídio consumado", "mensal": True},
    "tent_homicidio": {"nome": "Tentativas de homicídio", "detalhe": "Homicídios tentados", "mensal": True},
    "roubos":         {"nome": "Roubos", "detalhe": "Roubos consumados (com violência ou ameaça)", "mensal": True},
    "furtos":         {"nome": "Furtos", "detalhe": "Furtos consumados (sem violência)", "mensal": True},
    "lesao":          {"nome": "Lesão corporal", "detalhe": "Agressões que causaram ferimento", "mensal": True},
    "estupros":       {"nome": "Estupros", "detalhe": "Estupros consumados, incluindo de vulnerável", "mensal": False},
    "mulher":         {"nome": "Violência contra a mulher", "detalhe": "Registros de violência doméstica e familiar contra a mulher", "mensal": False},
}

GRUPOS_FOGO = [  # (chave, nome, palavras no tipo de ocorrência)
    ("lixo", "Lixo e entulho", ["LIXO", "ENTULHO", "CACAMBA"]),
    ("vegetacao", "Lotes, pastos e mato", ["VEGETA", "RURAL", "MATA", "PASTO", "PASTAGEM", "LAVOURA", "AGRICOLA", "CERRADO", "LOTE", "TERRENO", "FLORESTA", "RODOVIA", "AREA URBANA", "NAO PROTEGIDA", "REFLORESTAMENTO"]),
    ("edificacao", "Casas, comércios e prédios", ["EDIFICA", "RESIDEN", "COMERC", "INDUSTR", "PREDIO", "HABITA"]),
    ("veiculo", "Veículos", ["VEICULO", "AUTOMOTOR", "AERONAVE", "EMBARCA"]),
]


def grupo_fogo(descricao):
    d = norma(descricao)
    for chave, _, palavras in GRUPOS_FOGO:
        if any(p in d for p in palavras):
            return chave
    return "outros"


def somar(dest, ano, mes, n):
    if ano < ANO_INICIO or not (1 <= mes <= 12):
        return
    dest.setdefault(str(ano), [0] * 12)[mes - 1] += n


def main():
    saida = sys.argv[1] if len(sys.argv) > 1 else "site/cidade.json"
    anterior = json.load(open(saida, encoding="utf-8")) if os.path.exists(saida) else None
    seg = {k: {} for k in SERIES}
    fogo = {k: {} for k, _, _ in GRUPOS_FOGO + [("outros", "", [])]}
    tipos_fogo = {}

    # crimes violentos: um arquivo por ano
    mapa_cv = {"HOMICIDIO TENTADO": "tent_homicidio", "ROUBO CONSUMADO": "roubos",
               "ESTUPRO CONSUMADO": "estupros", "ESTUPRO DE VULNERAVEL CONSUMADO": "estupros"}
    for arq in arquivos("crimes-violentos"):
        for l in linhas(arq["url"]):
            nat = norma(l.get("natureza"))
            if l.get("cod_municipio") == ALFENAS and nat in mapa_cv:
                somar(seg[mapa_cv[nat]], inteiro(l["ano"]), inteiro(l["mes"]), inteiro(l["registros"]))

    for pacote, chave in [("sejusp_homicidio_consumado", "homicidios"),
                          ("sejusp_lesao_corporal_consumado", "lesao"),
                          ("sejusp_furto_consumado", "furtos")]:
        for arq in arquivos(pacote):
            for l in linhas(arq["url"]):
                if l.get("cod_ibge") == ALFENAS:
                    somar(seg[chave], inteiro(l.get("ano_fato")), inteiro(l["mes"]), inteiro(l["registros"]))

    for arq in arquivos("violencia-contra-mulher"):
        nome = (arq.get("name") or "").lower()
        if "violencia" not in nome:
            continue  # feminicídios: poucos casos, identificariam a vítima
        ano = inteiro(nome.split()[-1])
        if ano < ANO_INICIO:
            continue
        for l in linhas(arq["url"]):
            if l.get("municipio_cod") == ALFENAS:
                somar(seg["mulher"], inteiro(l["ano"]), inteiro(l["mes"]), inteiro(l.get("qtde_vitimas") or 1))

    for arq in arquivos("explosao-e-incendio"):
        for l in linhas(arq["url"]):
            if l.get("cdmunicipioibge6", "").split(",")[0] == ALFENAS:
                g = grupo_fogo(l.get("natureza_descricao", ""))
                n = inteiro(l.get("quantidade_ocorrencias"))
                somar(fogo[g], inteiro(l["ano"]), inteiro(l["mes"]), n)
                tipos_fogo[l.get("natureza_descricao", "")] = tipos_fogo.get(l.get("natureza_descricao", ""), 0) + n

    def ultimo_mes(series):
        """Último ano/mês com algum registro (para dizer até quando vão os dados)."""
        fim = (0, 0)
        for s in series.values():
            for ano, meses in s.items():
                for i, v in enumerate(meses):
                    if v:
                        fim = max(fim, (int(ano), i + 1))
        return {"ano": fim[0], "mes": fim[1]}

    def mensais(s, k):
        return s if SERIES[k]["mensal"] else {a: [sum(m)] for a, m in s.items()}

    dados = {
        "coletado_em": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "seguranca": {
            "fonte": "Sejusp-MG, dados abertos (Registros de Eventos de Defesa Social)",
            "fonte_url": "https://dados.mg.gov.br/organization/secretaria-de-estado-de-justica-e-seguranca-publica-sejusp",
            "ate": ultimo_mes({k: v for k, v in seg.items() if SERIES[k]["mensal"]}),
            "series": [{"chave": k, **SERIES[k], "dados": mensais(seg[k], k)} for k in SERIES],
        },
        "incendios": {
            "fonte": "Corpo de Bombeiros Militar de MG, dados abertos: Explosão e Incêndio",
            "fonte_url": "https://dados.mg.gov.br/dataset/explosao-e-incendio",
            "ate": ultimo_mes(fogo),
            "series": [{"chave": k, "nome": n, "dados": fogo[k]} for k, n, _ in GRUPOS_FOGO]
                      + [{"chave": "outros", "nome": "Outros", "dados": fogo["outros"]}],
            "tipos": sorted(([t, n] for t, n in tipos_fogo.items()), key=lambda x: -x[1])[:15],
        },
    }

    total = lambda d: sum(sum(m) for s in d["series"] for m in s["dados"].values())
    if total(dados["seguranca"]) == 0 or total(dados["incendios"]) == 0:
        raise SystemExit("NÃO SALVAR: algum arquivo veio sem nenhum registro de Alfenas")
    # conferência: ano já fechado não pode encolher muito
    if anterior:
        ano_atual = time.localtime().tm_year
        for bloco in ("seguranca", "incendios"):
            antes = {s["chave"]: s["dados"] for s in anterior.get(bloco, {}).get("series", [])}
            for s in dados[bloco]["series"]:
                for ano, meses in antes.get(s["chave"], {}).items():
                    agora = sum(s["dados"].get(ano, [0]))
                    if int(ano) < ano_atual and sum(meses) >= 20 and agora < 0.8 * sum(meses):
                        raise SystemExit(f"NÃO SALVAR: {s['nome']} {ano} caiu de {sum(meses)} para {agora}")

    json.dump(dados, open(saida, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    for b in ("seguranca", "incendios"):
        print(b, "até", dados[b]["ate"], {s["chave"]: {a: sum(m) for a, m in s["dados"].items()} for s in dados[b]["series"]})


if __name__ == "__main__":
    main()
