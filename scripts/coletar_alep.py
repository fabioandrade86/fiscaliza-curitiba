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

from comum import ANO_ATUAL, BRUTOS, gravar, get_json, numero, pedir, registrar_fonte, sem_acento

SITE = "https://www.assembleia.pr.leg.br"
WS = "http://webservices.assembleia.pr.leg.br/api/public"
TRANSP = "https://transparencia.assembleia.pr.leg.br/api"
ANO_INICIO = 2023


def limpar(s: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s or ""))).strip()


def deputados() -> list[dict]:
    pagina = pedir("GET", f"{SITE}/deputados/conheca").text
    saida = []
    for bloco in pagina.split('<div class="deputado-card')[1:]:
        m_id = re.search(r'/deputados/perfil/(\d+)', bloco)
        m_nome = re.search(r"<h3[^>]*>(.*?)</h3>", bloco, re.S)
        m_part = re.search(r'italic">\s*([^<]+)<', bloco)
        m_img = re.search(r'<img[^>]+src="([^"]+)"', bloco)
        if not (m_id and m_nome):
            continue
        foto = m_img.group(1) if m_img else ""
        if foto.startswith("/"):
            foto = SITE + foto
        saida.append({"id": f"alep-{m_id.group(1)}", "idFonte": m_id.group(1), "nome": limpar(m_nome.group(1)).title(),
                      "partido": limpar(m_part.group(1)) if m_part else "", "foto": foto, "cargo": "Deputado(a) estadual",
                      "esfera": "estadual", "fonte": f"{SITE}/deputados/perfil/{m_id.group(1)}"})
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
