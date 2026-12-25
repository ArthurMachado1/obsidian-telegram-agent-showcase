"""
Demo executável: conversor seguro de Markdown para Telegram HTML (`ParseMode.HTML`).

Transforma respostas de LLMs (com headings, tabelas Markdown, réguas, código e links)
em HTML limpo e escaneável para leitura em smartphone, sem depender de bibliotecas externas.
"""

from __future__ import annotations

import html
import re

_RE_FENCED_CODE = re.compile(r"```(?:[A-Za-z0-9_+\-#.]*)\n?(.*?)```", re.DOTALL)
_RE_INLINE_CODE = re.compile(r"`([^`\n]+)`")
_RE_LINK = re.compile(r"\[([^\]]+)\]\((https?://[^\s)]+)\)")
_RE_HEADING = re.compile(r"^(#{1,6})\s+(.+?)\s*#*\s*$", re.MULTILINE)
_RE_HR = re.compile(r"^\s*(?:---+|\*\*\*+|___+)\s*$", re.MULTILINE)
_RE_BULLET = re.compile(r"^([ \t]*)[*-]\s+", re.MULTILINE)
_RE_BOLD = re.compile(r"\*\*(.+?)\*\*|__(.+?)__")
_RE_ITALIC = re.compile(r"(?<![\w*\\])\*(?!\s)([^*\n]+?)(?<!\s)\*(?![\w*])")
_RE_TABLE_SEP = re.compile(r"^\s*\|?(?:\s*:?-{3,}:?\s*\|)+\s*:?-{3,}:?\s*\|?\s*$")


def _split_linha_tabela(linha: str) -> list[str]:
    limpa = linha.strip()
    if limpa.startswith("|"):
        limpa = limpa[1:]
    if limpa.endswith("|"):
        limpa = limpa[:-1]
    return [c.strip() for c in limpa.split("|")]


def converter_tabelas_para_lista(texto: str) -> str:
    """Converte tabelas Markdown em blocos verticais legíveis em tela estreita."""
    linhas = texto.splitlines()
    saida: list[str] = []
    i = 0
    total = len(linhas)

    while i < total:
        if i + 1 < total and "|" in linhas[i] and _RE_TABLE_SEP.match(linhas[i + 1]):
            cabecalhos = _split_linha_tabela(linhas[i])
            i += 2
            linhas_dados: list[list[str]] = []
            while i < total and "|" in linhas[i] and linhas[i].strip():
                linhas_dados.append(_split_linha_tabela(linhas[i]))
                i += 1

            for row in linhas_dados:
                if not row:
                    continue
                if len(cabecalhos) >= 2 and len(row) >= 2:
                    saida.append(f"• **{row[0].strip('* ')}**")
                    for col_idx in range(1, min(len(cabecalhos), len(row))):
                        nome_col = cabecalhos[col_idx].strip("* ")
                        saida.append(f"  - **{nome_col}:** {row[col_idx]}")
                else:
                    saida.append("• " + " — ".join(row))
            saida.append("")
            continue

        saida.append(linhas[i])
        i += 1

    return "\n".join(saida)


def markdown_para_telegram_html(texto: str) -> str:
    """Converte Markdown comum em HTML seguro compatível com o Telegram Bot API."""
    if not texto:
        return ""

    convertido = converter_tabelas_para_lista(texto)
    placeholders: dict[str, str] = {}

    def _guardar_bloco_codigo(match: re.Match[str]) -> str:
        chave = f"\x00CODEBLOCK{len(placeholders)}\x00"
        placeholders[chave] = f"<pre><code>{html.escape(match.group(1).strip(chr(10)), quote=False)}</code></pre>"
        return chave

    convertido = _RE_FENCED_CODE.sub(_guardar_bloco_codigo, convertido)

    def _guardar_inline_codigo(match: re.Match[str]) -> str:
        chave = f"\x00INLINECODE{len(placeholders)}\x00"
        placeholders[chave] = f"<code>{html.escape(match.group(1), quote=False)}</code>"
        return chave

    convertido = _RE_INLINE_CODE.sub(_guardar_inline_codigo, convertido)

    def _guardar_link(match: re.Match[str]) -> str:
        chave = f"\x00LINK{len(placeholders)}\x00"
        label = html.escape(match.group(1), quote=False)
        url = html.escape(match.group(2), quote=True)
        placeholders[chave] = f'<a href="{url}">{label}</a>'
        return chave

    convertido = _RE_LINK.sub(_guardar_link, convertido)
    convertido = html.escape(convertido, quote=False)
    convertido = _RE_HR.sub("", convertido)
    def _formatar_heading(match: re.Match[str]) -> str:
        titulo = re.sub(r"^\*\*(.+)\*\*$", r"\1", match.group(2).strip())
        return f"\n<b>▸ {titulo}</b>"

    convertido = _RE_HEADING.sub(_formatar_heading, convertido)
    convertido = _RE_BULLET.sub(lambda m: ("  " if len(m.group(1)) >= 2 else "") + "• ", convertido)
    convertido = _RE_BOLD.sub(lambda m: f"<b>{m.group(1) or m.group(2)}</b>", convertido)
    convertido = _RE_ITALIC.sub(r"<i>\1</i>", convertido)

    for chave, valor in placeholders.items():
        convertido = convertido.replace(chave, valor)

    return re.sub(r"\n{3,}", "\n\n", convertido).strip()


def dividir_em_blocos(texto: str, limite: int = 3400) -> list[str]:
    """Divide Markdown em blocos sem quebrar cercas ```...``` nem tags HTML."""
    texto_limpo = texto.strip()
    if not texto_limpo:
        return []
    if len(texto_limpo) <= limite:
        return [texto_limpo]

    blocos: list[str] = []
    atual: list[str] = []
    tamanho = 0
    dentro_codigo = False

    for linha in texto_limpo.splitlines():
        eh_fence = linha.strip().startswith("```")
        custo = len(linha) + 1
        if tamanho + custo > limite and atual and not dentro_codigo:
            blocos.append("\n".join(atual).strip())
            atual = []
            tamanho = 0
        atual.append(linha)
        tamanho += custo
        if eh_fence:
            dentro_codigo = not dentro_codigo

    if atual:
        blocos.append("\n".join(atual).strip())
    return [b for b in blocos if b]
