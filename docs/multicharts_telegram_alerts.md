# MultiCharts Telegram fill alerts

Use one **AQTradeFillAlerts** indicator on one active MultiCharts .NET chart in the Windows session that runs your strategies. The chart keeps the monitor running. It does not determine which accounts or instruments are watched. The reader covers **all profiles and accounts visible to the local Order and Position Tracker**, including Paper Trader, followers and manual orders.

## Adding a chart or strategy

**Leave the existing monitor chart open.** Add the new strategy to its trading chart as usual. No second indicator, Telegram preference, account list, bot code or reader rebuild is needed. A new strategy name passes through automatically. The monitor uses executed quantities, so a signal calculation or an unfilled order alone sends nothing.

For new AlphaQuest signals follow the [decision example](../multicharts/templates/SignalDecision.cs.txt) during normal development.

1. Put the matching class and file under `multicharts/signals/<id>/OFB_<Name>_Signal.cs`. Use the shared routing host, execution guards and completed decision scope. Keep the strategy's existing order timing and protection. Record native protection and session exits through the matching shared methods.
2. Use literal order names with the corresponding action. Existing named orders retain their legacy descriptions.

   | Purpose | Long | Short |
   | --- | --- | --- |
   | Entry | `LongEntry` (Buy) | `ShortEntry` (SellShort) |
   | Stop | `LongSL` (Sell) | `ShortSL` (BuyToCover) |
   | Target | `LongTP` (Sell) | `ShortTP` (BuyToCover) |
   | Other exit | `LongTimeExit`, `LongReversalExit`, `LongTrailingExit` | `ShortTimeExit`, `ShortReversalExit`, `ShortTrailingExit` |

   A single shared name can also be `TimeExit`, `ReversalExit` or `TrailingExit`. Declare only the orders the strategy uses.
3. Before the associated sends, call `multiAccount.DecisionContext` with a short reason and up to three labeled numbers already calculated by the strategy. Keep account identifiers and secrets out of these labels. The same local recorder supports Trade audit. No per-strategy Telegram formatter is required.
4. From the project root, run the normal signal build.

   ```powershell
   .\scripts\build_multicharts_signal_audit.ps1 -Python .\.venv\Scripts\python.exe
   ```

   The build checks the shared wrapper and signals against the SDK, checks named orders and recording calls, and writes source hashes and synthetic examples in `notification-previews.json` alongside the package. These static checks cover the shared template. They cannot verify which branch will execute on a real chart.
5. Follow the [paper deployment and validation steps](multicharts_trade_audit.md#install-on-an-isolated-paper-workspace) for the matching runtime, wrapper and signal sources. Preserve chart identity and configure any broker contract mapping as usual. Verify one entry and exit against Order and Position Tracker. Older installed studies keep basic fill coverage but cannot supply decision values they never recorded. Changing the shared runtime requires a coordinated study reload.

## One-time desktop setup and test

1. In **File → Preferences → External Alerts**, click **Get your User ID from the Telegram bot**. Open **MultiCharts_Alerts** from that link and press **Start**. Enter its reply in the Telegram User ID field in MultiCharts. Click **Test** and verify the destination on your phone. This uses the [built-in MultiCharts bot](https://www.multicharts.com/trading-software/index.php?title=Telegram). No bot token or Telegram ID goes into AlphaQuest.
2. On this VPS the compiled reader and ready-to-paste source are in `build\multicharts-alerts`. From PowerShell at the project root, copy the **generated** source. Run the build command first on a fresh checkout or after moving the project. Keep this checkout and its `.venv` at the installed path.

   ```powershell
   .\scripts\build_multicharts_alerts.ps1
   Get-Content -Raw .\build\multicharts-alerts\AQTradeFillAlerts.cs | Set-Clipboard
   ```

3. In PowerLanguage .NET Editor create a new **C# Indicator** named **AQTradeFillAlerts**. Replace its generated text with the copied file, save and compile that indicator alone. The DLL in the build directory only verifies compilation. The existing strategies and routing DLL need no changes.
4. Use **one** regularly updating chart. Auto Trading can remain off on the monitor chart. In MultiCharts x .NET 17, press **F7**, choose **Indicators**, select **AQTradeFillAlerts**, check **Format** and click **OK**. On [Alerts](https://www.multicharts.com/trading-software/index.php?title=Using_Alerts), select **Enable alerts** and **Every Tick**. Under the first **External Alerts** section, choose **Add → Telegram Alert**. Leave the separate Auto Trading on/off notifications and **Use as Default** unchecked. For Telegram only, clear **Audio Alert**, **Visual Alert** and **E-mail Alert**.

   For an optional installation test, set **TestMessage = true** on the Inputs tab. Expect one **AQ TEST** message on the next eligible calculation. Test mode issues no trade and starts no reader. On an already running chart, use **Preferences → External Alerts → Telegram → Test** to check the destination while keeping the monitor active.
5. Set **TestMessage = false** and keep the alert settings. Save the workspace. In the PowerLanguage output log, look for **Watching all accounts**. The first successful scan records existing quantities silently. Keep the workspace and chart open. The AlphaQuest portal can be closed.
6. Compare the next Paper Trader entry and exit with their Order and Position Tracker rows. Check the dated contract, account suffix, side, quantity, average price, signal and order number. For mirrored trades, expect separate messages per filled account. A cancelled unfilled sibling order should produce no message. Check two fills within one chart bar to confirm **Every Tick**. MultiCharts can add its own host-chart heading. Use the contract in the message body.

## Example messages

Synthetic example for two distinct physical orders from a new strategy with a recorded bracket.

```text
LONG ENTRY | MNQH7 | Buy 2
OFB_Range_Signal | LongEntry | Long setup
2/2 filled | avg 25000 | Market
Timeframe 15 Minutes
Range breakout | ADX 28.4 | Range high 24998
Plan | Stop 24975 | Risk USD 100.00 | Target 25050 | Reward USD 200.00 | 2.00R
Paper Trader *** 001
#101 | Filled | Completed Dec 18 10:15:02 EST

LONG EXIT | MNQH7 | Sell 2
OFB_Range_Signal | LongTP | Long profit target
2/2 filled | avg 25050 | Limit 25050
Timeframe 15 Minutes
Exit order | Entry 25000 | +50.0000 pts | Gross USD +200.00 | +2.00R | Held 0:07:46
Paper Trader *** 001
#102 | Filled | Completed Dec 18 10:22:48 EST
```

**What the numbers mean**

- Timeframe comes from the original strategy order or matched decision. A unique, complete decision matching the submission can add Noise bands and EMA, Relative Strength Z and beta, ORB range and ADX, VWAP and ADX, or Twin ATR, volume ratio and oscillator. Missing or ambiguous evidence leaves those fields out.
- A plan uses the entry's cumulative average and filled quantity with a matching same-decision stop or target, including supported per-contract directives. It describes intent. It does not prove a protective order was accepted or limit a future loss. One R equals the distance from the average entry price to the recorded initial stop.
- An exit can show points and gross P&L before fees for that **exit order's cumulative fills**. Do not add successive updates to the same order. Held time measures completed entry to completed exit. Pairing requires a single identifiable entry within the retained window, matching account and contract, and the same strategy chart or routed episode. Overlapping entries, combined reversals and missing history can prevent pairing.
- Dollar amounts require a usable USD point value with matching contract evidence. When MultiCharts omits instrument currency, only dated [MNQ](https://www.cmegroup.com/markets/equities/nasdaq/micro-e-mini-nasdaq-100/specs) and [NQ](https://www.cmegroup.com/markets/equities/nasdaq/e-mini-nasdaq-100/specs) contracts with matching USD strategy currency and published multipliers qualify. Followers use their own fills and quantities. Any leader decision is labeled separately and the leader's plan is never substituted for the follower's.

An exactly linked mirror uses the journal's signal, leader or follower designation and chart ID prefix. A follower can have a known signal but an unknown strategy if its leader is outside the capture. An unlinked manual buy or sell can either open or close exposure. Expect **FILL** and the recorded side when the role cannot be established. Multiple router links can indicate a combined reversal. One physical fill produces one message in that case.

## Operation and limits

- The indicator starts a hidden local Python reader. The existing SDK helper reads a private all-account history snapshot, including older working orders. After each capture the monitor waits three seconds before polling again. Expect several seconds of latency, with longer delays during bursts, history changes, retries or chart inactivity. The monitor is read-only and sends no trading commands.
- Each increase in cumulative filled quantity produces one alert. The first line gives the new quantity. The next quantity and average price are cumulative for that physical order. Partial executions between polls can merge. **Completed** is the terminal time for filled orders. **Seen** is the observation time when no precise completion time applies. Times use US Eastern.
- The study passes messages to MultiCharts, which handles delivery. Acceptance by the study cannot prove Telegram receipt. A crash while acknowledging an alert can repeat it. On restart the monitor recovers queued messages and new quantities still visible within the rolling 24-hour capture. Older activity, broker events missing from MultiCharts and unresolved contradictory order records can be missed. Check the output log for coverage warnings and [Trade audit](multicharts_trade_audit.md) for discrepancies.
- Messages include the profile, last four account characters, order number, trade details and available attribution. Accounts sharing a visible suffix on a profile get a short distinguishing hash. Treat messages as sensitive. The per-user folder `%LOCALAPPDATA%\AlphaQuest\FillAlerts` holds the monitor lock, hashed order keys, cumulative counts and pending message text. The monitor removes queued text after handoff. The local database contains no Telegram credentials.
- Remove the indicator or close its chart to stop. The helper exits after an in-progress read. Only one monitor can hold the Windows user lock. If a second chart reports a duplicate monitor, remove that copy. For a failed scan check that MultiCharts is open in the same Windows session, the reader exists, and the checkout is available. The monitor retries automatically. No separate service or startup task is installed.

## Monitoring the monitor

The PowerLanguage output log confirms reader startup and scan status. If history reads keep failing for two minutes while the indicator is still running, it queues one outage message and one on recovery. The chart retries an exited reader after about 15 seconds. A closed MultiCharts application cannot send through its bot.

Run these from the project directory in the same Windows session.

```powershell
.\.venv\Scripts\python.exe -E -s -m alphaquest.multicharts_alerts --health
.\scripts\watch_multicharts_alerts.ps1 -Once
```

Expect `watching`, an advancing `last_scan` (Unix seconds) and normally zero pending messages. `waiting` means the indicator still has a handoff pending. Check the chart's alert settings if it persists. `retrying` means a failed capture, `stalled` means no recent heartbeat and `unavailable` means the status database could not be read. The heartbeat checks local activity only. Verify Telegram receipt on the phone.

For an independent Windows tray notification, run `.\scripts\watch_multicharts_alerts.ps1` without `-Once` and leave that PowerShell window running. It checks every 30 seconds and can report a closed MultiCharts session or a stale reader. Press Ctrl+C to stop. This optional watchdog does not start automatically.

## Local verification

```powershell
.\build\audit-312\Scripts\python.exe -m pytest -q tests/test_multicharts_alerts.py tests/test_multicharts_notification_context.py tests/test_multicharts_audit.py tests/test_multicharts_signals.py tests/test_multicharts_execution_guard.py
```

The Windows test compiles the indicator against a chart double, exercises the real child process and its acknowledgement pipe, and uses synthetic orders. The build checks the installed .NET SDK separately. These checks cannot verify your Telegram pairing or the alert settings on an installed chart.
