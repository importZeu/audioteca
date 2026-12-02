"""Transforma um arquivo/pasta em texto por página. PDF, EPUB, TXT e fotos (via Umi-OCR)."""
from __future__ import annotations

import html
import re
import shutil
import subprocess
import zipfile
from pathlib import Path

import pymupdf

from .util import (ARQUIVO, EXT_IMAGEM, Livro, PROCESSANDO, Registro,
                   titulo_de_arquivo)

MIN_CHARS_PAGINA = 120          # abaixo disso a página "não tem texto de verdade"
UMI = Path(r"C:\Users\pc\Downloads\Umi-OCR_Rapid_v2.1.3\Umi-OCR.exe")


# --------------------------------------------------------------------------- PDF
def _paragrafos_pdf(doc, log: Registro) -> list[list[str]]:
    paginas = []
    for pag in doc:
        paras = []
        for b in pag.get_text("blocks"):
            t = (b[4] or "").strip()
            if t:
                paras.append(t)
        paginas.append(paras)
    return paginas


def _carregar_pdf(caminho: Path, log: Registro) -> Livro:
    doc = pymupdf.open(str(caminho))
    titulo, autor = titulo_de_arquivo(caminho.name)
    meta = doc.metadata or {}
    titulo = (meta.get("title") or "").strip() or titulo
    autor = (meta.get("author") or "").strip() or autor

    brutas = _paragrafos_pdf(doc, log)
    toc = doc.get_toc() or []
    total_chars = sum(len(" ".join(p)) for p in brutas)
    doc.close()

    livro = Livro(caminho=caminho, titulo=titulo, autor=autor, toc=toc)
    por_pagina = total_chars / max(1, len(brutas))
    if por_pagina < MIN_CHARS_PAGINA:
        livro.precisa_ocr = True
        livro.origem = "sem camada de texto"
        livro.avisos.append(
            f"média de {por_pagina:.0f} caracteres por página: o PDF parece ser só imagem. "
            "Rode o OCR do Umi antes (veja docs/01-ocr-umi.md).")
    livro.paginas = ["\n\n".join(p) for p in brutas]
    return livro


# -------------------------------------------------------------------------- EPUB
class _HTMLTexto(html.parser.HTMLParser if False else object):
    pass


def _texto_html(dados: str) -> list[str]:
    """Extrai parágrafos de um XHTML, sem dependências externas."""
    dados = re.sub(r"(?is)<(script|style|head).*?</\1>", " ", dados)
    dados = re.sub(r"(?i)<br\s*/?>", "\n", dados)
    dados = re.sub(r"(?i)</(p|div|h[1-6]|li|blockquote|section)>", "\n\n", dados)
    dados = re.sub(r"(?s)<[^>]+>", " ", dados)
    dados = html.unescape(dados)
    paras = []
    for bloco in re.split(r"\n\s*\n", dados):
        t = re.sub(r"\s+", " ", bloco).strip()
        if t:
            paras.append(t)
    return paras


def _carregar_epub(caminho: Path, log: Registro) -> Livro:
    titulo, autor = titulo_de_arquivo(caminho.name)
    paginas: list[str] = []
    toc: list[list] = []
    with zipfile.ZipFile(caminho) as z:
        nomes = z.namelist()
        opf = next((n for n in nomes if n.lower().endswith(".opf")), None)
        if not opf:
            raise ValueError("EPUB sem arquivo .opf")
        raiz = str(Path(opf).parent)
        conteudo = z.read(opf).decode("utf-8", "replace")

        m = re.search(r"(?is)<dc:title[^>]*>(.*?)</dc:title>", conteudo)
        if m:
            titulo = html.unescape(re.sub(r"<[^>]+>", "", m.group(1))).strip() or titulo
        m = re.search(r"(?is)<dc:creator[^>]*>(.*?)</dc:creator>", conteudo)
        if m:
            autor = html.unescape(re.sub(r"<[^>]+>", "", m.group(1))).strip() or autor

        spine = re.findall(r'(?is)<itemref[^>]*idref="([^"]+)"', conteudo)
        manifest = dict(re.findall(r'(?is)<item[^>]*id="([^"]+)"[^>]*href="([^"]+)"',
                                   conteudo))
        manifest.update({k: v for v, k in re.findall(
            r'(?is)<item[^>]*href="([^"]+)"[^>]*id="([^"]+)"', conteudo)})

        for i, idref in enumerate(spine, 1):
            href = manifest.get(idref)
            if not href:
                continue
            alvo = f"{raiz}/{href}" if raiz else href
            if alvo not in nomes:
                continue
            paras = _texto_html(z.read(alvo).decode("utf-8", "replace"))
            if not paras:
                continue
            # cada documento do spine vira uma "página" (preserva noção de capítulo)
            titulo_cap = paras[0] if len(paras[0]) < 90 else ""
            paginas.append("\n\n".join(paras))
            toc.append([1, titulo_cap or f"Seção {i}", i])
    livro = Livro(caminho=caminho, titulo=titulo, autor=autor, toc=toc)
    livro.paginas = paginas
    livro.origem = "epub"
    return livro


# ---------------------------------------------------------------------- texto puro
def _carregar_txt(caminho: Path, log: Registro) -> Livro:
    titulo, autor = titulo_de_arquivo(caminho.name)
    bruto = caminho.read_text(encoding="utf-8", errors="replace")
    paras = [re.sub(r"\s+", " ", p).strip() for p in re.split(r"\n\s*\n", bruto)]
    livro = Livro(caminho=caminho, titulo=titulo, autor=autor)
    # quebra em blocos de ~2500 palavras para ter "páginas"
    paginas, atual, cont = [], [], 0
    for p in paras:
        atual.append(p)
        cont += len(p.split())
        if cont > 2500:
            paginas.append("\n\n".join(atual))
            atual, cont = [], 0
    if atual:
        paginas.append("\n\n".join(atual))
    livro.paginas = paginas
    livro.origem = "txt"
    return livro


# --------------------------------------------------------------- fotos via Umi-OCR
def ocr_com_umi(pasta: Path, log: Registro) -> str:
    """Roda o Umi-OCR por linha de comando numa pasta de imagens e devolve o texto.

    Requisitos: a aba "OCR de captura" do Umi precisa estar com o modelo
    Português selecionado e o serviço HTTP ligado (é o padrão).
    """
    if not UMI.exists():
        raise FileNotFoundError(f"Umi-OCR não encontrado em {UMI}")
    destino = PROCESSANDO / f"ocr_{pasta.name}.txt"
    destino.parent.mkdir(parents=True, exist_ok=True)
    if destino.exists():
        destino.unlink()
    log(f"  OCR do Umi em {pasta.name} ...")
    r = subprocess.run([str(UMI), "--path", str(pasta), "--output", str(destino)],
                       capture_output=True, text=True)
    if not destino.exists():
        raise RuntimeError("Umi não gerou saída. Ele está aberto? O serviço HTTP "
                           f"está ligado?\n{r.stdout}\n{r.stderr}")
    return destino.read_text(encoding="utf-8", errors="replace")


def _carregar_pasta(caminho: Path, log: Registro) -> Livro:
    titulo, autor = titulo_de_arquivo(caminho.name)
    texto = ocr_com_umi(caminho, log)
    livro = Livro(caminho=caminho, titulo=titulo, autor=autor)
    livro.origem = "ocr (Umi)"
    livro.paginas = [texto]
    return livro


# ---------------------------------------------------------------------------- API
def carregar(caminho: Path, log: Registro) -> Livro:
    ext = caminho.suffix.lower()
    if caminho.is_dir():
        return _carregar_pasta(caminho, log)
    if ext == ".pdf":
        return _carregar_pdf(caminho, log)
    if ext == ".epub":
        return _carregar_epub(caminho, log)
    if ext in {".txt", ".md"}:
        return _carregar_txt(caminho, log)
    if ext in EXT_IMAGEM:
        return _carregar_pasta(caminho.parent, log)
    raise ValueError(f"formato não suportado: {ext}")


def arquivar(livro: Livro, log: Registro) -> None:
    """Move a fonte para 4-arquivo, mantendo o nome."""
    destino = ARQUIVO / livro.caminho.name
    if destino.exists():
        destino = ARQUIVO / f"{slug_unico(destino)}"
    try:
        shutil.move(str(livro.caminho), str(destino))
        log(f"  fonte arquivada em 4-arquivo/{destino.name}")
    except Exception as e:
        log(f"  (não movi a fonte: {e})")


def slug_unico(p: Path) -> str:
    n = 1
    while p.exists():
        p = p.with_name(f"{p.stem}-{n}{p.suffix}")
        n += 1
    return p.name
