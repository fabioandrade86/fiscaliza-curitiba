"""Emendas parlamentares federais (Portal da Transparência da CGU).

Precisa de uma chave gratuita da API (cadastro com conta gov.br em
https://portaldatransparencia.gov.br/api-de-dados/cadastrar-email). No GitHub, guarde-a no segredo
PORTAL_TRANSPARENCIA_KEY. Sem a chave, o coletor só registra que não rodou.
"""
from __future__ import annotations

import os
import time

from comum import ANO_ATUAL, BRUTOS, get_json, gravar, numero, registrar_fonte, sem_acento, temas_de

API = "https://api.portaldatransparencia.gov.br/api-de-dados/emendas"


def main() -> None:
    chave = os.environ.get("PORTAL_TRANSPARENCIA_KEY", "").strip()
    if not chave:
        registrar_fonte("emendas", False, "Sem chave da API do Portal da Transparência (segredo PORTAL_TRANSPARENCIA_KEY)", 0, API)
        return
    saida = []
    try:
        for ano in range(ANO_ATUAL - 3, ANO_ATUAL + 1):
            pagina = 1
            while True:
                itens = get_json(API, params={"ano": ano, "pagina": pagina}, headers={"chave-api-dados": chave})
                if not itens:
                    break
                for e in itens:
                    local = e.get("localidadeDoGasto") or ""
                    lt = sem_acento(local)
                    if "curitiba" not in lt and "parana" not in lt and "(pr)" not in lt and lt.strip() != "pr":
                        continue
                    saida.append({"codigo": e.get("codigoEmenda"), "ano": e.get("ano"), "tipo": e.get("tipoEmenda"),
                                  "autor": (e.get("nomeAutor") or e.get("autor") or "").strip(), "numero": e.get("numeroEmenda"),
                                  "local": local, "curitiba": "curitiba" in lt, "funcao": e.get("funcao"), "subfuncao": e.get("subfuncao"),
                                  "empenhado": numero(e.get("valorEmpenhado")), "liquidado": numero(e.get("valorLiquidado")),
                                  "pago": numero(e.get("valorPago")), "temas": temas_de(f"{e.get('funcao')} {e.get('subfuncao')}")})
                pagina += 1
                time.sleep(0.7)  # a API limita a cerca de 90 pedidos por minuto
        gravar(BRUTOS / "emendas.json", saida)
        registrar_fonte("emendas", True, "Emendas com gasto no Paraná ou em Curitiba", len(saida), API)
    except Exception as e:  # noqa: BLE001
        registrar_fonte("emendas", False, str(e)[:200], len(saida), API)


if __name__ == "__main__":
    main()
