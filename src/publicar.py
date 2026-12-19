"""
PUBLICAR: olha a pasta 'fila' e publica no Instagram tudo que já está na hora.

Uso:  python src/publicar.py            (publica de verdade)
      DRY_RUN=1 python src/publicar.py  (só simula, não publica nada)

Variáveis necessárias (ficam guardadas como "Secrets" no GitHub):
  IG_USER_ID        - número da sua conta profissional do Instagram
  IG_ACCESS_TOKEN   - token de acesso da API
  GITHUB_REPOSITORY - preenchida sozinha pelo GitHub (ex.: minhaloja/instagram-automacao)
"""
import json
import os
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
from validador import verificar, AVISO_PADRAO

RAIZ = Path(__file__).resolve().parent.parent
FILA = RAIZ / "fila"
VERSAO = "v21.0"
BASE = f"https://graph.facebook.com/{VERSAO}"
DRY = os.environ.get("DRY_RUN") == "1"
MAX_TENTATIVAS = 3
TOLERANCIA = timedelta(hours=36)  # se passar disso, o post é marcado como expirado


class ErroInstagram(Exception):
    pass


def chamar(metodo, caminho, **params):
    params["access_token"] = os.environ["IG_ACCESS_TOKEN"]
    r = requests.request(metodo, f"{BASE}/{caminho}", data=params if metodo == "POST" else None,
                         params=params if metodo == "GET" else None, timeout=60)
    dados = r.json()
    if r.status_code >= 400 or "error" in dados:
        msg = dados.get("error", {}).get("message", r.text)
        raise ErroInstagram(msg)
    return dados


def url_publica(pasta: Path, arquivo: str) -> str:
    repo = os.environ.get("GITHUB_REPOSITORY", "usuario/repositorio")
    ramo = os.environ.get("GITHUB_REF_NAME", "main")
    return f"https://raw.githubusercontent.com/{repo}/{ramo}/fila/{pasta.name}/{arquivo}"


def esperar_url(url, tentativas=12):
    """O GitHub pode demorar alguns segundos para liberar o arquivo recém-enviado."""
    for _ in range(tentativas):
        try:
            if requests.head(url, timeout=20, allow_redirects=True).status_code == 200:
                return
        except requests.RequestException:
            pass
        time.sleep(10)
    raise ErroInstagram(f"Arquivo não ficou acessível publicamente: {url} (o repositório precisa ser PÚBLICO)")


def esperar_processamento(container_id, tentativas=30):
    for _ in range(tentativas):
        s = chamar("GET", container_id, fields="status_code,status")
        if s.get("status_code") == "FINISHED":
            return
        if s.get("status_code") in ("ERROR", "EXPIRED"):
            raise ErroInstagram(f"Instagram recusou a mídia: {s.get('status')}")
        time.sleep(10)
    raise ErroInstagram("Tempo esgotado esperando o Instagram processar o vídeo")


def publicar_container(ig_id, container_id):
    return chamar("POST", f"{ig_id}/media_publish", creation_id=container_id)["id"]


def publicar_post(pasta: Path, post: dict) -> str:
    ig_id = os.environ["IG_USER_ID"]
    tipo, legenda = post["tipo"], post["legenda"]
    urls = [url_publica(pasta, m) for m in post["midias"]]
    for u in urls:
        esperar_url(u)

    if tipo == "imagem":
        c = chamar("POST", f"{ig_id}/media", image_url=urls[0], caption=legenda)["id"]
        return publicar_container(ig_id, c)

    if tipo == "story":
        c = chamar("POST", f"{ig_id}/media", image_url=urls[0], media_type="STORIES")["id"]
        return publicar_container(ig_id, c)

    if tipo == "carrossel":
        filhos = [chamar("POST", f"{ig_id}/media", image_url=u, is_carousel_item="true")["id"] for u in urls]
        c = chamar("POST", f"{ig_id}/media", media_type="CAROUSEL", children=",".join(filhos), caption=legenda)["id"]
        return publicar_container(ig_id, c)

    if tipo == "reel":
        c = chamar("POST", f"{ig_id}/media", media_type="REELS", video_url=urls[0],
                   caption=legenda, share_to_feed="true")["id"]
        esperar_processamento(c)
        return publicar_container(ig_id, c)

    raise ErroInstagram(f"Tipo desconhecido: {tipo}")


def main():
    if not FILA.exists():
        print("Fila vazia.")
        return 0
    if not DRY and not (os.environ.get("IG_ACCESS_TOKEN") and os.environ.get("IG_USER_ID")):
        print("ℹ️  Chaves do Instagram (IG_USER_ID / IG_ACCESS_TOKEN) ainda não configuradas. Nada foi publicado.")
        return 0
    agora = datetime.now(timezone.utc)
    falhas = 0
    # Só publica o que o dono APROVOU no painel (status "agendado").
    # Posts "aguardando_aprovacao", "refazer" ou "recusado" nunca vão ao ar.
    for pasta in sorted(FILA.glob("20*")):
        arq = pasta / "post.json"
        if not arq.exists():
            continue
        post = json.loads(arq.read_text(encoding="utf-8"))
        if post["status"] not in ("agendado", "erro"):
            continue
        quando = datetime.fromisoformat(post["publicar_em"])
        if quando > agora:
            continue
        if agora - quando > TOLERANCIA:
            post["status"] = "expirado"
            arq.write_text(json.dumps(post, ensure_ascii=False, indent=2), encoding="utf-8")
            print(f"⏭️  {pasta.name}: passou do prazo, marcado como expirado.")
            continue
        if post.get("tentativas", 0) >= MAX_TENTATIVAS:
            continue

        # trava final: confere a legenda (o dono pode tê-la editada no painel)
        problemas = verificar(post.get("legenda", "").replace(AVISO_PADRAO, ""))
        if problemas:
            post.update(status="erro", erro=f"Legenda com termos proibidos: {', '.join(problemas)}. No painel, cancele o agendamento e corrija a legenda.",
                        tentativas=MAX_TENTATIVAS)
            arq.write_text(json.dumps(post, ensure_ascii=False, indent=2), encoding="utf-8")
            print(f"⛔ {pasta.name}: bloqueado pelo validador ({problemas})")
            falhas += 1
            continue

        print(f"📤 Publicando {pasta.name} ...")
        if DRY:
            print("   (simulação: nada foi enviado)")
            continue
        try:
            media_id = publicar_post(pasta, post)
            post.update(status="publicado", instagram_id=media_id,
                        publicado_em=datetime.now(timezone.utc).isoformat())
            print(f"   ✅ publicado! id={media_id}")
        except Exception as e:  # noqa: BLE001
            post.update(status="erro", erro=str(e), tentativas=post.get("tentativas", 0) + 1)
            print(f"   ❌ erro: {e}")
            falhas += 1
        arq.write_text(json.dumps(post, ensure_ascii=False, indent=2), encoding="utf-8")
    return 1 if falhas else 0


if __name__ == "__main__":
    sys.exit(main())
