"""Junta o que os coletores trouxeram (dados/brutos) com as listas conferidas (dados/semente) e gera site/data/*.json.

Regra: nenhum número é inventado. Se uma fonte não rodou, o JSON correspondente fica vazio e status.json diz o motivo.
"""
from __future__ import annotations

import csv
import os
from collections import Counter, defaultdict

from comum import (BAIRROS, BRUTOS, NOMES_TEMAS, RAIZ, SEMENTE, SITE_DATA, agora, bairros_citados, gravar, ler,
                   sem_acento, slug, temas_de)

MANUAL = RAIZ / "dados" / "manual"


PARTIDOS = {"REP": "REPUBLICANOS", "UNIAO": "UNIÃO", "UNIÃO BRASIL": "UNIÃO", "UNIAO BRASIL": "UNIÃO", "PODEMOS": "PODE",
            "SOLIDARIEDADE": "SOLIDARIEDADE", "CIDADANIA": "CIDADANIA"}


def partido(s: str) -> str:
    s = (s or "").strip().upper()
    return PARTIDOS.get(s, s)


def chave(nome: str) -> str:
    return slug(nome).replace("-", "")


# ------------------------------------------------------------------ políticos

def politicos(status: dict) -> list[dict]:
    lista = []
    for bruto, semente, rotulo in (("camara_deputados.json", "camara_deputados.json", "camara_deputados"),
                                   ("senado_senadores.json", "senado_senadores.json", "senado_senadores"),
                                   ("alep_deputados.json", "alep_deputados.json", "alep_deputados")):
        coletado = ler(BRUTOS / bruto)
        if coletado:
            lista += [dict(p, origem="coleta") for p in coletado]
        else:
            sem = ler(SEMENTE / semente, {})
            lista += [dict(p, origem="lista conferida", conferido=sem.get("conferido")) for p in sem.get("itens", [])]
            status.setdefault("avisos", []).append(f"{rotulo}: usando a lista conferida em {sem.get('conferido')} até a primeira coleta")
    ver = ler(SEMENTE / "vereadores.json", {})
    lista += [dict(p, origem="lista conferida", conferido=ver.get("conferido")) for p in ver.get("itens", [])]
    status["avisoVereadores"] = ver.get("aviso")
    exe = ler(SEMENTE / "executivo.json", {})
    lista += [dict(p, origem="lista conferida", conferido=exe.get("conferido")) for p in exe.get("itens", [])]
    for p in lista:
        p["partido"] = partido(p.get("partido"))
    return lista


# ------------------------------------------------------------------ proposições

def cmc_manual(por_nome: dict) -> list[dict]:
    """Importa dados/manual/cmc_proposicoes.csv (Câmara Municipal de Curitiba), preenchido à mão ou por exportação."""
    arq = MANUAL / "cmc_proposicoes.csv"
    if not arq.exists():
        return []
    saida = []
    with open(arq, encoding="utf-8-sig", newline="") as f:
        for i, l in enumerate(csv.DictReader(f, delimiter=";")):
            if not (l.get("ementa") or "").strip():
                continue
            autores = [por_nome[chave(n)] for n in (l.get("autores") or "").split(",") if chave(n) in por_nome]
            saida.append({"id": f"cmc-{i}", "esfera": "vereador", "tipo": l.get("tipo", "").strip(), "numero": l.get("numero", "").strip(),
                          "data": l.get("data", "").strip(), "ano": int((l.get("data") or "0")[:4] or 0), "ementa": l["ementa"].strip(),
                          "situacao": l.get("situacao", "").strip(), "autores": autores, "autoresTexto": l.get("autores", ""),
                          "url": l.get("url", "").strip()})
    return saida


def proposicoes(pols: list[dict], status: dict) -> list[dict]:
    por_nome = {chave(p["nome"]): p["id"] for p in pols}
    todas = []
    for arq in ("camara_proposicoes.json", "senado_materias.json", "alep_proposicoes.json"):
        todas += ler(BRUTOS / arq, []) or []
    manual = cmc_manual(por_nome)
    if manual:
        status.setdefault("avisos", []).append(f"Câmara Municipal: {len(manual)} proposições importadas do arquivo manual")
    todas += manual
    saida = []
    for p in todas:
        texto = f"{p.get('ementa', '')} {p.get('extra', '')}"
        bairros = bairros_citados(texto)
        cwb = bool(bairros) or "curitiba" in sem_acento(texto) or p.get("esfera") == "vereador"
        saida.append({"id": p["id"], "e": p.get("esfera"), "t": p.get("tipo"), "n": p.get("numero"), "d": p.get("data"),
                      "em": (p.get("ementa") or "")[:420], "s": p.get("situacao"), "a": p.get("autores", []),
                      "at": p.get("autoresTexto", "") if not p.get("autores") else "", "u": p.get("url"),
                      "tm": temas_de(texto), "b": bairros, "cwb": cwb})
    saida.sort(key=lambda x: x.get("d") or "", reverse=True)
    return saida


# ------------------------------------------------------------------ bairros (TSE)

def bairros(pols: list[dict], status: dict) -> dict:
    por_nome = {chave(p["nome"]): p["id"] for p in pols}
    saida = {"bairros": {b: {} for b in BAIRROS}, "candidatos": {}, "anos": {}}
    votos_pol = defaultdict(dict)
    for ano in ("2024", "2022"):
        t = ler(BRUTOS / f"tse_{ano}.json")
        if not t:
            continue
        saida["anos"][ano] = {"locais": t.get("locais"), "locaisComBairro": t.get("locaisComBairro")}
        cands = t["candidatos"]
        for sq, c in cands.items():
            pid = por_nome.get(chave(c["nome"])) or por_nome.get(chave(c.get("nomeCompleto", "")))
            saida["candidatos"][sq] = {**c, "pid": pid, "eleito": c.get("situacao", "").lower().startswith("eleito")}
        for cargo, dados in t["cargos"].items():
            for bairro, info in dados["bairros"].items():
                saida["bairros"].setdefault(bairro, {})[cargo] = {"total": info["total"], "ano": int(ano), "top": info["top"]}
                for pos, item in enumerate(info["top"]):
                    pid = saida["candidatos"][item["sq"]]["pid"]
                    if pid:
                        votos_pol[pid][bairro] = {"votos": item["votos"], "pct": item["pct"], "posicao": pos + 1, "cargo": cargo}
            for sq, v in dados["cidade"].items():
                if sq in saida["candidatos"]:
                    saida["candidatos"][sq]["votosCidade"] = v
    # só guarda candidatos que aparecem em algum top de bairro
    usados = {i["sq"] for b in saida["bairros"].values() for c in b.values() for i in c["top"]}
    saida["candidatos"] = {sq: c for sq, c in saida["candidatos"].items() if sq in usados}
    if not saida["anos"]:
        status.setdefault("avisos", []).append("Votos por bairro: aguardando a primeira coleta do TSE (workflow 'Votos por bairro')")
    return saida, votos_pol


# ------------------------------------------------------------------ gastos

def gastos() -> dict:
    saida = {}
    for pid, anos in (ler(BRUTOS / "camara_despesas.json", {}) or {}).items():
        saida[pid] = {"tipo": "Cota parlamentar (CEAP)", "anos": anos}
    for pid, anos in (ler(BRUTOS / "senado_ceaps.json", {}) or {}).items():
        saida[pid] = {"tipo": "Cota parlamentar (CEAPS)", "anos": anos}
    for pid, anos in (ler(BRUTOS / "alep_diarias.json", {}) or {}).items():
        saida[pid] = {"tipo": "Diárias", "anos": {a: {"total": v} for a, v in anos.items()}}
    return saida


def votacoes(pols: list[dict]) -> list[dict]:
    ids = {p["id"] for p in pols}
    vs = ler(BRUTOS / "camara_votacoes.json", []) or []
    saida = []
    for v in sorted(vs, key=lambda x: x.get("data") or "", reverse=True)[:400]:
        votos = {k: val for k, val in (v.get("votos") or {}).items() if k in ids}
        if votos:
            saida.append({**v, "votos": votos, "tm": temas_de(f"{v.get('descricao')} {v.get('proposicao')}")})
    return saida


# ------------------------------------------------------------------ principal

def main() -> None:
    SITE_DATA.mkdir(parents=True, exist_ok=True)
    status = {"gerado": agora(), "fontes": ler(BRUTOS / "status.json", {}) or {}, "avisos": []}
    pols = politicos(status)
    props = proposicoes(pols, status)
    bai, votos_pol = bairros(pols, status)
    gas = gastos()
    vots = votacoes(pols)

    contagem = defaultdict(Counter)
    for p in props:
        for a in p["a"]:
            contagem[a]["total"] += 1
            for t in p["tm"]:
                contagem[a][t] += 1
    for p in pols:
        c = contagem.get(p["id"], Counter())
        p["nProposicoes"] = c.pop("total", 0)
        p["temas"] = dict(c.most_common())
        vb = votos_pol.get(p["id"], {})
        p["bairrosFortes"] = sorted(vb.items(), key=lambda kv: -kv[1]["votos"])[:8]
        g = gas.get(p["id"], {}).get("anos", {})
        if g:
            ultimo = max(g)
            p["gastoUltimoAno"] = {"ano": ultimo, "total": g[ultimo].get("total", 0)}

    meta = {"gerado": status["gerado"], "temas": NOMES_TEMAS, "bairros": BAIRROS,
            "esferas": {"vereador": "Vereadores", "prefeito": "Prefeito", "estadual": "Deputados estaduais",
                        "governador": "Governador", "federal": "Deputados federais", "senado": "Senadores"}}
    gravar(SITE_DATA / "meta.json", meta)
    gravar(SITE_DATA / "politicos.json", pols)
    gravar(SITE_DATA / "proposicoes.json", props)
    gravar(SITE_DATA / "bairros.json", bai)
    gravar(SITE_DATA / "gastos.json", gas)
    gravar(SITE_DATA / "votacoes.json", vots)
    gravar(SITE_DATA / "prefeitura.json", ler(BRUTOS / "prefeitura_saldos.json", {}) or {})
    hist = ler(BRUTOS / "siconfi_dca.json", {}) or {}
    if not hist and os.environ.get("PREVIEW") == "1":
        # só para a prévia: valores lidos do SICONFI em 15/12/2026, soma conferida com o total oficial de cada ano
        hist = ler(RAIZ / "dados" / "preview" / "siconfi_dca.json", {}) or {}
        status["avisos"].append("Prévia: histórico por função lido do SICONFI (Tesouro) em 15/12/2026; os demais números chegam na primeira coleta")
    parcial = ler(BRUTOS / "siconfi_rreo.json", {}) or {}
    if not parcial and os.environ.get("PREVIEW") == "1":
        # só para a prévia: totais de Curitiba lidos do RREO de 2026 (5º bimestre) em 15/12/2026
        parcial = ler(RAIZ / "dados" / "preview" / "siconfi_rreo.json", {}) or {}
    if parcial:
        hist = dict(hist, parcial=parcial)
    gravar(SITE_DATA / "historico.json", hist)
    gravar(SITE_DATA / "emendas.json", ler(BRUTOS / "emendas.json", []) or [])
    gravar(SITE_DATA / "status.json", status)
    print(f"{len(pols)} políticos, {len(props)} proposições, {len(vots)} votações, {len(gas)} com gastos")


if __name__ == "__main__":
    main()
