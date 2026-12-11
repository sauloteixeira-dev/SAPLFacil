"""Coleta os dados da legislatura atual da API pública do SAPL da Câmara Municipal de Alfenas.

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
import urllib.error
import urllib.request

BASE = "https://sapl.alfenas.mg.leg.br/api/"
UA = "SAPLFacil/1.0 (projeto civico independente; github.com/sauloteixeira-dev/SAPLFacil)"
PAUSA = 1.5  # segundos entre chamadas, para não pesar no servidor da Câmara


def get(url, tentativas=6):
    """Busca uma página da API. Se a Câmara pedir para esperar (429/503) ou recusar (403),
    espera mais a cada tentativa. Se continuar recusando, para com uma mensagem clara."""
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
        except urllib.error.HTTPError as e:
            erro = e
            if e.code in (403, 429, 503):
                espera = int(e.headers.get("Retry-After") or 0) or 30 * (i + 1)
                print(f"aviso: a Câmara respondeu {e.code}; esperando {espera}s antes de tentar de novo")
                time.sleep(min(espera, 300))
                continue
            if e.code == 404:
                raise RuntimeError(f"Endereço não existe mais na API ({url}). A Câmara pode ter mudado o sistema.")
            time.sleep(3 + 3 * i)
        except Exception as e:  # rede instável: espera e tenta de novo
            erro = e
            time.sleep(3 + 3 * i)
    if isinstance(erro, urllib.error.HTTPError) and erro.code in (403, 429):
        raise RuntimeError(f"A Câmara está recusando o robô ({erro.code}). Os dados antigos foram mantidos.")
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


# Tabelas pequenas de referência (poucas dezenas de linhas cada)
REFERENCIA = {
    "legislaturas": "parlamentares/legislatura/",
    "parlamentares": "parlamentares/parlamentar/",
    "filiacoes": "parlamentares/filiacao/",
    "partidos": "parlamentares/partido/",
    "sessoes_legislativas": "parlamentares/sessaolegislativa/",
    "mesas": "parlamentares/mesadiretora/",
    "composicao_mesa": "parlamentares/composicaomesa/",
    "cargos_mesa": "parlamentares/cargomesa/",
    "tipos_sessao": "sessao/tiposessaoplenaria/",
    "justificativas": "sessao/justificativaausencia/",
    "autores": "base/autor/",
    "tipos_materia": "materia/tipomaterialegislativa/",
}


def salvar(destino, nome, itens):
    json.dump(itens, open(os.path.join(destino, nome + ".json"), "w"), ensure_ascii=False)
    print(f"{nome}: {len(itens)}")


def main():
    destino = sys.argv[1] if len(sys.argv) > 1 else "raw"
    os.makedirs(destino, exist_ok=True)
    for nome, caminho in REFERENCIA.items():
        salvar(destino, nome, todos(caminho))

    # Só a legislatura atual (eleição mais recente)
    hoje = time.strftime("%Y-%m-%d")
    legs = json.load(open(os.path.join(destino, "legislaturas.json")))
    leg = [l for l in legs if l["data_inicio"] <= hoje <= l["data_fim"]][0]
    inicio = leg["data_inicio"]
    salvar(destino, "mandatos", todos(f"parlamentares/mandato/?legislatura={leg['id']}"))
    sessoes = todos(f"sessao/sessaoplenaria/?legislatura={leg['id']}")
    salvar(destino, "sessoes", sessoes)

    # Presença: consulta sessão por sessão (o filtro por legislatura não funciona nesse endpoint)
    presencas = []
    for s in sessoes:
        lote = todos(f"sessao/sessaoplenariapresenca/?sessao_plenaria={s['id']}")
        if any(r["sessao_plenaria"] != s["id"] for r in lote):
            raise RuntimeError(f"presença da sessão {s['id']} veio misturada com outra sessão")
        presencas += lote
    salvar(destino, "presencas", presencas)

    salvar(destino, "votos", todos(f"sessao/votoparlamentar/?data_hora__gte={inicio}"))
    salvar(destino, "registros_votacao", todos(f"sessao/registrovotacao/?data_hora__gte={inicio}"))

    materias = []
    for ano in range(int(inicio[:4]), int(hoje[:4]) + 1):
        materias += todos(f"materia/materialegislativa/?ano={ano}")
    salvar(destino, "materias", materias)
    json.dump({"coletado_em": time.strftime("%Y-%m-%dT%H:%M:%S%z")}, open(os.path.join(destino, "coleta.json"), "w"))


if __name__ == "__main__":
    main()
