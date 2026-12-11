"""Acidentes de trânsito com vítima em Alfenas, a partir dos dados abertos da Sejusp-MG (boletins REDS).

Uso: python scripts/acidentes.py site/acidentes.json

- Baixa os arquivos anuais "Vítimas de Acidente de Trânsito" do portal dados.mg.gov.br.
- Fica só com Alfenas e junta as vítimas de cada ocorrência num ponto do mapa.
- NÃO guarda nada pessoal: nada de idade, sexo, cor, escolaridade ou número da ocorrência.
  Cada ponto tem só: coordenada, ano, mês, gravidade, quantas vítimas e se houve pedestre.
- Acha os pontos com mais acidentes (raio de 100 m) e dá nome de rua pelo OpenStreetMap.
- Se o total de um ano já fechado cair muito em relação ao arquivo anterior, para sem salvar.
"""
import csv
import io
import json
import math
import os
import sys
import time
import urllib.parse
import urllib.request

PACOTE = "sejusp_vitimas_acidentes_transito"
CKAN = "https://dados.mg.gov.br/api/3/action/package_show?id=" + PACOTE
CODIGO_ALFENAS = "310160"
ANO_INICIO = 2024
UA = "SAPLFacil/1.0 (projeto civico independente de Alfenas-MG)"
RAIO_M = 100
GRAVIDADE = {  # quanto maior, mais grave
    "FATAL": 4, "GRAVES OU INCONSCIENTE": 3, "LEVES": 2,
    "GRAU DA LESAO - IGNORADO": 1, "SEM LESOES APARENTES": 0, "": 1,
}
AQUI = os.path.dirname(os.path.abspath(__file__))
CACHE_LUGARES = os.path.join(AQUI, "..", "dados_fixos", "acidentes_lugares.json")


def abrir(url, timeout=600):
    return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=timeout)


def recursos_por_ano():
    with abrir(CKAN, 60) as r:
        pacote = json.load(r)["result"]
    anos = {}
    for rec in pacote["resources"]:
        nome = rec.get("name", "")
        if rec.get("format", "").upper() == "CSV" and nome[-4:].isdigit():
            anos[int(nome[-4:])] = rec["url"]
    return dict(sorted((a, u) for a, u in anos.items() if a >= ANO_INICIO))


def ler_ano(url):
    """Lê o CSV aos poucos (o arquivo do estado é grande) e devolve as ocorrências de Alfenas."""
    ocorrencias = {}
    for tentativa in range(4):
        try:
            with abrir(url) as r:
                texto = io.TextIOWrapper(r, encoding="utf-8-sig", errors="replace", newline="")
                for linha in csv.DictReader(texto, delimiter=";"):
                    if not linha.get("codigo_municipio_fato", "").startswith(CODIGO_ALFENAS):
                        continue
                    chave = linha["numero_ocorrencia_associado"]
                    oc = ocorrencias.setdefault(chave, {"lat": None, "lon": None, "ano": None, "mes": None,
                                                        "grav": 0, "vitimas": 0, "pedestre": False})
                    if oc["lat"] is None and linha.get("latitude_sirgas2000", "").strip():
                        oc["lat"] = round(float(linha["latitude_sirgas2000"].replace(",", ".")), 5)
                        oc["lon"] = round(float(linha["longitude_sirgas2000"].replace(",", ".")), 5)
                    oc["ano"] = int(linha["ano_fato"])
                    oc["mes"] = int(float(linha["mes_numerico_fato"].replace(",", ".")))
                    oc["grav"] = max(oc["grav"], GRAVIDADE.get(linha.get("condicao_fisica_descricao", "").strip(), 1))
                    oc["vitimas"] += 1
                    if "PEDESTRE" in linha.get("envolvimento_descricao", ""):
                        oc["pedestre"] = True
            return list(ocorrencias.values())
        except Exception as e:
            print(f"aviso: falha lendo {url}: {e}")
            ocorrencias = {}
            time.sleep(10 * (tentativa + 1))
    raise RuntimeError(f"não consegui baixar {url}")


def distancia(a, b):
    dlat = math.radians(b[0] - a[0])
    dlon = math.radians(b[1] - a[1]) * math.cos(math.radians((a[0] + b[0]) / 2))
    return 6371000 * math.hypot(dlat, dlon)


def pontos_criticos(ocs, quantos=30, minimo=3):
    """Escolhe, um por vez, o ponto com mais acidentes num raio de 100 m, sem repetir a mesma área."""
    pts = [(o["lat"], o["lon"]) for o in ocs if o["lat"] is not None]
    vizinhos = [[j for j, q in enumerate(pts) if distancia(p, q) <= RAIO_M] for p in pts]
    usados, criticos = set(), []
    for i in sorted(range(len(pts)), key=lambda k: -len(vizinhos[k])):
        grupo = [j for j in vizinhos[i] if j not in usados]
        if len(grupo) < minimo or i in usados:
            continue
        usados.update(vizinhos[i])
        lat = sum(pts[j][0] for j in grupo) / len(grupo)
        lon = sum(pts[j][1] for j in grupo) / len(grupo)
        criticos.append({"lat": round(lat, 5), "lon": round(lon, 5), "idx": grupo})
        if len(criticos) == quantos:
            break
    return criticos


def nome_do_lugar(lat, lon, cache):
    chave_antiga = f"{lat:.4f},{lon:.4f}"
    if chave_antiga in cache:
        return cache[chave_antiga]
    # grade de uns 100 m: pontos críticos vizinhos (de filtros diferentes) reaproveitam o mesmo nome
    chave = f"g{round(lat*900)/900:.5f},{round(lon*900)/900:.5f}"
    if chave in cache:
        return cache[chave]
    try:
        url = ("https://nominatim.openstreetmap.org/reverse?format=jsonv2&zoom=17&addressdetails=1&"
               + urllib.parse.urlencode({"lat": lat, "lon": lon}))
        with abrir(url, 40) as r:
            a = json.load(r).get("address", {})
        rua = a.get("road") or a.get("pedestrian") or ""
        bairro = a.get("suburb") or a.get("neighbourhood") or a.get("quarter") or ""
        cache[chave] = {"rua": rua, "bairro": bairro}
        time.sleep(1.2)  # regra de uso do OpenStreetMap: no máximo 1 consulta por segundo
    except Exception as e:
        print(f"aviso: sem nome de rua para {chave}: {e}")
        time.sleep(5)  # o OpenStreetMap pediu calma: espera antes da próxima
        return {"rua": "", "bairro": ""}
    return cache[chave]


def main():
    saida = sys.argv[1] if len(sys.argv) > 1 else "site/acidentes.json"
    anterior = json.load(open(saida, encoding="utf-8")) if os.path.exists(saida) else None
    urls = recursos_por_ano()
    if not urls:
        raise SystemExit("NÃO SALVAR: o portal não listou nenhum arquivo anual")
    todas = []
    for ano, url in urls.items():
        ocs = ler_ano(url)
        print(f"{ano}: {len(ocs)} acidentes com vítima em Alfenas")
        todas += ocs

    totais = {}
    for ano in urls:
        oa = [o for o in todas if o["ano"] == ano]
        totais[str(ano)] = {
            "acidentes": len(oa), "vitimas": sum(o["vitimas"] for o in oa),
            "fatais": sum(1 for o in oa if o["grav"] == 4),
            "graves": sum(1 for o in oa if o["grav"] == 3),
            "atropelamentos": sum(1 for o in oa if o["pedestre"]),
            "sem_local": sum(1 for o in oa if o["lat"] is None),
            "ultimo_mes": max((o["mes"] for o in oa), default=0),
        }

    # conferência: ano já fechado não pode encolher muito de uma coleta para outra
    if anterior:
        ano_atual = time.localtime().tm_year
        for ano, t in anterior.get("totais", {}).items():
            if int(ano) < ano_atual and ano in totais and totais[ano]["acidentes"] < 0.8 * t["acidentes"]:
                raise SystemExit(f"NÃO SALVAR: {ano} caiu de {t['acidentes']} para {totais[ano]['acidentes']} acidentes")

    com_local = [o for o in todas if o["lat"] is not None]
    cache = json.load(open(CACHE_LUGARES, encoding="utf-8")) if os.path.exists(CACHE_LUGARES) else {}
    def resumo_criticos(ocs, minimo):
        lista = []
        for c in pontos_criticos(ocs, minimo=minimo):
            grupo = [ocs[j] for j in c["idx"]]
            lugar = nome_do_lugar(c["lat"], c["lon"], cache)
            lista.append({
                "lat": c["lat"], "lon": c["lon"], "rua": lugar["rua"], "bairro": lugar["bairro"],
                "acidentes": len(grupo), "vitimas": sum(o["vitimas"] for o in grupo),
                "fatais": sum(1 for o in grupo if o["grav"] == 4),
                "graves": sum(1 for o in grupo if o["grav"] == 3),
                "atropelamentos": sum(1 for o in grupo if o["pedestre"]),
            })
        lista.sort(key=lambda c: (-c["acidentes"], -c["vitimas"]))
        return lista

    # uma lista de pontos críticos para cada combinação de ano e filtro do mapa
    filtros = {"todos": lambda o: True, "pedestre": lambda o: o["pedestre"], "grave": lambda o: o["grav"] >= 3}
    criticos = {}
    for ano in ["todos"] + [str(a) for a in urls]:
        for nome_f, f in filtros.items():
            ocs = [o for o in com_local if (ano == "todos" or str(o["ano"]) == ano) and f(o)]
            criticos[f"{ano}|{nome_f}"] = resumo_criticos(ocs, 3 if nome_f == "todos" else 2)
            json.dump(cache, open(CACHE_LUGARES, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    os.makedirs(os.path.dirname(CACHE_LUGARES), exist_ok=True)
    json.dump(cache, open(CACHE_LUGARES, "w", encoding="utf-8"), ensure_ascii=False, indent=0)

    dados = {
        "fonte": "Sejusp-MG, dados abertos: Vítimas de Acidente de Trânsito (REDS)",
        "fonte_url": "https://dados.mg.gov.br/dataset/" + PACOTE,
        "coletado_em": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "anos": [int(a) for a in totais],
        "totais": totais,
        # cada ponto: [lat, lon, ano, mês, gravidade (0-4), vítimas, pedestre (0/1)]
        "pontos": [[o["lat"], o["lon"], o["ano"], o["mes"], o["grav"], o["vitimas"], int(o["pedestre"])]
                   for o in sorted(com_local, key=lambda o: (o["ano"], o["mes"]))],
        "criticos": criticos,
    }
    json.dump(dados, open(saida, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    print(f"ok: {len(com_local)} pontos no mapa, {sum(len(v) for v in criticos.values())} pontos críticos em {len(criticos)} combinações")


if __name__ == "__main__":
    main()
