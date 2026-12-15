"""Câmara dos Deputados: deputados federais do Paraná, cota parlamentar (CEAP),
proposições de autoria deles e votos nominais no plenário.

Fontes (dados abertos da Câmara):
- API v2: https://dadosabertos.camara.leg.br/api/v2/deputados?siglaUf=PR
- API v2: /deputados/{id}/despesas?ano=AAAA
- Arquivos: https://dadosabertos.camara.leg.br/arquivos/proposicoes/csv/proposicoes-AAAA.csv
            https://dadosabertos.camara.leg.br/arquivos/proposicoesAutores/csv/proposicoesAutores-AAAA.csv
            https://dadosabertos.camara.leg.br/arquivos/votacoes/csv/votacoes-AAAA.csv
            https://dadosabertos.camara.leg.br/arquivos/votacoesVotos/csv/votacoesVotos-AAAA.csv
"""
from __future__ import annotations

import csv
import io
import sys
from collections import defaultdict

from comum import ANO_ATUAL, BRUTOS, gravar, get_json, pedir, registrar_fonte

API = "https://dadosabertos.camara.leg.br/api/v2"
ARQ = "https://dadosabertos.camara.leg.br/arquivos"
ANO_INICIO = 2023  # início da legislatura atual (57ª)
TIPOS = {"PL", "PLP", "PEC", "PDL", "INC", "PRC"}
csv.field_size_limit(sys.maxsize)


def paginas(url: str, params: dict) -> list[dict]:
    itens, proxima = [], url
    params = {**params, "itens": 100}
    while proxima:
        corpo = get_json(proxima, params=params)
        itens += corpo.get("dados") or []
        proxima = next((l["href"] for l in corpo.get("links", []) if l.get("rel") == "next"), None)
        params = None  # o link "next" já traz os parâmetros
    return itens


def csv_remoto(url: str):
    r = pedir("GET", url, timeout=600)
    texto = r.content.decode("utf-8-sig", errors="replace")
    return csv.DictReader(io.StringIO(texto), delimiter=";")


def deputados() -> list[dict]:
    lista = paginas(f"{API}/deputados", {"siglaUf": "PR", "ordem": "ASC", "ordenarPor": "nome"})
    return [{"id": f"cam-{d['id']}", "idFonte": d["id"], "nome": d["nome"], "partido": d.get("siglaPartido"),
             "foto": d.get("urlFoto"), "email": d.get("email"), "cargo": "Deputado(a) federal", "esfera": "federal",
             "fonte": f"https://www.camara.leg.br/deputados/{d['id']}"} for d in lista]


def despesas(deps: list[dict]) -> dict:
    saida = {}
    for d in deps:
        anos = {}
        for ano in range(max(ANO_INICIO, ANO_ATUAL - 3), ANO_ATUAL + 1):
            try:
                itens = paginas(f"{API}/deputados/{d['idFonte']}/despesas", {"ano": ano, "ordem": "ASC", "ordenarPor": "mes"})
            except RuntimeError as e:
                print("  despesas", d["nome"], ano, e)
                continue
            por_tipo, por_mes, fornecedores = defaultdict(float), [0.0] * 12, defaultdict(float)
            for i in itens:
                v = float(i.get("valorLiquido") or 0)
                por_tipo[(i.get("tipoDespesa") or "Outros").strip().title()] += v
                mes = int(i.get("mes") or 0)
                if 1 <= mes <= 12:
                    por_mes[mes - 1] += v
                fornecedores[(i.get("nomeFornecedor") or "?").strip()] += v
            if itens:
                anos[str(ano)] = {"total": round(sum(por_tipo.values()), 2),
                                  "porTipo": {k: round(v, 2) for k, v in sorted(por_tipo.items(), key=lambda kv: -kv[1])},
                                  "porMes": [round(v, 2) for v in por_mes],
                                  "fornecedores": [[k, round(v, 2)] for k, v in sorted(fornecedores.items(), key=lambda kv: -kv[1])[:8]]}
        saida[d["id"]] = anos
    return saida


def proposicoes(deps: list[dict]) -> list[dict]:
    ids_pr = {str(d["idFonte"]): d["id"] for d in deps}
    saida = []
    for ano in range(ANO_INICIO, ANO_ATUAL + 1):
        autores = defaultdict(list)
        for a in csv_remoto(f"{ARQ}/proposicoesAutores/csv/proposicoesAutores-{ano}.csv"):
            pid = ids_pr.get((a.get("idDeputadoAutor") or "").strip())
            if pid:
                autores[a["idProposicao"]].append(pid)
        if not autores:
            continue
        for p in csv_remoto(f"{ARQ}/proposicoes/csv/proposicoes-{ano}.csv"):
            if p.get("id") not in autores or (p.get("siglaTipo") or "").strip() not in TIPOS:
                continue
            saida.append({
                "id": f"cam-p{p['id']}", "esfera": "federal", "tipo": p["siglaTipo"].strip(), "numero": p.get("numero"),
                "ano": int(p.get("ano") or ano), "data": (p.get("dataApresentacao") or "")[:10], "ementa": (p.get("ementa") or "").strip(),
                "situacao": (p.get("ultimoStatus_descricaoSituacao") or "").strip(),
                "autores": sorted(set(autores[p["id"]])),
                "url": f"https://www.camara.leg.br/propostas-legislativas/{p['id']}",
                "extra": (p.get("keywords") or "")[:300],
            })
    return saida


def votacoes(deps: list[dict]) -> list[dict]:
    """Votações nominais do plenário com o voto de cada deputado do PR."""
    ids_pr = {str(d["idFonte"]): d["id"] for d in deps}
    saida = []
    for ano in range(max(ANO_INICIO, ANO_ATUAL - 1), ANO_ATUAL + 1):
        votos = defaultdict(dict)
        for v in csv_remoto(f"{ARQ}/votacoesVotos/csv/votacoesVotos-{ano}.csv"):
            pid = ids_pr.get((v.get("deputado_id") or "").strip())
            if pid:
                votos[v["idVotacao"]][pid] = (v.get("voto") or "").strip()
        for vt in csv_remoto(f"{ARQ}/votacoes/csv/votacoes-{ano}.csv"):
            if vt.get("id") not in votos or (vt.get("siglaOrgao") or "").strip() != "PLEN":
                continue
            descricao = (vt.get("ultimaApresentacaoProposicao_descricao") or "").strip()
            id_prop = (vt.get("ultimaApresentacaoProposicao_idProposicao") or "").strip()
            saida.append({"id": f"cam-v{vt['id']}", "esfera": "federal", "data": (vt.get("data") or "")[:10],
                          "descricao": (vt.get("descricao") or "").strip()[:400], "proposicao": descricao[:400],
                          "aprovada": (vt.get("aprovacao") or "").strip() == "1",
                          "sim": int(vt.get("votosSim") or 0), "nao": int(vt.get("votosNao") or 0), "votos": votos[vt["id"]],
                          "url": f"https://www.camara.leg.br/propostas-legislativas/{id_prop}" if id_prop.isdigit() else (vt.get("uri") or "")})
    saida.sort(key=lambda x: x["data"], reverse=True)
    return saida


def main() -> None:
    try:
        deps = deputados()
        gravar(BRUTOS / "camara_deputados.json", deps)
        registrar_fonte("camara_deputados", True, "Lista de deputados federais do PR", len(deps), f"{API}/deputados?siglaUf=PR")
    except Exception as e:  # noqa: BLE001
        registrar_fonte("camara_deputados", False, str(e)[:200], 0, f"{API}/deputados?siglaUf=PR")
        return
    for chave, func, arquivo, rotulo in (
        ("camara_despesas", despesas, "camara_despesas.json", "Cota parlamentar (CEAP)"),
        ("camara_proposicoes", proposicoes, "camara_proposicoes.json", "Proposições de autoria"),
        ("camara_votacoes", votacoes, "camara_votacoes.json", "Votos nominais no plenário"),
    ):
        try:
            dados = func(deps)
            gravar(BRUTOS / arquivo, dados)
            registrar_fonte(chave, True, rotulo, len(dados), API if chave == "camara_despesas" else ARQ)
        except Exception as e:  # noqa: BLE001
            registrar_fonte(chave, False, f"{rotulo}: {str(e)[:200]}", 0, ARQ)


if __name__ == "__main__":
    main()
