"""Limpeza do texto bruto: hifenização, cabeçalhos repetidos, notas, números de página."""
from __future__ import annotations

import re
from collections import Counter

from .util import Livro, Registro

RE_NUMERO_PAGINA = re.compile(r"^[\s\-–—]*[\dIVXLC]{1,6}[\s\-–—]*$")
RE_SUPERSET_NOTa = re.compile(r"(?<=[a-záéíóúâêôãõçà])(\d{1,3})(?=[\s.,;:!?)\]]|$)")


def _normaliza_espacos(t: str) -> str:
    t = t.replace("\u00ad", "")                  # hífen suave da justificação
    t = t.replace("\u200b", "")
    t = re.sub(r"[ \t\u00a0]+", " ", t)
    return t.strip()


def _juntar_hifenizacao(t: str) -> str:
    # "conheci-\nmento" -> "conhecimento" (só se a segunda parte for minúscula)
    return re.sub(r"(\w)- ?\n ?(\w)", lambda m: m.group(1) + m.group(2)
                  if m.group(2)[0].islower() else m.group(0), t)


def _remover_cabecalhos(paginas: list[str], log: Registro) -> tuple[list[str], list[str]]:
    """Remove parágrafos curtos que se repetem em muitas páginas (título do livro, capítulo)."""
    contagem = Counter()
    for p in paginas:
        vistos = set()
        for par in p.split("\n\n"):
            chave = re.sub(r"\d+", "#", _normaliza_espacos(par).lower())
            if 3 <= len(chave) <= 110 and chave not in vistos:
                vistos.add(chave)
                contagem[chave] += 1
    limite = max(3, int(len(paginas) * 0.25))
    repetidos = {k for k, n in contagem.items() if n >= limite}
    if repetidos:
        log(f"  cabeçalhos repetidos detectados: {len(repetidos)}")
        for r in list(repetidos)[:3]:
            log(f"    · {r[:60]}")
    saida = []
    for p in paginas:
        paras = [x for x in p.split("\n\n")
                 if re.sub(r"\d+", "#", _normaliza_espacos(x).lower()) not in repetidos]
        saida.append("\n\n".join(paras))
    return saida, sorted(repetidos)


def limpar(livro: Livro, log: Registro, tirar_notas: bool = True) -> Livro:
    paginas = []
    notas_removidas = 0
    num_paginas = 0
    for p in livro.paginas:
        t = _juntar_hifenizacao(p)
        paras = []
        for par in t.split("\n\n"):
            par = _normaliza_espacos(par)
            if not par:
                continue
            if RE_NUMERO_PAGINA.match(par):
                num_paginas += 1
                continue
            paras.append(par)
        paginas.append("\n\n".join(paras))

    paginas, cabecalhos = _remover_cabecalhos(paginas, log)

    if tirar_notas:
        novas = []
        for p in paginas:
            p, n = RE_SUPERSET_NOTa.subn("", p)
            notas_removidas += n
            novas.append(p)
        paginas = novas

    livro.paginas = paginas
    if num_paginas:
        log(f"  {num_paginas} linhas de número de página descartadas")
    if notas_removidas:
        log(f"  {notas_removidas} chamadas de nota de rodapé coladas removidas")
    if cabecalhos:
        livro.avisos.append(f"{len(cabecalhos)} cabeçalho(s) repetido(s) removido(s)")
    return livro


def estatisticas(texto: str) -> dict:
    """Números que a validação usa para decidir se o texto está saudável."""
    letras = [c for c in texto if c.isalpha()]
    acentos = [c for c in letras if c in "áàâãäéèêëíìîïóòôõöúùûüçñÁÀÂÃÄÉÈÊËÍÌÎÏÓÒÔÕÖÚÙÛÜÇÑ"]
    palavras = texto.split()
    longas = [p for p in palavras if len(p) > 25]
    sem_vogal = [p for p in palavras if len(p) > 3 and not re.search(r"[aeiouáéíóúâêôãõà]", p, re.I)]
    mojibake = len(re.findall(r"(Ã[\u0080-\u00bf]|Â[\u0080-\u00bf]|â€)", texto))
    return {
        "chars": len(texto),
        "palavras": len(palavras),
        "letras": len(letras),
        "acentos": len(acentos),
        "pct_acentos": round(100 * len(acentos) / max(1, len(letras)), 2),
        "palavras_longas": len(longas),
        "palavras_sem_vogal": len(sem_vogal),
        "mojibake": mojibake,
        "exemplos_sem_vogal": sem_vogal[:5],
        "exemplos_longas": longas[:5],
    }
