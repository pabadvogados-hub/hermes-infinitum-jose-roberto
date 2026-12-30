# -*- coding: utf-8 -*-
"""Antes de cada mensagem do WhatsApp:
1. se quem digitou foi o escritorio (no celular do numero), pausa o robo naquela conversa;
2. se a conversa esta pausada, ou e comando "/" de quem nao e o responsavel, descarta;
3. senao, escreve [contato: numero] na frente, para o agente gravar o lead certo.

Na conversa do cliente, escreva  #robo  para o robo voltar a atender.
"""
import json
import os
import re
import time

PASTA = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ARQUIVO = os.path.join(PASTA, "pausadas.json")


def _ler():
    try:
        with open(ARQUIVO, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _gravar(d):
    with open(ARQUIVO + ".tmp", "w", encoding="utf-8") as f:
        json.dump(d, f)
    os.replace(ARQUIVO + ".tmp", ARQUIVO)


def _numero(source):
    ident = str(getattr(source, "user_id", "") or getattr(source, "chat_id", "") or "")
    if ident.endswith("@lid"):          # o WhatsApp as vezes esconde o numero: tenta o mapa da sessao
        try:
            from gateway.whatsapp_identity import canonical_whatsapp_identifier
            ident = canonical_whatsapp_identifier(ident) or ident
        except Exception:
            pass
        if ident.endswith("@lid"):
            return ""
    return re.sub(r"\D", "", ident.split("@")[0].split(":")[0])


def antes_de_despachar(event=None, **_):
    source = getattr(event, "source", None)
    plataforma = getattr(source, "platform", None)
    if str(getattr(plataforma, "value", plataforma)) != "whatsapp":
        return None
    chat = str(source.chat_id)
    texto = event.text or ""
    pausadas = _ler()
    if (event.metadata or {}).get("whatsapp_from_owner"):
        if "#robo" in texto.lower():
            pausadas.pop(chat, None)
        else:
            horas = float(os.environ.get("PAUSA_HORAS") or 72)
            pausadas[chat] = time.time() + horas * 3600
        _gravar(pausadas)
        return {"action": "skip", "reason": "mensagem do escritorio"}
    if pausadas.get(chat, 0) > time.time():
        return {"action": "skip", "reason": "conversa com a equipe"}
    numero = _numero(source)
    dono = re.sub(r"\D", "", os.environ.get("WHATSAPP_HOME_CHANNEL", "").split("@")[0])
    if texto.lstrip().startswith("/") and not (numero and numero == dono):
        return {"action": "skip", "reason": "comando de quem nao e o responsavel"}
    limpo = re.sub(r"\[\s*contato\s*:[^\]]*\]", "", texto, flags=re.I).strip()
    marca = numero or "numero oculto, pergunte o telefone com DDD"
    return {"action": "rewrite", "text": "[contato: %s] %s" % (marca, limpo)}


def register(ctx):
    ctx.register_hook("pre_gateway_dispatch", antes_de_despachar)
