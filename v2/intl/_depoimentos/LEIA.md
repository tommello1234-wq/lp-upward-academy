# Depoimentos traduzidos (/wdf-en e /wdf-es)

Rascunho de 30/11/2026, ainda não publicado. Esta pasta fica fora do site, porque o `.vercelignore` esconde `v2/intl/`.

**Ideia:** refazer cada print em inglês e em espanhol trocando só o texto. O balão, o fundo, a hora, as reações,
os emojis e os prévios de link continuam com os pixels do print original.

**Teste:** o print refeito em português saiu igual ao original.

- `amostra/amostra-3250.png`: original, EN e ES lado a lado. Mostrado ao dono em 30/11.
- `ferramenta/render.mjs` desenha o texto com a fonte do print (Roboto no Android, SF no iPhone) e mede as linhas.
- `ferramenta/compose.py` apaga o texto antigo e cola o novo. Quando o texto muda de número de linhas, ele estica
  ou encolhe o balão e guarda a hora e o emoji originais.
  - Uso: `python3 ferramenta/compose.py specs/<x>.json en|es|pt <saida.png>`.
  - O `pt` serve de teste: tem de sair igual ao original.
- `ferramenta/cal.mjs` mede a largura de uma linha para calibrar o espaçamento das letras.
- Precisa do Playwright com o Chrome do sistema. Este repositório não tem `node_modules`; crie um atalho:
  `ln -s ../../../../../editor-do-futuro/node_modules ferramenta/node_modules`.
- Pegadinha: a fonte só vale depois de `document.fonts.load`. Sem isso, a medida sai com a fonte reserva e o
  espaçamento fica errado.
- **Fonte do iPhone:** o Chrome não entende `-apple-system`, que cai em Times; a ferramenta já troca por `system-ui`.
  - Para bater com o iPhone, use `"css": "font-variation-settings:\"opsz\" 17"` (corpo de texto da SF) e `ls` negativo.
  - Exemplo do vídeo do Guto: 28px, opsz 17, ls −0,9.
- **WhatsApp do computador:** a fonte é Helvetica Neue.
- Texto de vídeo é um pouco borrado: use `"blur": 0.4`.
