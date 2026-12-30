#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Servidor MCP (stdio) que liga o Hermes ao Infinitum pela API publica.

Dois modos:
  --modo sdr         ferramentas do robo que fala com o lead: so grava o proprio lead e chama a equipe
  --modo escritorio  ferramentas do assistente interno: le quadros e cards, atualiza, move, cria tarefa

So usa a biblioteca padrao do Python. Configuracao em um arquivo .env (--env).
A API publica do Infinitum NAO tem mensagens de WhatsApp: ela trabalha com quadros (POPs), fases,
campos e cards.
"""
import argparse
import json
import os
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request

BASE_PADRAO = "https://public.infinitum.app.br/api/v1/public"

# apelido do campo -> pistas no nome do campo criado no quadro
CAMPOS = {
    "TELEFONE": ["telefone", "whatsapp", "celular"],
    "NOME": ["nome"],
    "SITUACAO": ["situacao"],
    "DATA_PARTO": ["parto", "nascimento do bebe"],
    "TRABALHO_INSS": ["inss", "trabalho"],
    "CIDADE": ["cidade"],
    "TEMPERATURA": ["temperatura"],
    "QUALIFICACAO": ["qualificacao"],
    "COM_EQUIPE": ["com a equipe", "atendimento humano"],
    "RESUMO": ["resumo"],
}
OBRIGATORIOS = ("TELEFONE", "RESUMO")


class Erro(RuntimeError):
    pass


def ler_env(caminho):
    cfg = {}
    if caminho and os.path.exists(caminho):
        with open(caminho, encoding="utf-8") as f:
            for linha in f:
                linha = linha.strip()
                if linha and not linha.startswith("#") and "=" in linha:
                    k, v = linha.split("=", 1)
                    cfg[k.strip()] = v.strip().strip('"').strip("'")
    for k, v in os.environ.items():
        if k.startswith("INFINITUM_"):
            cfg[k] = v
    return cfg


def digitos(t):
    return re.sub(r"\D", "", str(t or ""))


def chave_fone(t):
    """DDD + 8 ultimos digitos: ignora o 55 e o nono digito."""
    d = digitos(t)
    if d.startswith("55") and len(d) >= 12:
        d = d[2:]
    return d[:2] + d[-8:] if len(d) >= 10 else ""


def sem_acento(s):
    return unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()


def lista(r, *chaves):
    if isinstance(r, list):
        return r
    if isinstance(r, dict):
        for k in chaves + ("data", "items", "cards", "results"):
            if isinstance(r.get(k), list):
                return r[k]
    return []


def dado(r):
    if isinstance(r, dict) and isinstance(r.get("data"), dict):
        return r["data"]
    return r if isinstance(r, dict) else {}


class Infinitum:
    def __init__(self, cfg):
        self.cfg = cfg
        self.base = (cfg.get("INFINITUM_BASE_URL") or BASE_PADRAO).rstrip("/")
        self.org = cfg.get("INFINITUM_ORG_ID", "")

    def req(self, metodo, caminho, params=None, corpo=None):
        token = self.cfg.get("INFINITUM_PUBLIC_TOKEN")
        if not token:
            raise Erro("Falta INFINITUM_PUBLIC_TOKEN no arquivo de configuracao.")
        url = self.base + caminho
        if params:
            url += "?" + urllib.parse.urlencode(params)
        req = urllib.request.Request(url, method=metodo,
                                     data=None if corpo is None else json.dumps(corpo).encode("utf-8"),
                                     headers={"X-Public-Token": token, "Accept": "application/json",
                                              "Content-Type": "application/json",
                                              "User-Agent": "hermes-infinitum/1.0"})
        for tentativa in range(3):
            try:
                with urllib.request.urlopen(req, timeout=30) as r:
                    texto = r.read().decode("utf-8", "replace")
                    return json.loads(texto) if texto.strip() else {}
            except urllib.error.HTTPError as e:
                # 429 nunca gravou nada: pode repetir. 5xx so repete em leitura, para nao duplicar card.
                if tentativa < 2 and (e.code == 429 or (e.code >= 500 and metodo == "GET")):
                    time.sleep(5)
                    continue
                raise Erro("Infinitum %s %s -> HTTP %s: %s" % (metodo, caminho, e.code,
                                                              e.read().decode("utf-8", "replace")[:200]))
            except (urllib.error.URLError, TimeoutError, ValueError) as e:
                if tentativa < 2 and metodo == "GET":
                    time.sleep(3)
                    continue
                raise Erro("Infinitum sem resposta (%s)" % e.__class__.__name__)

    # leitura
    def orgs(self):
        r = self.req("GET", "/organizations/my")
        return lista(r) or [dado(r)]

    def quadros(self):
        return lista(self.req("GET", "/organizations/%s/pops" % self.org, {"limit": 100}))

    def fases(self, pop):
        f = dado(self.req("GET", "/pops/%s" % pop)).get("phases")
        return f if isinstance(f, list) else lista(self.req("GET", "/pops/%s/phases" % pop))

    def campos(self, pop):
        return lista(self.req("GET", "/pop-fields/by-pop", {"pop_id": pop, "limit": 200}))

    def cards(self, pop):
        todos = []
        for pagina in range(1, 31):
            lote = lista(self.req("GET", "/cards", {"organization_id": self.org, "pop_id": pop,
                                                    "limit": 100, "page": pagina}))
            todos.extend(lote)
            if len(lote) < 100:
                break
        return todos

    def card(self, card_id):
        return dado(self.req("GET", "/cards/%s" % card_id))

    # escrita
    def criar_card(self, pop, fase, titulo, valores):
        return dado(self.req("POST", "/cards", corpo={
            "organization_id": self.org, "pop_id": pop, "phase_id": fase, "title": titulo[:250],
            "values": [{"field_id": k, "value": v} for k, v in valores.items()]}))

    def atualizar(self, card_id, novos):
        """O PUT substitui a lista inteira de valores: sempre junta com o que ja esta no card."""
        atuais = valores_de(self.card(card_id))
        atuais.update(novos)
        return self.req("PUT", "/cards/%s" % card_id,
                        corpo={"values": [{"field_id": k, "value": v} for k, v in atuais.items()]})

    def mover(self, card_id, fase):
        return self.req("PUT", "/cards/%s/move" % card_id, corpo={"new_phase_id": fase, "position": 0})

    def tarefa(self, pop, card_id, titulo, data=None):
        corpo = {"organization_id": self.org, "title": titulo[:250], "priority": "high", "status": "pendente"}
        if data:
            corpo["due_date"] = data[:10]
        if self.cfg.get("INFINITUM_RESPONSAVEL_ID"):
            corpo["assigned_to_ids"] = [self.cfg["INFINITUM_RESPONSAVEL_ID"]]
        return dado(self.req("POST", "/pops/%s/cards/%s/tasks" % (pop, card_id), corpo=corpo))


def valores_de(card):
    return {str(v["field_id"]): v.get("value") for v in (card or {}).get("values") or [] if v.get("field_id")}


# ------------------------------------------------------------------ lead (SDR)
class Lead:
    def __init__(self, api):
        self.api, self.cfg = api, api.cfg

    def _conf(self):
        pop, fase = self.cfg.get("INFINITUM_POP_LEADS"), self.cfg.get("INFINITUM_FASE_ENTRADA")
        faltam = [c for c in OBRIGATORIOS if not self.cfg.get("INFINITUM_CAMPO_" + c)]
        if not pop or not fase or faltam:
            raise Erro("Quadro de leads nao configurado. Rode mapear.py. Faltando: %s"
                       % ", ".join(faltam or ["quadro/fase"]))
        return pop, fase

    def achar(self, pop, telefone):
        campo, alvo = self.cfg["INFINITUM_CAMPO_TELEFONE"], chave_fone(telefone)
        for c in self.api.cards(pop):
            if chave_fone(valores_de(c).get(campo)) == alvo:
                return c
        return None

    def registrar(self, args):
        pop, fase_entrada = self._conf()
        telefone = digitos(args.get("telefone"))
        if not chave_fone(telefone):
            raise Erro("Telefone invalido: informe DDD e numero.")
        card = self.achar(pop, telefone)
        antes = valores_de(self.api.card(card["id"])) if card else {}
        novos = {}
        for apelido in CAMPOS:
            uuid = self.cfg.get("INFINITUM_CAMPO_" + apelido)
            valor = str(args.get(apelido.lower()) or "").strip()
            if uuid and valor:
                novos[uuid] = valor[:2000]
        novos[self.cfg["INFINITUM_CAMPO_TELEFONE"]] = telefone
        # o resumo nunca e apagado: a anotacao nova entra embaixo da antiga
        campo_resumo = self.cfg["INFINITUM_CAMPO_RESUMO"]
        resumo = str(args.get("resumo") or "").strip()
        if resumo:
            antigo = str(antes.get(campo_resumo) or "")
            novos[campo_resumo] = (antigo + "\n" if antigo else "") + "[%s] %s" % (time.strftime("%d/%m %H:%M"), resumo[:2000])
        if card:
            self.api.atualizar(card["id"], novos)
            card_id = card["id"]
        else:
            nome = str(args.get("nome") or "Lead").strip()
            card_id = self.api.criar_card(pop, fase_entrada, "%s - %s" % (nome, telefone), novos).get("id")
            if not card_id:
                raise Erro("O Infinitum nao devolveu o card criado.")
        fase = self.cfg.get("INFINITUM_FASE_" + str(args.get("qualificacao") or "").upper())
        if fase:
            self.api.mover(card_id, fase)
        return card_id

    def chamar_equipe(self, args):
        pop, _ = self._conf()
        motivo = str(args.get("motivo") or "").strip() or "pediu atendimento humano"
        dados = {"telefone": args.get("telefone"), "nome": args.get("nome"), "com_equipe": "SIM",
                 "resumo": "CHAMAR PESSOA DA EQUIPE: " + motivo, "qualificacao": "ANALISAR"}
        card_id = self.registrar(dados)
        try:
            self.api.tarefa(pop, card_id, "Atender lead no WhatsApp: " + motivo, time.strftime("%Y-%m-%d"))
        except Erro as e:
            print("tarefa nao criada: %s" % e, file=sys.stderr)


def T(nome, descricao, props, obrig=()):
    return {"name": nome, "description": descricao,
            "inputSchema": {"type": "object", "properties": {k: {"type": "string", "description": v} for k, v in props.items()},
                            "required": list(obrig)}}


FERRAMENTAS = {
    "sdr": [
        T("registrar_lead", "Grava ou atualiza o lead desta conversa no Infinitum.", {
            "telefone": "numero do contato, exatamente o que veio em [contato: ...]",
            "nome": "nome da pessoa", "situacao": "gravida, bebe nasceu, adocao, outra",
            "data_parto": "data do parto, prevista ou da guarda", "trabalho_inss": "como trabalhava/contribuia",
            "cidade": "cidade e estado", "temperatura": "FRIO, MORNO ou QUENTE",
            "qualificacao": "QUALIFICADA, ANALISAR ou DESQUALIFICADA",
            "resumo": "so fatos que a pessoa contou"}, ("telefone", "resumo")),
        T("chamar_equipe", "Passa a conversa para uma pessoa do escritorio.", {
            "telefone": "numero que veio em [contato: ...]", "nome": "nome da pessoa",
            "motivo": "por que precisa de uma pessoa"}, ("telefone", "motivo")),
    ],
    "escritorio": [
        T("listar_quadros", "Lista os quadros (POPs) do Infinitum.", {}),
        T("ver_quadro", "Fases e campos de um quadro.", {"quadro_id": "id do quadro"}, ("quadro_id",)),
        T("listar_cards", "Cards de um quadro, com filtro opcional por texto.",
          {"quadro_id": "id do quadro", "busca": "texto a procurar no card"}, ("quadro_id",)),
        T("ver_card", "Detalhe de um card.", {"card_id": "id do card"}, ("card_id",)),
        T("atualizar_campo", "Grava o valor de um campo do card. So com pedido do usuario.",
          {"card_id": "id do card", "campo_id": "id do campo", "valor": "novo valor"}, ("card_id", "campo_id", "valor")),
        T("mover_card", "Move o card de fase. So com pedido do usuario.",
          {"card_id": "id do card", "fase_id": "id da fase"}, ("card_id", "fase_id")),
        T("criar_tarefa", "Cria tarefa em um card. So com pedido do usuario.",
          {"quadro_id": "id do quadro", "card_id": "id do card", "titulo": "o que fazer", "data": "AAAA-MM-DD"},
          ("quadro_id", "card_id", "titulo")),
    ],
}


def executar(modo, api, nome, a):
    if nome not in [f["name"] for f in FERRAMENTAS[modo]]:
        raise Erro("Ferramenta nao disponivel: %s" % nome)
    if nome == "registrar_lead":
        Lead(api).registrar(a)
        return "Lead registrado."          # nao devolve dados do card para a conversa com o lead
    if nome == "chamar_equipe":
        Lead(api).chamar_equipe(a)
        return "Equipe avisada no Infinitum."
    if nome == "listar_quadros":
        r = [{"id": q.get("id"), "nome": q.get("name")} for q in api.quadros()]
    elif nome == "ver_quadro":
        r = {"fases": [{"id": f.get("id"), "nome": f.get("name")} for f in api.fases(a["quadro_id"])],
             "campos": [{"id": c.get("id"), "nome": c.get("label"), "tipo": c.get("type")} for c in api.campos(a["quadro_id"])]}
    elif nome == "listar_cards":
        busca = sem_acento(a.get("busca"))
        achados = [c for c in api.cards(a["quadro_id"]) if not busca or busca in sem_acento(json.dumps(c, ensure_ascii=False))]
        r = {"total": len(achados), "cards": [{"id": c.get("id"), "titulo": c.get("title"),
                                              "fase_id": c.get("phase_id")} for c in achados[:80]]}
    elif nome == "ver_card":
        r = api.card(a["card_id"])
    elif nome == "atualizar_campo":
        api.atualizar(a["card_id"], {a["campo_id"]: a["valor"]})
        return "Campo gravado."
    elif nome == "mover_card":
        api.mover(a["card_id"], a["fase_id"])
        return "Card movido."
    else:
        api.tarefa(a["quadro_id"], a["card_id"], a["titulo"], a.get("data"))
        return "Tarefa criada."
    return json.dumps(r, ensure_ascii=False)


def tratar(modo, api, msg):
    metodo, ident = msg.get("method"), msg.get("id")
    if ident is None:
        return None
    ok = lambda r: {"jsonrpc": "2.0", "id": ident, "result": r}
    if metodo == "initialize":
        return ok({"protocolVersion": (msg.get("params") or {}).get("protocolVersion", "2024-11-05"),
                   "capabilities": {"tools": {}}, "serverInfo": {"name": "infinitum", "version": "1.0"}})
    if metodo == "ping":
        return ok({})
    if metodo == "tools/list":
        return ok({"tools": FERRAMENTAS[modo]})
    if metodo == "tools/call":
        p = msg.get("params") or {}
        try:
            texto, erro = executar(modo, api, p.get("name"), p.get("arguments") or {}), False
        except (Erro, KeyError) as e:
            texto, erro = "ERRO: %s" % e, True
        return ok({"content": [{"type": "text", "text": texto}], "isError": erro})
    return {"jsonrpc": "2.0", "id": ident, "error": {"code": -32601, "message": "metodo desconhecido"}}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--modo", choices=sorted(FERRAMENTAS), required=True)
    ap.add_argument("--env", default="")
    args = ap.parse_args()
    api = Infinitum(ler_env(args.env))
    sys.stdin.reconfigure(encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    for linha in sys.stdin:
        linha = linha.strip()
        if not linha:
            continue
        try:
            resposta = tratar(args.modo, api, json.loads(linha))
        except ValueError:
            continue
        if resposta is not None:
            sys.stdout.write(json.dumps(resposta, ensure_ascii=False) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
