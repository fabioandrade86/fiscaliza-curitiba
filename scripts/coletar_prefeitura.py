"""Dinheiro da Prefeitura de Curitiba (e histórico do Estado do Paraná).

Fontes:
- Saldos orçamentários da Prefeitura, espelho de dados abertos da UFPR:
  http://dadosabertos.c3sl.ufpr.br/curitiba/SaldosOrcamentarios/  (um CSV por mês, ';', valores "1234,56",
  cada arquivo é a posição acumulada do ano na data do arquivo)
- Tesouro Nacional / SICONFI, Declaração de Contas Anuais (DCA Anexo I-E, despesa por função):
  https://apidatalake.tesouro.gov.br/ords/siconfi/tt/dca  (Curitiba 4106902, Paraná 41)
"""
from __future__ import annotations

import csv
import io
import re
from collections import defaultdict

from comum import ANO_ATUAL, BRUTOS, bairros_citados, gravar, get_json, numero, pedir, registrar_fonte, temas_de

ESPELHO = "http://dadosabertos.c3sl.ufpr.br/curitiba/SaldosOrcamentarios/"
SICONFI = "https://apidatalake.tesouro.gov.br/ords/siconfi/tt/dca"
ENTES = {"curitiba": 4106902, "parana": 41}
CAMPOS = {"orcadoInicial": "ORCADO_INICIAL", "orcadoAtualizado": "ORCADO_ATUALIZADO", "empenhado": "VL_EMPENHADO",
          "liquidado": "VL_LIQUIDADO", "pago": "VL_PAGO"}


def arquivos_mensais() -> list[tuple[str, str]]:
    """(data, url) de cada CSV de saldos, o mais novo por data."""
    listagem = pedir("GET", ESPELHO).text
    por_data = {}
    for href in re.findall(r'href="([^"]+\.csv)"', listagem, re.I):
        m = re.match(r"(\d{4}-\d{2}-\d{2})_", href.split("/")[-1])
        if m and "dicionario" not in href.lower():
            por_data[m.group(1)] = href if href.startswith("http") else ESPELHO + href.lstrip("./")
    return sorted(por_data.items())


def ler_csv(url: str):
    bruto = pedir("GET", url, timeout=180).content
    for cod in ("utf-8-sig", "latin-1"):
        try:
            texto = bruto.decode(cod)
            break
        except UnicodeDecodeError:
            continue
    return csv.DictReader(io.StringIO(texto), delimiter=";")


def somar(destino: dict, linha: dict) -> None:
    for k, col in CAMPOS.items():
        destino[k] = destino.get(k, 0.0) + numero(linha.get(col))


def arred(d: dict) -> dict:
    return {k: round(v, 2) for k, v in d.items()}


def resumo_arquivo(data: str, url: str, completo: bool) -> dict:
    ano = data[:4]
    total, por_funcao, por_orgao, obras = {}, defaultdict(dict), defaultdict(dict), defaultdict(dict)
    camara = {}
    for l in ler_csv(url):
        if (l.get("ANO_DOTACAO") or "").strip() != ano:
            continue
        somar(total, l)
        if not completo:
            continue
        somar(por_funcao[(l.get("DS_FUNCAO") or "Não informado").strip().title()], l)
        orgao = (l.get("DS_ORGAO") or l.get("SIGLA_ORGAO") or "Não informado").strip()
        somar(por_orgao[orgao], l)
        if "CAMARA MUNICIPAL" in orgao.upper() or "CÂMARA MUNICIPAL" in orgao.upper():
            somar(camara, l)
        if "INVESTIMENTO" in (l.get("DS_GRUPO_DESPESA") or "").upper():
            acao = (l.get("DS_ACAO") or "").strip()
            o = obras[(acao, orgao)]
            somar(o, l)
            o.setdefault("_funcao", (l.get("DS_FUNCAO") or "").strip().title())
    saida = {"data": data, "ano": int(ano), "total": arred(total)}
    if completo:
        saida["porFuncao"] = {k: arred(v) for k, v in sorted(por_funcao.items(), key=lambda kv: -kv[1].get("empenhado", 0))}
        saida["porOrgao"] = {k: arred(v) for k, v in sorted(por_orgao.items(), key=lambda kv: -kv[1].get("empenhado", 0))}
        saida["camaraMunicipal"] = arred(camara)
        lista = []
        for (acao, orgao), v in obras.items():
            funcao = v.pop("_funcao", "")
            if v.get("orcadoAtualizado", 0) <= 0 and v.get("empenhado", 0) <= 0:
                continue
            lista.append({"acao": acao, "orgao": orgao, "funcao": funcao, **arred(v),
                          "bairros": bairros_citados(acao), "temas": temas_de(f"{acao} {funcao}")})
        saida["investimentos"] = sorted(lista, key=lambda o: -o.get("empenhado", 0))[:400]
    return saida


def prefeitura() -> dict:
    arquivos = arquivos_mensais()
    if not arquivos:
        raise RuntimeError("nenhum CSV de saldos encontrado no espelho")
    ultimo_do_ano = {}
    for data, url in arquivos:
        ultimo_do_ano[data[:4]] = (data, url)
    anos = {}
    mensal = defaultdict(list)
    recentes = [a for a in arquivos if int(a[0][:4]) >= ANO_ATUAL - 1]
    for data, url in recentes:
        completo = ultimo_do_ano[data[:4]][0] == data
        r = resumo_arquivo(data, url, completo)
        mensal[data[:4]].append({"data": data, **r["total"]})
        if completo:
            anos[data[:4]] = r
        print(f"  saldos {data}: empenhado R$ {r['total'].get('empenhado', 0):,.2f}")
    for ano, (data, url) in ultimo_do_ano.items():  # anos mais antigos: só o fechamento
        if ano not in anos:
            anos[ano] = resumo_arquivo(data, url, True)
    return {"fonte": ESPELHO, "anos": anos, "mensal": dict(mensal), "arquivos": len(arquivos)}


def dca(id_ente: int, ano: int) -> list[dict]:
    itens, offset = [], 0
    while True:
        corpo = get_json(SICONFI, params={"an_exercicio": ano, "no_anexo": "DCA-Anexo I-E", "id_ente": id_ente,
                                          "limit": 5000, "offset": offset})
        itens += corpo.get("items") or []
        if not corpo.get("hasMore"):
            return itens
        offset += len(corpo.get("items") or [])


def historico() -> dict:
    saida = {}
    for nome, ente in ENTES.items():
        por_ano = {}
        for ano in range(2015, ANO_ATUAL):
            try:
                linhas = dca(ente, ano)
            except Exception as e:  # noqa: BLE001
                print("  dca", nome, ano, e)
                continue
            # As funções aparecem primeiro sob "Despesas Exceto Intraorçamentárias" (conferido: a soma bate com esse total).
            # Se a mesma função reaparecer na parte intraorçamentária, fica só a primeira, para não contar em dobro.
            funcoes, vistos = defaultdict(dict), set()
            for l in linhas:
                conta = (l.get("conta") or "").strip()
                col = (l.get("coluna") or "").lower()
                chave = "empenhado" if "empenhad" in col else "liquidado" if "liquidad" in col else "pago" if col.startswith("despesas pagas") else None
                if not chave or not re.match(r"^\d{2} - ", conta) or (chave, conta) in vistos:
                    continue
                vistos.add((chave, conta))
                f = conta[5:].strip()
                funcoes[f][chave] = numero(l.get("valor"))
            if funcoes:
                por_ano[str(ano)] = {f: arred(v) for f, v in sorted(funcoes.items(), key=lambda kv: -kv[1].get("empenhado", 0))}
        saida[nome] = por_ano
    return saida


def main() -> None:
    try:
        p = prefeitura()
        gravar(BRUTOS / "prefeitura_saldos.json", p)
        registrar_fonte("prefeitura_saldos", True, f"Saldos orçamentários ({p['arquivos']} arquivos mensais)", len(p["anos"]), ESPELHO)
    except Exception as e:  # noqa: BLE001
        registrar_fonte("prefeitura_saldos", False, str(e)[:200], 0, ESPELHO)
    try:
        h = historico()
        gravar(BRUTOS / "siconfi_dca.json", h)
        n = sum(len(v) for v in h.values())
        registrar_fonte("siconfi_dca", n > 0, "Despesa por função, Curitiba e Paraná (DCA)", n, SICONFI)
    except Exception as e:  # noqa: BLE001
        registrar_fonte("siconfi_dca", False, str(e)[:200], 0, SICONFI)


if __name__ == "__main__":
    main()
