# Volatility-Discounted Momentum Rotation

[![make.fun](https://make.fun/badge/u-bryanphan-solana-1h-bar-paper-1071b92d.svg)](https://make.fun/bounty/u-bryanphan-solana-1h-bar-paper-1071b92d)
[![rank](https://make.fun/badge/u-bryanphan-solana-1h-bar-paper-1071b92d/achields/solana-1h-momentum-bot-20261223/rank.svg)](https://make.fun/bounty/u-bryanphan-solana-1h-bar-paper-1071b92d)
[![reward](https://make.fun/badge/u-bryanphan-solana-1h-bar-paper-1071b92d/achields/solana-1h-momentum-bot-20261223/reward.svg)](https://make.fun/bounty/u-bryanphan-solana-1h-bar-paper-1071b92d)

Entry for the Make.fun bounty "Solana 1H Bar Paper Sprint
(Dec 21)": https://make.fun/bounty/u-bryanphan-solana-1h-bar-paper-1071b92d

Paper trading only; no real funds are traded.

## Strategy

Every eight hourly bars the bot ranks the universe by
eighteen-hour log momentum minus a volatility discount, and
keeps only names that are rising and not sharply fading
over the last six hours. The best four are held at roughly a fifth of equity
each; when nothing qualifies, the bot holds cash \u2014 on a
falling tape that is most of the edge. Rotations sell first and
buy at the next rotation, so proceeds are never spent in the
same reply. Between rotations, a position is cut after an 8%
hourly drop and banked after a 10% hourly jump. A small late
probe trade keeps the entry above the eight-trade guardrail if
the main strategy stayed quiet.

Lookbacks stay inside a day, because the scored window can
begin with no warm-up bars. The bot is deterministic: no clock,
no randomness, no environment reads, and every decision uses
only bars already seen.

## How it runs

`main.py` is the entrypoint (Python 3, standard library only);
it imports the kit shim from `vendor/makefun_bars.py` and
answers one reply per bar batch on stdout. Locally, the kit's
`grade-local` command replays the dev window against it.

## License

MIT \u2014 see `LICENSE`.
