"""Detecção de capítulos e montagem do plano de episódios."""
from __future__ import annotations

import re

from .util import (Capitulo, EP_MAX, EP_MIN, Livro, PALAVRAS_POR_MINUTO, Registro,
                   minutos_txt)

RE_TITULO = re.compile(
    r"^(cap[íi]tulo\s+[\divxlcdm]+|[ivxlcdm]+\s*[-–—.]?\s*$|parte\s+[\divxlcdm]+|"
    r"prólogo|prologo|pref[áa]cio|introdu[çc][ãa]o|ep[íi]logo|conclus[ãa]o|"
    r"agradecimentos|posf[áa]cio|ap[êe]ndice)\b",
    re.I)


def _do_sumario(livro: Livro) -> list[Capitulo] | None:
    """Usa o sumário embutido do PDF/EPUB, quando confiável."""
    toc = getattr(livro, "toc", []) or []
    if len(toc) < 3:
        return None
    nivel = min(n for n, _, _ in toc)
    entradas = [(t, p) for n, t, p in toc if n == nivel]
    if len(entradas) < 3:
        return None
    # páginas do sumário são 1-based
    paginas = livro.paginas
    caps = []
    for i, (titulo, pag) in enumerate(entradas):
        ini = max(0, int(pag) - 1)
        fim = int(entradas[i + 1][1]) - 1 if i + 1 < len(entradas) else len(paginas)
        texto = "\n\n".join(paginas[ini:fim]).strip()
        if len(texto.split()) < 30:          # capa, dedicatória vazia, etc.
            continue
        caps.append(Capitulo(titulo=titulo.strip(), texto=texto, pagina=ini + 1))
    return caps or None


def _por_titulos(livro: Livro) -> list[Capitulo] | None:
    """Varre o texto procurando linhas de título de capítulo."""
    texto = "\n\n".join(livro.paginas)
    paras = [p for p in texto.split("\n\n") if p.strip()]
    marcas: list[int] = []
    for i, p in enumerate(paras):
        linha = p.strip().split("\n")[0]
        if len(linha) <= 80 and RE_TITULO.match(linha):
            marcas.append(i)
    if len(marcas) < 3:
        return None
    caps = []
    for j, i in enumerate(marcas):
        fim = marcas[j + 1] if j + 1 < len(marcas) else len(paras)
        corpo = "\n\n".join(paras[i:fim]).strip()
        if len(corpo.split()) < 50:
            continue
        caps.append(Capitulo(titulo=paras[i].strip().split("\n")[0][:80], texto=corpo))
    return caps or None


def _por_tamanho(livro: Livro, alvo_min: int = 75) -> list[Capitulo]:
    """Último recurso: corta em blocos de ~alvo_min minutos, em fim de parágrafo."""
    texto = "\n\n".join(livro.paginas)
    paras = [p for p in texto.split("\n\n") if p.strip()]
    alvo_palavras = alvo_min * PALAVRAS_POR_MINUTO
    caps, atual, cont, n = [], [], 0, 1
    for p in paras:
        atual.append(p)
        cont += len(p.split())
        if cont >= alvo_palavras:
            caps.append(Capitulo(titulo=f"Parte {n}", texto="\n\n".join(atual)))
            atual, cont, n = [], 0, n + 1
    if atual:
        caps.append(Capitulo(titulo=f"Parte {n}", texto="\n\n".join(atual)))
    return caps


def detectar(livro: Livro, log: Registro) -> list[Capitulo]:
    for nome, fn in (("sumário do arquivo", _do_sumario),
                     ("títulos no texto", _por_titulos)):
        caps = fn(livro)
        if caps:
            log(f"  capítulos detectados por {nome}: {len(caps)}")
            livro.avisos.append(f"capítulos por {nome}")
            return caps
    log("  sem sumário utilizável: dividindo por tamanho")
    livro.avisos.append("capítulos por tamanho (sem sumário)")
    return _por_tamanho(livro)


def _dividir(cap: Capitulo, partes: int) -> list[Capitulo]:
    paras = [p for p in cap.texto.split("\n\n") if p.strip()]
    alvo = max(1, len(cap.texto.split()) // partes)
    pedacos, atual, cont = [], [], 0
    for p in paras:
        atual.append(p)
        cont += len(p.split())
        if cont >= alvo and len(pedacos) < partes - 1:
            pedacos.append("\n\n".join(atual))
            atual, cont = [], 0
    if atual:
        pedacos.append("\n\n".join(atual))
    return [Capitulo(titulo=cap.titulo, texto=t, pagina=cap.pagina,
                     parte=i + 1, partes=len(pedacos))
            for i, t in enumerate(pedacos)]


def planejar(capitulos: list[Capitulo], log: Registro,
             ep_min: int = EP_MIN, ep_max: int = EP_MAX) -> list[Capitulo]:
    """Junta capítulos curtos e divide os longos para caber em [ep_min, ep_max]."""
    # 1) divide os que estouram o teto
    etapa: list[Capitulo] = []
    for c in capitulos:
        if c.minutos > ep_max:
            n = int(c.minutos // ep_max) + 1
            partes = _dividir(c, n)
            log(f"  '{c.titulo[:40]}' ({minutos_txt(c.minutos)}) dividido em {len(partes)} partes")
            etapa.extend(partes)
        else:
            etapa.append(c)

    # 2) junta os que ficam abaixo do piso — só curto com curto, nunca com capítulo inteiro
    final: list[Capitulo] = []
    for c in etapa:
        if final and final[-1].minutos < 25 and c.minutos < 25 and \
                final[-1].minutos + c.minutos <= ep_max and final[-1].partes == 1:
            ant = final[-1]
            ant.texto = ant.texto + "\n\n" + c.texto
            ant.titulo = f"{ant.titulo} + {c.titulo}"
        else:
            final.append(c)

    for i, c in enumerate(final, 1):
        c.ordem = i
    return final


def tabela(capitulos: list[Capitulo]) -> list[dict]:
    return [{"ordem": c.ordem, "titulo": c.titulo, "palavras": c.palavras,
             "minutos": round(c.minutos, 1), "duracao": minutos_txt(c.minutos),
             "arquivo": c.nome_arquivo} for c in capitulos]
