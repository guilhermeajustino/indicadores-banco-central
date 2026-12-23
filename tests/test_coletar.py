"""Sem rede: a API e substituida por dados falsos."""
import datetime as dt
import json
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))
from coletar import SERIES, DadoInvalido, coletar, ipca_12m  # noqa: E402

AGORA = dt.datetime(2026, 3, 16, 12, 0, tzinfo=dt.timezone.utc)


def api(valores=None, pedidos=None):
    """Um valor por dia no intervalo pedido, como o SGS devolve."""
    padrao = {1: "5.50", 432: "13.75", 433: "0.40"} | (valores or {})

    def buscar(codigo, ini, fim):
        if pedidos is not None:
            pedidos.append((codigo, ini, fim))
        dias = (ini + dt.timedelta(days=i) for i in range((fim - ini).days + 1))
        return [{"data": f"{d:%d/%m/%Y}", "valor": padrao[codigo]} for d in dias if codigo != 433 or d.day == 1]

    return buscar


class ColetaTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dados = pathlib.Path(tmp.name)

    def foto(self):
        return {p.name: p.read_text() for p in sorted(self.dados.iterdir())}

    def test_segunda_execucao_busca_so_o_trecho_final_e_nao_duplica(self):
        coletar(self.dados, AGORA, api())
        antes, pedidos = self.foto(), []
        resultado = coletar(self.dados, AGORA, api(pedidos=pedidos))
        self.assertTrue(all(v == {"novos": 0, "revisados": 0} for v in resultado.values()))
        self.assertEqual({k: v for k, v in self.foto().items() if k.endswith(".csv")},
                         {k: v for k, v in antes.items() if k.endswith(".csv")})
        inicio_dolar = next(ini for codigo, ini, _ in pedidos if codigo == 1)
        self.assertLess((AGORA.date() - inicio_dolar).days, 15)

    def test_dias_sem_execucao_sao_recuperados(self):
        coletar(self.dados, AGORA, api())
        resultado = coletar(self.dados, AGORA + dt.timedelta(days=45), api())
        self.assertEqual(resultado["dolar"]["novos"], 45)

    def test_revisao_do_banco_central_substitui_o_valor(self):
        coletar(self.dados, AGORA, api())
        resultado = coletar(self.dados, AGORA, api({1: "5.60"}))
        self.assertGreater(resultado["dolar"]["revisados"], 0)
        self.assertIn("2026-03-16,5.6\n", (self.dados / "dolar.csv").read_text())

    def test_valor_absurdo_em_uma_serie_nao_grava_nenhuma(self):
        coletar(self.dados, AGORA, api())
        antes = self.foto()
        with self.assertRaises(DadoInvalido):
            coletar(self.dados, AGORA + dt.timedelta(days=1), api({433: "99"}))
        self.assertEqual(self.foto(), antes)

    def test_api_fora_do_ar_mantem_os_dados(self):
        coletar(self.dados, AGORA, api())
        antes = self.foto()

        def cai(*_):
            raise OSError("fora do ar")

        with self.assertRaises(OSError):
            coletar(self.dados, AGORA, cai)
        self.assertEqual(self.foto(), antes)

    def test_datas_futuras_da_selic_ficam_de_fora(self):
        def buscar(codigo, ini, fim):
            return api()(codigo, ini, fim + dt.timedelta(days=20))

        coletar(self.dados, AGORA, buscar)
        painel = json.loads((self.dados / "painel.json").read_text())
        self.assertEqual(painel["series"]["selic"][-1][0], "2026-03-16")

    def test_serie_parada_e_recusada(self):
        def parada(codigo, ini, fim):
            return api()(codigo, ini, fim - dt.timedelta(days=SERIES["dolar"]["atraso"] + 80))

        with self.assertRaises(DadoInvalido):
            coletar(self.dados, AGORA, parada)

    def test_ipca_acumulado_e_composto(self):
        doze = {dt.date(2025, m, 1): 1.0 for m in range(1, 13)}
        self.assertEqual(ipca_12m(doze), 12.68)


if __name__ == "__main__":
    unittest.main()
