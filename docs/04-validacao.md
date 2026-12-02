# 04 — O que a máquina confere antes de aprovar

Cada livro gera um `laudo.txt` na sua pasta em `3-saida`. Ele é escrito depois
de todos os testes e termina com **APROVADO** ou **REPROVADO** com a lista de
motivos.

## Testes no texto (antes de gastar tempo sintetizando)

| Teste | Critério | Por que existe |
|---|---|---|
| Acentuação | ≥ 1,8% das letras acentuadas | texto português real tem ~3–5%. Abaixo disso o OCR usou modelo de inglês e o áudio vai ler "acao" |
| Caracteres corrompidos | 0 ocorrências de `Ã§`, `Â`, `â€` | quebra de encoding na extração |
| Palavras sem vogal | ≤ 0,6% do total | sintoma de OCR trocando letras (`facilitagao`, `diferengas`) |
| Palavras gigantes | ≤ 0,6% com mais de 25 letras | linhas coladas sem espaço |
| Laço de repetição | nenhum bloco de 8 palavras repetido 6+ vezes | OCR travado repetindo a mesma linha |
| Volume mínimo | ≥ 500 palavras | PDF que é só imagem, dedicatória vazia |

Se o texto reprovar, o programa **para** e não gera áudio. `--forcar` ignora.

## Testes no áudio (depois de sintetizar)

| Teste | Critério |
|---|---|
| Arquivo existe | todos os episódios do plano |
| Não está vazio | duração > 5 s |
| Duração coerente | entre 65% e 140% da estimativa por palavras |
| Soma total | impressa no laudo, para comparar com a expectativa |

Uma discrepância de duração grande costuma significar bloco truncado pelo TTS
(texto maior que o limite da requisição) — o arquivo existe e toca, mas perdeu
um trecho.

## O que a validação NÃO faz

- Não confere se o áudio está inteligível (só um ouvido humano sabe).
- Não compara com o original palavra por palavra — para isso, use o gabarito
  (a camada de texto do PDF) como fizemos no levantamento.
- Não detecta pronúncia errada de nome próprio (ex.: "Waal" virando "Vaal").

Ou seja: aprovar na máquina significa "o texto está íntegro e o áudio tem o
tamanho certo". Significa **não** ter que reescutar 11 horas — mas ouvir 2
minutos de um episódio antes de arquivar o livro ainda é recomendável.

## Números de referência deste projeto

Livro "Somos inteligentes o bastante…", 413 páginas:

```
palavras: 98.623 (sem notas e bibliografia)
acentuação: 3,2%
episódios: 11
duração estimada: 10h57
```

Duas páginas com 3,38% de erro versus 0,05% no modelo latino — a diferença
inteira está em `docs/01-ocr-umi.md`.
