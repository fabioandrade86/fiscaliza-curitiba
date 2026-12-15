"""Senado Federal: senadores do Paraná em exercício, matérias de autoria deles e cota (CEAPS).

Fontes:
- https://legis.senado.leg.br/dadosabertos/senador/lista/atual.json
- https://legis.senado.leg.br/dadosabertos/processo?codigoParlamentarAutor=CODIGO
- https://adm.senado.gov.br/adm-dadosabertos/api/v1/senadores/despesas_ceaps/AAAA
"""
from __future__ import annotations

from collections import defaultdict

from comum import ANO_ATUAL, BRUTOS, gravar, get_json, numero, registrar_fonte

LEGIS = "https://legis.senado.leg.br/dadosabertos"
ADM = "https://adm.senado.gov.br/adm-dadosabertos/api/v1"
TIPOS = {"PL", "PLS", "PEC", "PLP", "PDL", "PRS", "PDS"}


def lista(obj):
    if obj is None:
        return []
    return obj if isinstance(obj, list) else [obj]


def senadores() -> list[dict]:
    corpo = get_json(f"{LEGIS}/senador/lista/atual.json")
    saida = []
    for p in lista(corpo["ListaParlamentarEmExercicio"]["Parlamentares"]["Parlamentar"]):
        i = p["IdentificacaoParlamentar"]
        if i.get("UfParlamentar") != "PR":
            continue
        saida.append({"id": f"sen-{i['CodigoParlamentar']}", "idFonte": i["CodigoParlamentar"], "nome": i["NomeParlamentar"],
                      "nomeCompleto": i.get("NomeCompletoParlamentar"), "partido": i.get("SiglaPartidoParlamentar"),
                      "foto": i.get("UrlFotoParlamentar"), "email": i.get("EmailParlamentar"), "cargo": "Senador(a)",
                      "esfera": "senado", "participacao": (p.get("Mandato") or {}).get("DescricaoParticipacao"),
                      "fonte": i.get("UrlPaginaParlamentar") or f"https://www25.senado.leg.br/web/senadores/senador/-/perfil/{i['CodigoParlamentar']}"})
    return saida


def texto(v) -> str:
    if isinstance(v, dict):
        return str(v.get("descricao") or v.get("situacao") or v.get("sigla") or "")
    return str(v or "")


def materias(sens: list[dict]) -> list[dict]:
    por_id = {}
    for s in sens:
        itens = get_json(f"{LEGIS}/processo", params={"codigoParlamentarAutor": s["idFonte"]})
        for m in lista(itens):
            ident = texto(m.get("identificacao"))  # ex.: "PL 1234/2023"
            sigla = ident.split(" ")[0] if ident else ""
            data = texto(m.get("dataApresentacao"))[:10]
            if sigla not in TIPOS or (data and int(data[:4]) < 2019):
                continue
            chave = str(m.get("id") or m.get("codigoMateria") or ident)
            item = por_id.setdefault(chave, {
                "id": f"sen-p{chave}", "esfera": "senado", "tipo": sigla, "numero": ident, "ano": int(data[:4]) if data else None,
                "data": data, "ementa": texto(m.get("ementa")).strip(), "situacao": texto(m.get("situacaoAtual")).strip(),
                "autores": [], "url": f"https://www25.senado.leg.br/web/atividade/materias/-/materia/{m.get('codigoMateria')}" if m.get("codigoMateria") else "",
                "extra": texto(m.get("autoria"))[:200]})
            if s["id"] not in item["autores"]:
                item["autores"].append(s["id"])
    return list(por_id.values())


def ceaps(sens: list[dict]) -> dict:
    codigos = {str(s["idFonte"]): s["id"] for s in sens}
    saida = defaultdict(dict)
    for ano in range(ANO_ATUAL - 3, ANO_ATUAL + 1):
        try:
            itens = get_json(f"{ADM}/senadores/despesas_ceaps/{ano}")
        except RuntimeError as e:
            print("  ceaps", ano, e)
            continue
        acc = defaultdict(lambda: {"porTipo": defaultdict(float), "porMes": [0.0] * 12, "fornecedores": defaultdict(float)})
        for i in lista(itens):
            pid = codigos.get(str(i.get("codSenador")))
            if not pid:
                continue
            v = numero(i.get("valorReembolsado"))
            a = acc[pid]
            a["porTipo"][(i.get("tipoDespesa") or "Outros").strip().capitalize()] += v
            mes = int(i.get("mes") or 0)
            if 1 <= mes <= 12:
                a["porMes"][mes - 1] += v
            a["fornecedores"][(i.get("fornecedor") or "?").strip()] += v
        for pid, a in acc.items():
            saida[pid][str(ano)] = {"total": round(sum(a["porTipo"].values()), 2),
                                    "porTipo": {k: round(v, 2) for k, v in sorted(a["porTipo"].items(), key=lambda kv: -kv[1])},
                                    "porMes": [round(v, 2) for v in a["porMes"]],
                                    "fornecedores": [[k, round(v, 2)] for k, v in sorted(a["fornecedores"].items(), key=lambda kv: -kv[1])[:8]]}
    return dict(saida)


def main() -> None:
    try:
        sens = senadores()
        gravar(BRUTOS / "senado_senadores.json", sens)
        registrar_fonte("senado_senadores", True, "Senadores do PR em exercício", len(sens), f"{LEGIS}/senador/lista/atual.json")
    except Exception as e:  # noqa: BLE001
        registrar_fonte("senado_senadores", False, str(e)[:200], 0, f"{LEGIS}/senador/lista/atual.json")
        return
    for chave, func, arquivo, rotulo, url in (
        ("senado_materias", materias, "senado_materias.json", "Matérias de autoria", f"{LEGIS}/processo"),
        ("senado_ceaps", ceaps, "senado_ceaps.json", "Cota parlamentar (CEAPS)", f"{ADM}/senadores/despesas_ceaps"),
    ):
        try:
            dados = func(sens)
            gravar(BRUTOS / arquivo, dados)
            registrar_fonte(chave, True, rotulo, len(dados), url)
        except Exception as e:  # noqa: BLE001
            registrar_fonte(chave, False, f"{rotulo}: {str(e)[:200]}", 0, url)


if __name__ == "__main__":
    main()
