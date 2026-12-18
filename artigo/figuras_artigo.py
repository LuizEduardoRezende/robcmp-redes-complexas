"""Figuras do artigo, no tamanho da coluna do modelo SBC (15 cm) e sem título embutido.

Roda dentro do kernel do notebook, depois de todas as células (usa grafos, pos, comunidades,
ajustes_xmax, nulo, reais etc.). Quem executa é o gerar_figuras.py.
"""
from pathlib import Path

import matplotlib.pyplot as plt
import networkx as nx
import numpy as np
from scipy.special import zeta

DIR_ART = Path("artigo/figuras")
DIR_ART.mkdir(parents=True, exist_ok=True)
LARGURA = 6.3  # polegadas; a figura entra com \textwidth
plt.rcParams.update({"font.size": 8, "axes.titlesize": 8.5, "legend.fontsize": 7,
                     "savefig.bbox": "tight", "savefig.pad_inches": 0.02})


def br(x, casas=2):
    # número com vírgula decimal, como no texto do artigo
    return f"{x:.{casas}f}".replace(".", ",")


def salvar_art(fig, nome):
    fig.savefig(DIR_ART / f"{nome}.pdf", metadata={"CreationDate": None})
    plt.close(fig)


def desenhar_art(G, ax, cor_no, destacar_tinyml=True):
    nos = [x for x in G if x in pos]
    tam = [2 + 1.1 * G.in_degree(x) for x in nos]
    arestas = [(a, b) for a, b in G.edges() if a in pos and b in pos]
    tml = {x for x in nos if G.nodes[x]["fase"] == "tinyml"}
    fronteira = [(a, b) for a, b in arestas if (a in tml) != (b in tml)]
    normais = list(set(arestas) - set(fronteira))
    nx.draw_networkx_edges(G, pos, edgelist=normais, ax=ax, edge_color="#999999", alpha=0.25,
                           width=0.25, arrows=False)
    if destacar_tinyml and fronteira:
        nx.draw_networkx_edges(G, pos, edgelist=fronteira, ax=ax, edge_color=CORES["tinyml"],
                               alpha=0.4, width=0.35, arrows=False)
    nx.draw_networkx_nodes(G, pos, nodelist=nos, node_color=[cor_no(x) for x in nos], node_size=tam,
                           ax=ax, linewidths=0.15, edgecolors="white")
    ax.margins(0.01)
    ax.axis("off")


def legenda_fases_fig(fig, ncol=8):
    alcas = [plt.Line2D([], [], marker="o", ls="", color=CORES[f], ms=4, label=f) for f in FASES]
    fig.legend(handles=alcas, loc="lower center", ncol=ncol, frameon=False, handletextpad=0.1,
               columnspacing=0.9, bbox_to_anchor=(0.5, -0.02))


# Figura 1: grafo antes × depois, por fase
fig, eixos = plt.subplots(1, 2, figsize=(LARGURA, 4.0))
for ax, (v, G) in zip(eixos, grafos.items()):
    desenhar_art(G, ax, lambda x, G=G: CORES[G.nodes[x]["fase"]])
    ax.set_title(f"{v} ({VERSOES[v][:7]}): {G.number_of_nodes()} funções, {G.number_of_edges()} arestas")
legenda_fases_fig(fig)
fig.tight_layout(rect=(0, 0.05, 1, 1))
salvar_art(fig, "grafo_completo")

# Figura 2: distribuição do grau de entrada (versão depois), no estilo do slide da apresentação
import matplotlib.ticker as mt

x = np.array([k for _, k in grafos["depois"].in_degree() if k > 0])
faixas = [(1, 1), (2, 2), (3, 5), (6, 10), (11, 20), (21, 40), (41, int(x.max()))]
contagens = [int(((x >= a) & (x <= b)).sum()) for a, b in faixas]
rotulos_faixa = [str(a) if a == b else f"{a}–{b}" for a, b in faixas]
hubs = sorted(grafos["depois"].in_degree(), key=lambda t: -t[1])[:contagens[-1]]

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(LARGURA, 3.1), gridspec_kw={"width_ratios": [1, 1.15]})
cores_barra = ["#0067A5"] * (len(faixas) - 1) + ["#D62728"]
barras = ax1.bar(range(len(faixas)), contagens, color=cores_barra, width=0.7)
for b, c in zip(barras, contagens):
    ax1.text(b.get_x() + b.get_width() / 2, c + 6, str(c), ha="center", va="bottom", fontsize=7.5, fontweight="bold")
ax1.set_xticks(range(len(faixas)), rotulos_faixa, fontsize=6.8)
ax1.set_xlabel("número de chamadores")
ax1.set_ylabel("número de funções")
ax1.set_ylim(0, max(contagens) * 1.12)
nomes_hubs = ", ".join(grafos["depois"].nodes[n]["label"] for n, _ in hubs)
ax1.annotate(nomes_hubs.replace(", ", ",\n"), xy=(len(faixas) - 1, contagens[-1] + 30), xytext=(len(faixas) - 2.4, 170),
             fontsize=6.5, color="#B3202A", ha="center",
             arrowprops={"arrowstyle": "->", "color": "#B3202A", "lw": 0.8})
ax1.spines[["top", "right"]].set_visible(False)

fit_todos = ajustes["depois", "entrada"]
fit30 = ajustes_xmax["depois", "entrada", XMAX_FIG]
a30 = fit30.power_law.alpha
corte = 1 / fit_todos.truncated_power_law.Lambda
k, p = ccdf(x)
acima = (x > XMAX_FIG).mean()
kk = np.arange(1, XMAX_FIG + 1)
modelo30 = acima + (1 - acima) * (zeta(a30, kk) - zeta(a30, XMAX_FIG + 1)) / (zeta(a30, 1) - zeta(a30, XMAX_FIG + 1))
kt = np.arange(1, int(x.max()) + 1)
ax2.axvspan(XMAX_FIG, 70, color="#BBBBBB", alpha=0.35, lw=0, label=f"fora do ajuste (k > {XMAX_FIG})")
ax2.loglog(k, 100 * p, "o", color="#0067A5", ms=3.5, label="dados do Robcmp", zorder=3)
ax2.loglog(kk, 100 * modelo30, color="#D62728", lw=1.8, label=f"lei de potência, ajuste em k ≤ {XMAX_FIG} (α = {br(a30)})")
ax2.loglog(kt, 100 * fit_todos.truncated_power_law.ccdf(kt), color="#008856", lw=1.4,
           label="lei de potência truncada (todos os graus)")
ax2.loglog(kt, 100 * fit_todos.exponential.ccdf(kt), color="#7F4F24", ls="-.", lw=1.4, label="exponencial (cauda leve)")
ax2.axvline(corte, color="#008856", ls=":", lw=1.2)
ax2.text(corte * 0.97, 55, f"1/λ ≈ {corte:.0f}", color="#008856", fontsize=6.5, ha="right")
ax2.set_xlim(0.85, 70)
ax2.set_ylim(0.1, 130)
ax2.set_xticks([1, 2, 5, 10, 20, 30, 50])
ax2.xaxis.set_major_formatter(mt.FormatStrFormatter("%d"))
ax2.xaxis.set_minor_formatter(mt.NullFormatter())
ax2.yaxis.set_major_formatter(mt.FuncFormatter(lambda v, _: f"{v:g}%".replace(".", ",")))
ax2.set_xlabel("número de chamadores (k)")
ax2.set_ylabel("% das funções com k ou mais chamadores")
ax2.legend(loc="lower left", frameon=False, fontsize=6.3)
ax2.spines[["top", "right"]].set_visible(False)
fig.tight_layout()
salvar_art(fig, "distribuicao_grau_entrada")

# Figura 3: isolamento do TinyML × modelos nulos, no estilo do slide da apresentação
paineis = [("arestas internas ao TinyML", "Arestas internas ao TinyML"),
           ("arestas restante → TinyML", "Arestas que chegam ao TinyML"),
           ("arestas TinyML → restante", "Arestas que saem do TinyML")]
fig, eixos = plt.subplots(1, 3, figsize=(LARGURA, 3.4))
for ax, (met, titulo) in zip(eixos, paineis):
    for modelo, cor in (("Erdős–Rényi", "#A0A0A0"), ("configuração", "#0067A5")):
        r = nulo[(nulo["versão"] == "depois") & (nulo["modelo"] == modelo)][met]
        ax.hist(r, bins=30, color=cor, alpha=0.9)
    real = reais["depois"][met]
    media = nulo[(nulo["versão"] == "depois") & (nulo["modelo"] == "configuração")][met].mean()
    razao = real / media
    texto = (f"{br(razao, 1)}× mais" if razao > 1 else f"{1 / razao:.0f}× menos" if razao < 0.2
             else f"{br(razao, 2)}×")
    ax.axvline(real, color="#D62728", lw=2)
    esquerda = real < np.mean(ax.get_xlim())
    ax.text(real, 0.97, " real " if esquerda else "real ", transform=ax.get_xaxis_transform(), color="#D62728",
            fontweight="bold", fontsize=7.5, ha="left" if esquerda else "right", va="top")
    ax.set_title(f"{titulo}\nreal {real:.0f} · acaso ≈ {media:.0f} → {texto}", fontsize=7.4)
    ax.set_xlabel("número de arestas")
    ax.spines[["top", "right"]].set_visible(False)
eixos[0].set_ylabel("réplicas")
alcas = [plt.Rectangle((0, 0), 1, 1, color="#0067A5"), plt.Rectangle((0, 0), 1, 1, color="#A0A0A0"),
         plt.Line2D([], [], color="#D62728", lw=2)]
fig.legend(alcas, ["1.000 redes com os mesmos graus (modelo de configuração)", "1.000 redes Erdős–Rényi",
                   "valor real do Robcmp"], loc="lower center", ncol=3, frameon=False, fontsize=6.8,
           bbox_to_anchor=(0.5, -0.02))
fig.tight_layout(rect=(0, 0.06, 1, 1))
salvar_art(fig, "modelo_nulo_tinyml")

# Figura 4: fases × comunidades de Louvain (versão depois), comunidades rotuladas no centroide
G = grafos["depois"]
U, part, rot = comunidades["depois"]
cores = cores_por_versao["depois"]
fig, eixos = plt.subplots(1, 2, figsize=(LARGURA, 4.0))
desenhar_art(G, eixos[0], lambda x: CORES[G.nodes[x]["fase"]])
eixos[0].set_title("fases do compilador")
desenhar_art(G, eixos[1], lambda x: cores[rot[x]] if x in rot else CINZA, destacar_tinyml=False)
eixos[1].set_title(f"{len(part)} comunidades de Louvain (Q = {br(nx.community.modularity(U, part))})")
for i, c in enumerate(part):
    if len(c) >= 10:
        cx, cy = np.median([pos[x] for x in c], axis=0)
        eixos[1].text(cx, cy, f"C{i + 1}", fontsize=6.5, fontweight="bold", ha="center", va="center",
                      bbox={"fc": "white", "ec": cores[i], "lw": 0.8, "alpha": 0.75, "pad": 0.8})
legenda_fases_fig(fig)
fig.tight_layout(rect=(0, 0.05, 1, 1))
salvar_art(fig, "grafo_fases_x_comunidades")

print(sorted(p.name for p in DIR_ART.iterdir()))
