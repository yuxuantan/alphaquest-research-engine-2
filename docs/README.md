# Documentation

[Home](../README.md)

- [Core AlphaQuest terminology](terminology/README.md) explains how strategies, configurations, backtests and validation studies relate.

## Architecture and research

- [AlphaQuest Autonomous Research](autonomous_research/README.md) covers the overnight research proposal, current system audit and implementation approval status.
- [Architecture](architecture.md): requirements, workflow, code map and trade-offs.
- [Technical reference](architecture_reference.md): current storage and export contracts.
- [Research workflow](research_workflow.md#first-complete-campaign-a-practical-walkthrough):
  setup, nested research, complete-procedure freeze, current selection and forward
  observation, with manual IS/OOS and saved-history instructions.
- [Robust research execution checklist](robust_research_plan.md): fresh audit,
  requirements traceability, inner qualification, independent economic selection,
  chronological reliability, complete-procedure final verification and the
  searchable research catalogue with drafts/templates, frozen pair comparisons and
  supplied observation monitoring, declared-scope cash comparisons and frozen
  sizing arithmetic checks; the final complete suite passed 2,315 tests with no
  failures or skips. The checklist links source, report and publication evidence.

## Product guides

- [Guided prop configuration](prop_setup.md): choose a goal, confirm sources, configure only relevant settings, review/check/run, restore drafts and inspect previous work.

- [Strategies](strategies_navigation.md): browse and run backtests.
- [Backtests](backtests_portal.md): configure runs and read reports.
- [Optimizations](optimization.md): parameter searches and downloads.
- [Prop simulation](prop_simulation.md): model, source checks and saved results.
- [Evaluation/Funded calculation guide](prop_simulation_methodology.md): current
  IS searches, automatic selection, OOS account simulation and confidence gates,
  account rules, costs, result meanings and native percentage-risk portfolio scope.
- [Evaluation and Funded sizing studies](research_campaign_api.md): cross-job IS candidates, budgets, independent objectives, freeze and exports.
- [Prop review](prop_simulation_review.md): reproduction steps and dated evidence.
- [Market benchmark](market_benchmark.md): holding comparisons and assumptions.

## Contracts and strategies

- [Backtest contract](backtest_contract.md): inputs, strategy interface and execution.
- [Backtest API](backtest_api.md): requests and downloads.
- [Report identity/deletion](strategy_navigation.md): pairing and preservation rules.
- [Strategy features](strategy_features.md): preparation and reuse.
- [AlphaQuest and MultiCharts signal pairs](../multicharts/README.md) links both implementations for each paired strategy.
- [VWAP Pullback ADX](strategies/vwap_pullback_adx.md) covers parameters, data and execution.
- [Twin Continuation](strategies/twin_continuation.md): supplied PowerLanguage signal ported to Python and MultiCharts .NET, execution assumptions and saved examples.
- [NQ closure calendar](../calendars/README.md): 2016–2026 CSV, sources,
  date semantics, structural validation and manual maintenance.

## Planning and proposals

- [Independent phase optimization](phase_optimization_plan.md): implemented phase optimizers/campaigns
  with frozen OOS, native sizing and nested selection; dated generation/refinement
  milestones distinguish implemented controls from remaining optional work.
- [Percentage-risk research design](percentage_risk_research_plan.md): implemented
  one-contract/R-diagnostic campaign workflow and independent percentage-risk
  searches, native OOS qualification, performance gates and delivery milestones.
- [Prop portfolio plan](prop_portfolio_plan.md): completed phase/cash-ledger
  milestones and optional downstream portfolio work.
- [Planning costs](planning.md): dated estimates and missing quotes.
- [Trade export v1](designs/trade_export_v1.md): supported versioned canonical
  import contract, source limitations and historical proposal notes.

GitHub links stay within the viewed branch or commit.
