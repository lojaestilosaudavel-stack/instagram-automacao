"""Gera as imagens (feed, carrossel, story) e o vídeo do Reels."""
import re
import subprocess
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

RAIZ = Path(__file__).resolve().parent.parent
FONTE_NEGRITO = str(RAIZ / "fonts" / "Negrito.ttf")
FONTE_NORMAL = str(RAIZ / "fonts" / "Normal.ttf")

TAMANHOS = {
    "feed": (1080, 1350),     # 4:5
    "vertical": (1080, 1920),  # 9:16 (story e reel)
}


def _sem_emoji(txt: str) -> str:
    return re.sub(r"[\U0001F000-\U0001FFFF\u2600-\u27BF\uFE0F]", "", txt).strip()


def _fonte(caminho, tamanho):
    return ImageFont.truetype(caminho, tamanho)


def _quebrar(draw, texto, fonte, largura_max):
    palavras, linhas, atual = texto.split(), [], ""
    for p in palavras:
        teste = (atual + " " + p).strip()
        if draw.textlength(teste, font=fonte) <= largura_max:
            atual = teste
        else:
            linhas.append(atual)
            atual = p
    if atual:
        linhas.append(atual)
    return linhas


def _bloco(draw, texto, caminho_fonte, tamanho, cor, y, largura_max, largura_img, espaco=1.25):
    """Desenha texto centralizado, reduzindo a fonte se precisar. Devolve o novo y."""
    fonte = _fonte(caminho_fonte, tamanho)
    linhas = _quebrar(draw, texto, fonte, largura_max)
    while len(linhas) > 6 and tamanho > 36:
        tamanho -= 4
        fonte = _fonte(caminho_fonte, tamanho)
        linhas = _quebrar(draw, texto, fonte, largura_max)
    for linha in linhas:
        w = draw.textlength(linha, font=fonte)
        draw.text(((largura_img - w) / 2, y), linha, font=fonte, fill=cor)
        y += int(tamanho * espaco)
    return y


def criar_slide(cfg, titulo, texto, formato="feed", destaque=False, numero=None, total=None, saida="slide.jpg"):
    c = cfg["cores"]
    largura, altura = TAMANHOS[formato]
    escuro = destaque
    fundo = c["fundo_escuro"] if escuro else c["fundo"]
    cor_titulo = c["texto_claro"] if escuro else c["fundo_escuro"]
    cor_texto = c["texto_claro"] if escuro else c["texto"]

    img = Image.new("RGB", (largura, altura), fundo)
    d = ImageDraw.Draw(img, "RGBA")

    # formas decorativas suaves
    d.ellipse((-220, -220, 380, 380), fill=_rgba(c["destaque"], 70))
    d.ellipse((largura - 360, altura - 360, largura + 260, altura + 260), fill=_rgba(c["destaque"], 60))
    d.ellipse((largura - 200, 120, largura + 100, 420), fill=_rgba(c["destaque"], 35))

    # card central
    margem = 90
    topo = 330 if formato == "vertical" else 260
    base = altura - (420 if formato == "vertical" else 300)
    if not escuro:
        d.rounded_rectangle((margem, topo, largura - margem, base), radius=48, fill=(255, 255, 255, 190))

    largura_texto = largura - 2 * margem - 100
    y = topo + 120
    y = _bloco(d, _sem_emoji(titulo), FONTE_NEGRITO, 84, cor_titulo, y, largura_texto, largura)
    y += 40
    d.rounded_rectangle(((largura - 140) / 2, y, (largura + 140) / 2, y + 10), radius=5, fill=c["destaque"])
    y += 70
    _bloco(d, _sem_emoji(texto), FONTE_NORMAL, 46, cor_texto, y, largura_texto, largura, espaco=1.4)

    # rodapé
    nome = cfg["loja"]["nome"]
    arroba = cfg["loja"]["arroba"]
    f_rod = _fonte(FONTE_NEGRITO, 38)
    cor_rod = c["texto_claro"] if escuro else c["fundo_escuro"]
    w = d.textlength(arroba, font=f_rod)
    yrod = altura - (330 if formato == "vertical" else 180)
    d.text(((largura - w) / 2, yrod), arroba, font=f_rod, fill=cor_rod)
    f_peq = _fonte(FONTE_NORMAL, 30)
    w2 = d.textlength(nome, font=f_peq)
    d.text(((largura - w2) / 2, yrod + 52), nome, font=f_peq, fill=cor_rod)

    # bolinhas de progresso (carrossel)
    if numero and total and total > 1:
        r, gap = 11, 34
        x0 = (largura - (total - 1) * gap) / 2
        for i in range(total):
            cor = c["destaque"] if i + 1 == numero else _rgba(c["destaque"], 90)
            cx = x0 + i * gap
            d.ellipse((cx - r, yrod - 70 - r, cx + r, yrod - 70 + r), fill=cor)

    Path(saida).parent.mkdir(parents=True, exist_ok=True)
    img.save(saida, "JPEG", quality=92)
    return saida


def _rgba(hex_cor, alfa):
    h = hex_cor.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), alfa)


def criar_reel(cfg, slides, pasta, segundos_por_cena=3):
    """Monta um vídeo vertical 9:16 a partir das cenas (com transição suave) usando ffmpeg."""
    pasta = Path(pasta)
    imagens = []
    for i, s in enumerate(slides, 1):
        caminho = pasta / f"cena_{i}.jpg"
        criar_slide(cfg, s["titulo"], s["texto"], "vertical", destaque=(i == 1), saida=str(caminho))
        imagens.append(caminho)

    saida = pasta / "reel.mp4"
    cmd = ["ffmpeg", "-y", "-loglevel", "error"]
    for img in imagens:
        cmd += ["-loop", "1", "-t", str(segundos_por_cena), "-i", str(img)]
    n = len(imagens)
    filtros = []
    for i in range(n):
        filtros.append(
            f"[{i}:v]fps=24,fade=t=in:st=0:d=0.4,fade=t=out:st={segundos_por_cena - 0.4}:d=0.4,setsar=1[v{i}]"
        )
    cadeia = "".join(f"[v{i}]" for i in range(n))
    filtros.append(f"{cadeia}concat=n={n}:v=1:a=0,format=yuv420p[v]")
    cmd += ["-filter_complex", ";".join(filtros), "-map", "[v]", "-c:v", "libx264",
            "-preset", "veryfast", "-crf", "24", "-movflags", "+faststart", str(saida)]
    subprocess.run(cmd, check=True)
    return str(saida)
