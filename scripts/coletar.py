"""Coleta os dados brutos da API pública do SAPL da Câmara Municipal de Alfenas.

Uso: python scripts/coletar.py raw/

Regras:
- Toda paginação usa ordenação por id (o=id). Sem isso a API repete e perde registros.
- Coleta devagar (pausa entre chamadas) e se identifica.
- Confere se a quantidade baixada bate com o total informado pela API. Se não bater, para com erro.
"""
import json
import os
import sys
import time
import urllib.request

BASE = "https://sapl.alfenas.mg.leg.br/api/"
UA = "SAPLFacil/1.0 (projeto civico independente; github.com/sauloteixeira-dev/SAPLFacil)"
PAUSA = 1.0


def get(url, tentativas=6):
    url = url if url.startswith("http") else BASE + url
    url = url.replace("http://", "https://")
    erro = None
    for i in range(tentativas):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=60) as r:
                dados = json.loads(r.read().decode("utf-8"))
            time.sleep(PAUSA)
            return dados
        except Exception as e:  # rede instável ou servidor ocupado: espera e tenta de novo
            erro = e
            time.sleep(3 + 3 * i)
    raise RuntimeError(f"Falha ao acessar {url}: {erro}")


def todos(caminho, page_size=100):
    sep = "&" if "?" in caminho else "?"
    base = f"{caminho}{sep}o=id&page_size={page_size}"
    dados = get(base)
    total = dados["pagination"]["total_entries"]
    itens = list(dados["results"])
    while dados["pagination"].get("next_page"):
        dados = get(f"{base}&page={dados['pagination']['next_page']}")
        itens.extend(dados["results"])
    ids = [x["id"] for x in itens]
    if len(itens) != total or len(set(ids)) != len(ids):
        raise RuntimeError(f"{caminho}: baixados {len(itens)} ({len(set(ids))} únicos), API informa {total}")
    return itens


FONTES = {
    "parlamentares": "parlamentares/parlamentar/",
    "filiacoes": "parlamentares/filiacao/",
    "partidos": "parlamentares/partido/",
    "mandatos": "parlamentares/mandato/",
    "legislaturas": "parlamentares/legislatura/",
    "sessoes_legislativas": "parlamentares/sessaolegislativa/",
    "mesas": "parlamentares/mesadiretora/",
    "composicao_mesa": "parlamentares/composicaomesa/",
    "cargos_mesa": "parlamentares/cargomesa/",
    "tipos_sessao": "sessao/tiposessaoplenaria/",
    "sessoes": "sessao/sessaoplenaria/",
    "presencas": "sessao/sessaoplenariapresenca/",
    "justificativas": "sessao/justificativaausencia/",
    "registros_votacao": "sessao/registrovotacao/",
    "votos": "sessao/votoparlamentar/",
    "autores": "base/autor/",
    "tipos_materia": "materia/tipomaterialegislativa/",
}


def main():
    destino = sys.argv[1] if len(sys.argv) > 1 else "raw"
    os.makedirs(destino, exist_ok=True)
    for nome, caminho in FONTES.items():
        itens = todos(caminho)
        json.dump(itens, open(os.path.join(destino, nome + ".json"), "w"), ensure_ascii=False)
        print(f"{nome}: {len(itens)}")

    # Matérias da legislatura atual (anos da legislatura até hoje)
    legs = json.load(open(os.path.join(destino, "legislaturas.json")))
    hoje = time.strftime("%Y-%m-%d")
    atual = [l for l in legs if l["data_inicio"] <= hoje <= l["data_fim"]][0]
    materias = []
    for ano in range(int(atual["data_inicio"][:4]), int(hoje[:4]) + 1):
        materias += todos(f"materia/materialegislativa/?ano={ano}")
    json.dump(materias, open(os.path.join(destino, "materias.json"), "w"), ensure_ascii=False)
    print(f"materias: {len(materias)}")
    json.dump({"coletado_em": time.strftime("%Y-%m-%dT%H:%M:%S%z")}, open(os.path.join(destino, "coleta.json"), "w"))


if __name__ == "__main__":
    main()
