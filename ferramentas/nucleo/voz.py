"""Motores de voz. Hoje: edge (online, grátis, Azure). Amanhã: Kokoro/XTTS local."""
from __future__ import annotations

import asyncio
import json
import os
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

LIMITE_BLOCO = 1700          # edge-tts trava/trunca em blocos muito longos


def duracao(mp3: Path) -> float:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                        "-of", "csv=p=0", str(mp3)], capture_output=True, text=True)
    try:
        return float(r.stdout.strip())
    except ValueError:
        return 0.0


def _blocos(texto: str, limite: int = LIMITE_BLOCO) -> list[str]:
    paras = [p.strip() for p in texto.split("\n\n") if p.strip()]
    saida, atual = [], ""
    for p in paras:
        if len(atual) + len(p) + 2 > limite and atual:
            saida.append(atual)
            atual = p
        else:
            atual = f"{atual}\n\n{p}" if atual else p
    if atual:
        saida.append(atual)
    return saida or [texto]


@dataclass
class Motor:
    nome: str = "edge"

    def sintetizar(self, texto: str, destino: Path, voz: str, taxa: str = "-4%",
                   intro: str = "", metadados: dict = field(default_factory=dict)) -> float:
        raise NotImplementedError


@dataclass
class Edge(Motor):
    """Microsoft Edge TTS — grátis, online, vozes neurais pt-BR de boa qualidade."""
    nome: str = "edge"

    def sintetizar(self, texto, destino, voz, taxa="-4%", intro="", metadados=None):
        import edge_tts                       # importado aqui: falha cedo se faltar

        destino = Path(destino)
        destino.parent.mkdir(parents=True, exist_ok=True)
        blocos = _blocos((intro + "\n\n" if intro else "") + texto)
        tmp = destino.parent / f".tmp_{destino.stem}"
        tmp.mkdir(exist_ok=True)
        arquivos = []

        async def uma(i, txt):
            arq = tmp / f"{i:03d}.mp3"
            await edge_tts.Communicate(txt, voice=voz, rate=taxa).save(str(arq))
            arquivos.append(arq)

        try:
            asyncio.run(self._todas(uma, blocos))
        except RuntimeError:                  # já existe um loop rodando
            loop = asyncio.get_event_loop()
            loop.run_until_complete(self._todas(uma, blocos))

        lista = tmp / "lista.txt"
        lista.write_text("".join(f"file '{arquivos[i].name}'\n"
                                 for i in range(len(arquivos))), encoding="utf-8")
        cmd = ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(lista),
               "-c", "copy"]
        for k, v in (metadados or {}).items():
            cmd += ["-metadata", f"{k}={v}"]
        cmd.append(str(destino))
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode != 0:
            raise RuntimeError(f"ffmpeg falhou: {r.stderr[-400:]}")
        for a in arquivos:
            a.unlink(missing_ok=True)
        lista.unlink(missing_ok=True)
        tmp.rmdir()
        return duracao(destino)

    @staticmethod
    async def _todas(fn, blocos):
        # paralelo, mas em lotes: muitos pedidos simultâneos derrubam a conexão
        for ini in range(0, len(blocos), 6):
            lote = blocos[ini:ini + 6]
            await asyncio.gather(*[fn(ini + i, b) for i, b in enumerate(lote)])

    @staticmethod
    def vozes(filtro: str = "pt-BR") -> list[dict]:
        import edge_tts

        async def _pega():
            return await edge_tts.list_voices()

        try:
            todas = asyncio.run(_pega())
        except RuntimeError:
            todas = asyncio.get_event_loop().run_until_complete(_pega())
        return [{"nome": v["ShortName"], "genero": v["Gender"]}
                for v in todas if v["Locale"].lower().startswith(filtro.lower()[:2])
                and filtro.lower() in v["Locale"].lower()]


@dataclass
class Kokoro(Motor):
    """Kokoro-82M local (Apache-2.0). Vozes pt-BR: pf_dora, pm_alex, pm_santa.

    Roda em CPU. G2P do português passa pelo eSpeak: os nasais (ã, õ) saem
    corretos, mas algumas vogais finais ficam com timbre levemente anglo.
    """
    nome: str = "kokoro"
    _pipe: object = None

    def _motor(self):
        if Kokoro._pipe is None:
            from kokoro import KPipeline
            Kokoro._pipe = KPipeline(lang_code="p", repo_id="hexgrad/Kokoro-82M",
                                     device=self.dispositivo())
        return Kokoro._pipe

    @staticmethod
    def dispositivo() -> str:
        """Usa a GPU quando existir; cai para CPU sem quebrar."""
        try:
            import torch
            if torch.cuda.is_available():
                return "cuda"
        except Exception:
            pass
        return "cpu"

    def sintetizar(self, texto, destino, voz, taxa="-4%", intro="", metadados=None):
        import numpy as np
        import soundfile as sf

        destino = Path(destino)
        destino.parent.mkdir(parents=True, exist_ok=True)
        # -4% de taxa no edge ~ speed 0.96 no Kokoro
        try:
            speed = 1.0 + float(str(taxa).replace("%", "")) / 100
        except ValueError:
            speed = 0.96
        pipe = self._motor()

        blocos = _blocos((intro + "\n\n" if intro else "") + texto, 1500)
        pedacos = []
        for b in blocos:
            for _, _, audio in pipe(b, voice=voz, speed=speed):
                pedacos.append(audio.numpy() if hasattr(audio, "numpy") else audio)
        if not pedacos:
            raise RuntimeError("Kokoro não devolveu áudio")

        wav = destino.with_suffix(".wav")
        silencio = np.zeros(int(24000 * 0.25), dtype=pedacos[0].dtype)
        juntos = np.concatenate([np.concatenate([p, silencio]) for p in pedacos])
        sf.write(str(wav), juntos, 24000)

        cmd = ["ffmpeg", "-y", "-i", str(wav), "-c:a", "libmp3lame", "-b:a", "64k"]
        for k, v in (metadados or {}).items():
            cmd += ["-metadata", f"{k}={v}"]
        cmd.append(str(destino))
        r = subprocess.run(cmd, capture_output=True, text=True)
        if wav.exists():
            wav.unlink()
        if r.returncode != 0:
            raise RuntimeError(f"ffmpeg falhou: {r.stderr[-300:]}")
        return duracao(destino)


MOTORES = {"edge": Edge, "kokoro": Kokoro}


def obter(nome: str) -> Motor:
    if nome not in MOTORES:
        raise SystemExit(f"motor desconhecido: {nome}. Opções: {', '.join(MOTORES)}")
    return MOTORES[nome]()
