"""Conversa com o Claude (Anthropic API). Só funciona se existir a chave ANTHROPIC_API_KEY."""
import os

MODELO = "claude-opus-5-5"


def disponivel() -> bool:
    return bool(os.environ.get("ANTHROPIC_API_KEY"))


def perguntar(prompt: str, pesquisar_na_web: bool = False, esforco: str = "medium") -> str:
    """Envia o pedido e devolve o texto da resposta.

    Com `pesquisar_na_web=True`, o Claude pode buscar na internet (datas comemorativas,
    tendências etc.). A busca roda nos servidores da Anthropic; aqui só juntamos o texto final.
    """
    import anthropic

    cliente = anthropic.Anthropic()
    mensagens = [{"role": "user", "content": prompt}]
    extras = {}
    if pesquisar_na_web:
        extras["tools"] = [{
            "type": "web_search_20260318",
            "name": "web_search",
            "max_uses": 8,
            "user_location": {"type": "approximate", "country": "BR", "timezone": "America/Sao_Paulo"},
        }]

    resp = None
    for _ in range(6):  # a busca na web pode pausar a resposta; retomamos até 5 vezes
        resp = cliente.beta.messages.create(
            model=MODELO,
            max_tokens=16000,
            output_config={"effort": esforco},
            # se o modelo recusar por engano, a API tenta de novo com um modelo alternativo
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            messages=mensagens,
            **extras,
        )
        if resp.stop_reason != "pause_turn":
            break
        mensagens.append({"role": "assistant", "content": resp.content})
        if getattr(resp, "container", None):
            extras["container"] = resp.container.id

    if resp.stop_reason == "pause_turn":
        raise RuntimeError("A IA não terminou a resposta (pausada demais).")
    if resp.stop_reason == "refusal":
        raise RuntimeError("A IA recusou o pedido.")
    return "".join(b.text for b in resp.content if b.type == "text")
