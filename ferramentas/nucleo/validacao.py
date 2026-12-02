"""Validação automática: o livro só vai para 3-saida se passar nos testes."""
from __future__ import annotations

import re
from pathlib import Path

from .limpeza import estatisticas
from .util import Capitulo, Livro, Registro, minutos_txt
from .voz import duracao

# faixas consideradas saudáveis para texto em português de livro
PCT_ACENTOS_MIN = 1.8        # ~4-5% é o normal; abaixo disso o OCR perdeu acento
PCT_PALAVRAS_RUINS_MAX = 0.6  # % de palavras sem vogal / gigantes


def _repeticao(texto: str, n: int = 8, limite: int = 6) -> int:
    """Conta o maior número de vezes que o mesmo n-grama de palavras aparece."""
    palavras = re.findall(r"\w+", texto.lower())
    if len(palavras) < n * 2:
        return 0
    vistos: dict[tuple, int] = {}
    melhor = 0
    for i in range(len(palavras) - n):
        g = tuple(palavras[i:i + n])
        vistos[g] = vistos.get(g, 0) + 1
        melhor = max(melhor, vistos[g])
    return melhor if melhor >= limite else 0


def validar_texto(livro: Livro, log: Registro) -> list[str]:
    falhas: list[str] = []
    st = estatisticas(livro.texto)
    log(f"  letras {st['letras']:,} | acentos {st['pct_acentos']}% | "
        f"palavras {st['palavras']:,}")

    if st["pct_acentos"] < PCT_ACENTOS_MIN:
        falhas.append(
            f"acentuação em {st['pct_acentos']}% (mínimo {PCT_ACENTOS_MIN}%) — "
            "provável OCR com modelo de inglês; use o modelo Português")
    if st["mojibake"]:
        falhas.append(f"{st['mojibake']} ocorrências de caracteres corrompidos (Ã§, Â...)")
    if st["letras"] and 100 * st["palavras_sem_vogal"] / st["palavras"] > PCT_PALAVRAS_RUINS_MAX:
        falhas.append(f"{st['palavras_sem_vogal']} palavras sem vogal "
                      f"(ex.: {', '.join(st['exemplos_sem_vogal'])})")
    rep = _repeticao(livro.texto)
    if rep:
        falhas.append(f"bloco de 8 palavras repetido {rep}x — provável laço de OCR")
    if livro.palavras < 500:
        falhas.append(f"apenas {livro.palavras} palavras extraídas")
    return falhas


def validar_audio(capitulos: list[Capitulo], pasta: Path, log: Registro) -> list[str]:
    falhas: list[str] = []
    total = 0.0
    for c in capitulos:
        arq = pasta / c.nome_arquivo
        if not arq.exists():
            falhas.append(f"episódio ausente: {c.nome_arquivo}")
            continue
        d = duracao(arq)
        total += d
        esperado = c.minutos * 60
        if d <= 5:
            falhas.append(f"{arq.name}: arquivo praticamente vazio ({d:.0f}s)")
            continue
        if esperado and not (0.65 <= d / esperado <= 1.40):
            falhas.append(f"{arq.name}: {minutos_txt(d/60)} de áudio para "
                          f"{minutos_txt(c.minutos)} de texto (fora de ±35%)")
        log(f"    {arq.name:<52} {minutos_txt(d/60):>7}  ok")
    log(f"  total: {minutos_txt(total/60)}")
    return falhas


def montar_laudo(livro: Livro, capitulos: list[Capitulo], pasta: Path,
                 motor: str, voz: str, falhas_txt: list[str],
                 falhas_audio: list[str], total_planejado: int = 0) -> str:
    st = estatisticas(livro.texto)
    linhas = [
        f"LAUDO — {livro.titulo}",
        f"autor: {livro.autor}",
        f"fonte: {livro.caminho.name}",
        f"origem do texto: {livro.origem}",
        f"motor de voz: {motor} / {voz}",
        "",
        f"páginas: {len(livro.paginas)}",
        f"palavras: {st['palavras']:,}",
        f"acentuação: {st['pct_acentos']}% das letras",
        f"caracteres corrompidos: {st['mojibake']}",
        f"episódios gerados: {len(capitulos)}"
        + (f" de {total_planejado}" if total_planejado > len(capitulos) else ""),
        f"duração estimada: {minutos_txt(livro.minutos)}",
        "",
    ]
    if livro.avisos:
        linhas += ["avisos:"] + [f"  - {a}" for a in livro.avisos] + [""]
    todas = falhas_txt + falhas_audio
    if todas:
        linhas += ["RESULTADO: REPROVADO"] + [f"  ! {f}" for f in todas]
    else:
        linhas.append("RESULTADO: APROVADO")
    return "\n".join(linhas) + "\n"
