# quant-stack

One installer for 20 free, open-source repos from hedge funds, quant shops and exchanges. It covers trading agents, research, a quant brain, backtests and more, each set up and ready to run.

```
quant-stack install all
```

Each repo gets its own clean environment, so they never break each other. Each one is installed the way its own README recommends (PyPI, npm or the official installer), and its source code is cloned next to it so you can read the examples.

## What you get

| # | Category | Repo | What it is | Installed as |
|---|---|---|---|---|
| 1 | Trading agents | [openai/openai-agents-python](https://github.com/openai/openai-agents-python) | OpenAI's own SDK: a team of Astra agents that hand work to each other | `lab` env |
| 2 | Trading agents | [janestreet/agent_skills](https://github.com/janestreet/agent_skills) | Jane Street's own agent skills, the ones it uses day to day | Claude skills in `~/.claude/skills` |
| 3 | Trading agents | [TauricResearch/TradingAgents](https://github.com/TauricResearch/TradingAgents) | AI analysts and researchers argue over every trade idea; sign in with ChatGPT | `tradingagents` command (npm, macOS/Linux) |
| 4 | Trading agents | [HKUDS/Vibe-Trading](https://github.com/HKUDS/Vibe-Trading) | Data, backtests and an AI investment committee in one command | `vibe-trading` command |
| 5 | Trading agents | [virattt/ai-hedge-fund](https://github.com/virattt/ai-hedge-fund) | A team of AI analysts decides what a fund would trade | `aihf` command |
| 6 | Quant brain | [microsoft/RD-Agent](https://github.com/microsoft/RD-Agent) | Microsoft's agent that invents and tests new trading signals on its own | `rdagent` command (Linux) |
| 7 | Research | [krakenfx/kraken-cli](https://github.com/krakenfx/kraken-cli) | Kraken's official CLI with built-in MCP | `kraken`, `kraken-mcp` (macOS/Linux) |
| 8 | Research | [alpacahq/alpaca-mcp-server](https://github.com/alpacahq/alpaca-mcp-server) | Alpaca's official MCP server: stocks, ETFs, options, crypto | `alpaca-mcp-server` command |
| 9 | More | [coinbase/agentkit](https://github.com/coinbase/agentkit) | Gives an OpenAI Agents SDK agent its own crypto wallet | `agentkit` env |
| 10 | Backtests | [Lumiwealth/lumibot](https://github.com/Lumiwealth/lumibot) | AI agents inside your strategy that place the trade: backtest, paper, live | `lumibot` env |
| 11 | Research | [OpenBB-finance/OpenBB](https://github.com/OpenBB-finance/OpenBB) | Open data platform for analysts, quants and AI agents, with an MCP server | `openbb` env |
| 12 | Research | [ranaroussi/yfinance](https://github.com/ranaroussi/yfinance) | Free Yahoo Finance prices and financials | `lab` env |
| 13 | Research | [ccxt/ccxt](https://github.com/ccxt/ccxt) | One API for 100+ crypto exchanges | `lab` env |
| 14 | Quant brain | [shiyu-coder/Kronos](https://github.com/shiyu-coder/Kronos) | Open model that forecasts the next candles | `kronos` env (PyTorch, large) |
| 15 | Quant brain | [microsoft/qlib](https://github.com/microsoft/qlib) | Microsoft's AI quant platform: data, models, backtests | `qlib` env |
| 16 | Backtests | [polakowo/vectorbt](https://github.com/polakowo/vectorbt) | Test thousands of trading ideas at once | `lab` env |
| 17 | Backtests | [nautechsystems/nautilus_trader](https://github.com/nautechsystems/nautilus_trader) | Production-grade engine: same code in backtest and live | `nautilus` env |
| 18 | Backtests | [QuantConnect/Lean](https://github.com/QuantConnect/Lean) | QuantConnect's open-source engine: backtest, then trade live | `lean` command (needs Docker) |
| 19 | More | [freqtrade/freqtrade](https://github.com/freqtrade/freqtrade) | Free crypto trading bot with ML strategy optimization | `freqtrade` command |
| 20 | More | [hummingbot/hummingbot](https://github.com/hummingbot/hummingbot) | Market-making and arbitrage bots for crypto | `hbot` (conda, macOS/Linux) |

## Install

**Windows**, in PowerShell:

```powershell
irm https://raw.githubusercontent.com/ZycaZel/quant-stack/main/install.ps1 | iex
```

**macOS, Linux and WSL:**

```bash
curl -LsSf https://raw.githubusercontent.com/ZycaZel/quant-stack/main/install.sh | sh
```

Or download this repo (Code > Download ZIP), unzip it and double-click `install.cmd` on Windows, or run `sh install.sh`.

The installer sets up [git](https://git-scm.com) and [uv](https://docs.astral.sh/uv/) if they are missing (uv brings its own Python, so you don't need one). Then it opens a menu:

```
  Pick: all  ·  a category (agents research brain backtests more)  ·  numbers like 1 3 5 or 10-15
  Install what? [all]
```

After the first run, a `quant-stack` command works from any new terminal.

## Commands

```bash
quant-stack                         # menu
quant-stack install all             # everything that runs on this OS
quant-stack install agents brain    # whole categories: agents research brain backtests more
quant-stack install 3 4 10-12       # by number
quant-stack list                    # what is installed
quant-stack doctor                  # check git, uv, node, docker, conda
quant-stack update                  # pull sources, upgrade every installed package
quant-stack run lab -- python       # Python with openai-agents, yfinance, ccxt and vectorbt
quant-stack run openbb -- python my_research.py
quant-stack claude                  # use your Claude Code login as the agents' brain
quant-stack mcp                     # connect Alpaca, Kraken and OpenBB to Claude
quant-stack remove 14               # uninstall
```

Add `--dry-run` to see the exact commands without running them. Add `--no-source` to skip cloning the repos' source code. Set `QUANT_STACK_HOME` to install somewhere other than `~/quant-stack`.

Everything except Kronos takes about 6 GB: about 4 GB of environments and 2 GB of source code (`--no-source` skips most of the source).

## Where things go

```
~/quant-stack/
  src/<category>/<repo>     source code, examples and docs (shallow clones)
  envs/lab                  openai-agents + yfinance + ccxt + vectorbt
  envs/openbb, lumibot, qlib, nautilus, agentkit, kronos
  mcp.json                  MCP config written by `quant-stack mcp`
  state.json                what was installed, and any errors
```

Commands (`vibe-trading`, `aihf`, `rdagent`, `alpaca-mcp-server`, `lean`, `freqtrade`) are separate uv tools, each on its own pinned Python. The libraries are grouped into envs: putting all of them in one environment forces old versions (for example lumibot 1.5 instead of 4.x), so the heavy ones get their own.

## Use Claude as the brain (no API key)

If you have Claude Code (a Claude Pro or Max plan), the agents can think with it instead of an API key:

```bash
quant-stack claude
```

The installer also offers this at the end of an install. It does four things:

1. **Installs Claude Code** with Anthropic's official installer, if it's missing.
2. **Signs you in** with your Claude account, if you aren't already.
3. **Switches Vibe-Trading to Claude:** it sets `LANGCHAIN_PROVIDER=claude-cli` in `~/.vibe-trading/.env`, so Vibe-Trading uses your local `claude` login.
4. **Gives Claude Code the trading tools:** it adds OpenBB, Kraken and Alpaca as MCP servers, asking for your Alpaca paper keys, and you can press Enter to skip them.

Then run `vibe-trading`, or open `claude` and ask it to research or paper-trade. ai-hedge-fund and the OpenAI Agents SDK can't use a Claude subscription; they need an API key.

## Hook it up to your AI agent

`quant-stack mcp` writes `~/quant-stack/mcp.json` with the trading MCP servers you installed:

- **alpaca:** stocks, ETFs, options and crypto. Paper trading is on by default; add your paper keys from [Alpaca](https://app.alpaca.markets).
- **kraken:** market data and paper trading, with no account needed.
- **openbb:** market data, fundamentals and news.

Paste the entries into Claude Desktop (Settings > Developer > Edit Config), or run `quant-stack mcp --add` to add them to Claude Code. The Jane Street skills are copied into `~/.claude/skills`, so Claude Code picks them up automatically.

## What needs extra software

| Repo | Needs |
|---|---|
| TradingAgents (3) | Node.js 18+ on macOS or Linux. On Windows, use WSL |
| Lean (18) | Docker Desktop, for backtests |
| RD-Agent (6) | Linux and Docker. On Windows, run `install.sh` inside WSL |
| kraken-cli (7) | macOS or Linux. On Windows, use WSL |
| hummingbot (20) | conda and make on macOS or Linux. On Windows, use WSL or hummingbot's Docker setup |
| Kronos (14) | PyTorch: about 1 GB on Windows and macOS, about 5 GB on Linux |

Many of the agents need an LLM API key or a sign-in (OpenAI, ChatGPT, Codex, Anthropic and so on). Each repo's own README explains which; `quant-stack list` shows where its source code is.

## Tested

On Linux, every repo except hummingbot was installed with `quant-stack install` and checked:
- **Agents:** `tradingagents`, `vibe-trading`, `aihf`, `rdagent` and `alpaca-mcp-server` run.
- **Libraries:** openai-agents, yfinance, ccxt, OpenBB, qlib, nautilus_trader, lumibot, agentkit and Kronos's model code import cleanly, and vectorbt ran a 55-pair moving-average backtest.
- **Bots and MCP:** `kraken`, `kraken-mcp` and `freqtrade` run, and `quant-stack mcp` writes a working config.
- **Packages for Windows:** every Python package resolves to its latest version for Windows.

hummingbot's step runs its own `make install` and was not run in testing. agentkit pins `solana<0.40`, because solana 0.40 removed a module that agentkit 0.7.4 imports.

## Safety

These are third-party projects; this installer only downloads and sets them up. Start with paper trading. None of it is financial advice, and live trading with AI agents can lose real money.
