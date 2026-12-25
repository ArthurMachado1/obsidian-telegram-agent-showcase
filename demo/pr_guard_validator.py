"""
Demo executável: Gate 1 determinístico + invariante de segurança do LLM-as-a-Judge.

Demonstra como separar Hard Blocks (cancelamento imediato) de Soft Flags (>15% de
remoção em nota existente, escalonada para avaliação semântica e confirmação humana).
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path
from typing import Any

import yaml

READ_ONLY_EXACT: set[str] = {
    "00-VAULT-HOME.md",
    "00-MOC.md",
    "05-ia-hub/estilo-pessoal.md",
    ".gitignore",
}

READ_ONLY_PREFIXES: tuple[str, ...] = (
    ".obsidian/",
    ".github/",
    "_scripts/",
    "_templates/",
)

ALLOWED_TOP_DIRS: tuple[str, ...] = (
    "00-inbox/",
    "01-projetos/",
    "02-ambiente-dev/",
    "03-base-conhecimento/",
    "04-academico/",
    "05-ia-hub/",
    "06-carreira/",
)

MAX_ADDED_LINES_PER_PR = 400
SOFT_DELETE_RATIO_THRESHOLD = 0.15
SOFT_DELETE_MIN_LINES = 3

SECRET_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("Google/Gemini API Key", re.compile(r"AIza[0-9A-Za-z_\-]{35}")),
    ("GitHub Token", re.compile(r"(?:ghp_[0-9A-Za-z]{36}|github_pat_[0-9A-Za-z_]{40,})")),
    ("Telegram Bot Token", re.compile(r"\b\d{8,12}:[A-Za-z0-9_\-]{35}\b")),
    ("AWS Access Key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("Private Key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
]


def _run_git(vault_root: Path, args: list[str]) -> str:
    proc = subprocess.run(
        ["git", "-C", str(vault_root), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} falhou: {proc.stderr.strip()}")
    return proc.stdout


def validar_frontmatter_yaml(conteudo: str) -> str | None:
    linhas = conteudo.splitlines()
    if not linhas or linhas[0].strip() != "---":
        return None

    fim = next((i for i in range(1, len(linhas)) if linhas[i].strip() == "---"), None)
    if fim is None:
        return "Frontmatter YAML aberto com '---' sem fechamento."

    try:
        dados = yaml.safe_load("\n".join(linhas[1:fim]))
    except yaml.YAMLError as exc:
        return f"Frontmatter YAML inválido: {exc}"

    if dados is not None and not isinstance(dados, dict):
        return "Frontmatter YAML deve ser um mapeamento chave: valor."
    return None


def detectar_segredos_no_diff(diff_text: str) -> list[str]:
    achados: list[str] = []
    for linha in diff_text.splitlines():
        if not linha.startswith("+") or linha.startswith("+++"):
            continue
        for nome, padrao in SECRET_PATTERNS:
            if padrao.search(linha):
                achados.append(f"Possível segredo vazado detectado ({nome}).")
    return sorted(set(achados))


def analisar_mudancas(vault_root: Path, base_ref: str, head_ref: str) -> dict[str, Any]:
    hard_blocks: list[str] = []
    soft_flags: list[dict[str, Any]] = []

    name_status_raw = _run_git(vault_root, ["diff", "--name-status", f"{base_ref}...{head_ref}"])
    numstat_raw = _run_git(vault_root, ["diff", "--numstat", f"{base_ref}...{head_ref}"])
    diff_text = _run_git(vault_root, ["diff", f"{base_ref}...{head_ref}"])

    numstat_map: dict[str, tuple[int, int]] = {}
    total_adicionadas = 0
    for linha in numstat_raw.splitlines():
        partes = linha.split("\t")
        if len(partes) >= 3:
            add_n = int(partes[0]) if partes[0].isdigit() else 0
            del_n = int(partes[1]) if partes[1].isdigit() else 0
            caminho = partes[-1].replace("\\", "/").lstrip("./")
            numstat_map[caminho] = (add_n, del_n)
            total_adicionadas += add_n

    if total_adicionadas > MAX_ADDED_LINES_PER_PR:
        hard_blocks.append(f"Excede limite de {MAX_ADDED_LINES_PER_PR} linhas adicionadas.")

    for linha in name_status_raw.splitlines():
        partes = linha.split("\t")
        if len(partes) < 2:
            continue
        status = partes[0]
        caminho = partes[-1].replace("\\", "/").lstrip("./")
        _, removidas = numstat_map.get(caminho, (0, 0))

        if status.startswith("D"):
            hard_blocks.append(f"Deleção proibida: '{caminho}'.")
            continue

        if caminho in READ_ONLY_EXACT or any(caminho.startswith(p) for p in READ_ONLY_PREFIXES):
            hard_blocks.append(f"Arquivo protegido (READ_ONLY): '{caminho}'.")
            continue

        if ".." in Path(caminho).parts or not caminho.endswith(".md") or not any(
            caminho.startswith(p) for p in ALLOWED_TOP_DIRS
        ):
            hard_blocks.append(f"Caminho fora da taxonomia permitida: '{caminho}'.")
            continue

        arquivo_disco = vault_root / caminho
        if arquivo_disco.is_file():
            erro_yaml = validar_frontmatter_yaml(arquivo_disco.read_text(encoding="utf-8", errors="replace"))
            if erro_yaml:
                hard_blocks.append(f"'{caminho}': {erro_yaml}")

        if status == "M" and removidas >= SOFT_DELETE_MIN_LINES:
            linhas_base = len(_run_git(vault_root, ["show", f"{base_ref}:{caminho}"]).splitlines())
            if linhas_base > 0 and (removidas / linhas_base) > SOFT_DELETE_RATIO_THRESHOLD:
                soft_flags.append(
                    {
                        "tipo": "FLAG_REMOCAO_GRANDE",
                        "caminho": caminho,
                        "linhas_removidas": removidas,
                        "linhas_originais": linhas_base,
                        "percentual_removido": round((removidas / linhas_base) * 100, 1),
                    }
                )

    hard_blocks.extend(detectar_segredos_no_diff(diff_text))

    return {
        "aprovado_gate1": len(hard_blocks) == 0,
        "hard_blocks": hard_blocks,
        "soft_flags": soft_flags,
        "flag_remocao_grande": len(soft_flags) > 0,
    }


def aplicar_invariantes_seguranca(veredito: dict[str, Any], gate1: dict[str, Any]) -> dict[str, Any]:
    """Defesa em profundidade: Soft Flag >15% nunca faz auto-merge sem confirmação humana."""
    aprovado = bool(veredito.get("aprovado", False))
    requer_humana = bool(veredito.get("requer_revisao_humana", False))

    if aprovado and gate1.get("flag_remocao_grande", False):
        requer_humana = True
    if not aprovado:
        requer_humana = False

    return {
        "aprovado": aprovado,
        "requer_revisao_humana": requer_humana,
        "resumo": str(veredito.get("resumo", "")).strip(),
        "motivo": str(veredito.get("motivo", "")).strip(),
    }
