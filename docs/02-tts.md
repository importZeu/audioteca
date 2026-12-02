# 02 — Vozes (TTS)

## Decisão: Kokoro-82M local

Padrão do projeto. **Apache-2.0**, roda na sua GPU (1,0 GB de VRAM), sem
internet, sem chave de API. Vozes pt-BR: `pm_alex` (padrão), `pm_santa`,
`pf_dora`.

Ele foi escolhido depois de medir quatro motores com o mesmo texto em
português (WER = taxa de erro de palavra, medida com Whisper `small` como
ouvinte automático):

| Motor | Licença | pt-BR | Clonagem | VRAM | RTF (GPU) | RTF (CPU) | WER |
|---|---|---|---|---|---|---|---|
| **Kokoro-82M** | Apache-2.0 | nativo, 3 vozes | não | 1,0 GB | **0,05** | 0,63 | **1,4%** |
| Chatterbox Multilingual V3 pt-BR | MIT | nativo + finetune BR | **sim, 6–10 s** | 3,6 GB | ~2,0 | — | 1,4–5,6% |
| Piper | GPL-3.0 | nativo, 4 vozes | não | 0 | 0,11 | 0,11 | 2,8% |
| XTTS-v2 | CPML (não comercial) | nativo | sim, 6 s | 2,0 GB | ~3,0 | — | 12,7–14,1% |

RTF = tempo de geração ÷ duração do áudio. Menor é melhor: 0,05 significa 3
minutos para narrar 1 hora.

**O XTTS-v2 ficou de fora** apesar da fama: no teste ele truncou frases, falou
30% mais devagar e teve o pior WER do grupo. Não vale o atrito de instalação.

## O que ainda se ouve no Kokoro

O único estudo acadêmico recente em pt-BR (STIL 2026, UFMT) aponta que modelos
treinados majoritariamente em inglês — Kokoro incluso — suavizam as vogais
nasais e o ditongo `-ão`. A fonetização confirma:

```
ação              -> asˈɐ̃ʊ̃       nasal correto
Ângela            -> ˈɐ̃ŋʒelæ     nasal ok, final com timbre de inglês
cinquenta e cinco -> sˌiŋkwˈAŋtæ  idem
```

Ou seja: `ã` e `õ` saem certos — o que mais importa —, mas algumas vogais finais
têm timbre anglo. É o limite atual de TTS local em português. A alternativa com
melhor naturalidade é o **Chatterbox V3 pt-BR** (MIT, melhor WER do teste junto
com o Kokoro), ao custo de RTF ~2 e de um bug conhecido do watermarker no
Windows — vale se um dia a naturalidade incomodar.

## Quando usar o edge

`--motor edge` continua disponível: vozes neurais da Microsoft, ainda mais
naturais que qualquer modelo local, mas **exige internet**. Útil para comparar
ou para gerar quando a máquina estiver ocupada.

| Voz | Gênero |
|---|---|
| `pt-BR-AntonioNeural` | masculino |
| `pt-BR-FranciscaNeural` | feminino |
| `pt-BR-ThalitaMultilingualNeural` | feminino, mais expressiva |

## Velocidade prática

Com o Kokoro na 1660 e `torch 2.11+cu128` instalado:

- 1 hora de áudio ≈ 3 a 5 minutos de geração.
- O livro de teste (10h57) ≈ 40 a 55 minutos de máquina.
- Em CPU seria ~7 horas — a GPU muda tudo aqui.

Se a GPU não estiver disponível, o código detecta e cai para CPU sozinho.

## Trocar de motor ou voz

```bat
python audioteca.py gerar                      :: kokoro / pm_alex (padrão)
python audioteca.py gerar --voz pf_dora        :: voz feminina
python audioteca.py gerar --motor edge --voz pt-BR-AntonioNeural
```

A pasta de saída ganha um sufixo quando você foge do padrão
(`-kokoro-pf_dora`, `-edge-AntonioNeural`), então as versões coexistem sem se
sobrescrever.

## Clonar a própria voz (opcional, não configurado)

Se um dia quiser narrar com a sua voz: **Chatterbox Multilingual V3 pt-BR**
(MIT, ~6–10 s de referência, cabe nos 6 GB). O XTTS-v2 também clona, mas com a
qualidade medida acima. Gravação de referência: 20–30 min de leitura limpa, sem
ruído, ritmo constante, microfone a 20 cm.

## Adicionar um motor novo

`nucleo/voz.py` tem uma classe por motor. Basta implementar
`sintetizar(texto, destino, voz, taxa, intro, metadados)` e registrar em
`MOTORES`. O resto do pipeline não muda.

