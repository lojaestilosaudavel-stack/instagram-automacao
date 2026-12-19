"""
PESQUISAR: sugere temas novos para os próximos posts e grava em central/temas.json
com status "sugerido". O dono aprova ou recusa pelo painel.

Com a chave ANTHROPIC_API_KEY, o Claude pesquisa na internet (datas comemorativas,
estação do ano, tendências de produtos naturais no Brasil). Sem a chave, sugere
conteúdos do banco conteudos_prontos.json que ainda não foram usados.

Uso:  python src/pesquisar.py
"""
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import comum
import ia
from validador import verificar

TIPOS = {"carrossel", "imagem", "reel", "story"}


def _novo_id(dados, prefixo):
    hoje = date.today().strftime("%Y%m%d")
    usados = {t["id"] for t in dados["temas"]}
    n = 1
    while f"{prefixo}{hoje}-{n:02d}" in usados:
        n += 1
    return f"{prefixo}{hoje}-{n:02d}"


def arquivar_antigos(dados, cfg):
    """Sugestões não respondidas há muito tempo saem da lista (status 'arquivado')."""
    limite = (date.today() - timedelta(days=cfg.get("pesquisa", {}).get("arquivar_apos_dias", 21))).isoformat()
    for t in dados["temas"]:
        if t["status"] == "sugerido" and t.get("criado_em", "") < limite:
            t["status"] = "arquivado"


def sugerir_com_ia(cfg, dados, quantidade):
    hoje = comum.agora(cfg).date()
    fim = hoje + timedelta(days=cfg.get("dias_de_antecedencia", 14) + 7)
    tipos_agenda = [f"{s['dia']} = {s['tipo']}" for s in cfg["agenda_semanal"]]
    recentes = [t for t in dados["temas"] if t["status"] in ("aprovado", "sugerido")][-40:]
    recusados = [t for t in dados["temas"] if t["status"] == "recusado"][-20:]
    p = cfg.get("pesquisa", {})

    def lista(temas, com_motivo=False):
        if not temas:
            return "(nenhum)"
        return "\n".join(f"- {t['titulo']}" + (f" (motivo: {t['motivo_recusa']})" if com_motivo and t.get("motivo_recusa") else "")
                         for t in temas)

    prompt = f"""Você é o estrategista de conteúdo do Instagram da loja de produtos naturais e suplementos "{cfg['loja']['nome']}", em {cfg['loja'].get('cidade', 'Brasil')}.
Tom de voz: {cfg['loja']['tom_de_voz']}.
Hoje é {hoje:%d/%m/%Y}. Planeje temas para o período de {hoje:%d/%m} a {fim:%d/%m/%Y}.
Agenda de posts da loja: {"; ".join(tipos_agenda)}.
Assuntos que o dono prefere: {", ".join(p.get("assuntos_preferidos", [])) or "livre"}.
Produtos/categorias que a loja quer destacar: {", ".join(p.get("produtos_em_destaque", [])) or "não informado"}.
Evitar: {", ".join(p.get("evitar", [])) or "nada específico"}.

PESQUISE NA INTERNET antes de sugerir:
1. Datas comemorativas e eventos no Brasil nesse período que combinem com alimentação natural, bem-estar e rotina saudável.
2. Estação do ano/clima nesse período (ex.: calor, festas de fim de ano, volta às aulas) e o que as pessoas buscam.
3. Assuntos em alta sobre produtos naturais, receitas simples e hábitos no Brasil agora.

Já sugeridos ou aprovados (NÃO repetir nem fazer parecido):
{lista(recentes)}

O dono RECUSOU estes (entenda o gosto dele e evite temas parecidos):
{lista(recusados, com_motivo=True)}

Sugira {quantidade} temas, distribuindo os tipos de forma parecida com a agenda.

REGRAS OBRIGATÓRIAS (legislação de suplementos no Brasil / ANVISA):
- NUNCA prometa cura, tratamento, prevenção de doenças, emagrecimento ou resultados garantidos.
- NUNCA cite doenças nem diga que produto substitui remédio ou consulta.
- Prefira temas educativos, receitas, hábitos, curiosidades, dicas de compra/armazenamento e datas especiais.

Responda SOMENTE com JSON neste formato:
{{"temas":[{{"titulo":"título curto do post","tipo":"carrossel|imagem|reel|story","descricao":"1 a 2 frases sobre o que o post vai mostrar","motivo":"por que esse tema agora (data, estação, tendência)","data_sugerida":"AAAA-MM-DD ou vazio","fontes":["url1","url2"]}}]}}"""

    resposta = comum.extrair_json(ia.perguntar(prompt, pesquisar_na_web=True))
    novos = []
    for t in resposta.get("temas", []):
        texto = f"{t.get('titulo', '')} {t.get('descricao', '')}"
        if not t.get("titulo") or verificar(texto):
            print(f"  ⚠️  Tema descartado (termo proibido ou vazio): {t.get('titulo')}")
            continue
        tipo = t.get("tipo") if t.get("tipo") in TIPOS else "carrossel"
        novos.append({
            "titulo": t["titulo"].strip(), "tipo": tipo,
            "descricao": t.get("descricao", "").strip(), "motivo": t.get("motivo", "").strip(),
            "data_sugerida": (t.get("data_sugerida") or "")[:10],
            "fontes": [f for f in t.get("fontes", []) if isinstance(f, str)][:4],
            "origem": "ia",
        })
    return novos


def sugerir_do_banco(dados, quantidade, repetir_apos_dias=60):
    """Sem IA: sugere conteúdos prontos do banco, alternando os formatos (carrossel, story, reel...).
    Primeiro os nunca usados; quando acabam, repete os usados há mais de `repetir_apos_dias` dias."""
    ultimo_uso = {}
    for t in dados["temas"]:
        if t.get("conteudo_id"):
            ultimo_uso[t["conteudo_id"]] = max(ultimo_uso.get(t["conteudo_id"], ""), t.get("criado_em", ""))
    limite = (date.today() - timedelta(days=repetir_apos_dias)).isoformat()
    banco = comum.carregar_banco()
    nunca = [c for c in banco if c["id"] not in ultimo_uso]
    antigos = sorted((c for c in banco if c["id"] in ultimo_uso and ultimo_uso[c["id"]] < limite),
                     key=lambda c: ultimo_uso[c["id"]])
    por_tipo = {}
    for c in nunca + antigos:
        por_tipo.setdefault(c["tipo"], []).append(c)
    novos = []
    while len(novos) < quantidade and any(por_tipo.values()):
        for tipo in list(por_tipo):
            if por_tipo[tipo] and len(novos) < quantidade:
                c = por_tipo[tipo].pop(0)
                novos.append({
                    "titulo": c["titulo"], "tipo": c["tipo"],
                    "descricao": " / ".join(s["titulo"] for s in c.get("slides", [])[:4]),
                    "motivo": "Conteúdo pronto do banco da loja.", "data_sugerida": "", "fontes": [],
                    "origem": "banco", "conteudo_id": c["id"],
                })
    return novos


def main():
    cfg = comum.carregar_config()
    dados = comum.carregar_temas()
    arquivar_antigos(dados, cfg)
    quantidade = cfg.get("pesquisa", {}).get("temas_por_rodada", 8)

    novos = []
    if ia.disponivel():
        print("🔎 Pesquisando temas com o Claude (com busca na internet)...")
        try:
            novos = sugerir_com_ia(cfg, dados, quantidade)
        except Exception as e:  # noqa: BLE001
            print(f"  ⚠️  Não foi possível usar a IA agora: {e}")
    if not novos:
        print("📚 Sugerindo conteúdos do banco pronto...")
        novos = sugerir_do_banco(dados, quantidade, cfg.get("pesquisa", {}).get("repetir_banco_apos_dias", 60))
        if not novos:
            print("  ℹ️  Todos os conteúdos prontos foram usados recentemente. Crie temas seus no painel.")

    hoje = date.today().isoformat()
    for t in novos:
        t.update(id=_novo_id(dados, "t"), status="sugerido", criado_em=hoje)
        dados["temas"].append(t)
        print(f"  💡 [{t['tipo']}] {t['titulo']}")

    comum.salvar_temas(dados)
    print(f"\nPronto! {len(novos)} tema(s) novo(s) aguardando sua aprovação no painel.")


if __name__ == "__main__":
    main()
