# O que foi testado (30/12/2026)

Rodar de novo: `python3 testes/testar.py` (sem internet e sem chave).

## Passou (13 de 13), contra um Infinitum simulado

- Mapeamento do quadro, fases e campos.
- SDR só grava o lead e chama a equipe; não lê cards.
- Mesmo telefone em formatos diferentes não duplica card; o resumo acumula.
- Passagem para a equipe move o card e cria a tarefa.
- O robô se cala quando a equipe responde e volta com `#robo`.
- Comando `/` de quem não é o responsável é descartado.

## Ainda NÃO testado. Confira na sua VPS

| O quê | Como conferir |
|---|---|
| O SDR só enxerga o Infinitum (o mais importante) | `hermes -p sdr tools list --platform whatsapp`: não pode aparecer terminal, arquivos, internet nem memória ligados |
| A ligação Hermes > Infinitum abre | `hermes -p sdr mcp test infinitum` |
| O plugin carregou | `hermes -p sdr plugins list` mostra `atendimento` |
| Seu token e seu quadro reais | instalador e conversa de teste do LEIA-ME |
| Criar tarefa pela API do Infinitum | peça para falar com uma pessoa e veja se a tarefa aparece (se não aparecer, o card ainda é marcado e movido) |
| WhatsApp: texto, áudio e silêncio após sua resposta | testes 3 e 4 do LEIA-ME |
| Como o modelo se comporta com lead | converse fingindo ser lead, inclusive tentando tirar ele do roteiro |

A instalação completa do Hermes com este pacote ainda não foi executada do zero. Se algum comando reclamar, me mande a mensagem de erro.
