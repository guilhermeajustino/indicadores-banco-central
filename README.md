# Indicadores do Banco Central, atualizados sozinhos

[English](README.en.md) · [Página do caso](https://guilhermeajustino.github.io/indicadores/?lang=pt) · Portfólio: [guilhermeajustino.github.io](https://guilhermeajustino.github.io)

Uma rotina diária busca dólar, Selic e IPCA na API pública do Banco Central ([SGS](https://www3.bcb.gov.br/sgspub/)), valida, guarda o histórico e atualiza um gráfico. Sem servidor próprio e sem dependências além do Python.

```mermaid
flowchart LR
  A["API SGS<br>Banco Central"] --> B["Coleta incremental"]
  B --> C{"Validação"}
  C -->|passou| D["CSV + painel.json<br>commit no repositório"]
  C -->|falhou| E["mantém os dados<br>e a execução fica vermelha"]
  D --> F["Página do caso"]
```

| Série | Código SGS | Arquivo |
|---|---:|---|
| Dólar (venda) | 1 | `data/dolar.csv` |
| Meta Selic (% ao ano) | 432 | `data/selic.csv` |
| IPCA (% no mês) | 433 | `data/ipca.csv` |

## Como rodar

```bash
python src/coletar.py
python -m unittest discover -s tests
```

A rotina [`coletar.yml`](.github/workflows/coletar.yml) roda todo dia no GitHub Actions e pode ser disparada manualmente.

## Decisões

- **Incremental:** retoma do último dado gravado, o que também recupera dias em que a rotina não rodou.
- **Revisões:** busca de novo um trecho recente (10 dias; 120 no IPCA) e substitui valores revisados.
- **Tudo ou nada:** se uma série vier fora do intervalo plausível ou parada, nenhum arquivo muda.
- **Datas futuras:** a meta Selic é publicada até a próxima reunião; só entra o que já aconteceu.
- **Histórico em CSV no Git:** cada commit mostra o que mudou naquele dia.

## Limites

- O agendamento do GitHub pode atrasar e é desativado após 60 dias sem atividade no repositório.
- A validação pega valores implausíveis, não um número errado dentro do intervalo.
- Dados de terceiros, sem garantia: não use para decisão financeira.
