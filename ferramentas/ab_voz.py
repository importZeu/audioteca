"""A/B de motores de voz no mesmo texto em português, com acentos."""
import subprocess
import sys
import time
from pathlib import Path

SAIDA = Path(__file__).parent / "ab_voz"
SAIDA.mkdir(exist_ok=True)

TEXTO = """Ângela, Antônio e Conceição caminhavam pela rua São João, no coração de São Paulo.

A ação de João não foi em vão: ele levou a sério a lição de coração. Às vezes, a mãe pedia silêncio, mas a criançada não ouvia razão.

Numa manhã de novembro, quando os dias já iam ficando mais frios, percebi que Franje, uma chimpanzé fêmea, estava juntando toda a palha de sua jaula. Ela a levava debaixo do braço, com uma expressão de quem cumpre um dever antigo e conhecido."""


def mede(mp3: Path) -> float:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                        "-of", "csv=p=0", str(mp3)], capture_output=True, text=True)
    try:
        return float(r.stdout.strip())
    except ValueError:
        return 0.0


def edge():
    import asyncio

    import edge_tts
    alvo = SAIDA / "edge_antonio.mp3"
    t0 = time.time()
    asyncio.run(edge_tts.Communicate(TEXTO, voice="pt-BR-AntonioNeural",
                                     rate="-4%").save(str(alvo)))
    return alvo, time.time() - t0


def kokoro(voz: str, etiqueta: str):
    from kokoro import KPipeline
    import soundfile as sf
    import numpy as np

    alvo = SAIDA / f"kokoro_{etiqueta}.mp3"
    t0 = time.time()
    pipe = KPipeline(lang_code="p", repo_id="hexgrad/Kokoro-82M")
    pedacos = []
    for _, _, audio in pipe(TEXTO, voice=voz, speed=0.96):
        pedacos.append(audio)
    if not pedacos:
        raise RuntimeError("kokoro não devolveu áudio")
    wav = SAIDA / f"kokoro_{etiqueta}.wav"
    sf.write(str(wav), np.concatenate([p.numpy() if hasattr(p, "numpy") else p
                                       for p in pedacos]), 24000)
    subprocess.run(["ffmpeg", "-y", "-i", str(wav), "-c:a", "libmp3lame",
                    "-b:a", "64k", str(alvo)], capture_output=True)
    wav.unlink(missing_ok=True)
    return alvo, time.time() - t0


if __name__ == "__main__":
    alvos = []
    for nome, fn in (("edge", edge),
                     ("kokoro-pf_dora", lambda: kokoro("pf_dora", "pf_dora")),
                     ("kokoro-pm_alex", lambda: kokoro("pm_alex", "pm_alex")),
                     ("kokoro-pm_santa", lambda: kokoro("pm_santa", "pm_santa"))):
        try:
            arq, dt = fn()
            d = mede(arq)
            print(f"{nome:<18} {d:5.1f}s de audio | gerado em {dt:5.1f}s "
                  f"| fator {dt/max(d,0.1):.2f}x tempo real | {arq.name}")
            alvos.append(arq)
        except Exception as e:
            print(f"{nome:<18} FALHOU: {type(e).__name__}: {e}")
    print("\narquivos em:", SAIDA)
