# Automação do Instagram — Loja de produtos naturais e suplementos

> Este arquivo é o contexto do projeto para o Claude Code. Responda sempre em português (Brasil).
> O dono é **leigo em partes técnicas**: ao pedir que ele instale, configure ou clique em algo, dê passo a passo claro (clique a clique).

## Objetivo
Loja **Estilo Saudável** (@lojaestilosaudavel). Central de conteúdo do Instagram: **pesquisa de temas → aprovação do dono → geração → aprovação do post final → agendamento → publicação automática**. ~4 posts/semana: carrossel (seg), story (ter), reel (qua), imagem (sex). Nada é publicado sem o OK do dono no painel.

## Arquitetura
```
config.yaml              loja, cores (do logo), agenda semanal, hashtags, seção pesquisa:
conteudos_prontos.json   banco com 16 conteúdos (fallback quando não há ANTHROPIC_API_KEY)
central/temas.json       temas: status sugerido|aprovado|recusado|arquivado; origem ia|banco|manual
src/comum.py             config, leitura/gravação de JSON, listar_posts, proximo_horario (slots da agenda)
src/ia.py                Claude (claude-opus-5-5, beta messages + fallbacks, web_search_20260318, pause_turn)
src/pesquisar.py         sugere temas (IA com busca na web; sem chave usa o banco alternando formatos e repete após 60 dias)
src/gerar.py             tema aprovado -> fila/<AAAA-MM-DD_HHMM_tipo_temaid>/ (status aguardando_aprovacao);
                         posts em "refazer" ganham nova versão (arquivos com sufixo _vN p/ furar cache)
                         --verificar escreve trabalho=sim|nao no GITHUB_OUTPUT. Nunca edita temas.json.
src/arte.py              Pillow (feed 1080x1350, vertical 1080x1920) e ffmpeg (reel 12 s, sem áudio)
src/validador.py         termos proibidos (ANVISA) + AVISO_PADRAO
src/publicar.py          publica só status agendado/erro na hora; revalida a legenda antes (bloqueia -> erro)
docs/index.html, app.js  PAINEL (GitHub Pages, pasta /docs). API REST do GitHub com token fine-grained
                         (Contents RW + Actions RW) guardado no localStorage. Grava com sha e re-tenta em 409.
                         window.BACKEND_TESTE substitui o GitHub para testes locais.
.github/workflows/       pesquisar.yml (dom 12:00 UTC + botão do painel), gerar.yml (push em
                         central/temas.json ou fila/**/post.json), publicar.yml (a cada 30 min)
COPIAR_PARA_GITHUB/      cópia dos 3 workflows (a pasta .github some ao arrastar arquivos no navegador)
midia/loja/logo.jpg      logo da loja (150x150, baixa resolução)
```
Status do post: aguardando_aprovacao -> agendado -> publicado|erro|expirado; aguardando_aprovacao -> refazer (campo observacao) -> aguardando_aprovacao (versao+1); -> recusado.
Commits feitos pelo painel (token pessoal) disparam o gerar.yml; commits dos robôs (GITHUB_TOKEN) não disparam nada (sem loops).

## Decisões e restrições importantes
- **API:** Instagram Graph API com Facebook Login (host `graph.facebook.com`, v21.0). Permissões: `instagram_basic`, `instagram_content_publish`, `pages_read_engagement`. Usa o **token de Página** (derivado de token longo; não expira) e o **ID do Instagram**.
- **Secrets no GitHub:** `IG_USER_ID`, `IG_ACCESS_TOKEN`; `ANTHROPIC_API_KEY` (recomendado: pesquisa temas e escreve posts; modelo `claude-opus-5-5`). O painel usa um token fine-grained do GitHub que o dono cola no próprio painel (fica só no navegador).
- **Mídia precisa estar em URL pública** no momento da publicação (Meta baixa o arquivo) → repositório **público**. Imagens devem ser **JPEG**.
- Reel: `media_type=REELS` + `video_url`, aguardar `status_code=FINISHED` (polling), depois `media_publish`. Story: `media_type=STORIES`. Carrossel: filhos com `is_carousel_item=true` e depois container `CAROUSEL`. Limite ~100 publicações/24h.
- **Conformidade (ANVISA):** suplemento não pode prometer cura, tratamento, prevenção, emagrecimento nem citar doenças. `validador.py` barra termos comuns e todo post (exceto story) leva aviso padrão no fim da legenda. Manter esse comportamento em qualquer conteúdo novo. Não substitui revisão regulatória.
- Fuso: America/Sao_Paulo. O cron do GitHub pode atrasar até ~30 min.
- Dev: `python src/pesquisar.py`, `python src/gerar.py`, `DRY_RUN=1 python src/publicar.py` (simula). Dependências: Pillow, PyYAML, requests, anthropic, tzdata, ffmpeg. No Windows use `PYTHONUTF8=1` (emojis nos prints).
- Fontes em `fonts/` (DejaVu Sans). Emojis são removidos do texto das artes (a fonte não os renderiza), mas ficam nas legendas.

## Situação atual
- Central completa e testada localmente (dez/2026): pesquisa (modo banco), geração das 4 mídias, refazer sem IA (gera aviso), trava do validador no publicar, DRY_RUN, painel testado com backend falso (aprovar/recusar/editar tema, tema manual, aprovar post com edição de legenda/horário, pedir ajuste, agenda, celular).
- **Não testado de verdade:** chamadas reais ao Claude, à API do GitHub e à Graph API (sem chaves no ambiente de desenvolvimento).
- **Modo grátis (dono escolheu, dez/2026): sem ANTHROPIC_API_KEY.** Tema manual sem IA usa `conteudo_manual` (texto do dono: cada linha = slide; texto = legenda). Não gastar tokens gerando conteúdo sem o dono pedir.
- Publicado em github.com/lojaestilosaudavel-stack/instagram-automacao; painel em https://lojaestilosaudavel-stack.github.io/instagram-automacao/. Faltam Secrets IG_USER_ID/IG_ACCESS_TOKEN (Parte 4).
- `config.yaml`: preenchido (Estilo Saudável, Belford Roxo - RJ, WhatsApp, cores do logo).

## Próximas melhorias pedidas pelo dono
1. **Fotos reais dos produtos e da loja** nas artes.
   - Sugestão: pasta `midia/produtos/` e `midia/loja/` (JPG/PNG) + catálogo `produtos.json` (nome, arquivo, descrição curta, categoria). Ao criar slide, permitir layouts com foto de fundo (com sobreposição escura para legibilidade), foto + card de texto, e produto em destaque (recorte/fundo da cor da marca).
   - Cada item de `conteudos_prontos.json` pode ganhar o campo opcional `"foto": "produtos/arquivo.jpg"` (e `"layout"`); sem foto, usa o visual tipográfico atual.
   - Redimensionar/recortar para 1080x1350 (feed) e 1080x1920 (vertical) com crop centralizado; salvar em JPEG.
   - Cuidado com legendas: não associar produto a benefício de saúde (ver ANVISA acima).
2. **Áudio nos Reels.**
   - Pasta `midia/audio/` com músicas **livres de direitos / com licença para uso comercial** (o dono deve fornecer ou escolher; não baixar música protegida). Opcional: narração por TTS.
   - Em `criar_reel()`: adicionar `-i audio`, `-shortest`/corte e fade-out, codec AAC, mixar volume; escolher a faixa em rodízio ou por campo `"audio"` no post.
   - Considerar também vídeos curtos reais da loja como cenas do Reel (ffmpeg: scale+crop 9:16, concat).
3. Manter tudo configurável por `config.yaml` e por pastas, para o dono personalizar sem mexer em código.

## Como validar mudanças
1. `python src/pesquisar.py`, aprovar temas em `central/temas.json`, `python src/gerar.py` e abrir os `.jpg`/`.mp4` gerados em `fila/` para checar visual (texto legível, nada cortado).
2. `ffprobe` no reel: 1080x1920, H.264 + AAC, duração coerente.
3. `DRY_RUN=1 python src/publicar.py`; para testar a sequência de chamadas, mockar `publicar.chamar` e `publicar.esperar_url`.
4. Painel: servir uma cópia de `docs/` + dados de teste em 127.0.0.1 com `window.BACKEND_TESTE` (fora do projeto).
5. Limpar `fila/` (manter `.gitkeep`) e zerar `central/temas.json` (`{"temas": []}`) antes de entregar.
