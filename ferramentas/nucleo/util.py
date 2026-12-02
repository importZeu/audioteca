"""Caminhos, registro e utilidades comuns da Audioteca."""
from __future__ import annotations

import json
import os
import re
import sys
import unicodedata
from dataclasses import dataclass, field, asdict
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]      # .../Audioteca (nucleo -> ferramentas -> RAIZ)
ENTRADA = RAIZ / "1-entrada"
PROCESSANDO = RAIZ / "2-processando"
SAIDA = RAIZ / "3-saida"
ARQUIVO = RAIZ / "4-arquivo"
DOCS = RAIZ / "docs"
FERRAMENTAS = RAIZ / "ferramentas"

EXT_IMAGEM = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"}
EXT_LIVRO = {".pdf", ".epub", ".txt", ".md", ".mobi", ".azw3"}

PALAVRAS_POR_MINUTO = 140          # medido: ~145 wpm em prosa, voz AntonioNeural a -4%
EP_MIN, EP_MAX = 45, 120           # faixa alvo de duração de um episódio (min)


def agora() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M")


def slug(t: str, limite: int = 60) -> str:
    """Nome de pasta seguro a partir de um título."""
    t = unicodedata.normalize("NFKD", t)
    t = "".join(c for c in t if not unicodedata.combining(c))
    t = re.sub(r"[^\w\s.-]", "", t)
    t = re.sub(r"[\s_]+", "-", t).strip("-.")
    if len(t) > limite:                     # corta em fim de palavra
        t = t[:limite].rsplit("-", 1)[0]
    return t or "livro"


class Registro:
    """Log que vai para o console e para o laudo do livro."""

    def __init__(self):
        self.linhas: list[str] = []

    def __call__(self, msg: str = "") -> None:
        print(msg, flush=True)
        self.linhas.append(msg)

    def salvar(self, destino: Path) -> None:
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text("\n".join(self.linhas) + "\n", encoding="utf-8")


def ler_json(p: Path, padrao=None):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return padrao if padrao is not None else {}


def gravar_json(p: Path, dados) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")


@dataclass
class Capitulo:
    titulo: str
    texto: str
    pagina: int = 0
    parte: int = 1
    partes: int = 1

    @property
    def palavras(self) -> int:
        return len(self.texto.split())

    @property
    def minutos(self) -> float:
        return self.palavras / PALAVRAS_POR_MINUTO

    @property
    def nome_arquivo(self) -> str:
        base = f"ep-{self.ordem:02d}-{slug(self.titulo, 45)}"
        if self.partes > 1:
            base += f"-parte{self.parte}"
        return base + ".mp3"

    ordem: int = 0


@dataclass
class Livro:
    caminho: Path
    titulo: str
    autor: str = "Autor desconhecido"
    origem: str = "camada de texto"      # ou "ocr"
    paginas: list[str] = field(default_factory=list)
    capitulos: list[Capitulo] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)
    precisa_ocr: bool = False
    toc: list = field(default_factory=list)      # sumário embutido [(nível, título, pág)]

    @property
    def texto(self) -> str:
        return "\n\n".join(c.texto for c in self.capitulos)

    @property
    def palavras(self) -> int:
        return sum(c.palavras for c in self.capitulos)

    @property
    def minutos(self) -> float:
        return self.palavras / PALAVRAS_POR_MINUTO

    def resumo(self) -> dict:
        return {
            "caminho": str(self.caminho),
            "titulo": self.titulo,
            "autor": self.autor,
            "origem": self.origem,
            "paginas": len(self.paginas),
            "palavras": self.palavras,
            "minutos": round(self.minutos, 1),
            "capitulos": len(self.capitulos),
            "avisos": self.avisos,
            "precisa_ocr": self.precisa_ocr,
        }


def minutos_txt(m: float) -> str:
    """68.5 -> '1h08'."""
    h, resto = divmod(round(m), 60)
    return f"{h}h{resto:02d}" if h else f"{resto}min"


def titulo_de_arquivo(nome: str) -> tuple[str, str]:
    """Tenta extrair (titulo, autor) de nomes tipo 'Titulo -- Autor -- editora ...'."""
    base = Path(nome).stem
    base = re.sub(r"^\[OCR\]", "", base, flags=re.I)
    base = re.sub(r"_\d{8}_\d{4}\.layered$", "", base, flags=re.I)
    base = re.sub(r"\.layered$", "", base, flags=re.I)
    partes = [p.strip() for p in re.split(r"\s+--\s+", base) if p.strip()]
    titulo = partes[0] if partes else base
    autor = partes[1] if len(partes) > 1 else ""
    if not autor:
        m = re.search(r"\b([A-ZÁÉÍÓÚÂÊÔÃÕÇ][\wà-ú]+(?:\s+[A-ZÁÉÍÓÚÂÊÔÃÕÇ][\wà-ú]+){1,3})\s*$", titulo)
        if m:
            autor = m.group(1)
            titulo = titulo[: m.start()].strip(" -–—")
    return titulo, autor
