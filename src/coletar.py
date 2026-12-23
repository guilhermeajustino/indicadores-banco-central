"""Coleta incremental das series do Banco Central (SGS) e monta data/painel.json.

Regra de ouro: ou todas as series passam na validacao e sao gravadas, ou nada muda.
So biblioteca padrao.
"""
import csv
import datetime as dt
import json
import os
import pathlib
import sys
import time
import urllib.request

RAIZ = pathlib.Path(__file__).resolve().parents[1]
URL = "https://api.bcb.gov.br/dados/serie/bcdata.sgs.{codigo}/dados?formato=json&dataInicial={ini:%d/%m/%Y}&dataFinal={fim:%d/%m/%Y}"
HISTORICO_DIAS = 5 * 365

# sobreposicao: dias buscados de novo para pegar revisoes; atraso: idade maxima aceitavel do ultimo dado
SERIES = {
    "dolar": {"codigo": 1, "minimo": 1, "maximo": 20, "sobreposicao": 10, "atraso": 10},
    "selic": {"codigo": 432, "minimo": 0, "maximo": 50, "sobreposicao": 10, "atraso": 10},
    "ipca": {"codigo": 433, "minimo": -5, "maximo": 10, "sobreposicao": 120, "atraso": 80},
}


class DadoInvalido(Exception):
    pass


def baixar(codigo: int, ini: dt.date, fim: dt.date, tentativas: int = 4) -> list:
    url = URL.format(codigo=codigo, ini=ini, fim=fim)
    for n in range(tentativas):
        try:
            with urllib.request.urlopen(url, timeout=30) as resposta:
                return json.load(resposta)
        except (OSError, ValueError):
            if n == tentativas - 1:
                raise
            time.sleep(2 ** n * 3)


def converter(bruto: list, hoje: dt.date) -> dict:
    """{data: valor}. A Selic vem com datas futuras (ate a proxima reuniao): ficam de fora."""
    try:
        pontos = {dt.datetime.strptime(x["data"], "%d/%m/%Y").date(): float(x["valor"]) for x in bruto}
    except (KeyError, TypeError, ValueError) as erro:
        raise DadoInvalido(f"formato inesperado da API: {erro!r}") from erro
    return {d: v for d, v in pontos.items() if d <= hoje}


def validar(nome: str, pontos: dict, hoje: dt.date) -> None:
    regra = SERIES[nome]
    fora = {d.isoformat(): v for d, v in pontos.items() if not regra["minimo"] <= v <= regra["maximo"]}
    if fora:
        raise DadoInvalido(f"{nome}: valor fora do intervalo plausivel {fora}")
    if not pontos or (hoje - max(pontos)).days > regra["atraso"]:
        raise DadoInvalido(f"{nome}: serie parada ou vazia")


def ler(arquivo: pathlib.Path) -> dict:
    if not arquivo.exists():
        return {}
    with open(arquivo, encoding="utf-8") as f:
        return {dt.date.fromisoformat(l["data"]): float(l["valor"]) for l in csv.DictReader(f)}


def gravar(arquivo: pathlib.Path, texto: str) -> None:
    """Grava num temporario e troca: nunca deixa arquivo pela metade."""
    tmp = arquivo.with_suffix(arquivo.suffix + ".tmp")
    tmp.write_text(texto, encoding="utf-8", newline="")
    os.replace(tmp, arquivo)


def ipca_12m(pontos: dict) -> float:
    fator = 1.0
    for d in sorted(pontos)[-12:]:
        fator *= 1 + pontos[d] / 100
    return round((fator - 1) * 100, 2)


def mudancas(pontos: dict) -> list:
    """Guarda so os dias em que o valor muda (mais o ultimo): a Selic fica meses parada."""
    dias = sorted(pontos)
    return [d for i, d in enumerate(dias) if i in (0, len(dias) - 1) or pontos[d] != pontos[dias[i - 1]]]


def montar_painel(series: dict, execucao: dict, agora: dt.datetime) -> dict:
    lista = lambda nome, dias: [[d.isoformat(), series[nome][d]] for d in dias]
    return {
        "verificado_em": agora.strftime("%Y-%m-%dT%H:%MZ"),
        "execucao": execucao,
        "ipca_12m": ipca_12m(series["ipca"]),
        "series": {
            "dolar": lista("dolar", sorted(series["dolar"])),
            "selic": lista("selic", mudancas(series["selic"])),
            "ipca": lista("ipca", sorted(series["ipca"])),
        },
    }


def coletar(dados: pathlib.Path = RAIZ / "data", agora: dt.datetime | None = None, buscar=baixar) -> dict:
    agora = agora or dt.datetime.now(dt.timezone.utc)
    hoje = (agora - dt.timedelta(hours=3)).date()  # data de Brasilia
    series, execucao = {}, {}
    for nome, regra in SERIES.items():
        atual = ler(dados / f"{nome}.csv")
        # incremental: retoma do ultimo dado gravado, o que tambem cobre dias sem execucao
        inicio = max(atual) - dt.timedelta(days=regra["sobreposicao"]) if atual else hoje - dt.timedelta(days=HISTORICO_DIAS)
        novos = converter(buscar(regra["codigo"], inicio, hoje), hoje)
        execucao[nome] = {
            "novos": len(novos.keys() - atual.keys()),
            "revisados": sum(1 for d, v in novos.items() if d in atual and atual[d] != v),
        }
        series[nome] = atual | novos
        validar(nome, series[nome], hoje)
    # so chega aqui se TODAS passaram
    dados.mkdir(parents=True, exist_ok=True)
    for nome, pontos in series.items():
        gravar(dados / f"{nome}.csv", "data,valor\n" + "".join(f"{d.isoformat()},{pontos[d]}\n" for d in sorted(pontos)))
    gravar(dados / "painel.json", json.dumps(montar_painel(series, execucao, agora), separators=(",", ":")))
    return execucao


if __name__ == "__main__":
    try:
        resultado = coletar()
    except (DadoInvalido, OSError, ValueError) as erro:
        sys.exit(f"coleta abortada, dados anteriores mantidos: {erro}")
    for serie, n in resultado.items():
        print(f"{serie}: {n['novos']} novos, {n['revisados']} revisados")
