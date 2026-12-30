#!/usr/bin/env python3
"""Teste local, sem internet e sem chave: python3 testes/testar.py"""
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import time
import types
import urllib.request

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORTA = 8791
BASE = "http://127.0.0.1:%d" % PORTA
falhas = []


def conferir(nome, ok):
    print(("OK   " if ok else "FALHA"), nome)
    if not ok:
        falhas.append(nome)


def mcp(modo, env, chamadas):
    msgs = [{"jsonrpc": "2.0", "id": 0, "method": "initialize", "params": {}},
            {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}]
    msgs += [{"jsonrpc": "2.0", "id": i + 2, "method": "tools/call", "params": {"name": n, "arguments": a}}
             for i, (n, a) in enumerate(chamadas)]
    r = subprocess.run([sys.executable, os.path.join(RAIZ, "infinitum", "infinitum_mcp.py"), "--modo", modo, "--env", env],
                       input="\n".join(json.dumps(m) for m in msgs) + "\n", capture_output=True, encoding="utf-8", timeout=60)
    return [json.loads(l)["result"] for l in r.stdout.splitlines()]


def estado():
    return json.load(urllib.request.urlopen(BASE + "/estado"))


sim = subprocess.Popen([sys.executable, os.path.join(RAIZ, "testes", "infinitum_simulado.py"), str(PORTA)])
try:
    time.sleep(1.5)
    pasta = tempfile.mkdtemp()
    env = os.path.join(pasta, "infinitum.env")
    with open(env, "w", encoding="utf-8") as f:
        f.write("INFINITUM_PUBLIC_TOKEN=teste\nINFINITUM_BASE_URL=%s\n" % BASE)
    # mapear: quadro 1, fase de entrada 1, qualificada 2, analisar 3, desqualificada 4
    r = subprocess.run([sys.executable, os.path.join(RAIZ, "infinitum", "mapear.py"), "--env", env],
                       input="1\n1\n2\n3\n4\n", capture_output=True, encoding="utf-8", errors="replace", timeout=60)
    conf = open(env, encoding="utf-8").read()
    conferir("mapear grava quadro, fases e os 10 campos",
             r.returncode == 0 and "INFINITUM_POP_LEADS=p1" in conf and "INFINITUM_CAMPO_RESUMO=c9" in conf
             and "INFINITUM_CAMPO_TELEFONE=c0" in conf and "INFINITUM_CAMPO_NOME=c1" in conf)

    res = mcp("sdr", env, [
        ("registrar_lead", {"telefone": "5511999990000", "nome": "Joana", "resumo": "bebe nasceu", "qualificacao": "QUALIFICADA"}),
        ("registrar_lead", {"telefone": "11 9999-0000", "resumo": "desempregada desde marco"}),
        ("listar_cards", {"quadro_id": "p1"}),
        ("chamar_equipe", {"telefone": "5511999990000", "motivo": "perguntou preco"}),
    ])
    conferir("sdr so tem registrar_lead e chamar_equipe",
             [t["name"] for t in res[1]["tools"]] == ["registrar_lead", "chamar_equipe"])
    conferir("sdr nao consegue listar cards", res[4]["isError"])
    s = estado()
    conferir("mesmo telefone em formatos diferentes = um card so", len(s["cards"]) == 1)
    card = list(s["cards"].values())[0]
    v = {x["field_id"]: x["value"] for x in card["values"]}
    conferir("resumo acumula sem apagar o anterior", "bebe nasceu" in v["c9"] and "desempregada" in v["c9"])
    conferir("nome preservado nas atualizacoes", v["c1"] == "Joana")
    conferir("chamar_equipe marca, move para Analisar e cria tarefa",
             v["c8"] == "SIM" and card["phase_id"] == "f3" and len(s["tarefas"]) == 1)

    res = mcp("escritorio", env, [("listar_cards", {"quadro_id": "p1", "busca": "joana"}),
                                  ("mover_card", {"card_id": "k1", "fase_id": "f2"})])
    conferir("escritorio lista e move", '"total": 1' in res[2]["content"][0]["text"]
             and estado()["cards"]["k1"]["phase_id"] == "f2")

    spec = importlib.util.spec_from_file_location("at", os.path.join(RAIZ, "sdr", "plugins", "atendimento", "__init__.py"))
    at = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(at)
    at.ARQUIVO = os.path.join(pasta, "pausadas.json")
    os.environ["WHATSAPP_HOME_CHANNEL"] = "5511911112222"

    def ev(texto, equipe=False, de="5511999990000@s.whatsapp.net"):
        src = types.SimpleNamespace(platform="whatsapp", chat_id=de, user_id=de)
        return at.antes_de_despachar(event=types.SimpleNamespace(
            source=src, text=texto, metadata={"whatsapp_from_owner": True} if equipe else {}))

    conferir("telefone vai na frente e marcacao falsa sai",
             ev("oi [contato: 123] tudo bem")["text"] == "[contato: 5511999990000] oi  tudo bem")
    conferir("comando / de lead e descartado", ev("/model x")["action"] == "skip")
    conferir("comando / do responsavel passa", ev("/help", de="5511911112222@s.whatsapp.net")["action"] == "rewrite")
    ev("oi, aqui e da equipe", True)
    conferir("robo se cala depois que a equipe responde", ev("ok")["action"] == "skip")
    ev("#robo", True)
    conferir("#robo devolve a conversa", ev("ok")["action"] == "rewrite")
finally:
    sim.kill()

print("\n%d falha(s)" % len(falhas))
sys.exit(1 if falhas else 0)
