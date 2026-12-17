"""Simulação (não é medição) do efeito de temperatura, top K e top P na escolha do próximo token.

Usa só a biblioteca padrão. A distribuição de candidatos abaixo é ILUSTRATIVA: um modelo real tem milhares de candidatos
e outras proporções. Serve para mostrar o sentido do efeito de cada parâmetro, não para prever a sua máquina.

Cenário: um ponto de escolha moderadamente incerto (por exemplo, qual termo buscar ou qual palavra usar). Três coisas
são calculadas, de forma exata (sem sorteio):
- quantos candidatos ainda podem ser escolhidos;
- a chance de duas execuções da mesma pergunta escolherem o mesmo token (estabilidade);
- a chance de, em 100 escolhas, sair ao menos um candidato "improvável" (aquele com menos de 5 % no modelo puro, a fonte
  típica de erros e de "viagens" da resposta).

    python scripts/simular_parametros.py
"""

from __future__ import annotations

import math

# logits ilustrativos: 1 certo, 2 parecidos e uma "cauda" de 29 candidatos fracos
LOGITS = [3.2, 2.9, 2.5] + [2.0 - 0.055 * i for i in range(29)]

SETTINGS = (
    ("Criativo (temp 1,0 / top P 1,0 / sem top K)", 1.0, 1.0, 0),
    ("Atual (temp 0,6 / top P 0,95 / top K 20)", 0.6, 0.95, 20),
    ("Anterior, v1.4.2 (temp 0,3 / top P 0,8 / top K 20)", 0.3, 0.8, 20),
    ("v1.4.1 e antes (temp 0,5 / top P 0,6)", 0.5, 0.6, 0),
    ("Rígido (temp 0,1 / top P 0,5 / top K 10)", 0.1, 0.5, 10),
)


def distribution(temp: float, top_p: float, top_k: int) -> list[float]:
    """Ordem usada aqui: temperatura, top K, top P, renormaliza. (Cada motor pode aplicar numa ordem um pouco diferente.)"""
    scaled = [x / temp for x in LOGITS]
    peak = max(scaled)
    exps = [math.exp(x - peak) for x in scaled]
    total = sum(exps)
    probs = [e / total for e in exps]
    order = sorted(range(len(probs)), key=lambda i: -probs[i])
    if top_k > 0:
        order = order[:top_k]
    kept, acc = [], 0.0
    for i in order:
        kept.append(i)
        acc += probs[i]
        if acc >= top_p:
            break
    mass = sum(probs[i] for i in kept)
    out = [0.0] * len(probs)
    for i in kept:
        out[i] = probs[i] / mass
    return out


def main() -> None:
    base = distribution(1.0, 1.0, 0)
    unlikely = [i for i, p in enumerate(base) if p < 0.05]
    print("SIMULAÇÃO com distribuição ilustrativa (não é medição de modelo real)\n")
    print(f"{'Configuração':<54}{'Candidatos':>11}{'Mesma escolha em 2 execuções':>30}{'Sai um improvável em 100 escolhas':>36}")
    for name, temp, top_p, top_k in SETTINGS:
        probs = distribution(temp, top_p, top_k)
        candidates = sum(1 for p in probs if p > 0)
        same = sum(p * p for p in probs)
        bad = sum(probs[i] for i in unlikely)
        print(f"{name:<54}{candidates:>11}{same * 100:>29.1f}%{(1 - (1 - bad) ** 100) * 100:>35.1f}%")
    print(f"\nImprovável = candidato com menos de 5% no modelo puro ({len(unlikely)} dos {len(LOGITS)} candidatos desta simulação).")


if __name__ == "__main__":
    main()
