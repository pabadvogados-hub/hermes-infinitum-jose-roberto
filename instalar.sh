#!/usr/bin/env bash
# Instala o Hermes (se precisar) e cria os perfis "sdr" e "escritorio". Pode rodar de novo: atualiza os arquivos.
set -euo pipefail
ORIGEM="$(cd "$(dirname "$0")" && pwd)"
PASTA="$HOME/hermes-escritorio"
RAIZ="${HERMES_HOME:-$HOME/.hermes}"
export PATH="$HOME/.local/bin:$PATH"

command -v python3 >/dev/null || { echo "Instale o python3: apt install -y python3"; exit 1; }
command -v curl >/dev/null || { echo "Instale o curl: apt install -y curl"; exit 1; }
if ! command -v hermes >/dev/null; then
  echo ">> Instalando o Hermes Agent (instalador oficial da Nous Research)..."
  curl -fsSL https://hermes-agent.nousresearch.com/install.sh | bash -s -- --skip-setup
  command -v hermes >/dev/null || { echo "Feche o terminal, abra de novo e rode este instalador outra vez."; exit 1; }
fi

echo; echo "== Dados do escritorio (Enter mantem o que ja estava) =="
mkdir -p "$PASTA"; chmod 700 "$PASTA"
[ -f "$PASTA/respostas" ] && . "$PASTA/respostas"
perguntar() { local atual="${!1:-}" r; read -rp "$2${atual:+ [$atual]}: " r; printf -v "$1" '%s' "${r:-$atual}"; }
segredo()   { local r; read -rsp "$2 (nao aparece na tela): " r; echo; printf -v "$1" '%s' "$r"; }
perguntar ESCRITORIO "Nome do escritorio"
perguntar ASSISTENTE "Nome da assistente virtual"
perguntar DONO "Seu WhatsApp pessoal, com 55 e DDD (so numeros)"
[ -n "${ESCRITORIO:-}" ] && [ -n "${ASSISTENTE:-}" ] && [ -n "${DONO:-}" ] || { echo "Os tres sao obrigatorios."; exit 1; }
DONO="$(printf '%s' "$DONO" | tr -cd '0-9')"
printf 'ESCRITORIO=%q\nASSISTENTE=%q\nDONO=%q\n' "$ESCRITORIO" "$ASSISTENTE" "$DONO" > "$PASTA/respostas"

cp "$ORIGEM/infinitum/infinitum_mcp.py" "$ORIGEM/infinitum/mapear.py" "$PASTA/"
touch "$PASTA/infinitum.env"; chmod 600 "$PASTA/infinitum.env"
if ! grep -q '^INFINITUM_PUBLIC_TOKEN=.' "$PASTA/infinitum.env"; then
  segredo T "Token da API Publica do Infinitum (Integracoes > API Publica)"
  echo "INFINITUM_PUBLIC_TOKEN=$T" >> "$PASTA/infinitum.env"
fi
CHAVE="$(grep -h '^OPENROUTER_API_KEY=' "$RAIZ/profiles/sdr/.env" 2>/dev/null | head -1 | cut -d= -f2- || true)"
[ -n "$CHAVE" ] || segredo CHAVE "Chave do OpenRouter (openrouter.ai/keys)"

modelo() {  # origem destino
  python3 - "$1" "$2" "$PASTA" "$ESCRITORIO" "$ASSISTENTE" "$DONO" <<'PY'
import sys
o, d, pasta, esc, ass, dono = sys.argv[1:]
t = open(o, encoding="utf-8").read()
for k, v in {"{{PASTA}}": pasta, "{{ESCRITORIO}}": esc, "{{ASSISTENTE}}": ass, "{{DONO}}": dono}.items():
    t = t.replace(k, v)
open(d, "w", encoding="utf-8").write(t)
PY
}
definir() {  # arquivo chave valor
  touch "$1"; chmod 600 "$1"
  { grep -v "^$2=" "$1" || true; echo "$2=$3"; } > "$1.tmp"; chmod 600 "$1.tmp"; mv "$1.tmp" "$1"
}

for P in sdr escritorio; do
  D="$RAIZ/profiles/$P"
  [ -d "$D" ] || hermes profile create "$P" --no-skills
  mkdir -p "$D"
  modelo "$ORIGEM/$P/config.yaml" "$D/config.yaml"
  modelo "$ORIGEM/$P/SOUL.md" "$D/SOUL.md"
  definir "$D/.env" OPENROUTER_API_KEY "$CHAVE"
done

mkdir -p "$RAIZ/profiles/sdr/plugins"
cp -r "$ORIGEM/sdr/plugins/atendimento" "$RAIZ/profiles/sdr/plugins/"
E="$RAIZ/profiles/sdr/.env"
definir "$E" WHATSAPP_ENABLED true
definir "$E" WHATSAPP_MODE bot
definir "$E" WHATSAPP_DM_POLICY open
definir "$E" WHATSAPP_ALLOWED_USERS '*'
definir "$E" WHATSAPP_ALLOW_ALL_USERS true
definir "$E" WHATSAPP_GROUP_POLICY disabled
definir "$E" WHATSAPP_FORWARD_OWNER_MESSAGES true
definir "$E" WHATSAPP_HOME_CHANNEL "$DONO"
definir "$E" WHATSAPP_REPLY_PREFIX ''

echo; echo "== Ligando ao Infinitum =="
( cd "$PASTA" && python3 mapear.py --env "$PASTA/infinitum.env" )

cat <<FIM

Pronto. Falta:
  1. Testar sem WhatsApp:   hermes -p sdr
  2. Parear o numero:       hermes -p sdr whatsapp        (leia o QR Code com o celular do NUMERO DO ROBO)
  3. Ligar o servico:       hermes -p sdr gateway install --system --run-as-user $(whoami) --start-now
  4. Assistente interno:    hermes -p escritorio
FIM
