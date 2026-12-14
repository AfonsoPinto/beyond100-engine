# Reserva do Beyond100 (FonfasPC)

Decisão do Afonso a 14/12/2026: quando o Claude não está ativo (sem subscrição ou no limite semanal), um programa no
FonfasPC faz o essencial das tarefas do browser, sem IA no Direct. Entra sozinho quando o sinal de vida do Claude
(`autorizadas/heartbeat.json`, gravado pela tarefa "B100 · Autorizados") tem mais de 6 h, e para quando o Claude volta.

| O quê | Quando | Como |
|---|---|---|
| Contactos a jogadores | 19h | textos fixos A (ténis) e B (padel), até 20 por conta, 1,5 min entre envios |
| Pedidos aos torneios | segundas 16–18h | texto aprovado, máx. 3 |
| Respostas no Direct | 9h e 19h | só regista em `autorizadas/respostas.json` como "por responder (reserva)"; o Claude responde quando voltar |
| Comentários | seg, qua, sex 16–17h | até 5 propostas do motor (`ig_engage.json`, Gemini gratuito), com os limites de 13/12 |

Fica de fora: Red Bull Content Pool (regras: sem robô nem IA), fotos de contas pessoais, contas em falta.
Para ao primeiro aviso de limite do Instagram. Regista tudo em `reserva.log`.

## Instalar (uma vez)
1. Python 3.12+ (python.org, marcar "Add python.exe to PATH").
2. Copiar a pasta `fallback` do repositório `beyond100-engine` para o FonfasPC (ex.: `C:\Beyond100\fallback`).
3. PowerShell nessa pasta: `powershell -ExecutionPolicy Bypass -File install.ps1`.
4. Token do GitHub: github.com → Settings → Developer settings → Fine-grained tokens → Generate new token; Repository
   access: só `AfonsoPinto/beyond100`; Permissions: Contents = Read and write. Colar no ficheiro `.env` a seguir a
   `GITHUB_TOKEN=`. (Não o envies a ninguém, nem ao Claude.)
5. Entrar no Instagram, uma conta de cada vez (és tu que escreves a palavra-passe):
   `.\.venv\Scripts\python.exe run.py login tennis` e `.\.venv\Scripts\python.exe run.py login padel`.

## Testar
- Com `DRY_RUN=1` no `.env` (já vem assim), nada é enviado nem publicado:
  `.\.venv\Scripts\python.exe run.py --force respostas contactos comentarios torneios` e ver o `reserva.log`.
- Se o log estiver bem, mudar para `DRY_RUN=0`.

O Instagram muda o site de vez em quando: se o log disser que não encontrou a caixa de texto ou o botão, é preciso
ajustar o `run.py` (pede ao Claude quando ele estiver ativo).
