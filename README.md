# O compilador Robcmp como rede complexa

[![Abrir no Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/LuizEduardoRezende/robcmp-redes-complexas/blob/main/robcmp_redes_complexas.ipynb)

Análise do código-fonte do compilador [Robcmp](https://github.com/LuizEduardoRezende/robcmp) como um **grafo de chamadas dirigido**, antes e depois da integração nativa de modelos TinyML na *Robotics Language* (RL).

- **Nó:** uma função ou método definido em `src/`.
- **Aresta A → B:** A chama B, ou B sobrescreve o método virtual A (despacho dinâmico).

**Pergunta de pesquisa:** *a integração nativa do TinyML preservou a organização estrutural do compilador Robcmp?*

Trabalho da disciplina PPGCC0012 – Modelagem de Redes e Sistemas Complexos (PPGCC/UFJ, 2026-2), base do artigo *Estender sem reestruturar: uma análise de redes complexas da integração nativa de TinyML no compilador Robcmp*.

## Principais resultados

| | antes (`efad4af`) | depois (`9683ba3`) |
|---|---|---|
| funções (nós) | 666 | 756 (86 TinyML) |
| chamadas (arestas) | 1.506 | 1.817 |
| modularidade de Louvain (melhor partição) | 0,532 | 0,530 |

- **Acoplamento em sentido único.** Só 14 arestas levam do compilador ao TinyML, contra 154 no sentido contrário e 137 internas.
- **Isolamento além do acaso.** Em 1.000 redes aleatórias que preservam os graus de cada função, o TinyML teria cerca de 24 arestas internas e 127 de entrada: o real tem 5,7 vezes mais arestas internas e 9 vezes menos de entrada (z ≈ 26).
- **Núcleo preservado.** Nenhuma função ou chamada do compilador original foi removida; os rankings de centralidade se mantêm (Spearman ≥ 0,98), e nenhuma função TinyML está entre as 20 mais centrais por PageRank.
- **Arquitetura seguida.** O TinyML se dividiu entre as comunidades da análise semântica e da geração de código, mais um leitor de modelos autocontido.
- **Cauda pesada.** O grau de entrada é compatível com uma lei de potência (α ≈ 1,9) até k ≈ 30, com um corte de tamanho finito nos maiores hubs.

## Conteúdo

| Caminho | O que é |
|---|---|
| `robcmp_redes_complexas.ipynb` | Notebook com toda a análise: extração, caracterização, centralidade, comunidades, modelo nulo e comparação antes × depois |
| `extrair_grafo.py` | Extração do grafo de chamadas com a libclang (também gravado pelo próprio notebook) |
| `grafos/` | Grafos das duas versões em GraphML, relatórios da extração e réplicas do modelo nulo (`modelo_nulo.csv`) |
| `figuras/` | Figuras geradas pelo notebook (PNG e PDF) |
| `requirements.txt` | Pacotes Python e as versões usadas |
| `artigo/` | Artigo no modelo da SBC: fonte LaTeX (`artigo.tex`, `referencias.bib`), PDF compilado (`artigo.pdf`) e as figuras do artigo, geradas por `gerar_figuras.py` |

Cada nó dos arquivos GraphML tem os atributos `label`, `assinatura`, `file`, `module`, `fase`, `comunidade`, `virtual` e `definida`; cada aresta tem `tipo` (`chamada`, `virtual` ou `ambos`), `n_chamadas` e `local`. Os arquivos podem ser abertos no NetworkX, no Gephi ou no Cytoscape.

## Como executar

**No Google Colab:** use o botão acima e escolha *Ambiente de execução › Executar tudo*. A primeira célula de código baixa este repositório e trabalha dentro dele.

**Localmente** (Python 3.12):

```bash
python -m venv .venv
.venv/bin/pip install -r requirements.txt jupyter
.venv/bin/jupyter notebook robcmp_redes_complexas.ipynb
```

Com os grafos e as réplicas já incluídos em `grafos/`, o notebook roda do início ao fim em poucos minutos e não precisa do LLVM. O código do Robcmp é clonado de forma parcial para a validação da extração e para mostrar os trechos de código citados.

Os parâmetros ficam na primeira célula de código:

- `REEXTRAIR = True` refaz a extração dos grafos. Exige o LLVM 20 (`clang-20`, `llvm-20-dev`, `libclang-20-dev`) e o `bison`; no Colab, eles são instalados automaticamente a partir de [apt.llvm.org](https://apt.llvm.org). Leva alguns minutos por versão.
- `REFAZER_MODELO_NULO = True` refaz as 1.000 réplicas de cada modelo nulo (cerca de 25 minutos).

Todas as etapas aleatórias (layouts, Louvain e modelo nulo) usam a semente fixa `SEMENTE = 42`.

## Artigo

O PDF está em [`artigo/artigo.pdf`](artigo/artigo.pdf). Para compilar a partir do fonte:

```bash
cd artigo && latexmk -pdf artigo.tex
```

As figuras do artigo (`artigo/figuras/`) têm o tamanho da coluna do modelo da SBC. Para gerá-las de novo, a partir da raiz do repositório: `.venv/bin/python artigo/gerar_figuras.py`, que executa o notebook e, no fim, o `artigo/figuras_artigo.py`.

## Versões analisadas

| Versão | Commit | Data | Descrição |
|---|---|---|---|
| antes | [`efad4af`](https://github.com/LuizEduardoRezende/robcmp/commit/efad4af51e69711751dac26a3327b3b50e9b4b9a) | 14/09/2026 | pai do primeiro commit TinyML |
| depois | [`9683ba3`](https://github.com/LuizEduardoRezende/robcmp/commit/9683ba39b48459600d35f9e6c97d3a4d0fcb27e5) | 16/11/2026 | último commit do branch `mestrado/tflm-native` no momento da análise |

## Autor

Luiz Eduardo Rezende Moraes, Programa de Pós-Graduação em Ciência da Computação, Universidade Federal de Jataí (UFJ).
