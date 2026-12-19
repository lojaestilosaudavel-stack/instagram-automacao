"""Funções compartilhadas: configuração, temas, posts da fila e escolha de horários."""
import json
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import yaml

RAIZ = Path(__file__).resolve().parent.parent
FILA = RAIZ / "fila"
CENTRAL = RAIZ / "central"
ARQ_TEMAS = CENTRAL / "temas.json"
DIAS = {"segunda": 0, "terça": 1, "terca": 1, "quarta": 2, "quinta": 3, "sexta": 4,
        "sábado": 5, "sabado": 5, "domingo": 6}

# Status de um post (post.json):
#   aguardando_aprovacao -> (dono aprova) agendado -> publicado | erro | expirado
#   aguardando_aprovacao -> (dono pede ajuste) refazer -> aguardando_aprovacao
#   aguardando_aprovacao -> (dono recusa) recusado
STATUS_LIVRES = {"recusado", "expirado"}  # não ocupam horário na agenda


def carregar_config():
    with open(RAIZ / "config.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f)


def agora(cfg):
    return datetime.now(ZoneInfo(cfg["fuso"]))


def ler_json(caminho: Path, padrao):
    if caminho.exists():
        return json.loads(caminho.read_text(encoding="utf-8"))
    return padrao


def salvar_json(caminho: Path, dados):
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text(json.dumps(dados, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def carregar_temas():
    return ler_json(ARQ_TEMAS, {"temas": []})


def salvar_temas(dados):
    salvar_json(ARQ_TEMAS, dados)


def carregar_banco():
    return ler_json(RAIZ / "conteudos_prontos.json", [])


def listar_posts():
    """Devolve [(pasta, post_dict)] de todos os posts da fila."""
    if not FILA.exists():
        return []
    saida = []
    for pasta in sorted(FILA.glob("20*")):
        arq = pasta / "post.json"
        if arq.exists():
            saida.append((pasta, json.loads(arq.read_text(encoding="utf-8"))))
    return saida


def salvar_post(pasta: Path, post: dict):
    salvar_json(pasta / "post.json", post)


def horarios_ocupados():
    return {datetime.fromisoformat(p["publicar_em"]) for _, p in listar_posts()
            if p.get("status") not in STATUS_LIVRES}


def proximo_horario(cfg, tipo, ocupados, a_partir_de=None, folga_horas=12):
    """Próximo horário livre da agenda_semanal para o tipo pedido.

    Se a agenda não tiver nenhum dia para esse tipo, usa o próximo horário livre de qualquer tipo.
    `folga_horas` dá tempo para o dono aprovar o post antes de ele ir ao ar.
    """
    fuso = ZoneInfo(cfg["fuso"])
    inicio = agora(cfg) + timedelta(hours=folga_horas)
    if a_partir_de:
        base = datetime.combine(a_partir_de, datetime.min.time(), tzinfo=fuso)
        inicio = max(inicio, base)
    tem_tipo = any(s["tipo"] == tipo for s in cfg["agenda_semanal"])
    dia = inicio.date()
    for _ in range(90):
        for slot in sorted(cfg["agenda_semanal"], key=lambda s: s["hora"]):
            if DIAS[slot["dia"].lower()] != dia.weekday():
                continue
            if tem_tipo and slot["tipo"] != tipo:
                continue
            h, m = map(int, slot["hora"].split(":"))
            quando = datetime(dia.year, dia.month, dia.day, h, m, tzinfo=fuso)
            if quando >= inicio and quando not in ocupados:
                return quando
        dia += timedelta(days=1)
    return None


def extrair_json(texto: str):
    """Pega o primeiro objeto JSON {...} de um texto (a IA às vezes escreve algo antes/depois)."""
    return json.loads(texto[texto.index("{"): texto.rindex("}") + 1])
