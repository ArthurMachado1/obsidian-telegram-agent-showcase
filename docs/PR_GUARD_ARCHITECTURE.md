# 🛡️ Arquitetura de Governança — PR Guard (Nível 3A)

Este documento detalha o padrão **Agent Governance via GitOps** implementado para impedir que alucinações de um agente autônomo corrompam uma base de conhecimento em Markdown (Obsidian Vault), sem sacrificar a agilidade do uso móvel.

---

## 1. O Dilema de Escrita Autônoma

Ao conectar um agente de IA a um repositório pessoal de conhecimento existem dois extremos problemáticos:
- **Escrita direta na `main`:** rápida, porém uma única alucinação pode sobrescrever seções críticas, quebrar frontmatter YAML ou poluir pastas erradas silenciosamente.
- **Revisão 100% manual de todo commit:** segura, mas cria atrito excessivo no celular e gera atraso de contexto entre mensagens enviadas em sequência.

A arquitetura **Nível 3A** resolve esse dilema combinando **validação determinística**, **avaliação semântica independente (*LLM-as-a-Judge*)** e **escalonamento condicional para o humano**.

---

## 2. Pipeline em 2 Camadas + Defesa em Profundidade

### Camada 1 — Gate Determinístico (`validar_pr.py`)
Executa regras rápidas, reprodutíveis e com custo zero (sem LLM), classificando achados em duas severidades:

| Severidade | Regra Verificada | Ação Imediata |
| :--- | :--- | :--- |
| **Hard Block** | Deleção de qualquer arquivo (`status == D`) | Cancela PR + apaga branch + alerta |
| **Hard Block** | Alteração em `READ_ONLY` (`00-VAULT-HOME.md`, `.obsidian/`, `.github/`, `_scripts/`) | Cancela PR + apaga branch + alerta |
| **Hard Block** | Caminho fora da taxonomia permitida ou extensão diferente de `.md` | Cancela PR + apaga branch + alerta |
| **Hard Block** | Frontmatter YAML malformado (`yaml.safe_load`) | Cancela PR + apaga branch + alerta |
| **Hard Block** | Regex de segredo/token vazado nas linhas adicionadas | Cancela PR + apaga branch + alerta |
| **Hard Block** | Circuit breaker: mais de 400 linhas adicionadas em um único PR | Cancela PR + apaga branch + alerta |
| **Soft Flag** | Remoção de `> 15%` (mín. 3 linhas) em nota já existente | **Não cancela** — acende `FLAG_REMOCAO_GRANDE` para o Gate 2 |

### Camada 2 — Gate Semântico: *LLM-as-a-Judge* (`julgar_pr.py`)
Um segundo agente auditor (independente do bot conversacional) recebe:
1. O **pedido original do usuário** (texto ou transcrição literal do áudio `.ogg`), anexado automaticamente no corpo do PR;
2. O **relatório JSON do Gate 1** (incluindo `flag_remocao_grande`);
3. O **`git diff` real** entre `origin/main` e a branch `bot/*`.

O Judge responde estritamente em JSON estruturado:
```json
{
  "aprovado": true,
  "requer_revisao_humana": false,
  "resumo": "Resumo objetivo em 1 frase",
  "motivo": "Justificativa concreta citando arquivo e trecho"
}
```

### Invariante de Segurança em Código (Defesa em Profundidade)
Mesmo que o LLM-as-a-Judge aprove uma remoção grande e esqueça de marcar `requer_revisao_humana: true`, o código Python impõe deterministicamente a invariante:
```python
if aprovado and gate1.get("flag_remocao_grande", False):
    requer_humana = True
if not aprovado:
    requer_humana = False
```

---

## 3. Os 3 Desfechos Possíveis

1. **Aprovado sem Soft Flag:** o workflow comenta o parecer no PR e executa `gh pr merge --squash --delete-branch` (~20 s). Na próxima sincronização do PC (ou abertura do Obsidian), a nota já aparece localmente.
2. **Aprovado com Soft Flag (`> 15%` removido a pedido explícito):** o workflow aplica a label `revisao-humana`, mantém o PR aberto e envia o link no Telegram + Gmail para aprovação com 1 clique — evitando tanto apagar conteúdo por engano quanto jogar fora uma limpeza legítima solicitada por voz.
3. **Hard Block ou Reprovado pelo Judge:** o workflow comenta o motivo exato, executa `gh pr close --delete-branch` e dispara notificação dupla via **Gmail SMTP SSL (`smtplib` nativo, porta 465)** e **Telegram Bot API**.
