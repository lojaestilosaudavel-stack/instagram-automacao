"""
GERAR: transforma os temas APROVADOS em posts prontos (texto + arte/vídeo) e
refaz os posts em que o dono pediu ajuste. Tudo vai para a pasta fila/ com
status "aguardando_aprovacao": nada é publicado sem o OK do dono no painel.

Uso:  python src/gerar.py              (gera o que estiver pendente)
      python src/gerar.py --verificar  (só diz se há trabalho; usado pelo robô do GitHub)
"""
import os
import shutil
import sys
from datetime import date, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import comum
import ia
from validador import validar_post, AVISO_PADRAO

QTD_SLIDES = {"carrossel": "5 a 7 slides", "imagem": "1 slide", "reel": "3 a 4 cenas curtas", "story": "1 slide"}


# ---------------------------------------------------------------- o que fazer
def pendencias():
    posts = comum.listar_posts()
    temas_com_post = {p.get("tema_id") for _, p in posts}
    temas = [t for t in comum.carregar_temas()["temas"]
             if t["status"] == "aprovado" and t["id"] not in temas_com_post]
    refazer = [(pasta, p) for pasta, p in posts if p.get("status") == "refazer"]
    return temas, refazer


# ---------------------------------------------------------------- conteúdo
def conteudo_com_ia(cfg, tema, anterior=None, observacao=None):
    tipo = tema["tipo"]
    ajuste = ""
    if anterior:
        ajuste = f"""
Esta é uma NOVA VERSÃO. Versão anterior (JSON): {anterior}
Pedido de ajuste do dono: "{observacao or 'melhorar'}". Siga o pedido do dono."""
    prompt = f"""Você cria conteúdo de Instagram para a loja de produtos naturais e suplementos "{cfg['loja']['nome']}".
Tom de voz: {cfg['loja']['tom_de_voz']}.
Crie 1 post do tipo "{tipo}" com {QTD_SLIDES[tipo]} sobre o tema aprovado pelo dono:
Título: {tema['titulo']}
Abordagem: {tema.get('descricao', '')}
Contexto: {tema.get('motivo', '')}
{ajuste}
REGRAS OBRIGATÓRIAS (legislação de suplementos no Brasil):
- NUNCA prometa cura, tratamento, prevenção de doenças, emagrecimento ou resultados garantidos.
- NUNCA cite doenças, nem diga que o produto substitui remédio ou consulta médica.
- Não invente estudos, números ou percentuais.
- Títulos de slide com no máximo 6 palavras; textos de slide com no máximo 15 palavras.
- No carrossel, o 1º slide é a capa (chamada forte) e o último convida a salvar/comentar.

Responda SOMENTE com JSON neste formato:
{{"titulo":"...","slides":[{{"titulo":"...","texto":"..."}}],"legenda":"legenda com 2 a 4 linhas, emojis e uma pergunta no final","hashtags":["#...","#..."]}}"""
    for _ in range(3):
        try:
            post = comum.extrair_json(ia.perguntar(prompt))
        except ValueError:
            continue
        post["tipo"] = tipo
        if post.get("slides") and not validar_post(post):
            return post
    return None


def conteudo_do_banco(tema):
    for c in comum.carregar_banco():
        if c["id"] == tema.get("conteudo_id"):
            return dict(c)
    return None


def _cortar(texto, limite):
    texto = " ".join(texto.split())
    return texto if len(texto) <= limite else texto[:limite].rsplit(" ", 1)[0] + "…"


def conteudo_manual(tema):
    """Sem IA: monta o post com o título e o texto que o dono escreveu no painel.
    Cada linha do texto vira um slide (carrossel/reel); o texto inteiro vira a legenda."""
    titulo = (tema.get("titulo") or "").strip()
    texto = (tema.get("descricao") or "").strip()
    if not titulo:
        return None
    linhas = [l.strip(" -•\t") for l in texto.splitlines() if l.strip(" -•\t")]
    tipo = tema.get("tipo", "imagem")
    if tipo in ("carrossel", "reel"):
        slides = [{"titulo": _cortar(titulo, 60), "texto": "Arraste para o lado 👉" if tipo == "carrossel" else ""}]
        for linha in linhas[:9]:
            if ":" in linha[:50]:
                t, x = linha.split(":", 1)
                slides.append({"titulo": _cortar(t, 60), "texto": _cortar(x, 160)})
            else:
                slides.append({"titulo": _cortar(linha, 60) if len(linha) <= 60 else "", "texto": "" if len(linha) <= 60 else _cortar(linha, 160)})
        if len(slides) == 1:
            slides.append({"titulo": "Fale com a gente", "texto": "Chame no WhatsApp da loja"})
    else:
        slides = [{"titulo": _cortar(titulo, 60), "texto": _cortar(linhas[0], 160) if linhas else ""}]
    return {"tipo": tipo, "titulo": titulo, "slides": slides,
            "legenda": texto or titulo, "hashtags": []}


def obter_conteudo(cfg, tema, anterior=None, observacao=None):
    if ia.disponivel():
        try:
            c = conteudo_com_ia(cfg, tema, anterior, observacao)
            if c:
                return c
        except Exception as e:  # noqa: BLE001
            print(f"  ⚠️  IA indisponível agora: {e}")
    if not anterior:
        return conteudo_do_banco(tema) or conteudo_manual(tema)
    return None


# ---------------------------------------------------------------- mídia e legenda
def montar_legenda(cfg, post):
    partes = [post["legenda"].strip()] if post.get("legenda") else []
    if post["tipo"] != "story":
        partes.append(f"📲 Dúvidas? Chame no WhatsApp: {cfg['loja']['whatsapp']}")
        partes.append(f"ℹ️ {AVISO_PADRAO}")
        tags = list(dict.fromkeys(cfg["hashtags_fixas"] + post.get("hashtags", [])))[:15]
        partes.append(" ".join(tags))
    return "\n\n".join(partes)


def criar_midias(cfg, conteudo, pasta: Path):
    import arte  # importa aqui: precisa de Pillow/ffmpeg só quando realmente gera mídia

    for f in pasta.glob("*.jpg"):
        f.unlink()
    for f in pasta.glob("*.mp4"):
        f.unlink()
    slides, tipo, midias = conteudo["slides"], conteudo["tipo"], []
    if tipo == "carrossel":
        for i, s in enumerate(slides, 1):
            arq = pasta / f"slide_{i}.jpg"
            arte.criar_slide(cfg, s["titulo"], s["texto"], "feed", destaque=(i == 1), numero=i,
                             total=len(slides), saida=str(arq))
            midias.append(arq.name)
    elif tipo in ("imagem", "story"):
        arq = pasta / f"{tipo}.jpg"
        arte.criar_slide(cfg, slides[0]["titulo"], slides[0]["texto"],
                         "feed" if tipo == "imagem" else "vertical", destaque=True, saida=str(arq))
        midias.append(arq.name)
    elif tipo == "reel":
        arq = arte.criar_reel(cfg, slides, pasta)
        midias.append(Path(arq).name)
        for f in pasta.glob("cena_*.jpg"):
            f.unlink()
    # versão no nome do arquivo: evita que o navegador mostre a arte antiga em cache
    versao = conteudo.get("_versao", 1)
    if versao > 1:
        novas = []
        for m in midias:
            novo = f"{Path(m).stem}_v{versao}{Path(m).suffix}"
            (pasta / m).rename(pasta / novo)
            novas.append(novo)
        midias = novas
    return midias


# ---------------------------------------------------------------- ações
def gerar_tema(cfg, tema, ocupados):
    base = None
    if tema.get("data_sugerida"):
        try:
            base = date.fromisoformat(tema["data_sugerida"])
        except ValueError:
            pass
    quando = comum.proximo_horario(cfg, tema["tipo"], ocupados, a_partir_de=base)
    if not quando:
        print(f"  ⚠️  Sem horário livre na agenda para: {tema['titulo']}")
        return False
    conteudo = obter_conteudo(cfg, tema)
    if not conteudo:
        print(f"  ⚠️  Não consegui criar o conteúdo de: {tema['titulo']} (o tema precisa de um título)")
        return False
    conteudo["tipo"] = tema["tipo"] if not tema.get("conteudo_id") else conteudo["tipo"]
    pasta = comum.FILA / f"{quando:%Y-%m-%d_%H%M}_{conteudo['tipo']}_{tema['id']}"
    pasta.mkdir(parents=True, exist_ok=True)
    midias = criar_midias(cfg, conteudo, pasta)
    comum.salvar_post(pasta, {
        "id": tema["id"],
        "tema_id": tema["id"],
        "tipo": conteudo["tipo"],
        "titulo": conteudo.get("titulo") or tema["titulo"],
        "legenda": montar_legenda(cfg, conteudo),
        "midias": midias,
        "conteudo": {k: conteudo[k] for k in ("titulo", "slides", "legenda", "hashtags") if k in conteudo},
        "publicar_em": quando.isoformat(),
        "status": "aguardando_aprovacao",
        "versao": 1,
        "gerado_em": datetime.now().astimezone().isoformat(timespec="seconds"),
    })
    ocupados.add(quando)
    print(f"  ✅ {pasta.name}")
    return True


def refazer_post(cfg, pasta, post):
    tema = next((t for t in comum.carregar_temas()["temas"] if t["id"] == post.get("tema_id")),
                {"titulo": post.get("titulo", ""), "tipo": post["tipo"]})
    tema = dict(tema, tipo=post["tipo"])
    obs = post.get("observacao", "")
    conteudo = obter_conteudo(cfg, tema, anterior=post.get("conteudo"), observacao=obs)
    if not conteudo:
        post["status"] = "aguardando_aprovacao"
        post["aviso"] = "Não foi possível refazer automaticamente (a IA não está configurada ou falhou)."
        comum.salvar_post(pasta, post)
        print(f"  ⚠️  {pasta.name}: não consegui refazer")
        return False
    versao = post.get("versao", 1) + 1
    conteudo["_versao"] = versao
    midias = criar_midias(cfg, conteudo, pasta)
    post.update(
        titulo=conteudo.get("titulo") or post.get("titulo", ""),
        legenda=montar_legenda(cfg, conteudo), midias=midias,
        conteudo={k: conteudo[k] for k in ("titulo", "slides", "legenda", "hashtags") if k in conteudo},
        status="aguardando_aprovacao", versao=versao,
        gerado_em=datetime.now().astimezone().isoformat(timespec="seconds"),
    )
    post.pop("aviso", None)
    post.setdefault("historico_ajustes", []).append(obs)
    post.pop("observacao", None)
    comum.salvar_post(pasta, post)
    print(f"  🔁 {pasta.name} (versão {versao})")
    return True


def main():
    temas, refazer = pendencias()
    if "--verificar" in sys.argv:
        tem = bool(temas or refazer)
        print(f"Trabalho pendente: {len(temas)} tema(s) aprovado(s), {len(refazer)} ajuste(s).")
        saida = os.environ.get("GITHUB_OUTPUT")
        if saida:
            with open(saida, "a", encoding="utf-8") as f:
                f.write(f"trabalho={'sim' if tem else 'nao'}\n")
        return

    cfg = comum.carregar_config()
    ocupados = comum.horarios_ocupados()
    feitos = 0
    for tema in temas:
        print(f"Gerando: {tema['titulo']} ({tema['tipo']})")
        feitos += gerar_tema(cfg, tema, ocupados)
    for pasta, post in refazer:
        print(f"Refazendo: {post.get('titulo')}")
        feitos += refazer_post(cfg, pasta, post)
    print(f"\nPronto! {feitos} post(s) aguardando sua aprovação no painel.")


if __name__ == "__main__":
    main()
