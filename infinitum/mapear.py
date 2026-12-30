#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Descobre os IDs do seu Infinitum e grava no arquivo de configuracao. Nao altera nada no Infinitum.

Uso: python3 mapear.py --env ~/hermes-escritorio/infinitum.env
"""
import argparse
import os

import infinitum_mcp as m


def escolher(titulo, itens, opcional=False):
    print("\n" + titulo)
    for i, x in enumerate(itens, 1):
        print("  %d) %s" % (i, x.get("name")))
    while True:
        r = input("Numero%s: " % (" (Enter para pular)" if opcional else "")).strip()
        if opcional and not r:
            return None
        if r.isdigit() and 1 <= int(r) <= len(itens):
            return itens[int(r) - 1]


def casar_campos(campos):
    achados = {}
    for apelido, pistas in m.CAMPOS.items():
        for c in campos:
            rotulo = m.sem_acento(c.get("label"))
            if c.get("id") not in achados.values() and any(p in rotulo for p in pistas):
                achados[apelido] = c.get("id")
                break
    return achados


def gravar(caminho, novos):
    linhas = []
    if os.path.exists(caminho):
        with open(caminho, encoding="utf-8") as f:
            linhas = [l.rstrip("\n") for l in f if l.split("=", 1)[0].strip() not in novos]
    with open(caminho, "w", encoding="utf-8") as f:
        f.write("\n".join(linhas + ["%s=%s" % kv for kv in novos.items()]) + "\n")
    os.chmod(caminho, 0o600)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--env", required=True)
    caminho = os.path.expanduser(ap.parse_args().env)
    api = m.Infinitum(m.ler_env(caminho))
    try:
        orgs = api.orgs()
        org = orgs[0] if len(orgs) == 1 else escolher("Organizacao:", orgs)
        api.org = org["id"]
        novos = {"INFINITUM_ORG_ID": org["id"]}
        quadro = escolher("Quadro onde entram os leads:", api.quadros())
        novos["INFINITUM_POP_LEADS"] = quadro["id"]
        fases = api.fases(quadro["id"])
        novos["INFINITUM_FASE_ENTRADA"] = escolher("Fase de entrada (lead novo):", fases)["id"]
        for nome in ("QUALIFICADA", "ANALISAR", "DESQUALIFICADA"):
            f = escolher("Fase para lead %s:" % nome, fases, opcional=True)
            novos["INFINITUM_FASE_" + nome] = f["id"] if f else ""
        campos = casar_campos(api.campos(quadro["id"]))
    except m.Erro as e:
        raise SystemExit("Falhou: %s" % e)
    for apelido in m.CAMPOS:
        novos["INFINITUM_CAMPO_" + apelido] = campos.get(apelido, "")
    gravar(caminho, novos)
    print("\nGravado em", caminho)
    faltam = [a for a in m.CAMPOS if a not in campos]
    if faltam:
        print("Campos que nao achei no quadro:", ", ".join(faltam))
    if any(a in faltam for a in m.OBRIGATORIOS):
        raise SystemExit("Crie no quadro os campos de texto 'Telefone' e 'Resumo' e rode de novo.")


if __name__ == "__main__":
    main()
