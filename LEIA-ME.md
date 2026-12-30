# Hermes + Infinitum: SDR de salário-maternidade

## O que vem no pacote

- **SDR (perfil `sdr`)**: atende o lead no WhatsApp, faz a qualificação, cria o card no Infinitum, move de fase e chama vocês. Ele só enxerga o Infinitum: não tem terminal, arquivos, internet nem memória entre conversas.
- **Assistente interno (perfil `escritorio`)**: só para vocês, no terminal da VPS. Lê os quadros, move cards e cria tarefas quando pedirem.

## Antes de começar: duas decisões

1. **Um número, um robô.** Os agentes da Eli que já estão no Infinitum e este SDR **não podem atender o mesmo número**. Se os leads estão chegando hoje e você precisa de resposta agora, ligue a Eli no Infinitum, que já está montada, e coloque o Hermes depois, em um chip separado.
2. **O WhatsApp do Hermes é por QR Code (não é a API oficial).** Existe risco de bloqueio do número. Use um chip só para isso, já com algum tempo de uso, e não faça disparo em massa.

## O que separar

- VPS com Ubuntu (a sua serve com folga).
- Chave do OpenRouter com crédito (openrouter.ai/keys). Defina um limite de gasto na chave.
- Token da API Pública do Infinitum (Integrações > API Pública).
- No Infinitum, um quadro de leads com estes campos de texto: **Telefone** e **Resumo** (obrigatórios); Nome, Situação, Data do parto, Trabalho/INSS, Cidade, Temperatura, Qualificação, Com a equipe (recomendados).
- Fases sugeridas: Novo, Qualificada, Analisar, Desqualificada.

## Instalar

No terminal da VPS:

```bash
apt update && apt install -y git curl python3
git clone https://github.com/pabadvogados-hub/hermes-infinitum-jose-roberto.git hermes-infinitum
cd hermes-infinitum
bash instalar.sh
```

O instalador pergunta os dados, pede as chaves e mostra os seus quadros para escolher.

## Testar antes de abrir para lead

**Primeiro, a trava.** Rode `hermes -p sdr tools list --platform whatsapp`. Só o Infinitum pode estar ligado. Se aparecer terminal, arquivos, internet ou memória ligados, **não pareie o WhatsApp** e me chame.

1. `hermes -p sdr` e escreva: `[contato: 5511999990000] Oi, tive meu bebê mês passado e estou desempregada`. Confira se o card apareceu no Infinitum. Apague o card de teste.
2. Pareie o WhatsApp e ligue o serviço (os comandos aparecem no fim da instalação).
3. De **outro celular**, escreva para o número do robô. Teste texto e áudio, peça para falar com uma pessoa e mande `/help` (não pode responder).
4. Responda pelo celular do robô: ele tem que se calar naquela conversa.

## No dia a dia

- **Assumir uma conversa:** responda pelo WhatsApp do número do robô. Ele fica 72 horas sem falar naquele contato. Para devolver antes, escreva `#robo` na conversa (o cliente vê).
- **Ver o que aconteceu:** `hermes -p sdr logs`
- **Parar tudo:** `hermes -p sdr gateway stop --system`
- **Mudar o roteiro:** edite `sdr/SOUL.md`, rode `bash instalar.sh` de novo e `hermes -p sdr gateway restart --system`.

## O que foi testado e o que não foi

Ver `TESTES.md`. Em resumo: a ligação com o Infinitum foi testada contra um simulador; **falta testar com o seu token e o seu número de WhatsApp**.

## Antes de usar com cliente de verdade

- A advogada responsável precisa ler e aprovar `sdr/SOUL.md`, principalmente os critérios de QUALIFICADA, ANALISAR e DESQUALIFICADA.
- Coloque na política de privacidade que o primeiro atendimento é feito por assistente virtual e que os dados vão para o CRM (LGPD).
- O roteiro cobre só salário-maternidade. Para as outras duas áreas, a gente escreve o roteiro de cada uma.
