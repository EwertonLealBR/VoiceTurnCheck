# VoiceTurnCheck

[English](README.md)

O comando mudou na transcrição ou o agente escolheu outra ação mesmo com o texto correto? O VoiceTurnCheck compara as duas etapas usando registros locais em JSON. Basta ter Python 3.11 ou superior. A ferramenta usa apenas a biblioteca padrão, sem gravar áudio, consultar serviços ou controlar o computador.

## Experimente seis comandos simulados

```sh
python voiceturncheck.py demo.json
python voiceturncheck.py demo.json --json
python -B -m unittest -v
```

Estas três linhas do exemplo mostram por onde começar a investigação.

```text
en-route  text=match  action=mismatch
pt-neg  text=changed  action=mismatch  flags=negation
pt-gap  text=match  action=unknown
```

No primeiro caso, confira como o agente escolheu e executou a ação. No segundo, a transcrição perdeu uma negação e a ação foi diferente da esperada. Os registros, sozinhos, não provam que uma coisa causou a outra. No terceiro, procure o registro da ação antes de classificar o resultado.

## Use seus próprios registros

Crie uma lista JSON em UTF-8 com pelo menos um registro e até 4 MiB por arquivo. Cada registro representa um comando.

```json
[
  {"id":"caso-1","reference":"Abra as notas","transcript":"Abra as notas","expected":"abrir:notas","observed":"abrir:email"},
  {"id":"caso-2","reference":"Não envie","transcript":"Não envie","expected":"no_action","observed":null}
]
```

- Use identificadores únicos e sem dados pessoais. São aceitos de 1 a 80 caracteres ASCII, entre letras, números, pontos, sublinhados e hífens. Comece com letra ou número. O relatório mostra apenas os identificadores e classificações. Preserve os arquivos originais em local privado.
- Em `reference`, informe a frase pretendida. Em `transcript`, informe o que o sistema transcreveu. A transcrição pode ser vazia. A comparação converte o texto para minúsculas, normaliza o Unicode em NFC e ignora espaços repetidos. Acentos, ordem e pontuação contam.
- Em `expected` e `observed`, use rótulos para a ação esperada e a registrada. Eles precisam coincidir exatamente, inclusive nas maiúsculas. Inclua destino ou valor quando forem importantes. Use `no_action` se houver intenção ou decisão explícita de não agir. Quando `observed` estiver ausente ou for `null`, o resultado será `unknown`.
- O aviso `negation` indica diferenças em uma lista curta de negações em português e inglês. O aviso `number` compara sequências de números na ordem em que aparecem, incluindo sinais, separadores decimais e porcentagens. Uma mudança na posição do “não” ou um valor por extenso pode passar sem aviso específico. A ferramenta não deduz intenções, confirma efeitos no computador nem avalia segurança.

Um relatório válido retorna o código 0 por padrão. Com `--strict`, qualquer diferença de texto, ação divergente ou ação desconhecida retorna 1. Uma entrada inválida retorna 2 sem relatório parcial. A opção `--json` produz um resumo estruturado com os resultados individuais.

## Compare os testes do OpenSky

Use uma cópia local do [JSON do teste](https://github.com/saadkamal/opensky/blob/main/docs/benchmarks/whisper-languages.json). Em outro arquivo JSON em UTF-8, associe cada idioma à frase de referência do [script correspondente](https://github.com/saadkamal/opensky/blob/main/scripts/check-languages.js). Um exemplo fictício do formato é `{"en":"Open notes","pt":"Abrir notas"}`. Substitua pelos identificadores e frases do seu teste.

```sh
python voiceturncheck.py whisper-languages.json --opensky refs.json --json
```

As listas `primary` e `comparison` precisam ter os mesmos pares de idioma (`id`) e repetição (`run`, inteiro positivo). O adaptador compara `text` com a referência e preserva o resultado registrado para o atalho (`match`, `miss`, `wrong action`). O [teste do OpenSky](https://github.com/saadkamal/opensky/blob/main/docs/benchmarks/whisper.md) termina na seleção do atalho. Assim, todas as ações ficam como `unknown` e o modo estrito sempre retorna 1 nesse formato. O pacote contém apenas exemplos simulados.
