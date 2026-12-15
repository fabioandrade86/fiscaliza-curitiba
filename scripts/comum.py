"""Funções comuns dos coletores: rede com novas tentativas, gravação de JSON,
classificação por tema, bairros de Curitiba e registro do estado de cada fonte."""
from __future__ import annotations

import json
import re
import time
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

import requests

RAIZ = Path(__file__).resolve().parent.parent
BRUTOS = RAIZ / "dados" / "brutos"      # saída de cada coletor (guardada no repositório)
SEMENTE = RAIZ / "dados" / "semente"    # listas conferidas à mão, usadas quando a fonte falha
SITE_DATA = RAIZ / "site" / "data"      # o que a página lê

UA = "fiscaliza-curitiba/1.0 (painel civico; GitHub Actions)"
SESSAO = requests.Session()
SESSAO.headers.update({"User-Agent": UA, "Accept": "application/json, text/plain, */*"})

ANO_ATUAL = datetime.now().year


def agora() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def pedir(metodo: str, url: str, tentativas: int = 4, espera: float = 3.0, **kw) -> requests.Response:
    kw.setdefault("timeout", 90)
    ultimo = None
    for i in range(tentativas):
        try:
            r = SESSAO.request(metodo, url, **kw)
            if r.status_code in (429, 500, 502, 503, 504):
                raise requests.HTTPError(f"HTTP {r.status_code}", response=r)
            r.raise_for_status()
            return r
        except requests.RequestException as e:  # noqa: PERF203
            ultimo = e
            time.sleep(espera * (i + 1))
    raise RuntimeError(f"{url}: {ultimo}")


def get_json(url: str, **kw):
    return pedir("GET", url, **kw).json()


def baixar(url: str, destino: Path, **kw) -> Path:
    destino.parent.mkdir(parents=True, exist_ok=True)
    kw.setdefault("timeout", 600)
    with pedir("GET", url, stream=True, **kw) as r:
        with open(destino, "wb") as f:
            for bloco in r.iter_content(1 << 20):
                f.write(bloco)
    return destino


def gravar(caminho: Path, obj) -> None:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def ler(caminho: Path, padrao=None):
    try:
        return json.loads(caminho.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return padrao


def registrar_fonte(chave: str, ok: bool, mensagem: str, registros: int = 0, url: str = "") -> None:
    """Guarda em dados/brutos/status.json se a fonte funcionou na última coleta."""
    caminho = BRUTOS / "status.json"
    status = ler(caminho, {}) or {}
    anterior = status.get(chave, {})
    status[chave] = {
        "ok": ok, "mensagem": mensagem, "registros": registros, "url": url,
        "tentativa": agora(),
        "sucesso": agora() if ok else anterior.get("sucesso"),
    }
    gravar(caminho, status)
    print(("OK  " if ok else "ERRO") + f" {chave}: {mensagem} ({registros})")


def sem_acento(s: str) -> str:
    s = unicodedata.normalize("NFKD", s or "")
    return "".join(c for c in s if not unicodedata.combining(c)).lower()


def numero(v) -> float:
    """Aceita 1234.5, "1234,50" e "1.234,50"."""
    if v is None or v == "":
        return 0.0
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).strip().replace("R$", "").strip()
    if "," in s:
        s = s.replace(".", "").replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return 0.0


# ---------------------------------------------------------------- temas

TEMAS = [
    ("saude", "Saúde", r"saude|hospita|ubs\b|unidade basica|upa\b|medic|enferm|sus\b|vacin|doenca|cancer|dengue|odontolog|farmac|saude mental|autis|tea\b|caps\b|leito|cirurg|gestante|materni"),
    ("seguranca", "Segurança pública", r"seguranca publica|guarda municipal|policia|polici|crime|criminal|violencia|videomonitor|camera|armas?\b|droga|trafico|bombeir|presidi|penitenc|delegac|feminicid|roubo|furto"),
    ("educacao", "Educação", r"educa|escola|ensino|cmei|creche|professor|alun|estudant|universi|bolsa de estudo|alfabetiz|merenda|pedagog"),
    ("infraestrutura", "Infraestrutura e obras", r"pavimenta|asfalt|obra|calcad|ilumina|drenag|saneamento|esgoto|agua potavel|ponte|viaduto|recape|tapa.?buraco|galeria pluvial|construc|reforma|ampliac|manutenc|via publica|rua |estrada|rodovia|duplicac|habitac|moradia|regulariza.*fundiar"),
    ("mobilidade", "Transporte e mobilidade", r"transporte|onibus|tarifa|mobilidade|transito|ciclovia|ciclofaixa|semaforo|estacionamento|taxi|aplicativo de transporte|ligeirinho|metro|brt|terminal|pedestre|faixa de"),
    ("meio_ambiente", "Meio ambiente e animais", r"ambient|arvore|arboriz|parque|bosque|reciclag|residuo|lixo|coleta seletiva|rio |rios\b|enchente|clima|poluic|animal|animais|cao |caes|gato|pet\b|castrac|fauna|flora|sustentab"),
    ("social", "Assistência social e direitos", r"assistencia social|vulnerab|pobreza|fome|alimenta|cesta basica|morador de rua|situacao de rua|idos|pessoa com deficiencia|pcd\b|acessibil|mulher|crianca|adolesc|juventude|igualdade|racial|lgbt|direitos humanos|inclusao|renda|beneficio social|cras\b|creas\b"),
    ("economia", "Economia, emprego e impostos", r"imposto|iptu|iss\b|icms|tribut|taxa |fiscal|emprego|trabalho|empreend|empresa|comercio|industria|economi|microempre|feira|turismo|inovac|tecnolog|startup|agro|agricult|credito|financ"),
    ("cultura", "Cultura, esporte e lazer", r"cultur|esporte|esportiv|lazer|musica|teatro|cinema|arte|artist|festival|biblioteca|museu|patrimonio historico|evento|campeonato|atleta"),
    ("gestao", "Gestão pública e transparência", r"servidor|cargo|concurso|licitac|contrato|transparenc|orcament|ldo\b|loa\b|ppa\b|prestacao de contas|regimento|administra|gestao|ouvidoria|previdenc|remunerac|subsidio|verba|diaria"),
    ("homenagem", "Homenagens e datas", r"denomina|nome de (rua|logradouro|praca)|titulo de cidadao|cidadania honoraria|cidadao honorario|homenage|comend|medalha|dia (municipal|estadual|nacional)|semana (municipal|estadual)|utilidade publica|data comemorativa|insere no calendario|calendario oficial"),
]
_TEMAS_RE = [(k, n, re.compile(p)) for k, n, p in TEMAS]
NOMES_TEMAS = {k: n for k, n, _ in TEMAS} | {"outros": "Outros"}


def temas_de(texto: str) -> list[str]:
    t = " " + sem_acento(texto) + " "
    achados = [k for k, _, rx in _TEMAS_RE if rx.search(t)]
    if "homenagem" in achados and len(achados) > 1:
        # "denomina praça" fala de homenagem, não de obra
        achados = [a for a in achados if a not in ("infraestrutura", "meio_ambiente")] or achados
    return achados or ["outros"]


# ---------------------------------------------------------------- bairros

BAIRROS = [
    "Abranches", "Água Verde", "Ahú", "Alto Boqueirão", "Alto da Glória", "Alto da Rua XV", "Atuba", "Augusta",
    "Bacacheri", "Bairro Alto", "Barreirinha", "Batel", "Bigorrilho", "Boa Vista", "Bom Retiro", "Boqueirão",
    "Butiatuvinha", "Cabral", "Cachoeira", "Cajuru", "Campina do Siqueira", "Campo Comprido", "Campo de Santana",
    "Capão da Imbuia", "Capão Raso", "Cascatinha", "Caximba", "Centro", "Centro Cívico", "Cidade Industrial",
    "Cristo Rei", "Fanny", "Fazendinha", "Ganchinho", "Guabirotuba", "Guaíra", "Hauer", "Hugo Lange",
    "Jardim Botânico", "Jardim das Américas", "Jardim Social", "Juvevê", "Lamenha Pequena", "Lindóia", "Mercês",
    "Mossunguê", "Novo Mundo", "Orleans", "Parolin", "Pilarzinho", "Pinheirinho", "Portão", "Prado Velho",
    "Rebouças", "Riviera", "Santa Cândida", "Santa Felicidade", "Santa Quitéria", "Santo Inácio", "São Braz",
    "São Francisco", "São João", "São Lourenço", "São Miguel", "Seminário", "Sítio Cercado", "Taboão", "Tarumã",
    "Tatuquara", "Tingui", "Uberaba", "Umbará", "Vila Izabel", "Vista Alegre", "Xaxim",
]
assert len(BAIRROS) == 75, len(BAIRROS)

# nomes populares e grafias que aparecem nas fontes -> bairro oficial
APELIDOS = {
    "cic": "Cidade Industrial", "cidade industrial de curitiba": "Cidade Industrial",
    "alto da xv": "Alto da Rua XV", "alto da 15": "Alto da Rua XV", "alto xv": "Alto da Rua XV", "alto da rua 15": "Alto da Rua XV",
    "ecoville": "Mossunguê", "champagnat": "Bigorrilho", "vila isabel": "Vila Izabel", "jardim das americas": "Jardim das Américas",
    "sitio cercado": "Sítio Cercado", "sao braz": "São Braz", "sao bras": "São Braz", "capao raso": "Capão Raso",
    "boqueirao": "Boqueirão", "alto boqueirao": "Alto Boqueirão", "agua verde": "Água Verde", "ahu": "Ahú",
    "juveve": "Juvevê", "merces": "Mercês", "guaira": "Guaíra", "lindoia": "Lindóia", "mossungue": "Mossunguê",
    "umbara": "Umbará", "taruma": "Tarumã", "portao": "Portão", "santa candida": "Santa Cândida",
    "capao da imbuia": "Capão da Imbuia", "centro civico": "Centro Cívico", "jardim botanico": "Jardim Botânico",
    "santo inacio": "Santo Inácio", "seminario": "Seminário", "taboao": "Taboão", "uberaba": "Uberaba",
}
_BAIRRO_CHAVE = {sem_acento(b): b for b in BAIRROS} | APELIDOS
# nomes que são palavras comuns: só contam com "bairro" por perto
AMBIGUOS = {"Centro", "Augusta", "Cachoeira", "Riviera", "Fanny", "Orleans", "Cascatinha", "Seminário", "São João",
            "São Francisco", "São Miguel", "Boa Vista", "Vista Alegre", "Uberaba", "Atuba", "Tingui"}


def bairro_oficial(nome: str) -> str | None:
    """Nome de bairro vindo de uma fonte (ex.: TSE) -> bairro oficial, ou None."""
    s = re.sub(r"\s+", " ", sem_acento(nome)).strip(" .-")
    s = re.sub(r"^(bairro|vila|jd\.?|jardim) (?=(alto|sitio|cidade))", "", s)
    if s in _BAIRRO_CHAVE:
        return _BAIRRO_CHAVE[s]
    for chave, oficial in sorted(_BAIRRO_CHAVE.items(), key=lambda kv: -len(kv[0])):
        if len(chave) > 4 and re.search(rf"\b{re.escape(chave)}\b", s):
            return oficial
    return None


def bairros_citados(texto: str) -> list[str]:
    """Bairros de Curitiba citados num texto (ementa, descrição de ação)."""
    t = " " + re.sub(r"\s+", " ", sem_acento(texto)) + " "
    achados = []
    for chave, oficial in _BAIRRO_CHAVE.items():
        if oficial in achados or len(chave) < 4:
            continue
        if not re.search(rf"\b{re.escape(chave)}\b", t):
            continue
        if oficial in AMBIGUOS and not re.search(rf"bairros? {re.escape(chave)}\b|no {re.escape(chave)}\b.*curitiba|regional {re.escape(chave)}", t):
            continue
        achados.append(oficial)
    return sorted(achados)


def slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", sem_acento(s)).strip("-")
