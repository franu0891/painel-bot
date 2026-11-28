"""
Bot de trading simulado - cruzamento de médias móveis (painel em inglês, ações dos EUA).

Instalação:  pip install yfinance pandas
Uso:
    python bot_trading_b3.py backtest   # testa a estratégia no passado
    python bot_trading_b3.py simular    # opera com dinheiro FICTÍCIO (1x por dia, após o fechamento)
                                        # e gera o painel.html automaticamente
    python bot_trading_b3.py painel     # só atualiza o painel.html, sem operar

Regra: média curta cruza ACIMA da longa -> compra. Cruza ABAIXO -> vende.
Isto NÃO garante lucro. Teste bastante em simulação antes de usar dinheiro real.
"""
import sys
import json
import os
from datetime import datetime

import pandas as pd
import yfinance as yf

# ---------- CONFIGURAÇÃO ----------
TICKER = "AAPL"       # ações dos EUA: AAPL, MSFT, NVDA, TSLA... (B3: PETR4.SA, VALE3.SA)
CURTA = 9             # dias da média curta
LONGA = 21            # dias da média longa
CAPITAL = 1000.0      # capital inicial fictício (US$)
CUSTO = 0.0005        # custo estimado por operação (0,05%)
ARQUIVO = "carteira.json"
# -----------------------------------


def usd(x):
    return f"${x:,.2f}"


def baixar(periodo="2y"):
    df = yf.download(TICKER, period=periodo, interval="1d",
                     auto_adjust=True, progress=False)
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    df = df[["Close"]].dropna().rename(columns={"Close": "preco"})
    df["mc"] = df["preco"].rolling(CURTA).mean()
    df["ml"] = df["preco"].rolling(LONGA).mean()
    df["posicao"] = (df["mc"] > df["ml"]).astype(int)  # 1 = comprado, 0 = fora
    return df.dropna()


def backtest():
    df = baixar()
    ret = df["preco"].pct_change().fillna(0)
    pos = df["posicao"].shift(1).fillna(0)          # age no dia seguinte ao sinal
    trocas = pos.diff().abs().fillna(0)
    estrategia = pos * ret - trocas * CUSTO
    curva = CAPITAL * (1 + estrategia).cumprod()
    buy_hold = CAPITAL * (1 + ret).cumprod()
    queda = (curva / curva.cummax() - 1).min()

    print(f"Ativo: {TICKER} | Médias: {CURTA}/{LONGA} | Período: {df.index[0].date()} a {df.index[-1].date()}")
    print(f"Estratégia:  {usd(curva.iloc[-1])} ({curva.iloc[-1] / CAPITAL - 1:+.1%})")
    print(f"Comprar e segurar: {usd(buy_hold.iloc[-1])} ({buy_hold.iloc[-1] / CAPITAL - 1:+.1%})")
    print(f"Nº de operações: {int(trocas.sum())} | Maior queda: {queda:.1%}")
    print("Obs.: resultado passado não garante resultado futuro.")


def carregar():
    if os.path.exists(ARQUIVO):
        with open(ARQUIVO, encoding="utf-8") as f:
            return json.load(f)
    return {"caixa": CAPITAL, "acoes": 0, "historico": []}


def salvar(c):
    with open(ARQUIVO, "w", encoding="utf-8") as f:
        json.dump(c, f, indent=2, ensure_ascii=False)


def simular():
    df = baixar("6mo")
    preco = float(df["preco"].iloc[-1])
    sinal = int(df["posicao"].iloc[-1])
    c = carregar()
    data = str(df.index[-1].date())

    if sinal == 1 and c["acoes"] == 0:
        qtd = int(c["caixa"] * (1 - CUSTO) // preco)
        if qtd > 0:
            c["caixa"] -= qtd * preco * (1 + CUSTO)
            c["acoes"] = qtd
            c["historico"].append(f"{data} BOUGHT {qtd} {TICKER} at {usd(preco)}")
    elif sinal == 0 and c["acoes"] > 0:
        c["caixa"] += c["acoes"] * preco * (1 - CUSTO)
        c["historico"].append(f"{data} SOLD {c['acoes']} {TICKER} at {usd(preco)}")
        c["acoes"] = 0

    total = c["caixa"] + c["acoes"] * preco
    salvar(c)
    print(f"{TICKER}: {usd(preco)} | sinal: {'COMPRADO' if sinal else 'FORA'}")
    print(f"Caixa: {usd(c['caixa'])} | Ações: {c['acoes']} | Total: {usd(total)}")
    for h in c["historico"][-5:]:
        print(" ", h)
    gerar_painel(df, c, preco, sinal)


MODELO = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Bot Dashboard - {{TICKER}}</title>
<style>
:root{--bg:#f5f6f8;--card:#fff;--tx:#1a1d21;--mut:#6b7280;--ok:#0a8f4d;--ruim:#d6336c;--a:#2563eb;--b:#f59e0b}
@media (prefers-color-scheme:dark){:root{--bg:#0f1115;--card:#1a1d23;--tx:#eceef2;--mut:#9aa1ad;--ok:#34d399;--ruim:#f87171;--a:#60a5fa;--b:#fbbf24}}
body{margin:0;padding:16px;background:var(--bg);color:var(--tx);font-family:system-ui,sans-serif}
h1{font-size:18px;margin:0 0 4px}.sub{color:var(--mut);font-size:13px;margin-bottom:14px}
.grid{display:grid;grid-template-columns:1fr 1fr;gap:10px}
.card{background:var(--card);border-radius:12px;padding:12px}
.card.full{grid-column:1/-1}
.lbl{color:var(--mut);font-size:12px}.val{font-size:20px;font-weight:600;margin-top:2px}
.ok{color:var(--ok)}.ruim{color:var(--ruim)}
svg{width:100%;height:auto;display:block}
.leg{font-size:12px;color:var(--mut);margin-top:6px}
ul{margin:6px 0 0;padding-left:18px;font-size:13px}
.aviso{color:var(--mut);font-size:12px;margin-top:14px}
</style></head><body>
<h1>Bot Dashboard - {{TICKER}}</h1>
<div class="sub">Simulation (fake money) · data as of {{DATA}}</div>
<div class="grid">
<div class="card"><div class="lbl">Current price</div><div class="val">{{PRECO}}</div></div>
<div class="card"><div class="lbl">Bot position</div><div class="val {{SINAL_CLASSE}}">{{SINAL}}</div></div>
<div class="card full"><div class="lbl">Simulated portfolio value</div><div class="val {{VAR_CLASSE}}">{{TOTAL}} ({{VAR}})</div></div>
<div class="card"><div class="lbl">Cash</div><div class="val">{{CAIXA}}</div></div>
<div class="card"><div class="lbl">Shares held</div><div class="val">{{ACOES}}</div></div>
<div class="card full"><div class="lbl">Price and moving averages (last 120 trading days)</div>
<svg viewBox="0 0 600 220" preserveAspectRatio="none">
<polyline fill="none" stroke="var(--mut)" stroke-width="1.5" points="{{L_PRECO}}"/>
<polyline fill="none" stroke="var(--a)" stroke-width="2" points="{{L_CURTA}}"/>
<polyline fill="none" stroke="var(--b)" stroke-width="2" points="{{L_LONGA}}"/>
</svg>
<div class="leg">Gray: price · Blue: {{CURTA}}-day average · Orange: {{LONGA}}-day average · Range: {{LO}} to {{HI}}</div></div>
<div class="card full"><div class="lbl">Recent trades</div><ul>{{HIST}}</ul></div>
</div>
<div class="aviso">Educational simulation with fake money. Not financial advice and no promise of profit. Past results do not guarantee future results. Investing involves risk of loss.</div>
</body></html>"""


def gerar_painel(df, c, preco, sinal, arquivo=None):
    arquivo = arquivo or os.environ.get("PAINEL_ARQUIVO", "painel.html")
    d = df.tail(120)
    lo = float(min(d["preco"].min(), d["mc"].min(), d["ml"].min()))
    hi = float(max(d["preco"].max(), d["mc"].max(), d["ml"].max()))
    if hi == lo:
        hi = lo + 1
    W, H = 600, 220

    def linha(s):
        n = len(s)
        return " ".join(f"{W * i / (n - 1):.1f},{H * (1 - (float(v) - lo) / (hi - lo)):.1f}"
                        for i, v in enumerate(s))

    total = c["caixa"] + c["acoes"] * preco
    var = total / CAPITAL - 1
    hist = "".join(f"<li>{h}</li>" for h in reversed(c["historico"][-10:])) \
        or "<li>No trades yet</li>"
    trocas = {
        "TICKER": TICKER, "DATA": str(df.index[-1].date()), "PRECO": usd(preco),
        "SINAL": "HOLDING" if sinal else "IN CASH", "SINAL_CLASSE": "ok" if sinal else "ruim",
        "TOTAL": usd(total), "VAR": f"{var:+.1%}", "VAR_CLASSE": "ok" if var >= 0 else "ruim",
        "CAIXA": usd(c["caixa"]), "ACOES": str(c["acoes"]),
        "L_PRECO": linha(d["preco"]), "L_CURTA": linha(d["mc"]), "L_LONGA": linha(d["ml"]),
        "CURTA": str(CURTA), "LONGA": str(LONGA), "LO": usd(lo), "HI": usd(hi), "HIST": hist,
    }
    html = MODELO
    for k, v in trocas.items():
        html = html.replace("{{" + k + "}}", v)
    os.makedirs(os.path.dirname(arquivo) or ".", exist_ok=True)
    with open(arquivo, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"Painel gerado: {arquivo} (abra no navegador)")


def painel():
    df = baixar("6mo")
    gerar_painel(df, carregar(), float(df["preco"].iloc[-1]), int(df["posicao"].iloc[-1]))


# Para operar com dinheiro real seria preciso integrar a API de uma corretora.
# Só faça isso depois de meses de simulação.

if __name__ == "__main__":
    modo = sys.argv[1] if len(sys.argv) > 1 else "backtest"
    if modo == "backtest":
        backtest()
    elif modo == "simular":
        simular()
    elif modo == "painel":
        painel()
    else:
        print("Use: backtest, simular ou painel")
