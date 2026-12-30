#!/usr/bin/env python3
"""Infinitum de mentira, so para teste local. Guarda tudo na memoria e mostra em GET /estado."""
import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

FASES = [{"id": "f1", "name": "Novo"}, {"id": "f2", "name": "Qualificada"},
         {"id": "f3", "name": "Analisar"}, {"id": "f4", "name": "Desqualificada"}]
NOMES = ["Telefone", "Nome", "Situação", "Data do parto", "Trabalho/INSS", "Cidade", "Temperatura",
         "Qualificação", "Com a equipe", "Resumo"]
CAMPOS = [{"id": "c%d" % i, "label": n, "type": "text"} for i, n in enumerate(NOMES)]
CARDS, TAREFAS = {}, []


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def responder(self, obj, cod=200):
        b = json.dumps(obj).encode()
        self.send_response(cod)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        p = urlparse(self.path).path
        if p == "/estado":
            return self.responder({"cards": CARDS, "tarefas": TAREFAS})
        if p == "/organizations/my":
            return self.responder({"data": [{"id": "o1", "name": "Escritorio Teste"}]})
        if p == "/organizations/o1/pops":
            return self.responder({"data": [{"id": "p1", "name": "Leads"}]})
        if p == "/pops/p1":
            return self.responder({"id": "p1", "phases": FASES})
        if p == "/pop-fields/by-pop":
            return self.responder({"data": CAMPOS})
        if p == "/cards":
            return self.responder({"data": list(CARDS.values())})
        if p.startswith("/cards/"):
            return self.responder(CARDS.get(p.split("/")[2], {}))
        self.responder({"message": "nao existe"}, 404)

    def corpo(self):
        return json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")

    def do_POST(self):
        c = self.corpo()
        if self.path == "/cards":
            c["id"] = "k%d" % (len(CARDS) + 1)
            CARDS[c["id"]] = c
            return self.responder(c, 201)
        if self.path.endswith("/tasks"):
            TAREFAS.append(c)
            return self.responder(c, 201)
        self.responder({"message": "nao existe"}, 404)

    def do_PUT(self):
        c, partes = self.corpo(), self.path.split("/")
        card = CARDS[partes[2]]
        if self.path.endswith("/move"):
            card["phase_id"] = c["new_phase_id"]
        else:
            card["values"] = c["values"]
        self.responder(card)


ThreadingHTTPServer(("127.0.0.1", int(sys.argv[1])), H).serve_forever()
