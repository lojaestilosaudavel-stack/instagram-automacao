# Automação do Instagram da sua loja — Guia passo a passo

## Como funciona

Sua **Central de Conteúdo** tem 3 robôs e um painel (uma página no celular ou computador):

1. **Pesquisa (todo domingo):** o robô pesquisa na internet datas comemorativas, tendências e assuntos do momento e sugere **8 temas** de posts. Eles aparecem no painel, na aba **1. Temas**.
2. **Você aprova os temas** que gostar (ou edita, recusa, ou cria um tema seu).
3. **Geração (sozinha, logo após sua aprovação):** o robô escreve a legenda, desenha a arte (ou monta o vídeo do Reel) e coloca na aba **2. Posts para aprovar**.
4. **Você confere o post final:** pode mudar a legenda e o horário, pedir ajuste ("deixe mais curto") ou recusar. Só depois do seu **✅ Aprovar e agendar** ele vai para a agenda.
5. **Publicação (a cada 30 min):** o robô publica no Instagram o que você aprovou, na hora marcada.

Tudo roda de graça nos servidores do **GitHub**. Seu computador pode ficar desligado. **Nada vai ao ar sem a sua aprovação.**

Agenda padrão: **segunda** carrossel · **terça** story · **quarta** reel · **sexta** imagem (dá para mudar no `config.yaml`).

> ⚠️ A Meta (dona do Instagram) muda os nomes dos menus de vez em quando. Se algum botão estiver com nome um pouco diferente, procure o parecido. Se travar, me mande um print que eu te guio.

Tempo estimado: 1 hora, uma única vez.

---

## PARTE 1 — Criar sua conta no GitHub (o "cofre" do projeto)

1. Abra **github.com** e clique em **Sign up** (canto superior direito).
2. Digite seu e-mail, crie uma senha e escolha um nome de usuário. Confirme o código que chegar no e-mail.
3. Quando perguntar sobre plano, escolha o **gratuito (Free)**.

## PARTE 2 — Criar o repositório e enviar os arquivos

1. Logado no GitHub, clique no **+** (canto superior direito) → **New repository**.
2. Em **Repository name** digite: `instagram-automacao`.
3. Marque **Public** (público). *Isso é necessário: o Instagram precisa conseguir "baixar" as imagens por um link.*
4. Clique em **Create repository** (botão verde).
5. Na página que abrir, clique em **uploading an existing file**.
6. **Descompacte o ZIP** que te enviei no seu computador. Abra a pasta e selecione **todos os arquivos e pastas de dentro** (não a pasta de fora). Arraste tudo para a página do GitHub.
7. Espere o envio terminar. Embaixo, clique em **Commit changes** (botão verde).

### 2.1 Conferir se a pasta escondida `.github` subiu

1. Na página do repositório, veja se existe uma pasta chamada **.github**.
2. **Se existir:** ótimo, pule para a Parte 3.
3. **Se NÃO existir** (é comum, porque ela é "escondida" no computador):
   1. Clique em **Add file → Create new file**.
   2. No campo do nome, digite exatamente: `.github/workflows/publicar.yml` (ao digitar a barra `/`, o GitHub cria as pastas sozinho).
   3. Agora copie o conteúdo do arquivo, que está no seu computador:
      - Abra a pasta do projeto que você descompactou e entre na pasta **COPIAR_PARA_GITHUB**.
      - Clique com o **botão direito** no arquivo **publicar.yml** → **Abrir com** → **Bloco de Notas** (se não aparecer, clique em "Escolher outro aplicativo" e procure Bloco de Notas).
      - No Bloco de Notas, aperte **Ctrl + A** (seleciona tudo) e depois **Ctrl + C** (copia).
      - Volte para a página do GitHub, clique no **campo grande em branco** abaixo do nome do arquivo e aperte **Ctrl + V** (cola). O texto todo deve aparecer ali.
   4. Clique em **Commit changes… → Commit changes**.
   5. Repita para os outros dois arquivos: `.github/workflows/pesquisar.yml` (conteúdo de `pesquisar.yml`) e `.github/workflows/gerar.yml` (conteúdo de `gerar.yml`).

## PARTE 3 — Personalizar sua loja

O nome **Estilo Saudável**, o **@lojaestilosaudavel** e as cores do seu logo já estão preenchidos. Falta só o WhatsApp e a cidade:

1. No repositório, clique no arquivo **config.yaml**.
2. Clique no ícone de **lápis** (Edit this file), no canto direito.
3. Troque o que estiver entre aspas:
   - `cidade:` a cidade da loja
   - `whatsapp:` o número da loja
   - Se quiser, mude os **dias e horários** em `agenda_semanal`.
   - Em `pesquisa:`, conte para a IA o que você quer: `assuntos_preferidos`, `produtos_em_destaque` (ex.: `["Mel orgânico", "Chá de hibisco"]`) e assuntos a `evitar`.
4. Clique em **Commit changes… → Commit changes**.

## PARTE 4 — Criar o "app" na Meta (a permissão para o robô publicar)

Você já tem Instagram **Comercial/Criador** ligado a uma **Página do Facebook**, então essa parte é só pegar as chaves.

### 4.1 Criar o app

1. Abra **developers.facebook.com** e entre com o **mesmo Facebook** que administra a Página da loja.
2. Se for a primeira vez, clique em **Começar / Get Started** e aceite os termos (pode pedir confirmação de telefone).
3. Clique em **Meus apps (My Apps) → Criar app (Create App)**.
4. Dê um nome (ex.: `Automacao Minha Loja`) e confirme seu e-mail.
5. Se perguntar o **caso de uso**, escolha o relacionado a **Outro / Other** ou a gerenciar **Instagram**, e o tipo **Empresa (Business)**.
6. Clique em **Criar app**.
7. No menu da esquerda, abra **Configurações do app → Básico (App settings → Basic)**. Anote duas coisas num bloco de notas:
   - **ID do app** (App ID)
   - **Chave secreta do app** (App Secret): clique em **Mostrar** para ver.

> 🔒 A chave secreta é como uma senha. Nunca publique nem mande para ninguém.

### 4.2 Gerar o token (a "chave de acesso")

1. Abra **developers.facebook.com/tools/explorer** (Graph API Explorer).
2. No lado direito, em **Meta App**, escolha o app que você criou.
3. Em **User or Page**, escolha **User Token** (Token de usuário).
4. Em **Permissions**, adicione estas três (digite o nome e selecione):
   - `instagram_basic`
   - `instagram_content_publish`
   - `pages_read_engagement`

   (se aparecer `pages_show_list`, adicione também)
5. Clique em **Generate Access Token**. Vai abrir uma janela do Facebook: continue, **selecione a Página e a conta do Instagram da loja** quando pedir, e aceite.
6. Copie o token que apareceu no campo **Access Token** e guarde no bloco de notas. É o **token curto** (dura cerca de 1 hora).

### 4.3 Transformar em token duradouro

1. Abra uma nova aba do navegador e cole este endereço, **trocando** as partes em MAIÚSCULAS pelos seus dados (sem espaços):

   `https://graph.facebook.com/v21.0/oauth/access_token?grant_type=fb_exchange_token&client_id=ID_DO_APP&client_secret=CHAVE_SECRETA&fb_exchange_token=TOKEN_CURTO`

2. Aperte Enter. Vai aparecer um texto assim: `{"access_token":"EAAB...","token_type":"bearer"...}`
3. Copie o valor grande de `access_token`. É o **token longo**.

### 4.4 Pegar o token da Página (esse não vence)

1. Volte ao **Graph API Explorer**. Apague o token que está no campo **Access Token** e cole o **token longo**.
2. No campo de consulta (onde está escrito `me?fields=id,name`), apague e digite: `me/accounts` → clique em **Enviar (Submit)**.
3. Vai listar suas Páginas. Na Página da loja, copie:
   - o **`id`** (número) → é o **ID da Página**
   - o **`access_token`** (texto enorme) → é o **TOKEN DA PÁGINA**, **esse é o que vamos usar** (ele não expira quando vem de um token longo).
4. Agora pegue o ID do Instagram: no campo de consulta digite `ID_DA_PAGINA?fields=instagram_business_account` (trocando pelo ID da Página) → **Enviar**.
5. Copie o número que aparece em `instagram_business_account → id`. É o **ID DO INSTAGRAM**.

### 4.5 Conferir se o token não expira (opcional, recomendado)

1. Abra **developers.facebook.com/tools/debug/accesstoken**.
2. Cole o **TOKEN DA PÁGINA** e clique em **Depurar (Debug)**.
3. Em **Expira (Expires)** deve aparecer **Nunca (Never)**.

## PARTE 5 — Guardar as chaves no GitHub (Secrets)

1. No seu repositório, clique em **Settings** (Configurações, aba no topo).
2. No menu da esquerda: **Secrets and variables → Actions**.
3. Clique em **New repository secret** e crie **dois** segredos:

| Name (nome) | Secret (valor) |
|---|---|
| `IG_USER_ID` | o **ID DO INSTAGRAM** |
| `IG_ACCESS_TOKEN` | o **TOKEN DA PÁGINA** |

4. Para cada um: digite o nome, cole o valor, clique em **Add secret**.

### 5.1 Chave da IA (recomendado — é ela que pesquisa os temas e escreve os posts)

**Pode pular por enquanto (modo grátis).** Sem esta chave o sistema funciona assim:
- os temas sugeridos vêm dos 16 conteúdos prontos do projeto (eles voltam a ser sugeridos depois de 60 dias);
- em **Criar um tema seu**, você escreve o texto: ele vira a legenda e, no carrossel e no reel, cada linha vira um slide;
- o botão **Pedir ajuste** não funciona (edite a legenda direto no post).
Quando quiser mais automação, é só criar a chave abaixo.

1. Acesse **console.anthropic.com** e crie uma conta (pode usar seu e-mail).
2. Em **Billing (Cobrança)**, adicione um crédito pequeno (ex.: US$ 5 rendem muitas semanas).
3. Clique em **API Keys → Create Key**, dê o nome `instagram-loja` e **copie** a chave (começa com `sk-ant-`). Ela só aparece uma vez.
4. No GitHub: **Settings → Secrets and variables → Actions → New repository secret**, nome `ANTHROPIC_API_KEY`, cole a chave e clique em **Add secret**.

> 🔒 Não cole essa chave em nenhum arquivo nem mande para ninguém. Ela fica só no Secret.

## PARTE 6 — Ligar o painel (sua Central de Conteúdo)

### 6.1 Publicar o painel como site

1. No repositório, clique em **Settings** → no menu da esquerda, **Pages**.
2. Em **Build and deployment → Source**, escolha **Deploy from a branch**.
3. Em **Branch**, escolha **main** e, ao lado, a pasta **/docs**. Clique em **Save**.
4. Espere 1 a 2 minutos e atualize a página. Vai aparecer: *"Your site is live at https://SEU-USUARIO.github.io/instagram-automacao/"*. **Esse é o endereço do seu painel.** Salve nos favoritos do celular (no celular, use "Adicionar à tela inicial" para ficar como um app).

### 6.2 Criar a chave do painel (para ele poder salvar suas aprovações)

1. No GitHub, clique na sua **foto** (canto superior direito) → **Settings**.
2. No menu da esquerda, lá embaixo: **Developer settings** → **Personal access tokens** → **Fine-grained tokens**.
3. Clique em **Generate new token**. Nome: `painel-instagram`. Expiration: **Custom** → daqui a 1 ano.
4. Em **Repository access**, escolha **Only select repositories** e marque **instagram-automacao**.
5. Em **Permissions → Repository permissions**, ajuste:
   - **Contents** → *Read and write*
   - **Actions** → *Read and write*
6. Clique em **Generate token** e **copie** o código (começa com `github_pat_`).
7. Abra o endereço do painel, vá em **⚙️ Configurar**, cole o código no campo **Chave de acesso** e clique em **Salvar e testar**.

> 🔒 Essa chave fica guardada só no navegador daquele aparelho. Faça o passo 7 uma vez no celular e uma vez no computador, se usar os dois. Se perder o celular, apague a chave em GitHub → Settings → Developer settings → Fine-grained tokens → Delete.

## PARTE 7 — Ligar os robôs e fazer o primeiro teste

1. Clique na aba **Actions** do repositório. Se aparecer um botão verde **"I understand my workflows, go ahead and enable them"**, clique nele.
2. Abra o painel, aba **1. Temas**, e toque em **🔎 Pesquisar novos temas agora**. Em 3 a 5 minutos, toque em **🔄 Atualizar**: as sugestões aparecem.
3. Toque em **👍 Aprovar** em um tema. Em 3 a 5 minutos, o post pronto aparece na aba **2. Posts para aprovar**.
4. Confira a arte e a legenda. Para um **teste de publicação real**, mude a data e hora para daqui a uns 20 minutos e toque em **✅ Aprovar e agendar**.
5. Quando chegar a hora, o robô **3 - Publicar no Instagram** publica (pode atrasar até ~30 min). Para forçar na hora: **Actions → 3 - Publicar no Instagram → Run workflow**.
6. Confira no seu Instagram. 🎉 A aba **3. Agenda** mostra o post como **Publicado**.

## Dia a dia (o que você precisa fazer)

Uns 10 minutos por semana, pelo celular:

1. **Domingo ou segunda:** abra o painel → **1. Temas** → aprove os temas que gostar (recuse os outros; se disser o motivo, a IA aprende o seu gosto).
2. **Alguns minutos depois:** aba **2. Posts para aprovar** → confira cada post → **✅ Aprovar e agendar** (ou **🔁 Pedir ajuste**).
3. **Quando quiser:** aba **3. Agenda** para ver o que vai sair e o que já saiu.

Outras coisas que você pode fazer:
- **Criar um tema seu** (ex.: uma promoção, um produto que chegou): aba **1. Temas → Criar um tema seu**.
- **Mudar dias/horários/frequência**: edite o `config.yaml` (Parte 3).

## Cuidados importantes

- **Regras da ANVISA:** suplemento não pode prometer cura, tratamento, emagrecimento nem prevenção de doença. O sistema bloqueia as palavras mais comuns e coloca um aviso no fim da legenda, mas **isso não substitui a revisão de um profissional de regulamentação**. Se você mesmo for escrever conteúdos novos, mantenha o mesmo cuidado.
- **Repositório público:** os posts da fila e os temas ficam visíveis publicamente antes de saírem. Não coloque nada confidencial neles.
- **Revise sempre o post final:** a IA e a trava de palavras ajudam, mas quem aprova é você. O painel não deixa aprovar legenda com palavras proibidas nem sem o aviso padrão.
- **Chaves secretas:** guarde só nos *Secrets* (e a do painel só no próprio painel). Nunca escreva token ou senha nos arquivos.
- **Pausa do GitHub:** se o repositório ficar muito tempo sem nenhuma atividade, o GitHub pode pausar os robôs agendados. Se um dia parar de publicar, abra **Actions** e clique para reativar.
- **Reels:** ficam sem trilha sonora (vídeos simples com texto animado). Você pode adicionar áudio manualmente pelo app depois, se quiser.
- **Artes:** são tipográficas (texto sobre fundo de marca). Para usar fotos reais dos seus produtos, esse é o próximo passo que posso construir com você.

## Problemas comuns

| O que apareceu | O que fazer |
|---|---|
| ❌ no robô "Publicar" com a mensagem *"o repositório precisa ser PÚBLICO"* | Repositório está privado. Em Settings → General → Danger Zone → Change visibility → Public |
| Erro dizendo que o token é inválido ou expirou | Refaça a Parte 4.2 a 4.4 e atualize o Secret `IG_ACCESS_TOKEN` |
| Erro de permissão (`instagram_content_publish`) | Na Parte 4.2, confirme que as três permissões foram marcadas e que você selecionou a conta certa |
| Nada é publicado | Confira na aba **3. Agenda** se o post está **Agendado** (só sai o que você aprovou) e se há ❌ em Actions |
| Painel diz "Chave de acesso inválida" | A chave do painel venceu ou foi digitada errada: refaça a Parte 6.2 |
| Aprovei um tema e o post não aparece | Espere 5 min e toque em **Atualizar**. Se não vier, veja em Actions o robô **2 - Gerar posts** |
| Post com aviso "Não foi possível refazer" | A chave da IA (Parte 5.1) não está configurada ou acabou o crédito |
| Post com **Erro: termos proibidos** | Na Agenda, toque em **Cancelar agendamento**, corrija a legenda na aba 2 e aprove de novo |
| Post marcado **Passou do horário** | O robô ficou parado por mais de 36 h; aprove o tema de novo ou crie um tema manual |
