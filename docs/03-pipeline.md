# 03 — Como o pipeline funciona

## Fluxo

```
1-entrada/<livro>.pdf
      │
      ├─ ingestao.carregar()      extrai texto por página (PDF/EPUB/TXT/fotos)
      │
      ├─ limpeza.limpar()         hifenização, cabeçalho repetido, nota de rodapé
      │
      ├─ capitulos.detectar()     sumário do arquivo → títulos no texto → por tamanho
      ├─ capitulos.planejar()     divide >2h, junta <25min, numera
      │
      ├─ validacao.validar_texto()  REPROVA aqui se o texto estiver doente
      │
      ├─ voz.<Motor>.sintetizar()  blocos de 1700 chars, 6 em paralelo, concat
      │
      ├─ validacao.validar_audio() duração real vs estimada, arquivo presente
      │
      └─ 3-saida/<Título>/  ep-01-....mp3  +  laudo.txt  +  indice.json
                                     │
                                     └─ se aprovado: fonte vai para 4-arquivo/
```

## Módulos

| Arquivo | Responsabilidade |
|---|---|
| `audioteca.py` | linha de comando, orquestração, resumo final |
| `nucleo/util.py` | caminhos, constantes, modelo de dados (`Livro`, `Capitulo`) |
| `nucleo/ingestao.py` | arquivo → texto por página; chama o Umi para fotos |
| `nucleo/limpeza.py` | normalização do texto bruto + estatísticas |
| `nucleo/capitulos.py` | detecção de capítulos e montagem do plano |
| `nucleo/voz.py` | motores de TTS (edge agora, kokoro/xtts depois) |
| `nucleo/validacao.py` | testes automáticos e geração do laudo |

## Decisões que valem registrar

**Texto por página, não texto corrido.** Guardar `paginas: list[str]` preserva a
noção de onde cada capítulo começa (o sumário do PDF aponta páginas). Perdemos
isso se tudo virar uma string só.

**`page.get_text("blocks")`, não `get_text()`.** O modo simples colapsa a página
inteira num bloco só; um prólogo de 6 páginas sai com 3 parágrafos, e a síntese
perde as pausas. `blocks` devolve um parágrafo por bloco — é o que dá ritmo.

**Detecção de capítulo em cascata.** Sumário embutido é o mais confiável; se não
existir, varre o texto atrás de "CAPÍTULO/Capítulo/Prólogo/Parte"; se nada
aparecer, corta por tamanho. O laudo sempre diz qual caminho foi usado.

**Síntese em paralelo, em lotes de 6.** Um por vez é lento; 30 de uma vez derruba
a conexão do edge-tts. Seis é o ponto medido. Cada bloco vai para um arquivo
próprio e a concatenação é feita pelo ffmpeg com `-c copy` (sem reencodar).

**Blocos de 1700 caracteres.** Acima disso o edge-tts começa a truncar texto
silenciosamente — o episódio sai mais curto e ninguém percebe.

**A validação é porta, não sugestão.** Se a acentuação estiver abaixo de 1,8%,
o programa para antes de sintetizar. Já custou 12 minutos de áudio errado uma vez.

**Idempotência.** Episódio existente é pulado, a menos que `--refazer`. Dá para
interromper e retomar sem regravar 10 horas.

## Como estender

- **Novo formato de entrada**: função `_carregar_*` em `ingestao.py` + entrada em
  `carregar()`.
- **Novo motor de voz**: classe em `voz.py` com `sintetizar(...)` + registro em
  `MOTORES`.
- **Nova checagem**: mais uma condição em `validar_texto()` ou `validar_audio()`;
  ela aparece no laudo automaticamente.
- **Outro formato de saída** (m4b com capítulos, feed RSS): nova função que lê
  `indice.json` e os mp3 da pasta — nada acima precisa mudar.

## Ambiente

Python 3.12 isolado em `ferramentas/.venv` (não usa o Python do sistema).
Dependências: `pymupdf` (leitura de PDF), `edge-tts` (voz). `ffmpeg` é externo e
precisa estar no PATH.
