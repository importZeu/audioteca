# Audioteca

Transforma livros (PDF, EPUB, ou fotos de páginas) em **episódios de áudio** no
formato de podcast, em português do Brasil, tudo na sua máquina.

```
Audioteca\
├── 1-entrada\        ← jogue os livros aqui (PDF, EPUB, TXT ou pasta de fotos)
├── 2-processando\    ← trabalho temporário (pode apagar quando quiser)
├── 3-saida\          ← audiolivros prontos, um por livro, com laudo
├── 4-arquivo\        ← originais que já foram convertidos
├── docs\             ← como cada parte funciona (Umi, TTS, validação)
├── ferramentas\      ← o programa (não precisa mexer)
└── CONVERTER.bat     ← dê dois cliques
```

## Uso no dia a dia

1. Copie o livro para `1-entrada`.
2. Dê duplo clique em **`CONVERTER.bat`**.
3. Espere. Os episódios aparecem em `3-saida\<Título>\` — a pasta abre sozinha
   no fim.

Não precisa de terminal, nem de mim: é essa a rotina. Funciona com PDF, EPUB,
TXT, ou uma pasta com as fotos das páginas.

**`VER-PLANO.bat`** mostra antes quantos episódios o livro vai virar e com que
duração — útil quando você não quer descobrir depois de uma hora de máquina.

O programa imprime o **plano** antes de sintetizar: quantos episódios, com que
duração, e o total. Se o texto não passar na validação, ele para e diz o motivo
em vez de gerar 11 horas de áudio errado.

## Comandos manuais

```bat
cd ferramentas
.venv\Scripts\python.exe audioteca.py status        :: o que está na entrada e na saída
.venv\Scripts\python.exe audioteca.py planejar      :: só o plano, sem gerar áudio
.venv\Scripts\python.exe audioteca.py gerar --limite 2   :: testar 2 episódios
.venv\Scripts\python.exe audioteca.py gerar --refazer    :: regravar tudo
.venv\Scripts\python.exe audioteca.py vozes         :: vozes pt-BR disponíveis
```

Opções úteis: `--voz pf_dora`, `--taxa -4%`, `--ep-max 90`,
`--com-aparato` (inclui Notas e Bibliografia), `--manter-fonte` (não move o
original), `--forcar` (gera mesmo reprovado), `--motor edge` (voz online).

Voz padrão: **Kokoro `pm_santa`**, local, na GPU. Alternativas: `pm_alex`
(masculina, mais leve), `pf_dora` (feminina).

## O que cada episódio tem

- Um capítulo do livro por episódio, quando ele cabe entre 45 min e 2 h.
- Abertura falada: autor, título, capítulo — antes do texto.
- Metadados de álbum/autor/capítulo (aparecem no player).
- `laudo.txt` e `indice.json` na pasta do livro.

## Documentação

- `docs/01-ocr-umi.md` — configuração do Umi-OCR para português (o `ç`, `ã`, `õ`)
- `docs/02-tts.md` — motores de voz: o que está em uso e o que vem depois
- `docs/03-pipeline.md` — como o código funciona, arquivo por arquivo
- `docs/04-validacao.md` — o que a máquina confere antes de aprovar um livro

## Limites que você deve saber

- A voz padrão é o **Kokoro-82M**, local (Apache-2.0): roda na sua GPU, sem
  internet. `--motor edge` existe como alternativa mais natural, mas online.
- Pronúncia: os nasais (`ã`, `õ`) saem certos; algumas vogais finais têm timbre
  levemente anglo. É o limite atual de TTS local em português — detalhes e
  números em `docs/02-tts.md`.
- Livros com camada de texto saem com 0% de erro. Livros só em foto dependem do
  OCR — veja `docs/01-ocr-umi.md`.
- Uso pessoal/aceitabilidade é uma coisa; publicar feed de livro protegido é outra.
