"""Três layouts à vez (24/12/2026): que ficheiro publicar agora. Sem dependências de imagem: é usado pelos envios (ténis e padel)."""
import os

ESTILOS = ("A", "B", "C")


def irmao(fp, e):
    b, x = os.path.splitext(fp)
    return fp if e == "A" else f"{b}.L{e}{x}"


def proximo(pasta, imagem, recentes):
    """(layout, ficheiro) para publicar agora: dos que existem para esta imagem, o que não sai há mais tempo; nunca o do último post.
    recentes = layouts dos posts já publicados, do mais antigo para o mais recente."""
    ha = [e for e in ESTILOS if os.path.exists(os.path.join(pasta, irmao(imagem, e)))]
    if len(ha) < 2:
        return None, imagem
    rec = [r for r in recentes if r in ESTILOS]
    idade = lambda e: rec[::-1].index(e) if e in rec else 99
    e = max(ha, key=lambda e: (idade(e), -ESTILOS.index(e)))
    return e, irmao(imagem, e)


def usados(entradas, quando):
    """Layouts das entradas já publicadas, por ordem de publicação."""
    return [e["layout"] for e in sorted((e for e in entradas if e.get("layout") and e.get("sent") and not e.get("skipped")), key=quando)][-6:]
