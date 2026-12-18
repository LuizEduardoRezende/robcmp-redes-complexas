"""Extrai o grafo de chamadas (função -> função) do código C++ do Robcmp com a libclang.

Nó: função ou método definido em <src> (atributos: label, assinatura, file, module, virtual).
Aresta A -> B, com os atributos:
  - tipo = "chamada": A chama B (CALL_EXPR, incluindo construtores e operadores sobrecarregados);
  - tipo = "virtual": B sobrescreve o método virtual A (modela o despacho dinâmico);
  - tipo = "ambos":   as duas coisas;
  - n_chamadas: número de locais de chamada distintos de B dentro de A.
Ficam de fora: chamadas para fora de <src> (LLVM, STL, TFLM), funções declaradas em <src> mas
definidas só no código gerado pelo flex/bison, membros implícitos gerados pelo compilador
(construtor de cópia etc.) e chamadas recursivas (laços).

Uso: python3 extrair_grafo.py <src> <dir_gerados> <saida.graphml> [-I<dir_tflm> ...]
"""
import ctypes
import multiprocessing
import os
import shutil
import subprocess
import sys
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, as_completed

import clang.cindex as ci
import networkx as nx

FUNC_KINDS = {ci.CursorKind.FUNCTION_DECL, ci.CursorKind.CXX_METHOD, ci.CursorKind.CONSTRUCTOR,
              ci.CursorKind.DESTRUCTOR, ci.CursorKind.FUNCTION_TEMPLATE,
              ci.CursorKind.CONVERSION_FUNCTION}
CLASS_KINDS = {ci.CursorKind.CLASS_DECL, ci.CursorKind.STRUCT_DECL, ci.CursorKind.CLASS_TEMPLATE}


def _cmd(*args):
    return subprocess.run(args, capture_output=True, text=True, check=True).stdout.strip()


def versao_llvm():
    return _cmd("llvm-config", "--version")


def configurar_libclang():
    """Aponta os bindings Python para a libclang da mesma versão do LLVM instalado."""
    if ci.Config.loaded:
        return
    libdir = _cmd("llvm-config", "--libdir")
    major = versao_llvm().split(".")[0]
    for nome in (f"libclang-{major}.so.1", f"libclang-{major}.so", "libclang.so.1", "libclang.so"):
        caminho = os.path.join(libdir, nome)
        if os.path.exists(caminho):
            ci.Config.set_library_file(caminho)
            return
    raise FileNotFoundError(f"libclang não encontrada em {libdir}")


def flags_compilacao():
    """Flags comuns a todos os arquivos: C++17, LLVM (-I/-D) e headers internos do clang."""
    llvm = [f for f in _cmd("llvm-config", "--cxxflags").split() if f.startswith(("-I", "-D"))]
    clang = os.path.join(_cmd("llvm-config", "--bindir"), "clang")
    clang = clang if os.path.exists(clang) else shutil.which("clang")
    recursos = _cmd(clang, "-print-resource-dir")
    return ["-x", "c++", "-std=c++17", "-isystem", os.path.join(recursos, "include"),
            "-ferror-limit=0", *llvm]


def gerar_parsers(src, destino):
    """Reproduz o CMakeLists.txt: concatena LanguageHeader.y com cada gramática e roda o bison."""
    os.makedirs(destino, exist_ok=True)
    for gram, saida in [("Language.y", "Language_gen"), ("LanguageUse.y", "LanguageUse_gen")]:
        y = os.path.join(destino, saida + ".y")
        with open(y, "w") as f:
            for parte in ("LanguageHeader.y", gram):
                with open(os.path.join(src, parte)) as g:
                    f.write(g.read())
        subprocess.run(["bison", "-Wnone", "-d", "-o", os.path.join(destino, saida + ".cpp"), y],
                       check=True, capture_output=True)
    # o bison nomeia o header a partir do .cpp (Language_gen.hpp); o código inclui Language_gen_y.hpp
    os.replace(os.path.join(destino, "Language_gen.hpp"), os.path.join(destino, "Language_gen_y.hpp"))
    return destino


def _overridden(cur):
    """clang_getOverriddenCursors não está exposto nos bindings Python: chamada via ctypes."""
    lib = ci.conf.lib
    fn = lib.clang_getOverriddenCursors
    fn.argtypes = [ci.Cursor, ctypes.POINTER(ctypes.POINTER(ci.Cursor)), ctypes.POINTER(ctypes.c_uint)]
    fn.restype = None
    ptr, n = ctypes.POINTER(ci.Cursor)(), ctypes.c_uint(0)
    fn(cur, ctypes.byref(ptr), ctypes.byref(n))
    res = []
    for i in range(n.value):
        c = ci.Cursor.from_buffer_copy(ptr[i])
        c._tu = cur._tu
        res.append(c)
    if n.value:
        lib.clang_disposeOverriddenCursors.argtypes = [ctypes.POINTER(ci.Cursor)]
        lib.clang_disposeOverriddenCursors(ptr)
    return res


def _template(cur):
    """Especialização de template -> o template de origem (clang_getSpecializedCursorTemplate)."""
    lib = ci.conf.lib
    fn = lib.clang_getSpecializedCursorTemplate
    fn.argtypes = [ci.Cursor]
    fn.restype = ci.Cursor
    t = fn(cur)
    if t is None or t.kind.is_invalid():
        return cur
    t._tu = cur._tu
    return t


def _extrair_arquivo(caminho, src, args):
    """Processa uma unidade de tradução. Devolve nós, arestas por local de chamada e erros."""
    configurar_libclang()
    nos, chamadas, virtuais = {}, set(), set()

    def in_src(cur):
        f = cur.location.file
        return f is not None and os.path.abspath(f.name).startswith(src + os.sep)

    def implicito(cur):
        # membros gerados pelo compilador (cópia, movimento, destrutor) ficam na posição da classe
        p = cur.semantic_parent
        return p is not None and p.kind in CLASS_KINDS and cur.location.line == p.location.line \
            and cur.location.column == p.location.column

    def no(cur, definicao=False):
        canon = cur.canonical
        usr = canon.get_usr()
        if not usr:
            return None
        info = nos.get(usr)
        if info is None:
            p = canon.semantic_parent
            cls = p.spelling if p is not None and p.kind in CLASS_KINDS else ""
            info = nos[usr] = {"label": f"{cls}::{canon.spelling}" if cls else canon.spelling,
                               "assinatura": canon.displayname,
                               "file": os.path.relpath(canon.location.file.name, src),
                               "definida": False, "virtual": False}
        if cur.kind == ci.CursorKind.CXX_METHOD and cur.is_virtual_method():
            info["virtual"] = True
        if definicao and not info["definida"]:
            info.update(definida=True, file=os.path.relpath(cur.location.file.name, src))
        return usr

    def walk(cur, atual):
        for c in cur.get_children():
            prox = atual
            if c.kind in FUNC_KINDS and in_src(c):
                prox = no(c, definicao=c.is_definition()) if c.is_definition() else atual
                if c.kind == ci.CursorKind.CXX_METHOD:  # despacho virtual: base -> sobrescrita
                    for o in _overridden(c):
                        if in_src(o):
                            virtuais.add((no(o), no(c), os.path.relpath(c.location.file.name, src),
                                          c.location.line))
            elif c.kind == ci.CursorKind.CALL_EXPR and atual is not None:
                ref = c.referenced
                if ref is not None and ref.kind == ci.CursorKind.FUNCTION_DECL:
                    ref = _template(ref)
                if ref is not None and ref.kind in FUNC_KINDS and in_src(ref) and not implicito(ref):
                    loc = c.location
                    local = (os.path.relpath(loc.file.name, src) if loc.file else "", loc.line, loc.column)
                    chamadas.add((atual, no(ref), *local))
            walk(c, prox)

    tu = ci.Index.create().parse(caminho, args=args)
    erros = [(d.severity == ci.Diagnostic.Fatal, os.path.basename(str(d.location.file or "")),
              d.location.line, d.spelling) for d in tu.diagnostics if d.severity >= ci.Diagnostic.Error]
    for top in tu.cursor.get_children():  # ignora o que vem dos headers do LLVM/STL
        if in_src(top):
            walk(top, no(top, definicao=True) if top.kind in FUNC_KINDS and top.is_definition() else None)
    return nos, chamadas, virtuais, erros


def extrair(src, gen, extra_includes=None, processos=None, verbose=True):
    """Devolve (G, relatorio). `extra_includes` mapeia arquivo relativo a src -> lista de -I extras."""
    src = os.path.abspath(src)
    extra_includes = extra_includes or {}
    base = flags_compilacao() + [f"-I{src}", f"-I{os.path.abspath(gen)}"]
    arquivos = sorted(os.path.join(d, f) for d, _, fs in os.walk(src) for f in fs if f.endswith(".cpp"))

    nos, chamadas, virtuais, erros = {}, set(), set(), {}
    t0 = time.time()
    # fork: os processos herdam o módulo já importado (funciona também dentro do Jupyter)
    contexto = multiprocessing.get_context("fork")
    with ProcessPoolExecutor(processos or os.cpu_count(), mp_context=contexto) as pool:
        futs = {pool.submit(_extrair_arquivo, a, src, base + extra_includes.get(os.path.relpath(a, src), [])):
                os.path.relpath(a, src) for a in arquivos}
        for i, fut in enumerate(as_completed(futs), 1):
            n, c, v, e = fut.result()
            for usr, info in n.items():
                atual = nos.setdefault(usr, dict(info))
                atual["virtual"] |= info["virtual"]
                if info["definida"] and not atual["definida"]:
                    atual.update(definida=True, file=info["file"])
            chamadas |= c
            virtuais |= v
            if e:
                erros[futs[fut]] = e
            if verbose and (i % 10 == 0 or i == len(arquivos)):
                print(f"  {i:2d}/{len(arquivos)} arquivos analisados ({time.time() - t0:.0f}s)", flush=True)

    # Só entram nós definidos em src, ou métodos virtuais sem corpo (puros), que recebem o despacho.
    validos = {u for u, i in nos.items() if i["definida"] or i["virtual"]}
    descartados = sorted(nos[u]["assinatura"] for u in nos if u not in validos)
    G = nx.DiGraph()
    for u in sorted(validos):
        i = nos[u]
        rel = i["file"]
        G.add_node(u, label=i["label"], assinatura=i["assinatura"], file=rel,
                   module=rel.split(os.sep)[0] if os.sep in rel else "core",
                   virtual=i["virtual"], definida=i["definida"])
    # `local`: primeiro local de chamada (ou a declaração da sobrescrita), para conferir no código
    for a, b, arq, linha, _ in sorted(chamadas):
        if a != b and a in validos and b in validos:
            if G.has_edge(a, b):
                G.edges[a, b]["n_chamadas"] += 1
            else:
                G.add_edge(a, b, tipo="chamada", n_chamadas=1, local=f"{arq}:{linha}")
    for a, b, arq, linha in sorted(virtuais):
        if a != b and a in validos and b in validos:
            if G.has_edge(a, b):
                G.edges[a, b]["tipo"] = "ambos"
            else:
                G.add_edge(a, b, tipo="virtual", n_chamadas=0, local=f"{arq}:{linha}")

    relatorio = {
        "arquivos": [os.path.relpath(a, src) for a in arquivos],
        "erros": erros,
        "n_fatais": sum(f for es in erros.values() for f, *_ in es),
        "n_erros": sum(len(es) for es in erros.values()),
        "tipos_aresta": dict(Counter(d["tipo"] for *_, d in G.edges(data=True))),
        "descartados": descartados,
        "chamadas_recursivas": sum(1 for a, b, *_ in chamadas if a == b),
        "segundos": time.time() - t0,
    }
    return G, relatorio


if __name__ == "__main__":
    src, gen, saida, *inc = sys.argv[1:]
    gerar_parsers(src, gen)
    G, rel = extrair(src, gen, {"tinyml/TfliteModel.cpp": inc} if inc else None)
    nx.write_graphml(G, saida)
    print(f"{G.number_of_nodes()} nós, {G.number_of_edges()} arestas, {rel['tipos_aresta']}, "
          f"{rel['n_erros']} erros ({rel['n_fatais']} fatais), descartados: {rel['descartados']}")
    for arq, es in rel["erros"].items():
        for fatal, f, linha, msg in es[:3]:
            print(f"  {'FATAL' if fatal else 'erro '} {arq}: {f}:{linha} {msg}")
