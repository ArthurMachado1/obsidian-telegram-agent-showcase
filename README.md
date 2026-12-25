# 🤖 Obsidian Telegram AI Agent — Second Brain & GitOps Governance

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.12+-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python 3.12+" />
  <img src="https://img.shields.io/badge/Telegram-Bot_API_v22-26A5E4?style=for-the-badge&logo=telegram&logoColor=white" alt="Telegram Bot API" />
  <img src="https://img.shields.io/badge/Google_Gemini-Function_Calling_%26_Audio-8E75B2?style=for-the-badge&logo=googlegemini&logoColor=white" alt="Google Gemini" />
  <img src="https://img.shields.io/badge/GitHub_Actions-LLM--as--a--Judge-2088FF?style=for-the-badge&logo=githubactions&logoColor=white" alt="GitHub Actions" />
  <img src="https://img.shields.io/badge/Docker-Multi--Arch-2496ED?style=for-the-badge&logo=docker&logoColor=white" alt="Docker" />
  <img src="https://img.shields.io/badge/Google_Cloud-Always_Free_e2--micro-4285F4?style=for-the-badge&logo=googlecloud&logoColor=white" alt="Google Cloud" />
  <img src="https://img.shields.io/badge/Obsidian-Markdown_Second_Brain-7C3AED?style=for-the-badge&logo=obsidian&logoColor=white" alt="Obsidian" />
</p>

> **Vitrine pública de arquitetura e engenharia.** O código operacional privado e o cofre de notas pessoais permanecem em repositórios privados; este repositório documenta a arquitetura real em produção, decisões de design, métricas medidas e demonstrações executáveis e sanitizadas em [`demo/`](./demo/).

---

## 📌 1. Problema Resolvido

Manter um **Segundo Cérebro em Obsidian** (arquivos Markdown locais) atualizado enquanto você está longe do computador apresenta três desafios práticos:
1. **Acesso móvel contextualizado:** Assistentes genéricos no celular não conhecem seus projetos, decisões técnicas nem tarefas ativas — exigindo repetir contexto manualmente.
2. **Risco de alucinação escrevendo na memória:** Dar permissão de escrita direta na branch `main` a um LLM pode resultar em notas sobrescritas, arquivos na pasta errada ou fatos inventados misturados à sua base de conhecimento.
3. **Sincronização bidirecional sem conflitos:** Editar o mesmo vault por computador (IDE/agentes locais), aplicativo Obsidian e bot em nuvem exige controle rigoroso de concorrência e locks do Git.

### 💡 A Solução
Um **Agente Pessoal de IA no Telegram (texto e áudio `.ogg` nativo)** rodando **24/7 com custo US$ 0,00/mês** no Google Cloud Always Free (`e2-micro`), conectado a um repositório Git privado do Obsidian sob **Governança GitOps Nível 3A**:
- **Perguntas simples/conceituais:** o agente responde direto no Telegram sem tocar no repositório.
- **Consultas sobre projetos:** lê o índice e notas relevantes do vault via *Function Calling* antes de responder.
- **Novas ideias, decisões ou tarefas (por texto ou áudio):** abre automaticamente um **Pull Request efêmero** (`bot/AAAAMMDD-HHMMSS`) com a mensagem/transcrição original; um workflow do GitHub Actions valida em **2 camadas (Determinística + *LLM-as-a-Judge*)** e decide entre **auto-merge (`squash`)**, **revisão humana** ou **cancelamento automático com alerta via Gmail SMTP + Telegram**.

---

## 📊 2. Métricas Reais em Produção

| Indicador | Medição Real | Observação |
| :--- | :---: | :--- |
| **Consumo de RAM (Container)** | **93 MiB / 953,5 MiB (9,75%)** | Medido via `docker stats` em VM `e2-micro` (Ubuntu 24.04) |
| **CPU em Repouso (Idle)** | **0,00%** | Long Polling assíncrono (`python-telegram-bot` v22) |
| **Latência de Inferência (com Tools)** | **0,94 s** | `gemini-3.5-flash-lite` (fallback automático em `503`/`504`) |
| **Ciclo do PR Guard (GitHub Actions)** | **~20 s** | Gate 1 + Gate 2 (*LLM-as-a-Judge*) + `squash` auto-merge |
| **Portas de Entrada Expostas na VM** | **0 (HTTP/HTTPS fechados)** | Long Polling inicia conexões apenas de saída |
| **Custo Mensal de Infraestrutura** | **US$ 0,00 / mês** | GCP Always Free (`us-east1`, disco Standard 20 GB) + Actions |

---

## 🏛️ 3. Arquitetura do Sistema

```mermaid
flowchart TD
    subgraph Mobile ["📱 Canal Móvel"]
        TG["Telegram (Texto ou Áudio .ogg)\nWhitelist estrita por user_id"]
    end

    subgraph Cloud ["☁️ Google Cloud Always Free (e2-micro • Docker)"]
        BotMain["bot/main.py\nLong Polling + asyncio.Lock + ParseMode.HTML"]
        Agent["bot/agent.py\nGemini API (Áudio Nativo + 5 Tools + Fallback 503/504)"]
        Fmt["bot/formatting.py\nConversor Markdown ➔ Telegram HTML (Mobile-First)"]
        VaultMgr["bot/vault.py\nClone Git + Anti-Path-Traversal + GitHub PR API"]

        BotMain --> Agent
        Agent --> VaultMgr
        BotMain --> Fmt
    end

    subgraph GitOps ["🛡️ GitHub Privado + PR Guard (Nível 3A)"]
        Repo[("Repositório Privado\nObsidian Vault (main)")]
        Gate1["Gate 1: validar_pr.py\nHard Blocks (YAML, READ_ONLY, Segredos)\nSoft Flag (>15% remoção)"]
        Gate2["Gate 2: julgar_pr.py\nLLM-as-a-Judge (JSON Estruturado)\nDiff × Mensagem/Transcrição Original"]
        Alert["notificar.py\nGmail SMTP SSL (:465) + Espelho Telegram"]

        VaultMgr -->|"Branch bot/* + Pull Request"| Gate1
        Gate1 -->|"Passou Hard Blocks"| Gate2
        Gate1 -->|"Hard Block"| Alert
        Gate2 -->|"✅ Aprovado"| Repo
        Gate2 -->|"⚠️ Flag >15% OK"| Alert
        Gate2 -->|"🚨 Reprovado (Close PR)"| Alert
    end

    subgraph Desktop ["💻 Estação Local (Windows)"]
        Sync["Task Scheduler (30 min • wscript invisível)\nsync-vault.ps1 com lockfile"]
        Obs["Obsidian Desktop\nObsidian Git (apenas Pull on startup)"]
        LocalAI["Agentes Locais de Código\nLeitura/Escrita sincronizada via Git"]

        Repo <--> Sync
        Sync <--> Obs
        Sync <--> LocalAI
    end

    TG <-->|"Long Polling + HTML"| BotMain
```

---

## 🛡️ 4. Governança Anti-Alucinação (Nível 3A — Hard Gate + Soft Gate + LLM-as-a-Judge)

Em vez de aplicar regras rígidas que geram falsos positivos (como cancelar um PR quando o usuário pediu explicitamente por áudio para limpar tarefas antigas), o pipeline separa **invariantes absolutas** de **alterações sensíveis**:

```mermaid
flowchart LR
    PR["PR aberto pelo Bot\n(branch bot/*)"] --> G1{"Gate 1\nDeterminístico"}
    G1 -->|"Hard Block\n(Deleção, READ_ONLY,\nYAML inválido, Segredo)"| Close1["🚨 Fecha PR + Apaga Branch\nGmail SMTP + Telegram"]
    G1 -->|"Limpo ou\nSoft Flag >15%"| G2{"Gate 2\nLLM-as-a-Judge"}
    G2 -->|"Reprovado\n(Alucinação / Fora do pedido)"| Close2["🚨 Fecha PR + Apaga Branch\nGmail SMTP + Telegram"]
    G2 -->|"Aprovado +\nSoft Flag >15%"| Human["⚠️ Label revisao-humana\nMantém aberto + Link no Telegram"]
    G2 -->|"Aprovado\nsem Soft Flag"| Merge["✅ Squash Auto-Merge\nmain atualizada em ~20s"]
```

Veja a especificação técnica completa em [`docs/PR_GUARD_ARCHITECTURE.md`](./docs/PR_GUARD_ARCHITECTURE.md).

---

## 🧠 5. Decisões de Engenharia (ADRs)

1. **Telegram `ParseMode.HTML` em vez de `MarkdownV2`:** O `MarkdownV2` do Telegram quebra com `BadRequest` em dezenas de caracteres comuns (`.`, `-`, `(`, `)`, `!`). A conversão controlada para HTML (`demo/telegram_html_formatter.py`) escapa `&`, `<`, `>` previamente, protege blocos de código com placeholders, transforma tabelas Markdown em listas verticais legíveis no smartphone e inclui fallback automático para texto simples.
2. **Áudio `.ogg` nativo no Gemini (sem Whisper separado):** O Telegram envia mensagens de voz em Opus (`.ogg`). Passar os bytes direto em memória (`types.Part.from_bytes`) elimina armazenamento temporário em disco, remove infraestrutura extra de STT e gera uma transcrição literal anexada ao corpo do PR para auditoria do *LLM-as-a-Judge*.
3. **Resiliência a picos `503`/`504` da API:** Após observar latências de `19,24 s` (`504 DEADLINE_EXCEEDED`) em modelos maiores durante testes reais, foi adicionado timeout HTTP explícito de `30 s`, retry curto e cadeia de fallback automática entre modelos Flash Lite (`0,94 s` / `0,56 s`).
4. **Concorrência segura com `asyncio.Lock` + `asyncio.to_thread`:** Operações Git e chamadas síncronas rodam em thread separada sob um lock global, evitando colisão de `.git/index.lock` quando chegam múltiplas mensagens de voz em sequência.
5. **Segurança de Credenciais e Superfície Mínima:**
   - Whitelist obrigatória por `TELEGRAM_ALLOWED_USER_ID`;
   - Logger `httpx` ajustado para `WARNING` (impede vazamento do token do bot nos logs do Docker);
   - Deploy Key SSH `ed25519` **somente leitura** na VM para o código do bot + Fine-Grained PAT restrito exclusivamente ao repositório do vault no `.env` (`chmod 600`);
   - Container rodando com usuário não-root (`botuser`) e `1 GB` de swap na VM `e2-micro` para prevenir *OOM Kill* durante builds Docker.
6. **Sync Windows sem conflito de nuvem nem piscada de janela:** Vault mantido fora do OneDrive (evitando corrupção de `.git/index`), sincronizado a cada 30 min via `wscript.exe` (`SW_HIDE`, zero janela de terminal piscando) + `Obsidian Git` configurado apenas para *Pull on startup* (sem timers concorrentes).

---

## 🧪 6. Demos Sanitizadas e Executáveis (`demo/`)

Você pode executar localmente os módulos de demonstração e a suíte de testes sem precisar de nenhuma API key:

```bash
python -m venv .venv
# Windows: .\.venv\Scripts\Activate.ps1  |  Linux/macOS: source .venv/bin/activate
pip install pytest pyyaml
pytest demo/test_showcase.py -v
```

### O que está incluído em `demo/`
- [`demo/telegram_html_formatter.py`](./demo/telegram_html_formatter.py): conversor Markdown ➔ Telegram HTML (tabelas ➔ listas mobile, headings `▸`, proteção de blocos de código, escape de HTML perigoso e quebra segura em blocos).
- [`demo/pr_guard_validator.py`](./demo/pr_guard_validator.py): motor determinístico do Gate 1 (Hard Blocks, Soft Flag >15%, detecção de segredos, validação YAML) + invariante de segurança do Gate 2 (*LLM-as-a-Judge*).
- [`demo/sample_vault/`](./demo/sample_vault/): mini vault Markdown fictício de exemplo.
- [`demo/test_showcase.py`](./demo/test_showcase.py): testes `pytest` comprovando formatação mobile, bloqueios de segurança, Soft Flag e invariantes.

---

## 🚀 7. Como Reproduzir com Seu Próprio Vault

1. Crie um repositório privado no GitHub para o seu Obsidian Vault e adicione um `.gitignore` ignorando `.obsidian/workspace*.json`.
2. Gere um **Fine-Grained PAT** com permissão `Contents: Read and write` e `Pull requests: Read and write` **apenas** nesse repositório.
3. Crie um bot no `@BotFather` e obtenha seu ID numérico no `@userinfobot`.
4. Copie [`.env.example`](./.env.example) para `.env`, preencha suas credenciais e suba com Docker:
   ```bash
   docker compose up -d --build
   docker compose logs -f bot
   ```

---

## 📄 Licença

Distribuído sob a licença MIT. Consulte [`LICENSE`](./LICENSE) para mais detalhes.
