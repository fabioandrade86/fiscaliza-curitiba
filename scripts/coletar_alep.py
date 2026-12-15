"""Assembleia Legislativa do Paraná (ALEP): deputados estaduais, proposições e diárias.

Fontes:
- https://www.assembleia.pr.leg.br/deputados/conheca (lista e fotos, lida do HTML)
- http://webservices.assembleia.pr.leg.br/api/public/proposicao/filtrar (POST {"ano": AAAA})
- https://transparencia.assembleia.pr.leg.br/api/diarias?ano=&mes=  (melhor esforço)

A ALEP não publica verba de ressarcimento por deputado no portal; isso fica registrado em status.json.
"""
from __future__ import annotations

import html
import re
from collections import defaultdict

from comum import ANO_ATUAL, BRUTOS, SEMENTE, gravar, ler, get_json, numero, pedir, registrar_fonte, sem_acento

SITE = "https://www.assembleia.pr.leg.br"
WS = "http://webservices.assembleia.pr.leg.br/api/public"
TRANSP = "https://transparencia.assembleia.pr.leg.br/api"
ANO_INICIO = 2023


def limpar(s: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s or ""))).strip()


SIGLAS = r"(?:PSD|PL|PT|PP|MDB|PSB|PSDB|PDT|PODE|PODEMOS|REPUBLICANOS|UNIÃO|UNIAO|NOVO|PSOL|CIDADANIA|AVANTE|SOLIDARIEDADE|PV|PCdoB|PCDOB|PRD|AGIR|MOBILIZA|DC|PMB|REDE)"


def deputados() -> list[dict]:
    """Lê os perfis pelos links /deputados/perfil/<id>, sem depender das classes da página."""
    pagina = pedir("GET", f"{SITE}/deputados/conheca").text
    nomes, partidos, fotos = defaultdict(list), {}, {}
    for m in re.finditer(r'<a\b[^>]*href="[^"]*/deputados/perfil/(\d+)[^"]*"[^>]*>(.*?)</a>', pagina, re.S | re.I):
        ident, dentro = m.group(1), m.group(2)
        for t in re.findall(r'(?:title|alt)="([^"]+)"', m.group(0)) + [limpar(dentro)]:
            t = limpar(t)
            if t and len(t) <= 60 and not re.search(r"perfil|saiba|ver mais|conhe", t, re.I) and not re.fullmatch(SIGLAS, t):
                nomes[ident].append(t)
        img = re.search(r'<img[^>]+src="([^"]+)"', dentro)
        if img and ident not in fotos:
            fotos[ident] = img.group(1)
        depois = re.sub(r"<[^>]+>", " ", pagina[m.end():m.end() + 800])
        sig = re.search(r"\b" + SIGLAS + r"\b", depois)
        if sig and ident not in partidos:
            partidos[ident] = sig.group(0)
    saida = []
    for ident, lista in nomes.items():
        nome = max(lista, key=len)
        nome = re.sub(r"^(Deputad[oa]|Dep\.)\s+", "", nome, flags=re.I)
        foto = fotos.get(ident, "")
        if foto.startswith("/"):
            foto = SITE + foto
        saida.append({"id": f"alep-{ident}", "idFonte": ident, "nome": nome.title() if nome.isupper() else nome,
                      "partido": partidos.get(ident, ""), "foto": foto, "cargo": "Deputado(a) estadual",
                      "esfera": "estadual", "fonte": f"{SITE}/deputados/perfil/{ident}"})
    if len(saida) < 40:
        raise RuntimeError(f"só {len(saida)} deputados lidos; o layout da página pode ter mudado")
    return saida


def chave_nome(n: str) -> str:
    n = sem_acento(n).upper()
    n = re.sub(r"^(DEPUTAD[OA]|DEP\.)\s+", "", n.strip())
    return re.sub(r"[^A-Z ]", "", n).strip()


def proposicoes(deps: list[dict]) -> list[dict]:
    por_nome = {chave_nome(d["nome"]): d["id"] for d in deps}
    saida = []
    for ano in range(ANO_INICIO, ANO_ATUAL + 1):
        r = pedir("POST", f"{WS}/proposicao/filtrar", json={"ano": ano})
        corpo = r.json()
        if not corpo.get("sucesso", True):
            raise RuntimeError(f"ALEP {ano}: {corpo.get('erro')}")
        for p in corpo.get("lista") or []:
            autores_txt = p.get("autor") or ""
            autores = []
            for parte in re.split(r",| e ", autores_txt):
                pid = por_nome.get(chave_nome(parte))
                if pid and pid not in autores:
                    autores.append(pid)
            data = (p.get("dataRecebimento") or "")[:10]
            saida.append({"id": f"alep-p{p.get('codigo')}", "esfera": "estadual", "tipo": (p.get("tipoProposicao") or "").strip(),
                          "numero": f"{p.get('numero')}/{p.get('ano')}", "ano": p.get("ano"), "data": data,
                          "ementa": (p.get("ementa") or "").strip(), "situacao": (p.get("status") or "").replace("_", " ").capitalize(),
                          "autores": autores, "autoresTexto": autores_txt.title()[:300],
                          "url": f"{SITE}/atividade-parlamentar/proposicoes"})
        print(f"  ALEP {ano}: {len(corpo.get('lista') or [])} proposições")
    return saida


def diarias(deps: list[dict]) -> dict:
    """Diárias pagas, somadas por deputado e ano (a API devolve viagens de servidores e deputados)."""
    por_nome = {chave_nome(d["nome"]): d["id"] for d in deps}
    soma = defaultdict(lambda: defaultdict(float))
    for ano in range(max(ANO_INICIO, ANO_ATUAL - 2), ANO_ATUAL + 1):
        for mes in range(1, 13):
            try:
                itens = get_json(f"{TRANSP}/diarias", params={"ano": ano, "mes": mes})
            except Exception:  # noqa: BLE001
                continue
            if isinstance(itens, dict):
                itens = itens.get("lista") or itens.get("dados") or itens.get("content") or []
            for i in itens or []:
                nome = i.get("nome") or i.get("beneficiario") or i.get("favorecido") or ""
                pid = por_nome.get(chave_nome(nome))
                if pid:
                    soma[pid][str(ano)] += numero(i.get("valor") or i.get("valorTotal") or i.get("total"))
    return {pid: {a: round(v, 2) for a, v in anos.items()} for pid, anos in soma.items()}


def main() -> None:
    try:
        deps = deputados()
        gravar(BRUTOS / "alep_deputados.json", deps)
        registrar_fonte("alep_deputados", True, "Deputados estaduais (site da ALEP)", len(deps), f"{SITE}/deputados/conheca")
    except Exception as e:  # noqa: BLE001
        registrar_fonte("alep_deputados", False, str(e)[:200], 0, f"{SITE}/deputados/conheca")
        # segue com a lista conferida à mão, para que proposições e diárias ainda casem pelo nome
        deps = (ler(SEMENTE / "alep_deputados.json", {}) or {}).get("itens") or []
        if not deps:
            return
    try:
        props = proposicoes(deps)
        gravar(BRUTOS / "alep_proposicoes.json", props)
        registrar_fonte("alep_proposicoes", True, "Proposições (webservice da ALEP)", len(props), f"{WS}/proposicao/filtrar")
    except Exception as e:  # noqa: BLE001
        registrar_fonte("alep_proposicoes", False, str(e)[:200], 0, f"{WS}/proposicao/filtrar")
    try:
        d = diarias(deps)
        gravar(BRUTOS / "alep_diarias.json", d)
        registrar_fonte("alep_diarias", bool(d), "Diárias por deputado" if d else "Nenhuma diária casou com nome de deputado",
                        len(d), f"{TRANSP}/diarias")
    except Exception as e:  # noqa: BLE001
        registrar_fonte("alep_diarias", False, str(e)[:200], 0, f"{TRANSP}/diarias")
    registrar_fonte("alep_verba", False, "A ALEP não publica a verba de ressarcimento por deputado no portal de transparência", 0,
                    "https://transparencia.assembleia.pr.leg.br")


if __name__ == "__main__":
    main()
