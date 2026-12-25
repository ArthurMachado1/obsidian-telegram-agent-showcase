"""Testes executáveis de demonstração do showcase (formatação HTML + PR Guard)."""

from __future__ import annotations

import subprocess
from pathlib import Path

from demo.pr_guard_validator import analisar_mudancas, aplicar_invariantes_seguranca
from demo.telegram_html_formatter import dividir_em_blocos, markdown_para_telegram_html


def _init_demo_repo(path: Path) -> None:
    subprocess.run(["git", "init", "-b", "main", str(path)], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(path), "config", "user.name", "Demo"], check=True)
    subprocess.run(["git", "-C", str(path), "config", "user.email", "demo@example.local"], check=True)
    (path / "00-inbox").mkdir(parents=True)
    (path / "00-VAULT-HOME.md").write_text("# Home\n", encoding="utf-8")
    nota = "---\ntags:\n  - demo\n---\n\n# Nota\n" + "\n".join(f"- Item {i}" for i in range(1, 21)) + "\n"
    (path / "00-inbox" / "nota.md").write_text(nota, encoding="utf-8")
    subprocess.run(["git", "-C", str(path), "add", "."], check=True)
    subprocess.run(["git", "-C", str(path), "commit", "-m", "base"], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(path), "checkout", "-b", "bot/demo"], check=True, capture_output=True)


def test_converte_markdown_com_tabela_e_codigo_para_telegram_html() -> None:
    md = (
        "### Comparativo\n---\n"
        "| Recurso | Opção A | Opção B |\n"
        "| :--- | :--- | :--- |\n"
        "| **Fluxo** | Linear (`Chain`) | Cíclico (`Graph`) |\n\n"
        "```python\nif x < 10 and y > 0:\n    z = '**literal**'\n```"
    )
    out = markdown_para_telegram_html(md)
    assert "###" not in out
    assert "---" not in out
    assert "| :--- |" not in out
    assert "<b>▸ Comparativo</b>" in out
    assert "<code>Chain</code>" in out
    assert "<pre><code>if x &lt; 10 and y &gt; 0:\n    z = '**literal**'</code></pre>" in out


def test_dividir_em_blocos_preserva_blocos_de_codigo() -> None:
    bloco_codigo = "```python\n" + "\n".join(f"n_{i} = {i}" for i in range(35)) + "\n```"
    blocos = dividir_em_blocos(("Parágrafo de exemplo.\n\n" * 12) + bloco_codigo + "\n\nConclusão.", limite=250)
    assert len(blocos) >= 2
    assert all(b.count("```") % 2 == 0 for b in blocos)


def test_pr_guard_soft_flag_e_hard_blocks(tmp_path: Path) -> None:
    _init_demo_repo(tmp_path)

    # 1. Remoção >15% gera Soft Flag sem Hard Block
    (tmp_path / "00-inbox" / "nota.md").write_text(
        "---\ntags:\n  - demo\n---\n\n# Nota\n" + "\n".join(f"- Item {i}" for i in range(1, 10)) + "\n",
        encoding="utf-8",
    )
    subprocess.run(["git", "-C", str(tmp_path), "add", "."], check=True)
    subprocess.run(["git", "-C", str(tmp_path), "commit", "-m", "limpeza"], check=True, capture_output=True)

    res = analisar_mudancas(tmp_path, "main", "HEAD")
    assert res["aprovado_gate1"] is True
    assert res["flag_remocao_grande"] is True

    # 2. Invariante força revisão humana mesmo se Judge esquecer
    veredito = aplicar_invariantes_seguranca(
        {"aprovado": True, "requer_revisao_humana": False, "resumo": "OK", "motivo": "Pedido explícito"},
        res,
    )
    assert veredito["requer_revisao_humana"] is True

    # 3. Editar READ_ONLY dispara Hard Block imediato
    (tmp_path / "00-VAULT-HOME.md").write_text("# Alterado\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(tmp_path), "add", "."], check=True)
    subprocess.run(["git", "-C", str(tmp_path), "commit", "-m", "readonly"], check=True, capture_output=True)
    res_block = analisar_mudancas(tmp_path, "main", "HEAD")
    assert res_block["aprovado_gate1"] is False
    assert any("READ_ONLY" in b for b in res_block["hard_blocks"])
