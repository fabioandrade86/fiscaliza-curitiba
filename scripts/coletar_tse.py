"""Votos por bairro de Curitiba (TSE).

Vereadores são eleitos pela cidade inteira, não por bairro. Para saber "quem foi votado na Barreirinha" somamos os
votos de cada seção eleitoral pelo bairro do local de votação (escola, por exemplo) informado pelo TSE.

Fontes (Portal de Dados Abertos do TSE, CDN):
- votacao_secao/votacao_secao_{ANO}_PR.zip           votos por seção
- eleitorado_locais_votacao/eleitorado_local_votacao_{ANO}.zip   endereço e bairro de cada local de votação
- consulta_cand/consulta_cand_{ANO}.zip              partido e situação (eleito, suplente) de cada candidato

Uso: python coletar_tse.py 2024 2022   (padrão: 2024 e 2022). É pesado (centenas de MB); roda só sob demanda.
"""
from __future__ import annotations

import csv
import io
import sys
import zipfile
from collections import defaultdict
from pathlib import Path

from comum import BRUTOS, RAIZ, baixar, bairro_oficial, gravar, registrar_fonte

CDN = "https://cdn.tse.jus.br/estatistica/sead/odsele"
CURITIBA = "75353"
CARGOS = {"2024": {"11": "prefeito", "13": "vereador"},
          "2022": {"3": "governador", "5": "senador", "6": "deputado_federal", "7": "deputado_estadual"}}
MAJORITARIOS = {"prefeito", "governador", "senador"}
TMP = RAIZ / "dados" / "tmp"
csv.field_size_limit(10_000_000)


def linhas_zip(caminho: Path, filtro_nome=None):
    with zipfile.ZipFile(caminho) as z:
        for nome in z.namelist():
            if not nome.lower().endswith(".csv") or (filtro_nome and not filtro_nome(nome)):
                continue
            with z.open(nome) as f:
                yield from csv.DictReader(io.TextIOWrapper(f, encoding="latin-1", newline=""), delimiter=";")


def locais(ano: str) -> tuple[dict, dict]:
    arq = baixar(f"{CDN}/eleitorado_locais_votacao/eleitorado_local_votacao_{ano}.zip", TMP / f"locais_{ano}.zip")
    mapa, info = {}, {"comBairroTSE": 0, "semBairro": [], "colunaBairro": None}
    for l in linhas_zip(arq):
        if l.get("SG_UF") != "PR" or l.get("CD_MUNICIPIO") != CURITIBA:
            continue
        info["colunaBairro"] = "NM_BAIRRO" in l
        chave = (l["NR_ZONA"], l["NR_LOCAL_VOTACAO"])
        if chave in mapa:
            continue
        bairro = bairro_oficial(l.get("NM_BAIRRO") or "") or bairro_oficial(l.get("DS_ENDERECO") or "")
        mapa[chave] = {"bairro": bairro, "nome": (l.get("NM_LOCAL_VOTACAO") or "").title(),
                       "lat": l.get("NR_LATITUDE"), "lon": l.get("NR_LONGITUDE")}
        if bairro:
            info["comBairroTSE"] += 1
        else:
            info["semBairro"].append(f"{l.get('NM_LOCAL_VOTACAO')} | {l.get('NM_BAIRRO')}")
    return mapa, info


def candidatos(ano: str) -> dict:
    arq = baixar(f"{CDN}/consulta_cand/consulta_cand_{ano}.zip", TMP / f"cand_{ano}.zip")
    saida = {}
    for l in linhas_zip(arq, lambda n: n.upper().endswith("_PR.CSV")):
        if l.get("CD_CARGO") not in CARGOS[ano]:
            continue
        if ano == "2024" and l.get("SG_UE") != CURITIBA:
            continue
        saida[l["SQ_CANDIDATO"]] = {"nome": (l.get("NM_URNA_CANDIDATO") or "").title(), "nomeCompleto": (l.get("NM_CANDIDATO") or "").title(),
                                    "partido": l.get("SG_PARTIDO"), "numero": l.get("NR_CANDIDATO"),
                                    "cargo": CARGOS[ano][l["CD_CARGO"]], "situacao": (l.get("DS_SIT_TOT_TURNO") or "").title()}
    return saida


def votos(ano: str, mapa: dict, cands: dict) -> dict:
    arq = baixar(f"{CDN}/votacao_secao/votacao_secao_{ano}_PR.zip", TMP / f"secao_{ano}.zip")
    # cargo -> turno -> bairro -> sq -> votos
    acc = defaultdict(lambda: defaultdict(lambda: defaultdict(lambda: defaultdict(int))))
    for l in linhas_zip(arq):
        if l.get("CD_MUNICIPIO") != CURITIBA:
            continue
        cargo = CARGOS[ano].get(l.get("CD_CARGO"))
        if not cargo:
            continue
        sq = l.get("SQ_CANDIDATO") or ""
        if sq not in cands:  # brancos, nulos, legenda
            continue
        local = mapa.get((l["NR_ZONA"], l["NR_LOCAL_VOTACAO"]))
        bairro = (local or {}).get("bairro") or bairro_oficial(l.get("DS_LOCAL_VOTACAO_ENDERECO") or "") or "Sem bairro identificado"
        acc[cargo][l["NR_TURNO"]][bairro][sq] += int(l.get("QT_VOTOS") or 0)
    saida = {}
    for cargo, turnos in acc.items():
        turno = max(turnos) if cargo in MAJORITARIOS else "1"
        por_bairro = turnos[turno]
        cidade = defaultdict(int)
        for b in por_bairro.values():
            for sq, v in b.items():
                cidade[sq] += v
        bairros = {}
        for bairro, cand in por_bairro.items():
            total = sum(cand.values())
            top = sorted(cand.items(), key=lambda kv: -kv[1])[:15]
            bairros[bairro] = {"total": total, "top": [{"sq": sq, "votos": v, "pct": round(100 * v / total, 2)} for sq, v in top]}
        saida[cargo] = {"turno": int(turno), "bairros": bairros,
                        "cidade": {sq: v for sq, v in sorted(cidade.items(), key=lambda kv: -kv[1]) if v > 0}}
    return saida


def main(anos: list[str]) -> None:
    TMP.mkdir(parents=True, exist_ok=True)
    for ano in anos:
        url = f"{CDN}/votacao_secao/votacao_secao_{ano}_PR.zip"
        try:
            mapa, info = locais(ano)
            cands = candidatos(ano)
            dados = votos(ano, mapa, cands)
            usados = {sq for c in dados.values() for sq in c["cidade"]}
            gravar(BRUTOS / f"tse_{ano}.json", {"ano": int(ano), "candidatos": {sq: cands[sq] for sq in usados},
                                               "cargos": dados, "locais": len(mapa), "locaisComBairro": info["comBairroTSE"],
                                               "semBairro": info["semBairro"][:80]})
            msg = f"{len(mapa)} locais de votação, {info['comBairroTSE']} ligados a um dos 75 bairros"
            if info["colunaBairro"] is False:
                msg += " (o arquivo não trouxe a coluna NM_BAIRRO; usado o endereço)"
            registrar_fonte(f"tse_{ano}", True, msg, len(usados), url)
        except Exception as e:  # noqa: BLE001
            registrar_fonte(f"tse_{ano}", False, str(e)[:200], 0, url)


if __name__ == "__main__":
    main(sys.argv[1:] or ["2024", "2022"])
