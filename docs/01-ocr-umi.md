# 01 — OCR no Umi-OCR em português

O Umi-OCR é o leitor de fotos de página. Ele não vem com modelo de português,
e isso é a causa do "ç virando c" e do "~ sumindo".

## Por que o acento desaparece

O modelo de inglês (`rec_en_PP-OCRv3`) conhece **62 caracteres**: letras sem
acento, dígitos e pontuação. O `ç` não existe no vocabulário dele — ele é
obrigado a escolher o caractere mais parecido, e escolhe `c` ou `g`.
Nenhuma configuração conserta isso: falta o caractere no modelo.

Medição em 3 páginas reais (6.473 caracteres):

| Modelo | Erro de caractere | Acentos recuperados |
|---|---|---|
| English | 3,38% | 0 de 187 |
| Latino | 0,05% | 187 de 187 |

O erro do inglês não é só acento: `facilitagao` (por "facilitação"),
`diferengas` (por "diferenças").

## O que foi instalado

Modelo **latino** (`latin_PP-OCRv3`, 503 caracteres, cobre as línguas latinas
incluindo português), dentro do plugin:

```
Umi-OCR_Rapid_v2.1.3\UmiOCR-data\plugins\win7_x64_RapidOCR-json\models\
    rec_latin_PP-OCRv3_infer.onnx
    dict_latin.txt
    configs.txt          ← ganhou um bloco "Português"
    configs.txt.bak      ← backup do original
```

O pacote reutilizável está em `Documents\UmiOCR-ptbr\` (com `INSTALAR.bat`),
para reinstalar se você trocar de versão ou de PC.

## Como usar

1. Abra o Umi-OCR.
2. Na aba de OCR, painel de configurações à direita, campo **`语言/模型库`**
   (Idioma/Modelo) → **Português**.
3. A mesma escolha vale para a aba de captura de tela, que é a que o modo
   automático usa.

## Modo automático (sem clicar)

A Audioteca chama o Umi por linha de comando quando encontra uma pasta de fotos:

```bat
Umi-OCR.exe --path "C:\...\fotos" --output "C:\...\texto.txt"
```

Requisitos: o Umi precisa estar **aberto**, o serviço HTTP ligado (padrão) e a
aba de captura com o modelo Português. Ele varre subpastas e junta o texto.

Se preferir pela API HTTP (porta 1224), o endpoint é `POST /api/ocr` com
`{"base64": ..., "options": {"ocr.language": ..., "data.format": "text"}}` —
útil para integrar em qualquer outra coisa.

## Quando o PDF não tem camada de texto

Sintoma: o laudo diz "média de X caracteres por página, o PDF parece ser só
imagem". Aí o caminho é: exportar as páginas como imagem e rodar o Umi na pasta
(ou usar a aba **Documento em lote** do Umi, que gera um PDF com camada de texto
— mas atenção: só funciona se o modelo estiver em Português).

## Limites

- O modelo latino não é treinado só em português: em página muito ruim ele erra
  palavra, mas mantém o acento.
- Livros de tipografia antiga podem precisar de ajuste de contraste antes.
- Nomes próprios continuam merecendo revisão humana.
