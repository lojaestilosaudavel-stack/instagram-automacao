/* Central de Conteúdo do Instagram — painel de aprovação.
 * Lê e grava os arquivos do repositório pela API do GitHub:
 *   central/temas.json      -> temas sugeridos/aprovados
 *   fila/<pasta>/post.json  -> posts gerados (aguardando aprovação, agendados, publicados)
 * Cada clique vira um "commit" no repositório; os robôs do GitHub fazem o resto.
 */
"use strict";

// ------------------------------------------------------------------ utilidades
const $ = (sel) => document.querySelector(sel);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const TIPOS = { carrossel: "Carrossel", imagem: "Imagem", reel: "Reel", story: "Story" };
const STATUS = {
  aguardando_aprovacao: "Aguardando sua aprovação", refazer: "Sendo refeito pelo robô", agendado: "Agendado",
  publicado: "Publicado", erro: "Erro", expirado: "Passou do horário", recusado: "Recusado",
};
const AVISO_PADRAO = "Suplementos alimentares não são medicamentos e não substituem uma alimentação equilibrada. Consulte um profissional de saúde.";
// Mesma lista do src/validador.py (o robô confere de novo antes de publicar).
const TERMOS_PROIBIDOS = [
  /\bcura\b/i, /\bcurar\b/i, /\bcura[mn]\b/i, /\btrata(r|mento)?\b/i, /\bprev[eê]n[a-z]*/i, /\bprevenir\b/i,
  /\bremédio/i, /\bremedio\b/i, /\bmedicamento\b/i, /\bmilagr[a-z]*/i, /\bemagrec[a-z]*/i, /\bqueimar? gordura\b/i,
  /\bdiabetes\b/i, /\bcâncer\b/i, /\bcancer\b/i, /\bhipertens[aã]o/i, /\bdepress[aã]o/i, /\bansiedade\b/i,
  /\bcolesterol\b/i, /\bgarantid[oa]\b/i, /\b100% eficaz/i, /\bsubstitui\b/i, /\bantes e depois\b/i,
  /\bdispensa (o )?m[eé]dico/i, /\bcovid\b/i,
];
function termosProibidos(texto) {
  const t = String(texto || "").replace(AVISO_PADRAO, "");
  return TERMOS_PROIBIDOS.map((r) => (t.match(r) || [])[0]).filter(Boolean);
}
function toast(msg, ms = 3500) {
  const el = $("#toast"); el.textContent = msg; el.style.display = "block";
  clearTimeout(toast.t); toast.t = setTimeout(() => (el.style.display = "none"), ms);
}
const hojeISO = () => new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 10);
function dataBonita(iso, comHora = true) {
  if (!iso) return "";
  const d = new Date(iso.length === 10 ? iso + "T12:00:00" : iso);
  const o = { weekday: "short", day: "2-digit", month: "2-digit" };
  if (comHora && iso.length > 10) Object.assign(o, { hour: "2-digit", minute: "2-digit" });
  return d.toLocaleString("pt-BR", { ...o, timeZone: "America/Sao_Paulo" });
}
// "2026-12-21T11:30:00-03:00" <-> valor do campo datetime-local "2026-12-21T11:30"
const paraCampo = (iso) => (iso || "").slice(0, 16);
function deCampo(valor, original) {
  const m = /([+-]\d\d:\d\d)$/.exec(original || "");
  return `${valor}:00${m ? m[1] : "-03:00"}`;
}

// ------------------------------------------------------------------ configuração
const CFG = {
  get token() { return localStorage.getItem("gh_token") || ""; },
  get repo() {
    const salvo = localStorage.getItem("gh_repo");
    if (salvo) return salvo;
    const h = location.hostname, p = location.pathname.split("/").filter(Boolean);
    return h.endsWith(".github.io") && p[0] ? `${h.split(".")[0]}/${p[0]}` : "";
  },
  get ramo() { return localStorage.getItem("gh_ramo") || "main"; },
};

// ------------------------------------------------------------------ acesso ao GitHub
function b64ParaTexto(b64) {
  const bin = atob(b64.replace(/\s/g, ""));
  return new TextDecoder().decode(Uint8Array.from(bin, (c) => c.charCodeAt(0)));
}
function textoParaB64(texto) {
  const bytes = new TextEncoder().encode(texto);
  let bin = "";
  for (let i = 0; i < bytes.length; i += 0x8000) bin += String.fromCharCode.apply(null, bytes.subarray(i, i + 0x8000));
  return btoa(bin);
}
class ErroAPI extends Error { constructor(msg, status) { super(msg); this.status = status; } }

const GitHub = {
  async req(caminho, opcoes = {}) {
    const r = await fetch(`https://api.github.com/repos/${CFG.repo}${caminho}`, {
      cache: "no-store", ...opcoes,
      headers: { Accept: "application/vnd.github+json", Authorization: `Bearer ${CFG.token}`,
                 "X-GitHub-Api-Version": "2022-11-28", ...(opcoes.headers || {}) },
    });
    if (r.status === 204) return null;
    const dados = await r.json().catch(() => ({}));
    if (!r.ok) {
      const dicas = { 401: "Chave de acesso inválida ou vencida.", 403: "A chave não tem permissão para isso.",
                      404: "Não encontrado (confira o nome do repositório e as permissões da chave)." };
      throw new ErroAPI(dicas[r.status] || dados.message || `Erro ${r.status}`, r.status);
    }
    return dados;
  },
  async ler(caminho) {
    const d = await this.req(`/contents/${caminho}?ref=${encodeURIComponent(CFG.ramo)}`);
    return { texto: b64ParaTexto(d.content), sha: d.sha };
  },
  async salvar(caminho, texto, sha, mensagem) {
    return this.req(`/contents/${caminho}`, { method: "PUT",
      body: JSON.stringify({ message: mensagem, content: textoParaB64(texto), sha, branch: CFG.ramo }) });
  },
  async listar(caminho) {
    try { return await this.req(`/contents/${caminho}?ref=${encodeURIComponent(CFG.ramo)}`); }
    catch (e) { if (e.status === 404) return []; throw e; }
  },
  async disparar(workflow) {
    return this.req(`/actions/workflows/${workflow}/dispatches`, { method: "POST", body: JSON.stringify({ ref: CFG.ramo }) });
  },
  async execucoes() {
    const d = await this.req(`/actions/runs?per_page=10`);
    return d.workflow_runs || [];
  },
  urlMidia: (pasta, arq) => `https://raw.githubusercontent.com/${CFG.repo}/${CFG.ramo}/fila/${pasta}/${arq}`,
};
// Na página de teste local usamos um "GitHub de mentira".
const API = window.BACKEND_TESTE || GitHub;

// Lê o JSON, aplica a mudança e grava. Se outra pessoa/robô mexeu ao mesmo tempo, tenta de novo.
async function atualizar(caminho, mudar, mensagem) {
  for (let tentativa = 0; tentativa < 4; tentativa++) {
    const { texto, sha } = await API.ler(caminho);
    const obj = JSON.parse(texto);
    if (mudar(obj) === false) return obj;
    try {
      await API.salvar(caminho, JSON.stringify(obj, null, 2) + "\n", sha, mensagem);
      return obj;
    } catch (e) {
      if (e.status !== 409 && e.status !== 422) throw e;
      await new Promise((r) => setTimeout(r, 800));
    }
  }
  throw new Error("Não consegui salvar (o arquivo mudou várias vezes). Tente de novo.");
}

// ------------------------------------------------------------------ dados
const estado = { temas: [], posts: [], aba: "temas", carregado: false, erro: "" };

async function carregar() {
  estado.erro = "";
  try {
    let temas = { temas: [] };
    try { temas = JSON.parse((await API.ler("central/temas.json")).texto); }
    catch (e) { if (e.status !== 404) throw e; }
    estado.temas = temas.temas || [];

    const limite = new Date(Date.now() - 21 * 86400000).toISOString().slice(0, 10);
    const pastas = (await API.listar("fila"))
      .filter((i) => i.type === "dir" && /^\d{4}-\d\d-\d\d/.test(i.name) && i.name.slice(0, 10) >= limite);
    const posts = await Promise.all(pastas.map(async (p) => {
      try { return { pasta: p.name, post: JSON.parse((await API.ler(`fila/${p.name}/post.json`)).texto) }; }
      catch { return null; }
    }));
    estado.posts = posts.filter(Boolean).sort((a, b) => a.post.publicar_em.localeCompare(b.post.publicar_em));
    estado.carregado = true;
  } catch (e) {
    estado.erro = e.message;
  }
  contadores();
  render();
  verRobo();
}

async function verRobo() {
  const el = $("#aviso-topo");
  if (!API.execucoes || !CFG.token) { el.innerHTML = ""; return; }
  try {
    const ativos = (await API.execucoes()).filter((r) => r.status !== "completed");
    el.innerHTML = ativos.length
      ? `<div class="alerta">🤖 O robô está trabalhando agora (${esc(ativos.map((r) => r.name).join(", "))}). Em alguns minutos, toque em <b>Atualizar</b>.</div>`
      : "";
  } catch { el.innerHTML = ""; }
}

function contadores() {
  const n1 = estado.temas.filter((t) => t.status === "sugerido").length;
  const n2 = estado.posts.filter((p) => p.post.status === "aguardando_aprovacao").length;
  for (const [id, n] of [["#n-temas", n1], ["#n-posts", n2]]) { const el = $(id); el.textContent = n; el.hidden = !n; }
}

const postDoTema = (id) => estado.posts.find((p) => p.post.tema_id === id);

// ------------------------------------------------------------------ telas
function render() {
  document.querySelectorAll("#abas button").forEach((b) => b.classList.toggle("ativa", b.dataset.aba === estado.aba));
  const c = $("#conteudo");
  if (!CFG.token || !CFG.repo) { estado.aba = "config"; document.querySelectorAll("#abas button").forEach((b) => b.classList.toggle("ativa", b.dataset.aba === "config")); }
  if (estado.aba === "config") { c.innerHTML = telaConfig(); return; }
  if (estado.erro) { c.innerHTML = `<div class="alerta vermelho">⚠️ ${esc(estado.erro)}</div><button class="b sec" data-acao="recarregar">Tentar de novo</button>`; return; }
  if (!estado.carregado) { c.innerHTML = `<p class="vazio">Carregando…</p>`; return; }
  c.innerHTML = { temas: telaTemas, posts: telaPosts, agenda: telaAgenda }[estado.aba]();
}

const barraAtualizar = () => `<div class="botoes" style="margin:0 0 6px"><button class="b sec" data-acao="recarregar">🔄 Atualizar</button></div>`;

function telaTemas() {
  const sug = estado.temas.filter((t) => t.status === "sugerido").sort((a, b) => (a.data_sugerida || "").localeCompare(b.data_sugerida || ""));
  const aprov = estado.temas.filter((t) => t.status === "aprovado").slice(-20).reverse();
  return `${barraAtualizar()}
  <h2>💡 Sugestões de temas para você aprovar</h2>
  <p class="motivo">Aprove os temas que gostar. O robô cria a arte e o texto e eles aparecem na aba <b>2. Posts para aprovar</b> (leva uns minutos).</p>
  ${sug.length ? sug.map(cardTema).join("") : `<p class="vazio">Nenhuma sugestão nova. O robô pesquisa temas todo domingo — ou peça agora:</p>`}
  <div class="botoes"><button class="b sec" data-acao="pesquisar">🔎 Pesquisar novos temas agora</button></div>

  <h2>✍️ Criar um tema seu</h2>
  <div class="card">${formTema({}, "novo")}
    <p class="motivo">💡 Com a chave da IA, ela escreve o post a partir do título. Sem a chave, o post usa o seu texto: ele vira a legenda e, no carrossel e no reel, <b>cada linha vira um slide</b> (use "Título: texto" para separar). A imagem e o story mostram o título e a primeira linha.</p>
    <div class="botoes"><button class="b ok" data-acao="tema-novo">Criar e aprovar tema</button></div></div>

  <h2>✅ Temas aprovados</h2>
  ${aprov.length ? aprov.map((t) => {
    const p = postDoTema(t.id);
    const situacao = p ? `<span class="etiqueta ${esc(p.post.status)}">${esc(STATUS[p.post.status] || p.post.status)}</span>`
                       : `<span class="etiqueta refazer">Robô criando o post…</span>`;
    return `<div class="card"><div class="meta"><span class="etiqueta">${esc(TIPOS[t.tipo] || t.tipo)}</span>${situacao}</div>
      <h3>${esc(t.titulo)}</h3></div>`;
  }).join("") : `<p class="vazio">Nenhum ainda.</p>`}`;
}

function cardTema(t) {
  const fontes = (t.fontes || []).filter((f) => /^https?:\/\//.test(f));
  return `<div class="card" data-tema="${esc(t.id)}">
    <div class="meta"><span class="etiqueta">${esc(TIPOS[t.tipo] || t.tipo)}</span>
      ${t.data_sugerida ? `<span>📅 sugerido para ${esc(dataBonita(t.data_sugerida, false))}</span>` : ""}
      ${t.origem === "banco" ? "<span>📦 do banco de conteúdos</span>" : t.origem === "ia" ? "<span>🤖 pesquisado pela IA</span>" : ""}</div>
    <div class="ver">
      <h3>${esc(t.titulo)}</h3>
      ${t.descricao ? `<p>${esc(t.descricao)}</p>` : ""}
      ${t.motivo ? `<p class="motivo">💬 Por quê: ${esc(t.motivo)}</p>` : ""}
      ${fontes.length ? `<div class="fontes">${fontes.map((f) => `<a href="${esc(f)}" target="_blank" rel="noopener">${esc(new URL(f).hostname)}</a>`).join("")}</div>` : ""}
      <div class="botoes">
        <button class="b ok" data-acao="tema-aprovar">👍 Aprovar</button>
        <button class="b sec" data-acao="tema-editar">✏️ Editar</button>
        <button class="b nao" data-acao="tema-recusar">Recusar</button>
      </div>
    </div>
    <div class="editar" hidden>${formTema(t, t.id)}
      <div class="botoes"><button class="b ok" data-acao="tema-salvar-aprovar">Salvar e aprovar</button>
      <button class="b sec" data-acao="tema-cancelar">Cancelar</button></div></div>
  </div>`;
}

function formTema(t, chave) {
  const opc = Object.entries(TIPOS).map(([v, n]) => `<option value="${v}" ${t.tipo === v ? "selected" : ""}>${n}</option>`).join("");
  return `<label>Título do tema</label><input name="titulo" value="${esc(t.titulo)}" placeholder="Ex.: 5 chás para o fim de tarde">
    <label>Texto do post</label><textarea name="descricao" style="min-height:110px" placeholder="Ex.: Chegaram os chás da semana!&#10;Hibisco: ótimo gelado no verão&#10;Camomila: para o fim do dia">${esc(t.descricao)}</textarea>
    <div class="linha"><div><label>Formato</label><select name="tipo">${opc}</select></div>
    <div><label>Data desejada (opcional)</label><input type="date" name="data_sugerida" value="${esc(t.data_sugerida || "")}" min="${hojeISO()}"></div></div>`;
}

function midiasHTML(p) {
  return (p.post.midias || []).map((m) => /\.mp4$/i.test(m)
    ? `<video src="${esc(API.urlMidia(p.pasta, m))}" controls playsinline preload="metadata"></video>`
    : `<img src="${esc(API.urlMidia(p.pasta, m))}" loading="lazy" alt="arte do post">`).join("");
}

function telaPosts() {
  const lista = estado.posts.filter((p) => ["aguardando_aprovacao", "refazer"].includes(p.post.status));
  return `${barraAtualizar()}
  <h2>🖼️ Posts prontos esperando seu OK</h2>
  <p class="motivo">Confira a arte e o texto. Você pode mudar a legenda e o horário. Só vai para o Instagram o que você aprovar.</p>
  ${lista.length ? lista.map(cardPost).join("") : `<p class="vazio">Nada esperando aprovação. Aprove temas na aba 1.</p>`}`;
}

function cardPost(p) {
  const s = p.post;
  if (s.status === "refazer") {
    return `<div class="card"><div class="meta"><span class="etiqueta refazer">Sendo refeito</span><span class="etiqueta">${esc(TIPOS[s.tipo])}</span></div>
      <h3>${esc(s.titulo)}</h3><p class="motivo">Seu pedido: “${esc(s.observacao)}”. Em alguns minutos a nova versão aparece aqui.</p></div>`;
  }
  return `<div class="card" data-pasta="${esc(p.pasta)}">
    <div class="meta"><span class="etiqueta">${esc(TIPOS[s.tipo] || s.tipo)}</span>
      ${s.versao > 1 ? `<span>versão ${esc(s.versao)}</span>` : ""}<span>📅 ${esc(dataBonita(s.publicar_em))}</span></div>
    <h3>${esc(s.titulo)}</h3>
    ${s.aviso ? `<div class="alerta">⚠️ ${esc(s.aviso)}</div>` : ""}
    <div class="midias ${["story", "reel"].includes(s.tipo) ? "vertical" : ""}">${midiasHTML(p)}</div>
    ${s.tipo === "story" ? `<p class="motivo">Story não leva legenda (o texto está na arte).</p>`
      : `<label>Legenda</label><textarea name="legenda">${esc(s.legenda)}</textarea><div class="alerta-termos"></div>`}
    <label>Data e hora da publicação (horário de Brasília)</label>
    <input type="datetime-local" name="publicar_em" value="${esc(paraCampo(s.publicar_em))}">
    <div class="botoes">
      <button class="b ok" data-acao="post-aprovar">✅ Aprovar e agendar</button>
      <button class="b sec" data-acao="post-ajuste">🔁 Pedir ajuste</button>
      <button class="b nao" data-acao="post-recusar">Recusar</button>
    </div>
    <div class="ajuste" hidden>
      <label>O que você quer mudar?</label>
      <textarea name="observacao" style="min-height:70px" placeholder="Ex.: deixe o texto mais curto e cite nosso chá de hibisco"></textarea>
      <div class="botoes"><button class="b ok" data-acao="post-ajuste-enviar">Enviar pedido ao robô</button></div>
    </div>
  </div>`;
}

function telaAgenda() {
  const prox = estado.posts.filter((p) => ["agendado", "erro"].includes(p.post.status));
  const feitos = estado.posts.filter((p) => ["publicado", "expirado"].includes(p.post.status)).reverse();
  let dia = "";
  const itens = prox.map((p) => {
    const d = dataBonita(p.post.publicar_em.slice(0, 10), false);
    const cab = d !== dia ? `<div class="dia">${esc(d)}</div>` : ""; dia = d;
    return cab + miniPost(p, true);
  }).join("");
  return `${barraAtualizar()}
  <h2>📅 Próximas publicações</h2>
  ${itens || `<p class="vazio">Nada agendado. Aprove posts na aba 2.</p>`}
  <h2>📜 Já publicados (últimas 3 semanas)</h2>
  ${feitos.length ? feitos.map((p) => miniPost(p, false)).join("") : `<p class="vazio">Nada ainda.</p>`}`;
}

function miniPost(p, comBotoes) {
  const s = p.post, m = (s.midias || [])[0] || "";
  const thumb = /\.mp4$/i.test(m) ? `<video src="${esc(API.urlMidia(p.pasta, m))}#t=1" muted preload="metadata"></video>`
                                  : `<img src="${esc(API.urlMidia(p.pasta, m))}" loading="lazy" alt="">`;
  return `<div class="card mini" data-pasta="${esc(p.pasta)}">${thumb}<div class="corpo">
    <div class="meta"><span class="etiqueta ${esc(s.status)}">${esc(STATUS[s.status] || s.status)}</span>
      <span class="etiqueta">${esc(TIPOS[s.tipo] || s.tipo)}</span><span>🕒 ${esc(dataBonita(s.publicar_em))}</span></div>
    <h3>${esc(s.titulo)}</h3>
    ${s.status === "erro" ? `<div class="alerta vermelho">${esc(s.erro || "Falhou ao publicar.")}</div>` : ""}
    ${comBotoes ? `<div class="botoes">
      ${s.status === "erro" ? `<button class="b ok" data-acao="post-tentar">Tentar publicar de novo</button>` : ""}
      <button class="b sec" data-acao="post-desagendar">Cancelar agendamento</button></div>` : ""}
  </div></div>`;
}

function telaConfig() {
  const ok = CFG.token && CFG.repo;
  return `<h2>⚙️ Conectar o painel ao seu repositório</h2>
  ${ok ? `<div class="alerta">✅ Painel configurado para <b>${esc(CFG.repo)}</b>.</div>` : `<div class="alerta">Preencha os campos abaixo uma única vez neste aparelho (celular e computador precisam de configuração separada).</div>`}
  <div class="card">
    <label>Repositório (usuario/nome)</label><input id="cfg-repo" value="${esc(CFG.repo)}" placeholder="minhaloja/instagram-automacao">
    <label>Ramo</label><input id="cfg-ramo" value="${esc(CFG.ramo)}">
    <label>Chave de acesso do GitHub (token)</label><input id="cfg-token" type="password" value="${esc(CFG.token)}" placeholder="github_pat_..." autocomplete="off">
    <p class="motivo">A chave fica guardada só neste navegador. Nunca a envie para ninguém.</p>
    <div class="botoes"><button class="b ok" data-acao="cfg-salvar">Salvar e testar</button>
      ${ok ? `<button class="b nao" data-acao="cfg-sair">Apagar chave deste aparelho</button>` : ""}</div>
  </div>
  <details><summary>Como criar a chave de acesso (passo a passo)</summary>
  <ol>
    <li>No GitHub, clique na sua foto (canto superior direito) → <b>Settings</b>.</li>
    <li>No menu da esquerda, lá embaixo: <b>Developer settings</b> → <b>Personal access tokens</b> → <b>Fine-grained tokens</b>.</li>
    <li>Clique em <b>Generate new token</b>. Nome: <code>painel-instagram</code>. Expiração: <b>1 ano</b>.</li>
    <li>Em <b>Repository access</b>, escolha <b>Only select repositories</b> e marque o seu repositório.</li>
    <li>Em <b>Permissions → Repository permissions</b>: <b>Contents</b> = <i>Read and write</i> e <b>Actions</b> = <i>Read and write</i>.</li>
    <li>Clique em <b>Generate token</b>, copie o código (começa com <code>github_pat_</code>) e cole no campo acima.</li>
  </ol></details>`;
}

// ------------------------------------------------------------------ ações
async function acao(nome, alvo) {
  const card = alvo.closest(".card");
  const temaId = card?.dataset.tema, pasta = card?.dataset.pasta;
  const campo = (n) => card?.querySelector(`[name="${n}"]`)?.value?.trim() ?? "";
  const temas = "central/temas.json", postArq = pasta && `fila/${pasta}/post.json`;
  const mudarTema = (fn, msg) => atualizar(temas, (o) => { const t = o.temas.find((x) => x.id === temaId); if (!t) return false; fn(t); }, msg);
  const mudarPost = (fn, msg) => atualizar(postArq, fn, msg);

  switch (nome) {
    case "recarregar": toast("Atualizando…", 1500); return carregar();
    case "cfg-salvar": {
      localStorage.setItem("gh_repo", $("#cfg-repo").value.trim().replace(/^https:\/\/github\.com\//, "").replace(/\/$/, ""));
      localStorage.setItem("gh_ramo", $("#cfg-ramo").value.trim() || "main");
      localStorage.setItem("gh_token", $("#cfg-token").value.trim());
      estado.aba = "temas"; estado.carregado = false; render();
      await carregar();
      if (!estado.erro) toast("✅ Conectado!");
      return;
    }
    case "cfg-sair": localStorage.removeItem("gh_token"); toast("Chave apagada deste aparelho."); return render();
    case "pesquisar":
      await API.disparar("pesquisar.yml");
      toast("🔎 Pesquisa iniciada! Os temas aparecem aqui em uns 3 a 5 minutos.", 6000);
      return setTimeout(verRobo, 4000);
    case "tema-aprovar":
      await mudarTema((t) => { t.status = "aprovado"; t.aprovado_em = new Date().toISOString(); }, `Aprova tema: ${temaId}`);
      toast("👍 Aprovado! O robô vai criar o post (uns minutos)."); break;
    case "tema-recusar": {
      const motivo = prompt("Por que recusar? (opcional — ajuda a IA a sugerir melhor)");
      if (motivo === null) return;
      await mudarTema((t) => { t.status = "recusado"; if (motivo.trim()) t.motivo_recusa = motivo.trim(); }, `Recusa tema: ${temaId}`);
      toast("Tema recusado."); break;
    }
    case "tema-editar": card.querySelector(".ver").hidden = true; card.querySelector(".editar").hidden = false; return;
    case "tema-cancelar": card.querySelector(".ver").hidden = false; card.querySelector(".editar").hidden = true; return;
    case "tema-salvar-aprovar":
    case "tema-novo": {
      const dados = { titulo: campo("titulo"), descricao: campo("descricao"), tipo: campo("tipo"), data_sugerida: campo("data_sugerida") };
      if (!dados.titulo) return toast("Escreva um título para o tema.");
      const ruins = termosProibidos(dados.titulo + " " + dados.descricao);
      if (ruins.length) return toast(`⛔ Evite estas palavras (regras da ANVISA): ${ruins.join(", ")}`, 7000);
      if (!dados.data_sugerida) delete dados.data_sugerida;
      if (nome === "tema-novo") {
        await atualizar(temas, (o) => {
          o.temas = o.temas || [];
          o.temas.push({ id: `m${Date.now()}`, ...dados, status: "aprovado", origem: "manual",
                         criado_em: new Date().toISOString(), aprovado_em: new Date().toISOString() });
        }, `Novo tema manual: ${dados.titulo}`);
      } else {
        await mudarTema((t) => { Object.assign(t, dados); if (!dados.data_sugerida) delete t.data_sugerida;
                                 t.status = "aprovado"; t.aprovado_em = new Date().toISOString(); }, `Edita e aprova tema: ${temaId}`);
      }
      toast("✅ Tema aprovado! O robô vai criar o post (uns minutos)."); break;
    }
    case "post-aprovar": {
      const legenda = card.querySelector('[name="legenda"]') ? campo("legenda") : null;
      const quando = campo("publicar_em");
      if (legenda !== null) {
        const ruins = termosProibidos(legenda);
        if (ruins.length) return toast(`⛔ A legenda tem palavras proibidas pela ANVISA: ${ruins.join(", ")}. Ajuste antes de aprovar.`, 8000);
        if (!legenda.includes(AVISO_PADRAO)) return toast("⛔ Mantenha o aviso “Suplementos alimentares não são medicamentos…” no fim da legenda.", 8000);
      }
      if (!quando) return toast("Escolha data e hora.");
      const novoISO = deCampo(quando, estado.posts.find((p) => p.pasta === pasta)?.post.publicar_em);
      if (new Date(novoISO) < new Date(Date.now() - 5 * 60000)) return toast("Esse horário já passou. Escolha um horário futuro.");
      await mudarPost((s) => {
        if (s.status !== "aguardando_aprovacao") { toast("Este post mudou. Atualizando…"); return false; }
        if (legenda !== null) s.legenda = legenda;
        s.publicar_em = novoISO; s.status = "agendado"; s.aprovado_em = new Date().toISOString();
        delete s.aviso; delete s.erro; s.tentativas = 0;
      }, `Aprova post: ${pasta}`);
      toast(`✅ Agendado para ${dataBonita(novoISO)}!`); break;
    }
    case "post-ajuste": card.querySelector(".ajuste").hidden = !card.querySelector(".ajuste").hidden; return;
    case "post-ajuste-enviar": {
      const obs = campo("observacao");
      if (!obs) return toast("Conte o que quer mudar.");
      await mudarPost((s) => { s.status = "refazer"; s.observacao = obs; }, `Pede ajuste: ${pasta}`);
      toast("🔁 Pedido enviado! A nova versão aparece aqui em alguns minutos.", 5000); break;
    }
    case "post-recusar":
      if (!confirm("Recusar este post? Ele não será publicado.")) return;
      await mudarPost((s) => { s.status = "recusado"; }, `Recusa post: ${pasta}`);
      toast("Post recusado."); break;
    case "post-desagendar":
      if (!confirm("Cancelar o agendamento? O post volta para a aba 'Posts para aprovar'.")) return;
      await mudarPost((s) => { if (s.status === "publicado") return false; s.status = "aguardando_aprovacao"; }, `Cancela agendamento: ${pasta}`);
      toast("Agendamento cancelado."); break;
    case "post-tentar":
      await mudarPost((s) => {
        s.status = "agendado"; s.tentativas = 0; delete s.erro;
        if (new Date(s.publicar_em) < new Date(Date.now() - 30 * 3600000)) {   // muito antigo: joga para daqui a 30 min
          const d = new Date(Date.now() + 30 * 60000 - 3 * 3600000);
          s.publicar_em = d.toISOString().slice(0, 16) + ":00-03:00";
        }
      }, `Tenta publicar de novo: ${pasta}`);
      toast("Ok! O robô tenta de novo no próximo horário (até 30 min)."); break;
    default: return;
  }
  await carregar();
}

document.addEventListener("click", async (ev) => {
  const aba = ev.target.closest("#abas button");
  if (aba) { estado.aba = aba.dataset.aba; render(); window.scrollTo(0, 0); return; }
  const btn = ev.target.closest("[data-acao]");
  if (!btn || btn.disabled) return;
  btn.disabled = true;
  try { await acao(btn.dataset.acao, btn); }
  catch (e) { toast(`⚠️ ${e.message}`, 7000); }
  finally { btn.disabled = false; }
});
// Aviso ao vivo de palavras proibidas enquanto o dono edita a legenda.
document.addEventListener("input", (ev) => {
  if (ev.target.name !== "legenda") return;
  const ruins = termosProibidos(ev.target.value), box = ev.target.parentElement.querySelector(".alerta-termos");
  box.innerHTML = ruins.length ? `<div class="alerta vermelho">⛔ Palavras não permitidas (ANVISA): ${esc(ruins.join(", "))}</div>` : "";
});

render();
if (CFG.token && CFG.repo) carregar();
