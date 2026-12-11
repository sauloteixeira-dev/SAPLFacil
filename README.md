# SAPL Fácil · Câmara de Alfenas em linguagem simples

Site cívico independente que organiza os dados públicos da Câmara Municipal de Alfenas-MG.
Todos os números vêm da API pública do SAPL (https://sapl.alfenas.mg.leg.br) e têm link para o registro oficial.

## Como funciona

- `scripts/coletar.py` baixa os dados da API (devagar, com nova tentativa e conferência de totais).
- `scripts/processar.py` organiza tudo em `site/dados.json` e **bloqueia a publicação** se os dados vierem incompletos
  ou se algum total cair mais de 5% em relação à versão publicada.
- `site/index.html` é a estrutura da página, `site/css/estilo.css` o visual e `site/js/app.js` o código que lê `dados.json` e monta tudo.
- `.github/workflows/atualizar.yml` roda duas vezes por dia (06:17 e 18:17, horário de Brasília), confere os dados e **salva no repositório** (`site/dados.json`) quando há novidade. Não publica nada.
- `.github/workflows/publicar.yml` publica o site no GitHub Pages **só quando alguém manda** pela aba Actions.

## Regras que o site segue

- Só dado oficial. Nada digitado à mão.
- Presença aparece como "presente em X de Y sessões com presença registrada". Nunca "faltas":
  o sistema da Câmara não registra justificativas de ausência.
- Sessões sem nenhuma presença lançada ficam fora da conta.
- Quando o período no cargo informado pelo sistema não combina com os registros, o site mostra só o número de presenças.
- Mesma régua para todos. Sem nota, ranking ou opinião.
- Só contato público de gabinete.

## Lição técnica importante

A paginação da API do SAPL **perde e repete registros** se não houver ordenação fixa.
Toda consulta paginada usa `o=id` e confere a quantidade com `total_entries`.

## Rodar localmente

```
python scripts/coletar.py raw
python scripts/processar.py raw site/dados.json
cd site && python -m http.server
```

## Ajustes com fonte (`ajustes.json`)

Quando o sistema da Câmara não registra um fato (posse de suplente, morte, cargo atual), ele entra em `ajustes.json`
**sempre com link de fonte pública**. A fonte fica registrada no arquivo; o site mostra só o necessário (data de entrada, selo). Não coloque nada sem fonte.

## Bairros

`scripts/locais.py` acha rua, número, bairro e ponto de referência no texto das indicações e cruza a rua com o bairro
pelo cadastro de CEP dos Correios (ViaCEP). O resultado fica em `dados_fixos/ruas_viacep.json`. Para consultar tudo de novo:

```
python scripts/locais.py raw/materias.json dados_fixos/ruas_viacep.json
```

## Glossário e "em palavras simples"

- `site/js/glossario.js`: termos técnicos e explicações curtas. Aparecem sublinhados no texto oficial; tocar mostra a explicação.
- `dados_fixos/resumos.json`: resumos em linguagem simples (id da matéria → resumo) para projetos de lei, leis complementares,
  resoluções, vetos e emenda à Lei Orgânica. Cada resumo foi conferido para não ter número, nome ou valor fora do texto oficial.
  O site mostra o resumo **abaixo** do texto oficial, com o aviso de que vale o texto oficial.
  Projetos novos que chegarem não ganham resumo automático: precisam ser escritos e conferidos.

## Datas futuras

Se a Câmara registrar uma data que ainda não chegou (erro de digitação), o site mostra a data como está e marca
"data futura, provável erro no sistema da Câmara".

## O que pode dar errado (e o que já está previsto)

- **A Câmara mudar o sistema:** a coleta falha ou os totais caem, o robô não salva nada e o site fica com os dados antigos.
  O site mostra "o robô não conseguiu atualizar" se a última conferência tiver 3 dias ou mais (`site/status.json`).
  O GitHub avisa por e-mail quando uma rodada falha.
- **A Câmara bloquear o robô:** ele se identifica, espera 1,5 s entre chamadas e, se a Câmara responder 403/429/503,
  espera mais (respeitando o pedido de espera do servidor) antes de tentar de novo.
- **Muito tráfego:** cada visita baixa cerca de 300 KB compactados. O limite do GitHub Pages é de cerca de 100 GB por mês.

## Acidentes de trânsito

`scripts/acidentes.py` baixa os dados abertos da Sejusp-MG (Vítimas de Acidente de Trânsito, boletins REDS) de 2024 em diante,
fica só com Alfenas e gera `site/acidentes.json`: um ponto por ocorrência com coordenada, ano, mês, gravidade, número de vítimas
e se houve pedestre. **Nenhum dado pessoal** (idade, sexo, cor, escolaridade, número da ocorrência) vai para o site.
Os pontos com mais acidentes (raio de 100 m) ganham nome de rua pelo OpenStreetMap (cache em `dados_fixos/acidentes_lugares.json`).
O robô roda isso uma vez por dia. O mapa usa Leaflet e o mapa do OpenStreetMap, e só carrega quando a seção aparece na tela.

## Tema escuro

Botão no topo. Segue o tema do aparelho na primeira visita e lembra a escolha depois.

## Segurança e incêndios

`scripts/cidade.py` baixa dos dados abertos de MG (dados.mg.gov.br) os números de Alfenas por mês:
crimes violentos, homicídios, lesão corporal e furtos (Sejusp-MG), violência contra a mulher (só total do ano)
e incêndios (Corpo de Bombeiros). Esses arquivos não têm endereço, então o site mostra gráficos, não mapa.
Saída: `site/cidade.json`. O robô roda uma vez por dia.
