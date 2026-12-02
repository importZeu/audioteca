"""Audioteca — de livro (PDF/EPUB/fotos) a episódios de áudio, local e validado.

Uso:
    python audioteca.py status
    python audioteca.py planejar            # o que está na entrada
    python audioteca.py gerar               # gera tudo da entrada
    python audioteca.py gerar --limite 3    # só os 3 primeiros episódios (teste)
    python audioteca.py vozes               # vozes pt-BR disponíveis
"""
from __future__ import annotations

import argparse
import sys
import traceback
from pathlib import Path

from nucleo import capitulos as cap_mod
from nucleo import ingestao, limpeza, validacao
from nucleo import voz as voz_mod
from nucleo.util import (ARQUIVO, ENTRADA, EXT_LIVRO, PROCESSANDO, RAIZ, SAIDA,
                         Registro, gravar_json, minutos_txt, slug, titulo_de_arquivo)

EXT_OK = EXT_LIVRO | {".png", ".jpg", ".jpeg"}


# ------------------------------------------------------------------ descoberta
def alvos(pedido: str | None, log: Registro) -> list[Path]:
    if not ENTRADA.exists():
        ENTRADA.mkdir(parents=True)
    if pedido:
        p = Path(pedido)
        if not p.is_absolute():
            for base in (ENTRADA, RAIZ):
                if (base / pedido).exists():
                    p = base / pedido
                    break
        if not p.exists():
            raise SystemExit(f"não encontrei: {pedido}")
        return [p]
    itens = [p for p in sorted(ENTRADA.iterdir())
             if p.is_dir() or p.suffix.lower() in EXT_OK]
    if not itens:
        log(f"nada em 1-entrada. Jogue livros lá: {ENTRADA}")
    return itens


# --------------------------------------------------------------------- pipeline
def processar(caminho: Path, args, log: Registro) -> dict:
    log("")
    log("=" * 74)
    log(f"LIVRO: {caminho.name}")
    log("=" * 74)

    livro = ingestao.carregar(caminho, log)
    log(f"  título: {livro.titulo}")
    log(f"  autor : {livro.autor}")
    log(f"  origem: {livro.origem} | {len(livro.paginas)} páginas")
    if livro.precisa_ocr:
        log("  ✗ precisa de OCR antes de continuar:")
        for a in livro.avisos:
            log(f"    {a}")
        return {"livro": livro.titulo, "status": "precisa_ocr", "avisos": livro.avisos}

    livro = limpeza.limpar(livro, log)
    capitulos = cap_mod.detectar(livro, log)
    if not args.com_aparato:
        aparato = ("sumário", "sumario", "notas", "bibliografia", "índice", "indice",
                   "créditos", "creditos", "referências", "referencias")
        antes = len(capitulos)
        capitulos = [c for c in capitulos
                     if not any(c.titulo.strip().lower().startswith(a) for a in aparato)]
        if antes != len(capitulos):
            log(f"  {antes - len(capitulos)} seção(ões) de aparato puladas "
                f"(use --com-aparato para incluir)")
    capitulos = cap_mod.planejar(capitulos, log, args.ep_min, args.ep_max)
    livro.capitulos = capitulos

    log(f"  palavras: {livro.palavras:,} | estimativa: {minutos_txt(livro.minutos)}")
    log("  plano de episódios:")
    for c in capitulos:
        log(f"    {c.ordem:02d}  {minutos_txt(c.minutos):>7}  {c.titulo[:52]}")

    falhas_txt = validacao.validar_texto(livro, log)
    if args.forcar and falhas_txt:
        livro.avisos.extend(f"forçado apesar de: {f}" for f in falhas_txt)
        log("  (--forcar: seguindo apesar dos avisos acima)")
        falhas_txt = []
    if falhas_txt and not args.forcar:
        log("  ✗ texto reprovado na validação:")
        for f in falhas_txt:
            log(f"    ! {f}")
        log("  (use --forcar para gerar mesmo assim)")
        return {"livro": livro.titulo, "status": "reprovado_texto", "falhas": falhas_txt}

    if args.somente_plano:
        return {"livro": livro.titulo, "status": "planejado",
                "episodios": cap_mod.tabela(capitulos)}

    suf = ""
    if (args.motor, args.voz) != ("kokoro", "pm_santa"):
        suf = f"-{args.motor}-{args.voz.split('-')[-1]}"
    destino = SAIDA / (slug(livro.titulo, 90) + suf)
    destino.mkdir(parents=True, exist_ok=True)
    motor = voz_mod.obter(args.motor)

    total_planejado = len(capitulos)
    if args.limite:
        capitulos = capitulos[: args.limite]
    log("")
    log(f"  sintetizando {len(capitulos)} episódio(s) com {args.motor} / {args.voz}")
    for c in capitulos:
        intro = f"{livro.autor}. {livro.titulo}. {c.titulo}. "
        alvo = destino / c.nome_arquivo
        if alvo.exists() and not args.refazer:
            log(f"    [{c.ordem:02d}] já existe, pulando")
            continue
        log(f"    [{c.ordem:02d}] {c.titulo[:50]} ({minutos_txt(c.minutos)}) ...")
        try:
            d = motor.sintetizar(c.texto, alvo, args.voz, args.taxa, intro=intro,
                                 metadados={"title": f"{c.titulo} — {livro.titulo}",
                                            "album": livro.titulo,
                                            "artist": livro.autor,
                                            "album_artist": livro.autor,
                                            "genre": "Audiobook"})
            log(f"         ok: {minutos_txt(d/60)}")
        except Exception as e:
            log(f"         ✗ falhou: {e}")
            traceback.print_exc()

    falhas_audio = validacao.validar_audio(capitulos, destino, log)
    laudo = validacao.montar_laudo(livro, capitulos, destino, args.motor, args.voz,
                                   falhas_txt, falhas_audio, total_planejado)
    (destino / "laudo.txt").write_text(laudo, encoding="utf-8")
    gravar_json(destino / "indice.json",
                {"titulo": livro.titulo, "autor": livro.autor,
                 "fonte": livro.caminho.name, "origem": livro.origem,
                 "motor": args.motor, "voz": args.voz,
                 "episodios": cap_mod.tabela(capitulos)})
    status = "aprovado" if not (falhas_txt or falhas_audio) else "reprovado_audio"
    log("")
    log(f"  → {status.upper()} — {destino}")
    if status == "aprovado" and not args.manter_fonte:
        ingestao.arquivar(livro, log)
    return {"livro": livro.titulo, "status": status, "pasta": str(destino),
            "episodios": len(capitulos)}


# ------------------------------------------------------------------------- CLI
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="audioteca", add_help=True)
    ap.add_argument("comando", nargs="?",
                    default="gerar",
                    choices=["status", "planejar", "gerar", "vozes", "tudo"])
    ap.add_argument("alvo", nargs="?", help="arquivo ou pasta dentro de 1-entrada")
    ap.add_argument("--motor", default="kokoro", choices=["edge", "kokoro"],
                    help="kokoro = local (padrao); edge = online")
    ap.add_argument("--voz", default="pm_santa",
                    help="kokoro: pf_dora | pm_alex | pm_santa  /  edge: pt-BR-AntonioNeural ...")
    ap.add_argument("--taxa", default="-4%", help="velocidade, ex.: -4%%, +0%%")
    ap.add_argument("--ep-min", type=int, default=45)
    ap.add_argument("--ep-max", type=int, default=120)
    ap.add_argument("--limite", type=int, default=0, help="gerar só N episódios (teste)")
    ap.add_argument("--refazer", action="store_true", help="regravar episódios existentes")
    ap.add_argument("--forcar", action="store_true", help="gerar mesmo se o texto reprovar")
    ap.add_argument("--manter-fonte", action="store_true", help="não mover o livro para 4-arquivo")
    ap.add_argument("--com-aparato", action="store_true",
                    help="incluir Notas, Bibliografia, Índice, Créditos (padrão: pular)")
    args = ap.parse_args(argv)
    args.somente_plano = args.comando == "planejar"

    log = Registro()
    for d in (ENTRADA, PROCESSANDO, SAIDA, ARQUIVO):
        d.mkdir(parents=True, exist_ok=True)

    if args.comando == "status":
        log(f"Audioteca em {RAIZ}")
        log(f"\n1-entrada ({len(list(ENTRADA.iterdir()))} item(ns)):")
        for p in sorted(ENTRADA.iterdir()):
            log(f"  - {p.name}")
        log(f"\n3-saida ({len(list(SAIDA.iterdir()))} livro(s)):")
        for p in sorted(SAIDA.iterdir()):
            eps = list(p.glob("*.mp3"))
            total = sum(voz_mod.duracao(a) for a in eps) / 60
            log(f"  - {p.name}: {len(eps)} episódio(s), {minutos_txt(total)}")
        log(f"\n4-arquivo: {len(list(ARQUIVO.iterdir()))} fonte(s)")
        return 0

    if args.comando == "vozes":
        for v in voz_mod.Edge.vozes("pt-BR"):
            log(f"  {v['nome']:<32} {v['genero']}")
        return 0

    lista = alvos(args.alvo, log)
    if not lista:
        return 1
    resultados = [processar(p, args, log) for p in lista]

    log("")
    log("=" * 74)
    log("RESUMO")
    for r in resultados:
        extra = ""
        if r.get("episodios"):
            extra = f" — {r['episodios']} episódio(s)"
        log(f"  {r['status']:<16} {r['livro'][:50]}{extra}")
        for f in r.get("falhas", [])[:3]:
            log(f"     ! {f}")
    return 0 if all(r["status"] in ("aprovado", "planejado") for r in resultados) else 2


if __name__ == "__main__":
    sys.exit(main())
