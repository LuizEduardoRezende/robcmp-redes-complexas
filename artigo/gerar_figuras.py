"""Executa o notebook (sem gravá-lo) e, no fim, o figuras_artigo.py, que salva as figuras do artigo.

Uso, a partir da pasta do projeto:  .venv/bin/python artigo/gerar_figuras.py
"""
import nbformat
from nbclient import NotebookClient

nb = nbformat.read("robcmp_redes_complexas.ipynb", 4)
nb.cells.append(nbformat.v4.new_code_cell("%run -i artigo/figuras_artigo.py"))
NotebookClient(nb, timeout=3600, kernel_name="python3", resources={"metadata": {"path": "."}}).execute()
for o in nb.cells[-1].outputs:
    print(o.get("text", ""))
