"use strict";

// Campaign narratives plus real dataset/run navigation. Prop Sim is owned by prop-sim.js.
(() => {
  const get = (selector) => document.querySelector(selector);
  const node = (tag, text, className) => {
    const item = document.createElement(tag);
    if (text !== undefined) item.textContent = text;
    if (className) item.className = className;
    return item;
  };
  const campaigns = [
    {
      id: "event_stack", name: "Event Stack", multiChartsSignal: "OFB_EventStack_Signal",
      hypothesis: "Five setups share one position. Calendar entries take priority over a rebound on the same close.",
      overview: {
        steps: [
          "At 17:05 CT, buy ahead of a listed FOMC decision or on Sunday evening for a qualifying Monday. The trend filter uses 200 cash closes once available.",
          "At 08:30 CT, sell short on the third Friday or buy in the next observed session. Each scheduled opportunity is checked once while flat.",
          "After a weak cash close, watch for a dip of 0.4 ATR. Buy at the next open after a reclaim or submit a one-bar buy stop at the level.",
          "The entry bar is unprotected. From the following bar, use a 60-point stop and take half off at 60 points. Lock in 25 points after a 100-point move and trail by 150 after 200. FOMC exits at 12:55 CT. Flatten by 15:10 CT.",
        ],
        example: "A six-contract long at 20,000 has a first target of 20,060 for three contracts. After that fill the stop covers the remaining three.",
      },
      dataNotes: ["Use one-minute close labels in Chicago time. Verify the instrument’s tick size, point value and quantity. Include at least a year of identical warmup in both platforms. Skip five leading bars."],
      interpretationNotes: ["Each exit counts as a trade. The strategy retains its Chicago session and event schedule. Only the earlier MNQH7 historical runs have matched MultiCharts. Paper execution remains unverified."],
      broad: ["Setup switches, exit distances and entry times."],
      narrow: ["Selected Broad values stay locked unless an eligible numeric axis is refined."],
    },
    {
      id: "vwap_pullback_adx", multiChartsSignal: "OFB_VwapPullbackADX_Signal",
      hypothesis: "A breakout of the day’s opening range followed by a pullback into VWAP signals continuation.",
      overview: {
        steps: [
          "Mark the opening range. Use the highs and lows of the one-minute bars that close after 08:30 through 09:00 CT. Once the range is set, a close strictly beyond it records a breakout. The defaults allow longs only, one contract and one entry submission per reset day.",
          "Wait for the VWAP reclaim. After an upside break, price must touch or dip below VWAP and close back above it. The alternate retest mode requires a close below VWAP followed by a later reclaim. For shorts, the rules reverse. By default, 14-period ADX must be at least 20 and no higher than it was one bar ago.",
          "Set the orders on the signal close. A long needs a confirmed swing high above that close for the target and a confirmed swing low below it for the stop. An alternate stop uses the pullback low. The market entry fills at the next observed bar’s open. The stop and target keep their signal-bar prices and activate immediately when entry fills, including the entry bar.",
          "Exit on the stop or target. If still open at the daily cutoff, send a market exit for the next observed open. The default cutoff is 15:55 CT on a regular session and five minutes before a scheduled early close.",
        ],
        example: "The opening-range high is 20,000. After a breakout and VWAP retest, a qualifying long signal closes at 20,025 with a confirmed stop at 20,010 and target at 20,055. If the next open fills at 20,030, the stop is 20 points away and the target is 25 points away before costs.",
      },
      entryNotes: [
        "Retest mode 1 remembers a Low touching or falling below VWAP for longs, or a High touching or rising above VWAP for shorts, then requires a close back on the entry side. Mode 2 remembers a close through VWAP and requires a later reclaim. These latches survive delays from ADX or other entry gates until an entry submission or the configured day reset; the eventual entry bar need not touch VWAP again.",
        "Pivots become usable only after the configured number of bars on both sides is complete; equal highs/lows do not qualify. With the default stop swing strength of 20, a fresh low needs 20 completed bars to its right before it can become a confirmed stop pivot. The target has its own strength, default 5. A visible turning point is not yet a confirmed pivot.",
        "Stop mode 1 uses the latest confirmed stop pivot, with the outward buffer. During a sharp decline, the older confirmed low can still be above a long setup’s closing price while the new low awaits confirmation; that makes the long stop invalid and blocks entry. Stop mode 2 instead uses the extreme since the retest latch, with the buffer. Shorts mirror these rules.",
        "On the decision bar, a long needs stop < close < confirmed target; a short needs confirmed target < close < stop. Missing pivots, a stop on the wrong side, or a target already passed block entry. MinRR=0 and MaxStopPoints=0 disable only those optional thresholds: they do not waive the positive stop distance, profitable target direction or required pivot checks. Any enabled reward/risk and maximum-stop limits must also pass.",
        "The strategy must be flat, the direction enabled, the entry/VWAP windows and calendar cutoff eligible, and the submitted quantity positive. Risk sizing can round down to zero. The default daily allowance is one entry submission per configured reset day; exiting or losing that trade does not restore the allowance. Use the saved run’s actual inputs, which may differ from defaults.",
        "To explain a skipped setup, compare the decision bar’s retest and ADX gates, candidate stop and target, stop distance, reward/risk, quantity and used daily allowance. If you use a separate ADX indicator, match its length and compare it with the strategy’s saved threshold and lookback.",
      ],
      dataNotes: [
        "Use full-session, close-labelled one-minute NQ or MNQ bars with trade volume. VWAP weights each bar’s typical price by volume. The default daily reset is triggered by crossing 23:00 CT, so regular-session-only data misses that reset.",
        "The default MaxBarsBack uses the first 42 bars as leading history. Allow additional bars to form the opening range and confirm the swings used for the stop and target.",
      ],
      interpretationNotes: [
        "In MultiCharts .NET, enable ShowTradeValidation and inspect the decision bar before the fill marker for the breakout, retest, ADX and order-level checks. Compare the subsequent order fills with the native trade markers and performance export.",
        "The MultiCharts signal’s VWAP overlay shows the value used in that calculation run. If live prices or volume weights differ from later historical backfill, replacing data and recalculating can change VWAP, retest latches and reconstructed entry times. This is a possible explanation for live/backtest differences, not proof of missing data in a particular trade. Later bars alone do not rewrite earlier overlay segments.",
        "Preserve the original live decision values and order source before comparing with refreshed history. Recalculated commentary describes the recalculated run; it cannot recover the original live decision or undo a broker fill.",
      ],
      broad: ["Stop mode · 1: confirmed pivot; 2: pullback extreme.", "Retest mode · 1: touch VWAP; 2: close through VWAP, then reclaim."],
      narrow: ["ADX length and elevation threshold", "Stop / target swing strength", "Entry window and minimum reward/risk"],
    },
    {
      id: "twin_continuation", multiChartsSignal: "OFB_TwinContinuation_Signal",
      hypothesis: "Confirmed swing breakouts and morning momentum offer complementary continuation setups.",
      overview: {
        steps: [
          "Swing Breakout. Build six-hour candles from the Globex session open. A swing high or low becomes eligible after three completed candles on either side and is applied at a 15-minute calculation. While flat, the strategy can place a buy stop at an unbroken swing high or a sell stop at an unbroken swing low, with the opposite confirmed swing as protection. The default entry cutoff is 15:30 CT.",
          "Morning Momentum. On completed 10-minute buckets from 08:40 through 09:30 CT, look for a fresh cross above +100 to buy or below −100 to sell short. A qualifying cross submits a market order for the next one-minute open. The setups share one position, and Momentum takes priority when it qualifies while flat on the same decision bar.",
          "Protect each trade from its fill by default. Breakout uses the opposite swing as its stop and targets 2× the 15-minute ATR captured when the entry order was armed, measured from the actual fill. An optional ATR cap can tighten the stop. Momentum uses a 75-point stop from its fill and has no profit target.",
          "Exit any remaining Breakout position at the 15:45 CT close. For Momentum, the 14:50 CT decision sends a market exit for the next open. The scheduled Globex close is a backup for either setup, including on early-close days.",
        ],
        example: "A Breakout buy stop at 20,050 fills at 20,052. With a confirmed swing low at 20,020 and a frozen ATR of 12 points, the default stop remains at 20,020 and the target is 20,076. That leaves 32 points to the stop and 24 to the target before costs.",
      },
      breakoutTargetNotes: [
        "Build 15-minute bars from the one-minute data, aligned to the Globex session open, 17:00 CT by default. Each bucket uses its highest high, lowest low and last close. True range is max(bucket high, previous bucket close) − min(bucket low, previous bucket close), so gaps from the previous close count. The first bucket uses its high minus its low.",
        "The default BO_ATRPeriod is 14. The first ATR is the average of the first 14 completed buckets’ true ranges. For each later bucket, Wilder’s update is (13 × previous ATR + new true range) ÷ 14. If the closing minute is missing, the strategy can finish the bucket from its observed bars when it detects the next bucket.",
        "At a 15-minute calculation while flat, the strategy copies the warmed-up ATR into the Breakout setup together with the confirmed swing levels. Entry orders from that setup carry that value. A later 15-minute calculation can refresh the ATR and levels or disarm the setup while still flat. After the entry fills, the current ATR keeps updating and the trade keeps its frozen ATR.",
        "Multiply the frozen ATR by BO_TargetMult, which defaults to 2. Add the raw distance to a long’s actual fill or subtract it from a short’s actual fill. Round the price outward to an instrument tick, up for longs and down for shorts. Setting BO_TargetMult to 0 disables the Breakout target.",
        "In the saved AlphaQuest example on 2019-01-24, the 21:30 CT calculation froze ATR at 9.26074046 points. With a multiplier of 2, the raw distance was 18.52148092 points. The long filled at 6,724.25 on the bar labelled 21:41 CT. Rounding the target outward to the 0.25-point NQ grid gave 6,743.00, or 18.75 points above the fill.",
        "Twin Continuation’s Find Bar window shows the frozen ATR and current ATR separately. Its BO TP line shows the raw distance before tick rounding. Use the fill price and the instrument tick size to get the target price.",
      ],
      entryNotes: [
        "Once the range history is available, the volatility filter blocks Breakout arming if the previous session’s range exceeds twice the average of the 50 sessions before it. When both Breakout orders are working, the first one to fill cancels the other.",
        "Momentum measures the close’s distance from a 21-period EMA in units of three times the 14-period Wilder ATR, scales the result by 100 and smooths it with a 3-period EMA. The defaults require at least 60 completed buckets and all ten minutes in the decision bucket. The signal also checks for a flat position, an unused daily opportunity, an enabled direction and the strategy’s half-day exclusions.",
      ],
      dataNotes: [
        "Use a single close-labelled one-minute NQ or MNQ Globex series, with the 17:00–16:00 CT session template. The strategy builds its own 10-minute, 15-minute and swing candles from that series.",
        "Load the same leading history in AlphaQuest and MultiCharts. The supplied strategy recommends at least six months before the comparison period so both versions can build the swing and session-range history.",
      ],
      gapNotes: [
        "Missing minute, no-trade interval or recording outage. Gap replay evaluates already-submitted entries on the next observed chart bar, including across time and session gaps. A missing minute alone keeps the Breakout setup armed. At the first observed price, orders use normal gap-fill rules. OHLC cannot establish the cause, so missing trading minutes are flagged as unknown coverage.",
        "Scheduled breaks and verified halts. The calendar excludes reviewed closures and historical pauses from missing-minute counts. Unscheduled halts currently have no imported status record and remain labeled unknown coverage. Reopening execution assumes that the order remained active within its lifetime. This keeps the modeled price and order-persistence assumptions visible.",
        "Source order timing and overdue exits. BO_LastFill gates entry submission at the observed close. It does not cancel a next-bar order already submitted. This matches the supplied MultiCharts code, including entries on the first bar after the historical 15:15–15:30 pause. MO market entries also use the next observed open. Held trades keep protection; overdue market exits resolve at the first observed open with opening protection first.",
        "Unobserved prices and incomplete history. Recording gaps can hide entries, exits and drawdowns. AQ models only recorded prices and flags affected trades and indicator buckets, because those hidden outcomes cannot be reconstructed. Momentum still requires ten observed minutes when Full bars only is enabled. Replay ending with an open position fails as unresolved.",
      ],
      interpretationNotes: [
        "On minute OHLC, AlphaQuest models the order in which prices are visited. Same-minute stops and targets can fill only along the modeled path after the entry. Turning Immediate Protection off uses the original following-bar timing.",
        "Replay across data gaps is a study setting. Open positions carry through the gap and overdue exits use the first observed open. The report records affected trades and flags incomplete indicator history. With the setting off, a held position that crosses an unavailable scheduled close fails the run.",
        "In MultiCharts .NET, use one one-minute series on the Chicago clock with IOG and Bar Magnifier off. Enable ShowTradeValidation and search for the decision bar in Find Bar. Expert Commentary also supports bar inspection on builds where clicking a candle works. Compare fills with the native trade markers and export.",
      ],
      broad: ["Examples of searchable inputs include the setup switches, Breakout pivot timeframe and volatility cap, Momentum trigger and stop distance, and protection timing."],
      narrow: ["Narrow locks the selected Broad values by default. Eligible numeric axes can be explicitly refined on a finer grid."],
    },
    {
      id: "overnight_bias_orb", name: "Overnight Bias ORB", multiChartsSignal: "OFB_OvernightBiasORB_Signal",
      hypothesis: "This strategy tests whether a breakout in the direction suggested by the regular-session open will continue intraday.",
      overview: {
        steps: [
          "Choose a side for the day. Measure the overnight high and low from midnight Central through 08:30 CT (09:30 ET). If the regular-session open is at least 67% of the way from the overnight low to the high, only longs are allowed. At 33% or lower, only shorts are allowed. In between, the strategy sits out.",
          "Wait for a breakout. Mark the high and low from 09:30 to 09:45 ET. From the 10:00 through the 13:00 ET close, look for a 15-minute close strictly above that high for a long or strictly below that low for a short. The signal must pass the trend-strength and range filters. The default is one contract, one position at a time and up to four entry submissions per day.",
          "Enter at the next open. The initial stop is 30% of the 15-day regular-session average true range (ATR). The target is three times that distance. Both levels are measured from the breakout close and are active on the entry bar. They stay at those prices if the market gaps at entry.",
          "Exit on the stop or target. If a position is still open at the first 15-minute close at or after 15:30 ET, send a market exit for the next open. The scheduled Globex close is the backup exit, including on early-close days.",
        ],
        example: "If the overnight range is 20,000–20,100 and the regular session opens at 20,080, the day is long-only. If the opening-range high is 20,095 and a qualifying bar closes at 20,100, a 100-point ATR puts the stop at 20,070 and the target at 20,190. A next-open fill at 20,105 leaves 35 points to the stop and 85 to the target, before costs.",
      },
      entryNotes: [
        "Trend strength uses Wilder ADX on 15-minute candles, with length 16 and a minimum reading of 20 by default. ADX measures trend strength. The overnight range determines the trade direction.",
        "The breakout candle’s high-low range can be at most 2.5 times the average range of the preceding 20 candles. A skipped breakout leaves the daily bias in effect for later qualifying closes.",
        "The opening range can be at most twice its 20-period exponential moving average through the previous session. This filter starts at opening range 20 once the reference is positive. The ATR gate requires 15 completed regular sessions and a positive stop distance.",
      ],
      dataNotes: [
        "Use full-session, close-labelled one-minute NQ or MNQ Globex OHLC in AlphaQuest. The range includes the 15-minute candle stamped 00:00 CT. Time inputs remain Eastern. Historical v1 results used midnight Eastern.",
        "Allow about two months of data inside each calculation window. The first 250 completed 15-minute candles supply MaxBarsBack, then the strategy builds its daily ATR and opening-range history.",
      ],
      interpretationNotes: [
        "For MultiCharts comparison, use a single 15-minute Globex series on the Chicago exchange clock with Central time inputs, one-minute Bar Magnifier and the same dates and costs. With showValidation enabled, check the breakout bar’s gates and submitted stop and target against the fills in the trade export.",
      ],
      broad: ["Examples of searchable inputs include the overnight bias thresholds, ADX, breakout-candle and opening-range filters, ATR stop multiplier and target multiple."],
      narrow: ["Narrow locks the selected Broad values by default. Eligible numeric axes can be explicitly refined on a finer grid."],
    },
    {
      id: "relative_strength", name: "Relative Strength", multiChartsSignal: "OFB_RelStrength_Signal",
      hypothesis: "When NQ moves unusually far beyond what its relationship with ES explains, the move may continue through the session.",
      overview: {
        steps: [
          "Estimate how NQ moves with ES. During 08:30–15:00 CT, update exponential averages of one-minute log returns squared and multiplied together. Their default span is 20 regular sessions. These averages give the NQ-on-ES beta and the variance of the move left over after accounting for ES.",
          "Check once per day at the first regular-session close at or after 09:00 CT. Measure both moves from the last close at or before the 08:30 CT opening boundary. Subtract beta times the ES move from the NQ move, then divide by the estimated standard deviation for the number of observed minutes since the anchor. The decision minute is included in the estimate.",
          "Buy NQ at the next bar’s open if Z is at least +1.25, or sell short if Z is at most −1.25. The defaults allow both sides and one contract. A day can produce at most one entry. The supplied NYSE holidays and early closes through 2027 are skipped by default.",
          "Use 0.6× the average high–low range of the prior 20 eligible regular sessions for the stop and 1.0× for the target. Freeze these distances before entry and measure them from the actual fill. Enabled exits activate immediately when entry fills, including the entry bar. Each leg can be disabled independently. If still open, flatten on the 15:00 CT bar’s close.",
        ],
        example: "If NQ gains 60 basis points, ES gains 20, beta is 1.5 and the residual standard deviation is 20 basis points, Z is +1.50. A qualifying long filled at 20,000 with a 300-point average range has a stop at 19,820 and a target at 20,300 before costs.",
      },
      dataNotes: [
        "In Datasets, upload one close-labelled one-minute Globex CSV for NQ or MNQ with an ESClose column joined from ES at exactly the same timestamps. Use the same feed, continuous-contract conventions and session template for both series. The first regular-session bar closes at 08:31 CT.",
        "Include about three months of history inside each calculation window for comparison. The first trade needs at least 1,950 eligible minute observations at the default settings. Estimates start from the first eligible return, and the range average uses the eligible history available up to its 20-session limit.",
      ],
      interpretationNotes: [
        "In MultiCharts .NET, apply OFB_RelStrength_Signal to NQ Data1 with ES as Data2, set Exchange time and enable showValidation. Inspect both anchor and decision closes, beta, residual variance, Z, direction gates, observed position changes, stop/target levels and the close-exit order. Compare with native trade markers and the performance export.",
      ],
      broad: ["Searchable inputs include the Z threshold, beta span, stop and target multipliers, range lookback and trade direction."],
      narrow: ["Narrow locks selected Broad values by default. Eligible numeric axes can be refined. The −1 / 0 / +1 trade-direction codes are categories."],
    },
    {
      id: "noise", name: "Noise", multiChartsSignal: "OFB_Noise_Signal",
      hypothesis: "Noise looks for directional moves that are unusually large for that time of day.",
      overview: {
        steps: [
          "Build a separate noise band for each 15-minute slot from 09:00 through 14:15 CT. Average the prior 20 observations of the absolute percentage move from the day’s opening price at that slot. Expand the higher of the date open and previous close upward by that percentage, and the lower anchor downward.",
          "From 09:00 through 14:00 CT, buy when the close is strictly above both the upper band and the candle’s open. Sell short when the close is strictly below both the lower band and the candle’s open. Market entries fill at the next open. The default size is two contracts.",
          "A 50-point stop and 25-point target are active from the actual entry fill. At a warmed-up slot, a long sends a next-open exit if the close is below the higher of the upper band and EMA 20. A short exits above the lower of the lower band and EMA 20. The exact 14:30 CT close also sends a next-open exit. An early close that omits that bar can leave a position open into the next session.",
          "An opposite breakout through 14:00 CT sends a next-open exit and can reverse. The exit still goes through if the new entry is blocked. Each chart date allows up to 10 entry submissions, including reversals, and bars new entries after three closed losses at least as large as the full position’s stop.",
        ],
        example: "With a date open of 20,000, a previous close of 19,980 and a prior average move of 0.25%, the upper band is 20,050 and the lower band is 19,930.05. A bullish close at 20,060 qualifies for a long if the entry gates pass. If the next open fills at 20,065, the stop is 20,015 and the target is 20,090.",
      },
      dataNotes: [
        "Select close-labelled one-minute NQ or MNQ OHLC data. AlphaQuest evaluates 15-minute closes in Central time. Supply enough history for 20 prior observations of each slot inside the selected window.",
        "The anchors come from the first candle of each Central chart date and the immediately preceding close. On a regular-session dataset they are the session open and previous session close. With Globex coverage they come from around midnight. Match the chart session template and history for comparison.",
      ],
      interpretationNotes: [
        "In MultiCharts .NET, use one close-stamped 15-minute series on the Exchange clock, with IOG off and one-minute Bar Magnifier. Turn on showValidation to inspect the anchors, bands, EMA, daily limits and order submissions. Use native trade markers and the export to check fills.",
        "AlphaQuest follows a modeled path inside each minute. Start the comparison with matching data and zero costs, then repeat with your commission and slippage settings.",
      ],
      broad: ["Examples of searchable inputs include band lookback and multiplier, EMA length, stop distance, target multiple and direction switches."],
      narrow: ["Narrow locks the selected Broad values by default. Eligible numeric axes can be explicitly refined on a finer grid."],
    },
  ];
  const list = get("#workflow-campaign-list");
  let catalogue, definitions, generation = 0, deletionNotice = null;
  const read = async (url, method='GET', payload) => {
    const response = await window.portalLoading.fetch(url, {cache:'no-store',method,headers:payload?{'Content-Type':'application/json'}:undefined,body:payload?JSON.stringify(payload):undefined});
    const body = await response.json();
    if (!response.ok) throw Error(typeof body.detail === 'string' ? body.detail : 'Could not load validation studies and datasets.');
    return body;
  };
  function section(parent, title, values) {
    const host = node("section", undefined, "workflow-detail-section");
    host.append(node("h3", title));
    const bullets = node("ul");
    for (const value of values) bullets.append(node("li", value));
    host.append(bullets);
    parent.append(host);
    return host;
  }
  const action = (parent, title, href) => {
    const link = node('a', title, 'workflow-inline-link'); link.href = href; parent.append(link); return link;
  };
  async function renderCampaign() {
    const current = ++generation;
    if (!/^#campaigns(?:\/[^/]+)?$/.test(location.hash)) return;
    const host = get("#workflow-campaign-detail");
    const finishSectionLoading=window.portalLoading.region(host,'Loading validation studies and datasets…');
    try {
    try {
      [catalogue, definitions] = await Promise.all([read('/api/strategies/library'), read('/api/strategies')]);
      if (current !== generation) return;
      const id = location.hash === '#campaigns' ? catalogue.items.find(item => item.id === 'vwap_pullback_adx')?.id || catalogue.items[0]?.id : canonicalStrategyId(location.hash.slice('#campaigns/'.length));
      list.replaceChildren(node('h2', 'Choose a strategy'));
      for (const item of catalogue.items) {
        const name = strategyDisplayName(item.id, campaigns.find(c => c.id === item.id)?.name || item.name);
        const link = node('a', undefined, 'workflow-campaign-link');
        link.href = `#campaigns/${encodeURIComponent(item.id)}`;
        if (item.id === id) link.setAttribute('aria-current','true');
        link.append(node('strong',name),node('small',item.id)); list.append(link);
      }
      host.replaceChildren();
      const item = catalogue.items.find(c => c.id === id);
      if (!item) { host.append(node('h2','Strategy not found'),node('p','Choose a strategy from the list.')); return; }
      const definition = definitions.find(c => c.id === id);
      const campaign = campaigns.find(c => c.id === id) || {id, hypothesis:definition?.description || 'Archived strategy code.', logic:[], broad:[], narrow:[]};
      const name = strategyDisplayName(id, campaign.name || item.name);
      get('#campaign-new-backtest').href = `#backtests/new?${new URLSearchParams({workflow:'mechanic', strategy:id})}`;
      get('#campaign-new-backtest').hidden = !definition;
      host.append(node('h2',name),node('p',campaign.hypothesis,'campaign-hypothesis'));
      if (campaign.overview) {
        const overview = section(host, 'How it trades', campaign.overview.steps);
        overview.classList.add('campaign-overview');
        const example = node('p',undefined,'campaign-example');
        example.append(node('strong','Example. '), campaign.overview.example);
        overview.append(example);
      }
      const datasets = node('section',undefined,'workflow-datasets');
      const datasetsStatus = window.portalLoading.message('Loading saved validation studies and datasets…');
      datasets.append(node('h3','Validation studies and saved backtests'),datasetsStatus);
      const notes = node('details',undefined,'campaign-strategy-notes');
      notes.append(node('summary','Strategy notes and source'));
      if (!campaign.overview) {
        host.append(datasets);
        notes.append(node('p','No research linked yet.','field-help'));
        section(notes,'Shared logic',campaign.logic.length ? campaign.logic : [definition?.description || 'Open a saved report to inspect its recorded logic.']);
      }
      if (campaign.breakoutTargetNotes?.length) section(notes,'Breakout profit target and frozen 15-minute ATR',campaign.breakoutTargetNotes);
      if (campaign.entryNotes?.length) section(notes,'Entry requirements and common blockers',campaign.entryNotes);
      if (campaign.dataNotes?.length) section(notes,'Data and warm-up',campaign.dataNotes);
      if (campaign.gapNotes?.length) section(notes,'Missing data and order handling',campaign.gapNotes);
      if (campaign.interpretationNotes?.length) section(notes,'Live and backtest interpretation',campaign.interpretationNotes);
      const params = node('div',undefined,'workflow-parameter-layout');
      section(params,'Broad parameters',campaign.broad?.length ? campaign.broad : ['Not classified yet']);
      section(params,'Narrow parameters',campaign.narrow?.length ? campaign.narrow : ['Not classified yet']); notes.append(params);
      const source = node('details',undefined,'workflow-source');
      source.append(node('summary','Source code'));
      if (definition) {
        const python = node('p','AlphaQuest · ');
        python.append(node('code',`alphaquest/strategies/${id}.py`));
        source.append(python);
        if (campaign.multiChartsSignal) {
          const multiCharts = node('p','MultiCharts .NET · ');
          multiCharts.append(node('code',`multicharts/signals/${id}/${campaign.multiChartsSignal}.cs`));
          source.append(multiCharts);
        }
      } else {
        source.append(node('p','No current local strategy code. Inspect the saved report for recorded provenance.'));
      }
      action(source,'Browse existing saved runs →',`#strategies/${encodeURIComponent(id)}`); notes.append(source);
      host.append(notes);
      if (campaign.overview) host.append(datasets);
      const [workflows, groups] = await Promise.all([read(`/api/campaign-workflows?${new URLSearchParams({strategy_id:id})}`), read(`/api/strategies/${encodeURIComponent(id)}/datasets?limit=100`)]);
      window.portalLoading.clear(datasetsStatus);
      datasetsStatus.remove();
      if (current !== generation) return;
      const sourceOf = dataset => ({sha256:dataset.sha256,source_timezone:dataset.source_timezone,source_kind:dataset.source_kind||'native'});
      const currentPage = () => current===generation && /^#campaigns(?:\/[^/]+)?$/.test(location.hash);
      if(deletionNotice?.strategy_id===id){
        const notice=node('div',undefined,'workflow-link-notice');notice.setAttribute('role','status');
        notice.append(node('span',deletionNotice.text));datasets.append(notice);
      }
      const deleteButton = (card,dataset,target) => {
        const controls=node('div',undefined,'workflow-link-actions'),button=node('button',target.workflow_id?'Delete validation study and results…':'Delete saved results…','button secondary danger'),
          cascade=node('button','Delete results and dependent records…','button secondary danger'),notice=node('p',undefined,'small');
        button.type=cascade.type='button';button.setAttribute('aria-label',target.workflow_id?`Delete validation study ${target.workflow_id.slice(0,8)} for ${dataset.name}`:`Delete saved results for ${dataset.name}`);notice.setAttribute('role','status');controls.append(button,cascade);card.append(controls,notice);
        function disableActions(disabled){button.disabled=cascade.disabled=disabled;}
        async function openPreview(includeDependents){
          notice.textContent='Preparing deletion preview…';
          disableActions(true);
          try {
            const body={strategy_id:id,source:sourceOf(dataset),...target,...(includeDependents?{include_dependents:true}:{})},preview=await read('/api/campaign-dataset-links/preview','POST',body);
            if(!currentPage())return;
            notice.textContent='';
            const dialog=node('dialog',undefined,'workflow-delete-dialog');dialog.setAttribute('aria-labelledby','workflow-delete-title');
            const title=node('h2',includeDependents?'Permanently delete results and dependent records':preview.workflow_id?'Permanently delete validation study and results':'Permanently delete saved results');title.id='workflow-delete-title';
            dialog.append(title,node('p',`${name} · ${preview.dataset_name}`),node('p',preview.workflow_id?`Selected validation study ${preview.workflow_id}`:'Selected saved-results group'),node('p',preview.interpretation));
            const summary=node('ul');
            const studyCount=preview.workflow_ids.length;
            for(const text of [`${studyCount} validation ${studyCount===1?'study':'studies'}, including their reviews and frozen selections`,`${preview.job_ids.length} backtest batch(es) and ${preview.run_ids.length} backtest report(s)`,`${preview.simulation_ids.length} downstream Prop Sim / portfolio simulation(s) and ${preview.phase_campaign_ids.length} phase package(s)`,`${(preview.research_studies||[]).length} dependent research ${(preview.research_studies||[]).length===1?'study':'studies'}`,`${preview.analysis_ids.length} Monte Carlo / prop / research report(s)`,`${preview.file_count} files · ${(preview.bytes/1024/1024).toFixed(2)} MB`])summary.append(node('li',text));
            dialog.append(summary);
            const detail=(label,items,href)=>{
              if(!items.length)return;
              const box=node('details');box.append(node('summary',label));const values=node('ul');
              for(const value of items){const row=node('li');if(href)action(row,value,href(value));else row.textContent=value;values.append(row);}box.append(values);dialog.append(box);
            };
            detail('Affected validation studies',preview.workflow_ids,value=>`#campaigns/workflows/${value}/mechanic_validation`);
            detail('Downstream simulations that will also be deleted',preview.simulation_ids,value=>`#prop-sim?analysis=${value}`);
            detail('Research campaigns and phase packages',preview.phase_campaign_ids,value=>`#backtests/prop/campaign/${value}`);
            if(preview.research_studies?.length){
              const box=node('details');box.append(node('summary','Dependent research studies that will also be deleted'));const list=node('ul');
              for(const study of preview.research_studies){
                const row=node('li'),text=`${study.name} · ${study.status} · ${study.saved_steps} saved steps · created ${study.created_at_utc.slice(0,10)} · ${study.id}`;
                if(study.analysis_id)action(row,text,`#backtests/prop/job/${study.analysis_id}`);else row.textContent=text;
                list.append(row);
              }box.append(list,node('p','These saved study plans, checkpoints and unshared results will be removed. Shared reports and research-access history are retained.','muted small'));dialog.append(box);
            }
            detail('Backtest batches',preview.job_ids,value=>`#jobs/backtest_batch/${value}`);
            detail('Backtest reports',preview.run_ids,value=>`#backtests/report/${value}`);
            detail('Monte Carlo / prop reports',preview.analysis_ids,value=>`#jobs/prop_analysis/${value}`);
            detail('Files to delete',preview.files.map(f=>`${f.kind}: ${f.path} (${f.bytes.toLocaleString()} bytes)`));
            const retained=[...preview.retained_jobs.map(r=>`Batch ${r.id}: ${r.reasons.join('; ')}`),...preview.retained_runs.map(r=>`Backtest ${r.id}: ${r.reasons.join('; ')}`),...preview.retained_analyses.map(r=>`Analysis ${r.id}: ${r.reasons.join('; ')}`)];
            detail(`Shared evidence kept · ${retained.length}`,retained);
            if(retained.length)dialog.append(node('p','Shared reports stay under Saved results and may still have a saved-results card. Other validation studies using this dataset remain linked.','muted small'));
            if(preview.blockers.length){
              const blocked=node('div',undefined,'workflow-delete-blockers');blocked.setAttribute('role','alert');blocked.append(node('h3','Deletion is blocked'));
              for(const item of preview.blockers){const line=node('p',item.message);if(item.href)action(line,' Open dependency →',item.href);blocked.append(line);}dialog.append(blocked);
            }
            const consent=node('label',undefined,'workflow-delete-consent'),check=node('input');check.type='checkbox';
            consent.append(check,node('span','I understand that the selected validation study or saved-results group, listed downstream research studies, simulations and unshared results will be permanently deleted. There is no Undo.'));dialog.append(consent);
            const status=node('p',undefined,'small');status.setAttribute('role','status');dialog.append(status);
            const hasWork=[preview.workflow_ids,preview.job_ids,preview.run_ids,preview.simulation_ids,preview.phase_campaign_ids,
              preview.research_study_ids||[],preview.analysis_ids].some(items=>items.length>0);
            if(!hasWork)status.textContent='No records are eligible for deletion with this option.';
            if(includeDependents)consent.lastChild.textContent='I understand that all listed results and dependent records will be permanently deleted. There is no Undo.';
            const buttons=node('div',undefined,'workflow-link-actions'),cancel=node('button','Cancel','button secondary'),confirm=node('button','Permanently delete','button danger');
            cancel.type=confirm.type='button';confirm.disabled=true;check.onchange=()=>{confirm.disabled=!check.checked||!preview.deletable||!hasWork;};cancel.onclick=()=>dialog.close();
            buttons.append(cancel,confirm);dialog.append(buttons);document.body.append(dialog);
            const navigation=()=>dialog.close();window.addEventListener('hashchange',navigation);
            dialog.addEventListener('close',()=>{window.removeEventListener('hashchange',navigation);dialog.remove();if(button.isConnected)disableActions(false);},{once:true});
            confirm.onclick=async()=>{
              confirm.disabled=cancel.disabled=check.disabled=true;status.textContent='Deleting the listed records and files…';
              // Escape must not dismiss an in-flight deletion and hide its receipt.
              const prevent=event=>event.preventDefault();dialog.addEventListener('cancel',prevent);
              try {
                const receipt=await read('/api/campaign-dataset-links','DELETE',{...body,confirmation_sha256:preview.confirmation_sha256});
                if(receipt.cleanup_pending.length){
                  status.textContent='Catalogue deletion is complete, but some files still need cleanup. Click Retry file cleanup.';confirm.textContent='Retry file cleanup';confirm.disabled=false;cancel.disabled=false;return;
                }
                deletionNotice={strategy_id:id,text:`${preview.dataset_name}: ${includeDependents?'selected results and dependent records':`selected ${preview.workflow_id?'validation study':'saved results'} and unshared results`} permanently deleted. Original dataset and strategy kept.${retained.length?' Shared evidence retained.':''}`};
                dialog.close();if(currentPage())await renderCampaign();
              }catch(error){status.textContent=error.message+' Close this preview and review again before retrying.';cancel.disabled=false;}
              finally{dialog.removeEventListener('cancel',prevent);}
            };
            dialog.showModal();cancel.focus();
          } catch(error) { if(card.isConnected)notice.textContent=error.message; }
          finally { if(button.isConnected&&!document.querySelector('.workflow-delete-dialog'))disableActions(false); }
        }
        button.onclick=()=>openPreview(false);
        cascade.onclick=()=>openPreview(true);
      };
      const seen = new Set();
      for (const workflow of workflows.items) {
        const saved = workflow.declaration, dataset = saved.dataset;
        seen.add(dataset.id);
        const card = node('div',undefined,'workflow-dataset workflow-real-dataset');
        card.dataset.workflowId=workflow.id;
        const latest=workflow.phases.find(phase=>phase.id===workflow.latest_phase);
        const pendingNarrow=latest.id==='is_narrow' ? workflow.narrow.find(branch=>!branch.confirmed_at_utc) : null;
        const destination=`#campaigns/workflows/${workflow.id}/${latest.id}${pendingNarrow?`?broad_trial=${pendingNarrow.broad_trial}`:''}`;
        const heading = node('a',`${name} · ${dataset.name}`,'workflow-inline-link');
        heading.href = destination;
        const context = [dataset.symbol, `IS ${saved.plan.is_start} → ${saved.plan.is_end}`, `OOS ${saved.plan.oos_start} → ${saved.plan.oos_end}`];
        card.append(heading,node('span',context.filter(Boolean).join(' · ')));
        card.append(node('span',`Created ${new Date(workflow.created_at_utc).toLocaleString()} · Study ${workflow.id.slice(0,8)}`,'muted small'));
        const version=node('details');version.append(node('summary','Validation study details'),node('code',`Strategy ${String(saved.strategy_source_sha256||'unknown').slice(0,12)} · Engine ${String(saved.engine_identity||'unknown').slice(0,12)}`));card.append(version);
        card.append(node('span',`${latest.label} · ${latest.status.replaceAll('_',' ')}`,'workflow-stage'));
        deleteButton(version,dataset,{workflow_id:workflow.id});datasets.append(card);
      }
      for (const group of groups.items) {
        if (seen.has(group.available_dataset_id)) continue;
        const d = group.dataset, card = node('div',undefined,'workflow-dataset workflow-real-dataset');
        const start = group.available_dataset_id && definition ? `#backtests/new?${new URLSearchParams({workflow:'mechanic',strategy:id,dataset:group.available_dataset_id})}` : `#strategies/${id}/datasets/${group.id}`;
        action(card, d.name, start);
        card.append(node('span',`${group.instrument} · ${d.start_date || 'Unknown start'} → ${d.end_date || 'Unknown end'}`),node('span',`Saved results · ${group.reports} report(s) · no active validation study`,'workflow-stage'));
        action(card,'Inspect saved results →',`#strategies/${id}/datasets/${group.id}`);
        const savedResults=node('details');savedResults.append(node('summary','Manage saved results'));card.append(savedResults);
        deleteButton(savedResults,d,{group_id:group.id});datasets.append(card);
      }
      if (!datasets.querySelector('.workflow-real-dataset')) datasets.append(node('p','No validation studies or saved backtests for this strategy. Choose New validation study to select or upload a dataset.'));
      if (groups.total > groups.items.length) action(datasets,'Browse all saved datasets →',`#strategies/${id}`);
    } catch (error) {
      if (current === generation) {
        host.replaceChildren(node('p',error.message));
        const retry = node('button','Retry','button secondary'); retry.onclick = renderCampaign; host.append(retry);
      }
    }
    } finally { finishSectionLoading(); }
  }

  window.addEventListener("hashchange", renderCampaign);
  renderCampaign();
})();
