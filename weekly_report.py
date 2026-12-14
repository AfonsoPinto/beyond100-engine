"""Relatório semanal automático (13/12/2026; substitui a análise semanal feita pelo Claude, para não depender da subscrição).
Lê ig_insights.json (estatísticas pela API, ig_weekly.py), handles_validacao.json e os ficheiros dos autorizados, e escreve
relatorio_semanal.md no repositório privado (às segundas, ou com REPORT_FORCE=1):
  - por conta: publicações, visualizações, alcance, interações, guardados e partilhas da semana vs a anterior;
  - por hora de publicação e por tipo (feed, reels, carrossel): mediana de visualizações (para o teste das horas);
  - as 3 melhores e as 3 piores publicações;
  - autorizações, contactos, fotos autorizadas e perfis em dúvida;
  - 3 a 5 conclusões e propostas escritas pela IA gratuita (Gemini, via llm.py), sem decidir nada: decisões são do Afonso.
Sem chave de IA, o relatório sai só com os números."""
import datetime as dt
import json
import os
import statistics

OUT = "relatorio_semanal.md"


def _load(p, d):
    try:
        return json.load(open(p, encoding="utf-8"))
    except (OSError, ValueError):
        return d


def _rows():
    d = _load("ig_insights.json", {})
    rows = []
    for acc, rs in d.items():
        if acc in ("tennis", "padel") and isinstance(rs, list):
            for r in rs:
                rows.append(dict(r, account=acc))
    if not rows:                              # formato antigo: só "posts" (ténis)
        rows = [dict(r, account="tennis") for r in d.get("posts") or [] if isinstance(r, dict)]
    return rows


def _when(r):
    try:
        return dt.datetime.strptime(r.get("when", ""), "%Y-%m-%d %H:%M")
    except ValueError:
        return None


def _sum(rs, k):
    return sum(r.get(k) or 0 for r in rs if isinstance(r.get(k), (int, float)))


def build():
    now = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)
    rows = [r for r in _rows() if _when(r)]
    wk = [r for r in rows if now - _when(r) <= dt.timedelta(days=7)]
    prev = [r for r in rows if dt.timedelta(days=7) < now - _when(r) <= dt.timedelta(days=14)]
    L = [f"# Relatório semanal Beyond100 — {now:%d/%m/%Y}", "", "_Gerado automaticamente (API do Instagram + IA gratuita). As decisões são do Afonso._", ""]
    facts = {}
    for acc in sorted({r["account"] for r in rows}):
        a, b = [r for r in wk if r["account"] == acc], [r for r in prev if r["account"] == acc]
        L += [f"## {acc}", "", "| | Esta semana | Semana anterior |", "|---|---|---|"]
        for k, lab in (("views", "Visualizações"), ("reach", "Alcance"), ("total_interactions", "Interações"), ("saved", "Guardados"), ("shares", "Partilhas")):
            L.append(f"| {lab} | {_sum(a, k)} | {_sum(b, k)} |")
        L.append(f"| Publicações | {len(a)} | {len(b)} |")
        fol = (_load("ig_insights.json", {}).get("followers") or {}).get(acc) or {}
        if fol:
            ks = sorted(fol)
            back = next((k for k in ks if k >= (now - dt.timedelta(days=7)).date().isoformat()), ks[0])
            L.append(f"| Seguidores | {fol[ks[-1]]} | {fol[back]} |")
        by_h, by_t = {}, {}
        for r in [r for r in rows if r["account"] == acc and now - _when(r) <= dt.timedelta(days=28)]:
            if isinstance(r.get("views"), (int, float)):
                by_h.setdefault(r.get("hour"), []).append(r["views"])
                # 14/12/2026: separar carrosséis, imagens e vídeos (o carrossel tem tido ~3x as visualizações da imagem
                # e os Reels do padel ~7x)
                t = "REELS" if r.get("type") == "REELS" else {"CAROUSEL_ALBUM": "CARROSSEL", "IMAGE": "IMAGEM"}.get(r.get("media_type"), r.get("type"))
                by_t.setdefault(t, []).append(r["views"])
        L += ["", "Mediana de visualizações (últimas 4 semanas) por hora: " +
              ", ".join(f"{h}h {statistics.median(v):.0f} ({len(v)})" for h, v in sorted(by_h.items(), key=lambda x: (x[0] is None, x[0]))),
              "Por tipo: " + ", ".join(f"{t} {statistics.median(v):.0f} ({len(v)})" for t, v in by_t.items()), ""]
        # 14/12/2026 (Afonso: chegar a um número ótimo de publicações por dia): alcance por publicação nos dias com mais de 3
        # publicações (Reels dos vídeos dos torneios, até 5) contra os dias normais, últimas 4 semanas. Regra combinada: ao fim
        # de 2 semanas com dados, se o alcance por publicação se mantiver (até -10%) propõe-se subir para 6; se cair mais de 20%, voltar a 4.
        by_day = {}
        for r in [r for r in rows if r["account"] == acc and now - _when(r) <= dt.timedelta(days=28)]:
            by_day.setdefault(_when(r).date(), []).append(r)
        big = [r.get("reach") for d_, rs in by_day.items() if len(rs) > 3 for r in rs if isinstance(r.get("reach"), (int, float))]
        nor = [r.get("reach") for d_, rs in by_day.items() if len(rs) <= 3 for r in rs if isinstance(r.get("reach"), (int, float))]
        nbig = sum(1 for rs in by_day.values() if len(rs) > 3)
        if big and nor:
            ch = (statistics.median(big) / max(1, statistics.median(nor)) - 1) * 100
            L.append(f"Alcance por publicação (mediana, 4 semanas): dias com mais de 3 publicações {statistics.median(big):.0f} "
                     f"({nbig} dias) vs. dias normais {statistics.median(nor):.0f} ({ch:+.0f}%). "
                     + ("Sugestão: subir para 6 por dia (pedir OK ao Afonso)." if ch >= -10 and nbig >= 4 else
                        "Sugestão: voltar a 4 por dia (pedir OK ao Afonso)." if ch < -20 and nbig >= 4 else "Ainda sem dados suficientes para mudar."))
            L.append("")
        top = sorted([r for r in a if isinstance(r.get("views"), (int, float))], key=lambda r: -r["views"])
        if top:
            L.append("Melhores: " + "; ".join(f"{r['when']} {r['views']} vis. {r.get('permalink', '')}" for r in top[:3]))
            L.append("Piores: " + "; ".join(f"{r['when']} {r['views']} vis. {r.get('permalink', '')}" for r in top[-3:]))
            L.append("")
        facts[acc] = {"week": {k: _sum(a, k) for k in ("views", "reach", "total_interactions", "saved", "shares")}, "posts": len(a),
                      "prev": {k: _sum(b, k) for k in ("views", "reach", "total_interactions")}, "prev_posts": len(b),
                      "by_hour": {str(h): round(statistics.median(v)) for h, v in by_h.items()},
                      "by_type": {str(t): round(statistics.median(v)) for t, v in by_t.items()}}
    lista = _load("autorizadas/lista.json", [])
    cont = _load("autorizadas/contactados.json", {})
    reg = _load("autorizadas/registo.json", [])
    val = _load("handles_validacao.json", {})
    duv = [f"{r.get('player')} → {h} ({r.get('why')})" for h, r in sorted(val.items()) if r.get("result") == "duvida"]
    L += ["## Autorizações e contactos", "",
          f"- Autorizados: {len(lista)} ({', '.join(e.get('name', '') for e in lista)})",
          f"- Contas contactadas: ténis {len(cont.get('tennis') or [])}, padel {len(cont.get('padel') or [])}",
          f"- Fotos autorizadas guardadas: {len(reg)}",
          f"- Perfis em dúvida na validação: {len(duv)}" + ("".join(f"\n  - {x}" for x in duv[:15]) if duv else ""), ""]
    facts["autorizados"] = len(lista)
    site, sfacts, alerts = site_section(now)
    L += site
    facts["site"] = sfacts
    if alerts:
        L += ["## ⚠️ Alertas", ""] + [f"- {a}" for a in alerts] + [""]
    facts["alertas"] = alerts
    return L, facts


def site_section(now):
    """14/12/2026 (Afonso: o site também precisa de ser analisado e mantido): Google (gsc.json), indexação, PageSpeed e
    a saúde dos workflows. Devolve (linhas, factos, alertas). Os alertas também fazem o passo falhar no workflow (o GitHub
    manda email ao Afonso)."""
    L, f, alerts = ["## Site (Google)", ""], {}, []
    g = _load("gsc.json", {})
    daily = g.get("daily") or []
    def wk(a, b):
        rs = daily[-b:len(daily) - a] if a else daily[-b:]
        return sum(x.get("i") or 0 for x in rs), sum(x.get("c") or 0 for x in rs), (
            round(statistics.mean([x["p"] for x in rs if x.get("p")]), 1) if any(x.get("p") for x in rs) else None)
    if len(daily) >= 14:
        (i1, c1, p1), (i0, c0, p0) = wk(0, 7), wk(7, 14)
        peak = max((x.get("i") or 0) for x in daily)
        L += ["| | Últimos 7 dias | 7 dias anteriores |", "|---|---|---|",
              f"| Impressões | {i1} | {i0} |", f"| Cliques | {c1} | {c0} |", f"| Posição média | {p1} | {p0} |", "",
              f"Último dia com dados: {daily[-1].get('d')} (o Google atrasa 2–3 dias). Pico diário: {peak} impressões."]
        f.update(impr=i1, impr_prev=i0, clicks=c1, pos=p1, pos_prev=p0, peak_day=peak)
        if i0 and i1 < i0 * 0.5 and i0 >= 50:
            alerts.append(f"impressões no Google caíram para metade numa semana ({i0} → {i1})")
        try:
            age = (now.date() - dt.date.fromisoformat(daily[-1]["d"])).days
            if age > 6:
                alerts.append(f"os dados do Google têm {age} dias (o gsc.yml pode ter parado)")
        except (KeyError, ValueError):
            pass
    q = [x for x in g.get("queries") or [] if isinstance(x, dict)][:8]
    if q:
        L.append("Pesquisas principais: " + "; ".join(f"{x['q']} ({x.get('impressions')}, pos. {x.get('position')})" for x in q))
        f["queries"] = [x["q"] for x in q]
    rows = ((g.get("index") or {}).get("rows")) or []
    if rows:
        from collections import Counter
        c = Counter(r.get("state") for r in rows)
        ok = c.get("Submitted and indexed", 0)
        L.append(f"Indexação (100 páginas principais): {ok} indexadas; " + ", ".join(f"{k}: {v}" for k, v in c.items() if k != "Submitted and indexed"))
        f["indexed"] = ok
        if ok < 70:
            alerts.append(f"só {ok} das {len(rows)} páginas principais estão indexadas")
    pages = ((g.get("health") or {}).get("pages")) or []
    if pages:
        worst = min(pages, key=lambda p: p.get("perf") or 0)
        L.append(f"PageSpeed: pior página {worst.get('url', '').replace('https://beyond100tennis.com', '') or '/'} "
                 f"(desempenho {worst.get('perf')}, LCP {worst.get('lcp')}); {len(pages)} páginas medidas.")
        f["pagespeed_min"] = worst.get("perf")
        if (worst.get("perf") or 100) < 70:
            alerts.append(f"PageSpeed baixo em {worst.get('url')} ({worst.get('perf')})")
    wf = _workflows()
    if wf:
        L.append("Workflows (últimos 7 dias): " + ", ".join(f"{n} {ok}/{tot}" for n, (ok, tot) in sorted(wf.items())))
        f["workflows"] = {n: f"{ok}/{tot}" for n, (ok, tot) in wf.items()}
        for n, (ok, tot) in wf.items():
            if tot >= 3 and ok / tot < 0.8:
                alerts.append(f"o workflow {n} falhou {tot - ok} de {tot} vezes esta semana")
    rep = _load("weekly_report.json", {})
    if rep.get("text"):
        L += ["", "Análise do Google (IA, painel de administração):", "", rep["text"]]
    L.append("")
    return L, f, alerts


def _workflows():
    """Execuções dos workflows do motor nos últimos 7 dias (API do GitHub com o GITHUB_TOKEN do próprio workflow)."""
    tok, repo = os.environ.get("GITHUB_TOKEN"), os.environ.get("GITHUB_REPOSITORY")
    if not (tok and repo):
        return {}
    try:
        import requests
        since = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=7)).strftime("%Y-%m-%d")
        r = requests.get(f"https://api.github.com/repos/{repo}/actions/runs", params={"per_page": 100, "created": f">={since}"},
                         headers={"Authorization": f"Bearer {tok}", "Accept": "application/vnd.github+json"}, timeout=30)
        out = {}
        for run in r.json().get("workflow_runs") or []:
            if run.get("status") != "completed" or run.get("conclusion") in ("skipped", "cancelled"):
                continue
            n = run.get("name") or "?"
            ok, tot = out.get(n, (0, 0))
            out[n] = (ok + (run.get("conclusion") == "success"), tot + 1)
        return out
    except Exception as e:
        print("Relatório: workflows indisponíveis", type(e).__name__)
        return {}


def ai_notes(facts):
    try:
        import llm
        if llm.provider() != "gemini":
            return None                       # só a IA gratuita: sem chave do Gemini, o relatório sai sem conclusões
        sys_ = ("És analista do Beyond100 (site beyond100tennis.com e Instagram de ténis fora do top 100 e de padel). Escreve em "
                "português de Portugal 4 a 6 pontos curtos: o que mudou face à semana anterior no Instagram (horas e tipos que funcionam: "
                "imagem, carrossel, Reels) e no site (Google, indexação, alertas), e 2-3 propostas concretas com números. Não inventes "
                "dados; se a amostra for pequena, diz. Até 15/01/2027 não se mudam títulos, URLs nem estrutura do site: não o proponhas. "
                "Não decidas: propõe.")
        r = llm.post("", json={"model": "gemini", "max_tokens": 700, "system": sys_, "_feature": "weekly_report",
                               "messages": [{"role": "user", "content": json.dumps(facts, ensure_ascii=False)}]}, timeout=120)
        if r.status_code >= 400:
            return None
        return "".join(b.get("text", "") for b in r.json().get("content", []) if b.get("type") == "text").strip() or None
    except Exception as e:
        print("Relatório: IA indisponível", type(e).__name__)
        return None


def main():
    if dt.datetime.now(dt.timezone.utc).replace(tzinfo=None).weekday() != 0 and os.environ.get("REPORT_FORCE") != "1":
        print("Relatório semanal: só às segundas.")
        return False
    L, facts = build()
    notes = ai_notes(facts)
    L += ["## Conclusões e propostas (IA)", "", notes or "_Sem IA disponível nesta semana: só os números acima._", ""]
    open(OUT, "w", encoding="utf-8").write("\n".join(L))
    print("\n".join(L))
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        try:
            open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8").write("\n".join(L))
        except OSError:
            pass
    if facts.get("alertas"):
        open("relatorio_alertas.txt", "w", encoding="utf-8").write("\n".join(facts["alertas"]))
    return True


if __name__ == "__main__":
    main()
