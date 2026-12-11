"""Acha rua, número, bairro e ponto de referência no texto das indicações,
e cruza a rua com o bairro pela base de CEP dos Correios (consultada no ViaCEP).

Regras:
- Bairro escrito no texto vale primeiro.
- Rua que fica inteira num bairro só: usa esse bairro.
- Rua em vários bairros: só usa se o texto tiver o número e ele cair numa faixa de CEP.
- Senão, guarda o ponto de referência escrito no texto (se houver).
- Senão, "sem bairro identificado".
"""
import json
import os
import re
import time
import unicodedata
import urllib.parse
import urllib.request

LETRA = r"A-ZÁÉÍÓÚÂÊÔÃÕÇ"
PALAVRA = rf"[{LETRA}0-9][\wÁÉÍÓÚÂÊÔÃÕÇáéíóúâêôãõç\.\-ºª]*"
LIGA = r"(?:d[aeo]s?|e|de)"
NOME = rf"{PALAVRA}(?:\s+(?:{PALAVRA}|{LIGA}(?=\s+[{LETRA}0-9]))){{0,7}}"

TIPOS_RUA = {"rua": "Rua", "r": "Rua", "avenida": "Avenida", "av": "Avenida",
             "travessa": "Travessa", "alameda": "Alameda", "praça": "Praça", "praca": "Praça",
             "estrada": "Estrada", "rodovia": "Rodovia"}
RE_RUA = re.compile(rf"\b((?i:rua|r\.|avenida|av\.?|travessa|alameda|pra[çc]a|estrada|rodovia))\s+(?:(?i:denominada)\s+)?({NOME})")
RE_NUM_LOGO = re.compile(r"^\s*(?:,|-)?\s*(?:n[º°o]\.?|n\.º|número|numero)?\s*(\d{1,5})\b", re.I)
RE_NUM_PERTO = re.compile(r"(?:n[º°]\.?|n\.º|número|numero)\s*(\d{1,5})\b", re.I)
RE_BAIRRO = re.compile(rf"\b(?i:bairro)\s+({NOME})|\b((?:Jardim|Vila|Residencial|Parque|Conjunto Habitacional|Distrito)\s+{NOME})")
RE_REF = re.compile(rf"\b(?i:em frente|próximo|proximo|nas proximidades|ao lado|atrás|atras|defronte)\s+(?i:a[oa]?s?|à|às|d[aeo]s?)\s+({NOME})")

ABREV = {"dr": "doutor", "dra": "doutora", "prof": "professor", "profa": "professora", "profª": "professora",
         "pe": "padre", "sta": "santa", "sto": "santo", "cel": "coronel", "gov": "governador",
         "eng": "engenheiro", "ver": "vereador", "dep": "deputado", "pres": "presidente", "sen": "senador",
         "cap": "capitao", "ten": "tenente", "maj": "major", "gal": "general", "mal": "marechal", "d": "dom"}


def norm(s):
    s = unicodedata.normalize("NFD", s or "").encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^\w\s]", " ", s)
    palavras = [ABREV.get(p, p) for p in s.split()]
    return " ".join(p for p in palavras if p not in ("de", "da", "do", "das", "dos", "e"))


def limpar_nome(nome):
    nome = re.split(r"\s+(?:no|na|nos|nas|em|entre|esquina|com|próximo|proximo|até|ate|bairro|altura|sentido|trecho)\s", nome + " ", maxsplit=1)[0]
    nome = re.sub(rf"\s+{LIGA}$", "", nome.strip(" .,;-"))
    return nome.strip()


def extrair(ementa):
    """Devolve {ruas: [(tipo, nome, numero)], bairros: [texto], referencias: [texto]}."""
    texto = ementa or ""
    ruas = []
    for m in RE_RUA.finditer(texto):
        tipo = TIPOS_RUA.get(m.group(1).lower().rstrip("."), "Rua")
        nome = limpar_nome(m.group(2))
        if len(norm(nome)) < 3:
            continue
        numero = None
        fim_nome = texto.find(nome, m.start(2)) + len(nome)
        resto = texto[fim_nome:fim_nome + 70]
        prox = RE_RUA.search(resto)  # não pega número de outra rua citada logo depois
        if prox:
            resto = resto[:prox.start()]
        mn = RE_NUM_LOGO.match(resto) or RE_NUM_PERTO.search(resto)
        if mn:
            numero = int(mn.group(1))
        ruas.append((tipo, nome, numero))
    bairros = []
    for m in RE_BAIRRO.finditer(texto):
        for b in re.split(r"\s+e\s+|,\s*", limpar_nome(m.group(1) or m.group(2))):
            b = b.strip()
            if len(norm(b)) >= 3:
                bairros.append(b)
    refs = [limpar_nome(m.group(1)) for m in RE_REF.finditer(texto)]
    refs = [r for r in refs if len(norm(r)) >= 3 and not RE_RUA.match(r) and not re.match(r"(?i)n[º°o]|número|numero|\d", r)]
    return {"ruas": ruas, "bairros": bairros, "referencias": refs}


# ---------------- ViaCEP ----------------

def consultar_viacep(nome, tentativas=5):
    termo = re.sub(r"[^\w\sÁÉÍÓÚÂÊÔÃÕÇáéíóúâêôãõç]", " ", nome)
    termo = re.sub(r"\s+", " ", termo).strip()
    url = "https://viacep.com.br/ws/MG/Alfenas/" + urllib.parse.quote(termo) + "/json/"
    erro = None
    for i in range(tentativas):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "SAPLFacil/1.0 (projeto civico)"})
            with urllib.request.urlopen(req, timeout=40) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code == 400:
                return []
            erro = e
        except Exception as e:
            erro = e
        time.sleep(3 + 4 * i)
    raise RuntimeError(f"ViaCEP falhou para {nome}: {erro}")


def faixa(complemento):
    """'de 2100 a 2538 - lado par' -> (2100, 2538, 'par'); sem faixa -> None."""
    c = (complemento or "").lower()
    lado = "par" if "lado par" in c else "impar" if ("ímpar" in c or "impar" in c) else None
    nums = [int(x) for x in re.findall(r"\d+", c.replace("/", " "))]
    if c.startswith("de ") and "ao fim" in c and nums:
        return (nums[0], 10 ** 6, lado)
    if c.startswith("de ") and len(nums) >= 2:
        return (nums[0], nums[-1], lado)
    if c.startswith("até") and nums:
        return (0, nums[-1], lado)
    return None


def bairro_por_rua(tipo, nome, numero, cache):
    """Usa o cache do ViaCEP. Devolve (bairro, como) ou (None, motivo)."""
    resultados = cache.get(norm(nome))
    if resultados is None:
        return None, "rua não consultada"
    alvo = norm(nome)
    mesmos = [r for r in resultados if norm(re.sub(r"^(rua|avenida|travessa|alameda|praça|estrada|rodovia)\s+", "", r["logradouro"], flags=re.I)) == alvo]
    if not mesmos:
        return None, "rua não achada nos Correios"
    com_tipo = [r for r in mesmos if r["logradouro"].lower().startswith(tipo.lower())]
    if com_tipo:
        mesmos = com_tipo
    bairros = {r["bairro"] for r in mesmos if r["bairro"]}
    if len(bairros) == 1:
        return bairros.pop(), "rua"
    if numero is not None:
        for r in mesmos:
            f = faixa(r.get("complemento"))
            if f and f[0] <= numero <= f[1] and (f[2] is None or (f[2] == "par") == (numero % 2 == 0)):
                return r["bairro"], "número"
    return None, "rua passa por vários bairros"


def nomes_de_rua(materias):
    nomes = {}
    for m in materias:
        if m.get("tipo") != "IND":
            continue
        for tipo, nome, _ in extrair(m.get("ementa", ""))["ruas"]:
            nomes.setdefault(norm(nome), nome)
    return nomes


def atualizar_cache(materias, caminho, limite=None, pausa=1.5):
    """Consulta só as ruas que ainda não estão no cache. Falhas não param nada."""
    cache = json.load(open(caminho, encoding="utf-8")) if os.path.exists(caminho) else {}
    faltam = [(k, v) for k, v in nomes_de_rua(materias).items() if k not in cache]
    if limite:
        faltam = faltam[:limite]
    for i, (chave, nome) in enumerate(faltam):
        try:
            res = consultar_viacep(nome)
            cache[chave] = [{"logradouro": r.get("logradouro", ""), "bairro": r.get("bairro", ""),
                             "complemento": r.get("complemento", ""), "cep": r.get("cep", "")}
                            for r in (res if isinstance(res, list) else [])]
        except Exception as e:
            print(f"aviso: {e}")
        if i % 25 == 0:
            json.dump(cache, open(caminho, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
        time.sleep(pausa)
    json.dump(cache, open(caminho, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    return cache


if __name__ == "__main__":
    # Uso: python scripts/locais.py raw/materias.json dados_fixos/ruas_viacep.json [limite]
    import sys
    materias = json.load(open(sys.argv[1], encoding="utf-8"))
    tipos = {}
    if os.path.exists(os.path.join(os.path.dirname(sys.argv[1]), "tipos_materia.json")):
        tipos = {t["id"]: t["sigla"] for t in json.load(open(os.path.join(os.path.dirname(sys.argv[1]), "tipos_materia.json")))}
    for m in materias:
        if isinstance(m.get("tipo"), int):
            m["tipo"] = tipos.get(m["tipo"], m["tipo"])
    os.makedirs(os.path.dirname(sys.argv[2]) or ".", exist_ok=True)
    c = atualizar_cache(materias, sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else None)
    print(f"cache com {len(c)} ruas")
