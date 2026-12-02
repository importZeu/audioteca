# Audioteca

Transforma livros em **episódios de áudio** (formato podcast), em português do Brasil, rodando
inteiramente na sua máquina: PDF, EPUB, TXT ou **fotos das páginas**.

*Transforma livros (PDF, EPUB, ou fotos de páginas) em episódios de áudio, em pt-BR, offline. The
pipeline keeps text page-by-page so each audio block maps back to a source page, picks chapters from
the book's own table of contents, refuses to synthesise a book that fails text validation, and writes
a `laudo.txt` (report) with what was checked. Voices: Kokoro-82M locally on GPU (Apache-2.0) or
Edge-TTS online.*

## Por que existe

Narrar um livro com TTS parece trivial até o terceiro capítulo: hifenização atravessando linhas,
cabeçalho repetido em toda página, nota de rodapé no meio da frase, capítulo que vira 3h de áudio,
número de página lido em voz alta. A Audioteca é o pipeline que resolve isso antes de gravar — e que
**recusa gerar áudio** quando o texto extraído está doente, em vez de produzir 11 horas erradas.

## Como funciona

```
1-entrada/<livro>.pdf
      │
      ├─ ingestao.carregar()      texto por página (PDF/EPUB/TXT/fotos; fotos → Umi-OCR)
      ├─ limpeza.limpar()         hifenização, cabeçalho repetido, nota de rodapé, números de página
      ├─ capitulos.detectar()     sumário do arquivo → títulos no texto → corte por tamanho
      ├─ capitulos.planejar()     divide capítulo > 2h, junta < 25min, numera
      ├─ validacao.validar_texto()  REPROVA aqui se o texto estiver doente
      ├─ voz.<Motor>.sintetizar()   blocos de ~1700 caracteres, 6 em paralelo, concatenados
      ├─ validacao.validar_audio()  duração real vs. estimada, arquivo presente
      └─ 3-saida/<Título>/  ep-01-....mp3 + laudo.txt + indice.json
```

Cada episódio traz abertura falada (autor, título, capítulo) e metadados de álbum/autor/capítulo,
que aparecem no player.

## Uso

1. Copie o livro para `1-entrada/` (PDF, EPUB, TXT ou uma pasta com as fotos das páginas).
2. Dois cliques em **`CONVERTER.bat`**.
3. Os episódios aparecem em `3-saida\<Título>\` e a pasta abre sozinha no fim.

`VER-PLANO.bat` mostra antes quantos episódios o livro vai virar e com que duração, sem sintetizar
nada — útil para não descobrir depois de uma hora de máquina.

### Comandos manuais

```bat
cd ferramentas
.venv\Scripts\python.exe audioteca.py status
.venv\Scripts\python.exe audioteca.py planejar
.venv\Scripts\python.exe audioteca.py gerar --limite 2     :: testar 2 episódios
.venv\Scripts\python.exe audioteca.py gerar --refazer      :: regravar tudo
.venv\Scripts\python.exe audioteca.py vozes                :: vozes pt-BR disponíveis
```

Opções: `--voz pf_dora`, `--taxa -4%`, `--ep-max 90`, `--com-aparato` (inclui Notas e Bibliografia),
`--manter-fonte`, `--forcar`, `--motor edge`.

## Instalação

Requisitos: Python 3.12, [`uv`](https://docs.astral.sh/uv/), `ffmpeg` no `PATH`.

```bat
cd ferramentas
uv venv --python 3.12 .venv
uv pip install --python .venv\Scripts\python.exe pymupdf edge-tts kokoro soundfile
```

Para **fotos de páginas** é preciso o [Umi-OCR](https://github.com/hiroi-sora/Umi-OCR) com o idioma
português instalado (detalhes em `docs/01-ocr-umi.md`). Para o motor Kokoro, uma GPU com ~1 GB de
VRAM (roda em CPU, ~12× mais devagar).

## Vozes

| Motor | Licença | pt-BR | VRAM | RTF (GPU) | WER |
|---|---|---|---|---|---|
| **Kokoro-82M** (padrão) | Apache-2.0 | nativo, 3 vozes | 1,0 GB | **0,05** | **1,4%** |
| Piper | GPL-3.0 | nativo, 4 vozes | 0 | 0,11 | 2,8% |
| Edge-TTS (online) | — | nativo | 0 | — | — |

RTF = tempo de geração ÷ duração do áudio (0,05 = 3 minutos para narrar 1 hora). WER medido com
Whisper `small` como ouvinte automático; comparação completa em `docs/02-tts.md`.

## Estrutura do repositório

```
1-entrada/           livros a converter (vazio no repositório)
3-saida/             audiolivros prontos (gerado)
docs/                como cada etapa funciona: OCR, TTS, pipeline, validação
ferramentas/         o programa
  audioteca.py       linha de comando e orquestração
  nucleo/            ingestão, limpeza, capítulos, voz, validação, utilidades
  ab_voz/            amostras de voz (mp3) para comparar timbres
CONVERTER.bat        conversão de duplo clique
VER-PLANO.bat        só o plano, sem gerar áudio
```

## Limites conhecidos

- Livros com camada de texto saem com 0% de erro; livros só em foto dependem do OCR — erros de
  reconhecimento aparecem também no áudio.
- Pronúncia: os nasais (`ã`, `õ`) saem corretos; algumas vogais finais têm timbre levemente anglo.
  É o limite atual de TTS local em português (números e referências em `docs/02-tts.md`).
- Uso pessoal é uma coisa; publicar feed de obra protegida é outra. Este projeto não inclui nenhum
  livro.

## Licença

Sem licença definida pelo autor até o momento. Dependências: Kokoro-82M (Apache-2.0), PyMuPDF
(AGPL-3.0), Umi-OCR (MIT), ffmpeg (LGPL/GPL).
