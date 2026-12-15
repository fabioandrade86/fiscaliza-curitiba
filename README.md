# De olho em Curitiba

Painel cívico estático (GitHub Pages) para acompanhar o dinheiro e os políticos de Curitiba e do Paraná: Prefeitura, vereadores, prefeito, governador, deputados estaduais, deputados federais e senadores do PR.

- **Curitiba em destaque:** gasto da Prefeitura por área, órgão, mês e obra; histórico anual; vereadores.
- **Os 75 bairros:** quem foi mais votado em cada bairro (vereador, prefeito, deputados, senador), projetos e obras que citam o bairro.
- **Projetos:** proposições com filtros combináveis por tema (saúde, segurança, educação, infraestrutura…), esfera, partido, político, bairro citado e "autor entre os mais votados no bairro".
- **Página por político:** temas, bairros onde foi mais votado, cota parlamentar, votações nominais e proposições.

Nenhum número é estimado. Quando uma fonte não pôde ser lida, o painel diz isso na página **Fontes**.

## Como funciona

```
scripts/coletar_*.py  ->  dados/brutos/*.json  ->  scripts/montar.py  ->  site/data/*.json  ->  site/ (GitHub Pages)
```

| Script | Fonte |
|---|---|
| `coletar_camara.py` | API e arquivos de dados abertos da Câmara dos Deputados (deputados do PR, cota parlamentar, proposições, votações) |
| `coletar_senado.py` | Dados abertos do Senado (senadores do PR, matérias, CEAPS) |
| `coletar_alep.py` | Site e webservice da Assembleia Legislativa do Paraná (deputados, proposições, diárias) |
| `coletar_prefeitura.py` | Saldos orçamentários da Prefeitura (espelho de dados abertos da UFPR) e SICONFI/Tesouro (contas anuais de Curitiba e do Paraná) |
| `coletar_tse.py` | TSE: votos por seção + locais de votação, somados por bairro (2024 e 2022) |
| `coletar_emendas.py` | Portal da Transparência: emendas parlamentares (precisa de chave) |
| `montar.py` | Junta tudo, classifica temas e bairros, gera os JSON do site |

`dados/semente/` guarda listas conferidas à mão (deputados, senadores, vereadores, prefeito, governador), usadas até a primeira coleta.

## Colocar no ar

1. Suba esta pasta para um repositório no GitHub (por exemplo `fiscaliza-curitiba`).
2. Em **Settings > Pages**, em *Source*, escolha **GitHub Actions**.
3. Em **Actions**, rode **Atualizar dados e publicar** (Run workflow). Depois ele roda sozinho todo dia às 6h30.
4. Rode também **Votos por bairro (TSE)** uma vez (demora; baixa arquivos grandes). Só precisa repetir depois de nova eleição.
5. Opcional, para emendas: crie uma chave gratuita em https://portaldatransparencia.gov.br/api-de-dados/cadastrar-email e salve em **Settings > Secrets and variables > Actions** com o nome `PORTAL_TRANSPARENCIA_KEY`.

## Câmara Municipal de Curitiba (lacuna conhecida)

O portal da Câmara Municipal (cmc.pr.gov.br) recusa leitura automática, o Sistema de Proposições Legislativas pede CAPTCHA e o portal financeiro Eloweb (cmcuritiba.eloweb.net) é um app que só abre com navegador. Não há API pública conhecida, então projetos, indicações e votos dos vereadores não são coletados sozinhos. Para incluir, crie `dados/manual/cmc_proposicoes.csv` (modelo em `dados/manual/cmc_proposicoes.modelo.csv`), separado por `;`:

```
data;tipo;numero;ementa;autores;situacao;url
2026-03-10;Indicação;123/2026;Pavimentação da rua X no bairro Barreirinha;Nome do Vereador;Protocolado;https://...
```

O nome do autor precisa ser igual ao que aparece no painel. Na próxima atualização essas linhas entram no explorador de projetos e nas páginas de bairro.

## Rodar localmente

```
pip install -r requirements.txt
cd scripts && python coletar_senado.py && python montar.py
cd ../site && python -m http.server 8000
```

## Anos de eleição

Os votos por bairro usam 2024 (municipal) e 2022 (estadual e federal, mandatos atuais). Para os mandatos que começam em 2027, rode o workflow do TSE com `2026` quando o TSE publicar os arquivos e atualize as listas em `dados/semente/`.
