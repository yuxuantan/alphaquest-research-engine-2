using System;
using System.Drawing;
using System.Linq;
using System.Reflection;
using PowerLanguage;
using Signal = PowerLanguage.Strategy.OFB_VwapPullbackADX_Signal;

static class Program
{
    static int assertions;
    static DateTime Start = new DateTime(2024,1,16,9,1,0);
    static void Check(bool ok, string message) { assertions++; if(!ok) throw new Exception(message); }
    static void Set(Signal s, string name, object value)
    { typeof(Signal).GetField(name,BindingFlags.NonPublic|BindingFlags.Instance).SetValue(s,value); }
    static object Get(Signal s, string name)
    { return typeof(Signal).GetField(name,BindingFlags.NonPublic|BindingFlags.Instance).GetValue(s); }
    static Signal Setup(bool visual, bool shortSide, int retest, string calendar,
        bool? externalCalendar = null, string symbol = "NQ", bool chartSessionExit = false)
    {
        var s = new Signal(null) { ShowTradeValidation=visual, UseEODFlat=calendar!=null || externalCalendar.HasValue || chartSessionExit,
            UseChartSessionExit=chartSessionExit,
            UseExternalCalendar=externalCalendar ?? true,
            SessionCalendarDirectory=calendar, PlotTradeLevels=false, RetestMode=retest,
            TradeLongs=!shortSide, TradeShorts=shortSide, ValidationHistoryBars=1000 };
        s.Bars.Info.Resolution.Size = 1;
        s.Bars.Info.Name = symbol;
        s.Initialize();
        // Explicit known pivots/finished ORB; no dependence on a platform's ADX or fill engine.
        s.Bars.Add(Start.AddMinutes(-1),100,100,100); s.Bars.CurrentBar=0;
        Set(s,"_firstBar",false);
        Set(s,"_orbReady",true); Set(s,"_orbHigh",105.0); Set(s,"_orbLow",95.0);
        Set(s,"_hasStopLow",true); Set(s,"_lastStopLow",90.0);
        Set(s,"_hasStopHigh",true); Set(s,"_lastStopHigh",110.0);
        Set(s,"_hasTargetHigh",true); Set(s,"_lastTargetHigh",120.0);
        Set(s,"_hasTargetLow",true); Set(s,"_lastTargetLow",80.0);
        if(retest==2) Set(s,shortSide?"_shortClosedThrough":"_longClosedThrough",true);
        return s;
    }
    static void Step(Signal s, DateTime time, bool shortSide, double position)
    {
        s.StrategyInfo.MarketPosition=position;
        s.Bars.Add(time,shortSide?102:112,shortSide?88:98,shortSide?92:108);
        s.Calculate();
    }
    static string Inspect(Signal s, int bar)
    {
        int current=s.Bars.CurrentBar;
        s.Bars.CurrentBar=bar; s.ExpertCommentary.AtCommentaryBar=true;
        int orders=s.OrderCreator.Sent.Count, lines=s.DrwTrendLine.Created.Count;
        object pv=Get(s,"_cumPV"), used=Get(s,"_tradesToday");
        s.Calculate();
        Check(orders==s.OrderCreator.Sent.Count && lines==s.DrwTrendLine.Created.Count,"inspection sends/draws nothing");
        Check(pv.Equals(Get(s,"_cumPV")) && used.Equals(Get(s,"_tradesToday")),"inspection preserves state");
        string text=s.ExpertCommentary.Written.Last();
        s.Bars.CurrentBar=current; s.ExpertCommentary.AtCommentaryBar=false;
        return text;
    }
    static void EntriesAndExits(string calendar)
    {
        foreach(bool shortSide in new[]{false,true}) foreach(int retest in new[]{1,2})
        {
            var on=Setup(true,shortSide,retest,calendar); var off=Setup(false,shortSide,retest,calendar);
            Step(on,Start,shortSide,0); Step(off,Start,shortSide,0);
            string side=shortSide?"Short":"Long";
            Check(on.OrderCreator.Sent.SequenceEqual(new[]{side+" market 1", side+" SL "+(shortSide?"110.00":"90.00")+" 1",
                side+" TP "+(shortSide?"80.00":"120.00")+" 1"}),"entry and both fixed-price exits submitted while flat");
            Check(on.OrderCreator.Parent[side+" SL"] == Get(on, shortSide ? "_shortEntry" : "_longEntry") &&
                on.OrderCreator.Parent[side+" TP"] == Get(on, shortSide ? "_shortEntry" : "_longEntry"),
                "Both exits are conditional on the matching parent entry, never naked exits.");
            string entry=Inspect(on,1);
            Check(entry.Contains("bracket submitted=True") && entry.Contains("activate on fill"),
                "The signal-close readout identifies the attached bracket before any fill is observed.");
            Check(entry.Contains("daily used BEFORE=0/1") && entry.Contains("retest latched=True reclaim signal=True"),"pre-clear gate snapshot");
            Check(entry.Contains("distance=18.00 reward=12.00") && entry.Contains("RR=0.67"),"independent risk/reward");
            Check(on.DrwTrendLine.Created.Count(l=>l.Color==Color.Red && l.Begin.Price==(shortSide?110:90))==1,"frozen SL plotted");
            Check(on.DrwTrendLine.Created.Count(l=>l.Color==Color.LimeGreen && l.Begin.Price==(shortSide?80:120))==1,"frozen TP plotted");
            double vwap=shortSide?94:106;
            Check(on.DrwTrendLine.Created.Any(l=>l.Color==Color.Goldenrod && l.End.Price==vwap),"independent HLC3 VWAP");
            Step(on,Start.AddMinutes(1),shortSide,shortSide?-1:1);
            Step(off,Start.AddMinutes(1),shortSide,shortSide?-1:1);
            string held=Inspect(on,2);
            Check(held.Contains("bracket submitted=True") && held.Contains("Submissions are not fills"),"bracket observation distinguished from fill");
            Check(on.OrderCreator.Sent.Contains(side+" SL "+(shortSide?"110.00":"90.00")+" 1"),"same frozen stop submitted");
            Step(on,Start.Date.AddHours(15).AddMinutes(55),shortSide,shortSide?-1:1);
            Step(off,Start.Date.AddHours(15).AddMinutes(55),shortSide,shortSide?-1:1);
            Check(Inspect(on,3).Contains("flatten submitted=True"),"cutoff flatten submitted, no bracket claimed");
            Check(on.OrderCreator.Sent.Last()==(shortSide?"EOD.S":"EOD.L")+" market 1","independent flatten order");
            Step(on,Start.Date.AddHours(15).AddMinutes(56),shortSide,0);
            Step(off,Start.Date.AddHours(15).AddMinutes(56),shortSide,0);
            Check(Inspect(on,4).Contains("Position observed "+(shortSide?"-1":"1")+" -> 0"),"flat observation recorded without invented exit cause");
            Check(on.OrderCreator.Sent.SequenceEqual(off.OrderCreator.Sent),"visuals on/off order parity");
            Check(off.DrwTrendLine.Created.Count==0 && off.DrwText.Created.Count==0,"disabled creates no drawings");
            Check(Inspect(on,1)==entry,"older entry inspection uses original snapshot");
        }
    }
    static void Rejections(string calendar)
    {
        foreach(string gate in new[]{"adx","rr","stop","quantity","pivot","daily","window","retest","calendar"})
        {
            var s=Setup(true,false,1,calendar);
            DateTime time=Start;
            if(gate=="adx") s.ADXElev_Thr=30;
            if(gate=="rr") s.MinRR=1;
            if(gate=="stop") s.MaxStopPoints=17;
            if(gate=="quantity") s.PositionSize=0;
            if(gate=="pivot") Set(s,"_hasTargetHigh",false);
            if(gate=="daily") s.MaxTradesPerDay=0;
            if(gate=="window") s.EntryStartTime=1000;
            if(gate=="retest") s.RetestMode=2;
            if(gate=="calendar") time=Start.Date.AddHours(15).AddMinutes(54);
            Step(s,time,false,0);
            Check(s.OrderCreator.Sent.Count==0,"reject "+gate);
            string text=Inspect(s,1);
            string expected=gate=="adx"?">= 30.00: False":gate=="quantity"?"quantity=0":
                gate=="pivot"?"target known=False":gate=="daily"?"daily used BEFORE=0/0":
                gate=="window"?"Entry window=False":gate=="retest"?"reclaim signal=False":
                gate=="calendar"?"session allows next-bar entry=False":"risk valid=False";
            Check(text.Contains(expected),"visible rejection "+gate);
        }
    }
    static void HistoryAndRestart()
    {
        var s=Setup(true,false,1,null); s.ValidationHistoryBars=2;
        Step(s,Start,false,0); Step(s,Start.AddMinutes(1),false,1); Step(s,Start.AddMinutes(2),false,1);
        Check(s.DrwTrendLine.Created.Take(5).Where(l=>l.Color!=Color.Goldenrod).All(l=>l.Deleted),"oldest frame overlays pruned");
        Check(s.DrwTrendLine.Created.Where(l=>l.Color==Color.Goldenrod).All(l=>!l.Deleted),"VWAP survives frame pruning");
        Check(s.DrwText.Created.First().Deleted,"oldest frame entry label pruned");
        Check(Inspect(s,1).Contains("Outside retained validation history"),"expired history explicit");
        Check(Inspect(s,2).Contains("09:02"),"retained bar snapshot");
        int labels=s.DrwText.Created.Count;
        Step(s,Start.AddMinutes(3),false,1);
        Check(labels==s.DrwText.Created.Count,"held bracket refresh creates no repeated label");
        s.ShowTradeValidation=false; s.Restart();
        Check(s.DrwTrendLine.Created.All(l=>l.Deleted) && s.DrwText.Created.All(t=>t.Deleted),"restart/disable cleans owned drawings");
        var invalid=Setup(false,false,1,null); invalid.ShowTradeValidation=true; invalid.ValidationHistoryBars=0;
        bool rejected=false; try {invalid.Restart();} catch(ArgumentException) {rejected=true;}
        Check(rejected,"enabled nonpositive history rejects");
        var intrabar=Setup(true,false,1,null); intrabar.Bars.Add(Start,112,98,108); intrabar.Bars.Status=EBarState.Open; intrabar.Calculate();
        Check(intrabar.OrderCreator.Sent.Count==0 && intrabar.DrwTrendLine.Created.Count==0,"incomplete bar produces no order or drawings");
    }

    static void OptionalCalendar(string calendar)
    {
        Check(!new Signal(null).UseExternalCalendar, "default chart mode does not request an external calendar");
        DateTime holiday = new DateTime(2018, 5, 28, 9, 1, 0);
        var reviewed = Setup(false, false, 1, calendar, symbol: "NQ TIP");
        var fixedHours = Setup(false, false, 1, null, false, "NQ TIP");
        fixedHours.EODFlatTime = 1545;
        foreach (var s in new[] {reviewed, fixedHours})
        {
            Step(s, holiday, false, 0);
            Step(s, holiday.AddMinutes(1), false, 1);
            Step(s, holiday.Date.AddHours(11).AddMinutes(55), false, 1);
        }
        Check(reviewed.OrderCreator.Sent.Last()=="EOD.L market 1", "NQ TIP uses the CSV noon close and submits at 11:55");
        Step(reviewed, holiday.Date.AddHours(11).AddMinutes(56), false, 0);
        Step(reviewed, holiday.Date.AddHours(17).AddMinutes(1), false, 0);
        bool unknownSymbolRejected = false;
        try { Setup(false, false, 1, calendar, symbol: "NQ TIP Copy"); }
        catch (ArgumentException e) { unknownSymbolRejected = e.Message.Contains("No reviewed session calendar"); }
        Check(unknownSymbolRejected, "the alias does not allow arbitrary NQ suffixes");
        Check(!fixedHours.OrderCreator.Sent.Contains("EOD.L market 1"), "fixed clock skips the holiday adjustment");
        Step(fixedHours, holiday.Date.AddHours(15).AddMinutes(45), false, 1);
        Check(fixedHours.OrderCreator.Sent.Last()=="EOD.L market 1", "fixed clock still submits EOD flatten");

        var beyondCoverage = Setup(false, false, 1, null, false);
        DateTime future = new DateTime(2027, 1, 4, 9, 1, 0);
        Step(beyondCoverage, future, false, 0);
        Check(beyondCoverage.OrderCreator.Sent.First()=="Long market 1" && beyondCoverage.OrderCreator.Sent.Count==3, "fixed mode needs no CSV or coverage");
        Step(beyondCoverage, future.AddMinutes(1), false, 1);
        Step(beyondCoverage, future.Date.AddHours(15).AddMinutes(55), false, 1);
        Check(beyondCoverage.OrderCreator.Sent.Last()=="EOD.L market 1", "fixed 16:00 close uses the default five-minute buffer");
    }

    static void FullVwapHistory()
    {
        var on = Setup(true,false,1,null);
        var off = Setup(false,false,1,null);
        on.ValidationHistoryBars = 1;
        on.MaxTradesPerDay = off.MaxTradesPerDay = 0;
        Action<DateTime,double,double> add = (stamp,price,volume) =>
        {
            foreach (var s in new[] {on,off})
            {
                s.Bars.Add(stamp,price,price,price);
                s.Bars.Ticks.Values[s.Bars.Ticks.Values.Count-1] = volume;
                s.Calculate();
            }
        };
        add(Start,100,1);
        add(Start.AddMinutes(1),104,3);
        var gold = on.DrwTrendLine.Created.Where(l=>l.Color==Color.Goldenrod).ToArray();
        Check(gold.Length == 2 && gold[1].Begin.Price == 100 && gold[1].End.Price == 103,
            "full VWAP history joins the known volume-weighted values: (100 + 3*104)/4 = 103");
        Check(gold.All(l=>!l.Deleted),"one-bar validation retention keeps both VWAP segments");
        add(Start.AddMinutes(3),108,2);
        var gap = on.DrwTrendLine.Created.Last(l=>l.Color==Color.Goldenrod);
        Check(gap.Begin.Time == Start.AddMinutes(3) && gap.End.Time == Start.AddMinutes(3).AddSeconds(1)
            && Math.Abs(gap.End.Price - 628.0/6) < 1e-10,
            "missing minute starts a new segment at the actual cumulative VWAP without bridging the gap");
        add(Start.Date.AddHours(17).AddMinutes(1),100000,10000);
        Check(on.DrwTrendLine.Created.Count(l=>l.Color==Color.Goldenrod) == 3,
            "outside-window bars create no VWAP line");
        DateTime next = Start.Date.AddDays(1).AddHours(8).AddMinutes(31);
        add(next,120,1);
        add(next.AddMinutes(1),124,3);
        gold = on.DrwTrendLine.Created.Where(l=>l.Color==Color.Goldenrod).ToArray();
        Check(gold.Length == 5 && gold.All(l=>!l.Deleted),
            "all calculated VWAP history survives across days with ValidationHistoryBars=1");
        Check(gold[3].Begin.Time == next && gold[3].Begin.Price == 120 && gold[3].End.Price == 120
            && gold[4].Begin.Price == 120 && gold[4].End.Price == 123,
            "the next VWAP window starts fresh and is not connected to the previous day");
        Check(((System.Collections.ICollection)Get(on,"_validationByBar")).Count == 1,
            "full VWAP history does not expand other commentary retention");
        int count = on.DrwTrendLine.Created.Count;
        on.Calculate();
        Inspect(on,on.Bars.CurrentBar);
        Check(on.DrwTrendLine.Created.Count == count,"repeated callbacks and inspection never duplicate VWAP lines");
        Check(Get(on,"_cumPV").Equals(Get(off,"_cumPV")) && Get(on,"_cumVol").Equals(Get(off,"_cumVol")) &&
            on.OrderCreator.Sent.SequenceEqual(off.OrderCreator.Sent) && off.DrwTrendLine.Created.Count == 0,
            "VWAP history has no effect on trading calculations and draws nothing when validation is off");
        on.Restart();
        Check(on.DrwTrendLine.Created.All(l=>l.Deleted) &&
            ((System.Collections.ICollection)Get(on,"_validationVwapLines")).Count == 0,
            "recalculation clears all previous VWAP drawings before rebuilding history");
    }

    static void ChartIntervalAndMissingExit(string calendar)
    {
        foreach (bool useCalendar in new[] { false, true })
        {
            var wrongInterval = new Signal(null) { UseExternalCalendar = useCalendar };
            wrongInterval.Bars.Info.Resolution.Size = 15;
            bool rejected = false;
            try { wrongInterval.Initialize(); }
            catch (ArgumentException e) { rejected = e.Message.Contains("requires a 1-minute chart"); }
            Check(rejected && wrongInterval.OrderCreator.Sent.Count == 0, "15-minute chart rejects before orders or calendar loading");

            var missingExit = Setup(false, false, 1, useCalendar ? calendar : null, useCalendar);
            Step(missingExit, Start, false, 0);
            Step(missingExit, Start.AddMinutes(1), false, 1);
            Step(missingExit, Start.Date.AddHours(15).AddMinutes(55), false, 1);
            Check(missingExit.OrderCreator.Sent.Last() == "EOD.L market 1", "exit submitted on the 1-minute cutoff bar");
            rejected = false;
            try { Step(missingExit, Start.Date.AddHours(17).AddMinutes(1), false, 0); }
            catch (InvalidOperationException e)
            {
                rejected = e.Message.Contains("flatten cutoff 15:55, session close 16:00")
                    && e.Message.Contains("2024-01-16 17:01");
            }
            Check(rejected, "a fill only visible in the evening still rejects with the cutoff and timestamp");
        }
    }

    static void ChartSessionExits()
    {
        var defaults = new Signal(null);
        Check(defaults.UseEODFlat && defaults.UseChartSessionExit && defaults.EODFlatTime == 1555,
            "default exits need only chart sessions and retain the fixed 15:55 cutoff");
        // Invalid calendar settings cannot be used accidentally in default mode.
        defaults.SessionCalendarDirectory = "missing-calendar-directory";
        defaults.CloseBufferMinutes = 0;
        defaults.Bars.Info.Resolution.Size = 1;
        defaults.Initialize();
        Check(Get(defaults,"_calendar") == null && defaults.Output.Written.Any(t=>t.Contains("No CSV is read")),
            "chart mode ignores CSV and buffer settings and discloses that choice");
        DateTime day = new DateTime(2027,1,4,9,1,0); // Outside the CSV's coverage.
        foreach (bool shortSide in new[] {false,true})
        foreach (bool visual in new[] {false,true})
        {
            var s = Setup(visual,shortSide,1,"missing-calendar-directory",symbol:"MNQ",chartSessionExit:true);
            Step(s,day,shortSide,0);
            Check(s.OrderCreator.Sent.Single(t => t.Contains(" market ")) == (shortSide ? "Short" : "Long") + " market 1",
                "chart mode still admits the same independently known entry without CSV coverage");
            Step(s,day.AddMinutes(1),shortSide,shortSide ? -1 : 1);
            if (!visual) s.EODFlatTime = 1200; // A coincident timed cutoff must not enqueue a next-session exit.
            s.Bars.LastBarInSession = true;
            Step(s,day.Date.AddHours(12),shortSide,shortSide ? -1 : 1);
            Check(s.SessionExitCalls == 3 && !s.OrderCreator.Sent.Any(t=>t.StartsWith("EOD.")),
                "noon closing bar requests host session exit, without a next-session market exit");
            Check(s.OrderCreator.Sent.Contains((shortSide ? "Short" : "Long") + " SL " + (shortSide ? "110.00" : "90.00") + " 1"),
                "the existing protective orders are retained");
            if (visual)
            {
                string text = Inspect(s,3);
                Check(text.Contains("Chart-session exit requested") && text.Contains("chart closing bar=True") &&
                    text.Contains("flatten submitted=False") && text.Contains("not confirmed fills"),
                    "validation distinguishes host session requests from next-bar orders and fills");
                Check(s.SessionExitCalls == 3,"historical commentary inspection does not reissue session exits");
            }
            s.Bars.LastBarInSession = false;
            Step(s,day.Date.AddHours(17).AddMinutes(1),shortSide,0);
            Check(s.SessionExitCalls == 4,"chart session transition does not run CSV holding guards");
        }
        foreach (int minute in new[] {53,54,55})
        {
            var s = Setup(false,false,1,null,chartSessionExit:true);
            Step(s,day.Date.AddHours(15).AddMinutes(minute),false,0);
            Check(s.OrderCreator.Sent.Count == (minute == 53 ? 3 : 0),
                "the next-minute entry label remains strictly before the fixed cutoff");
        }
        var closed = Setup(false,false,1,null,chartSessionExit:true);
        closed.Bars.LastBarInSession = true;
        Step(closed,day,false,0);
        Check(closed.OrderCreator.Sent.Count == 0 && closed.SessionExitCalls == 1,
            "a qualifying setup on the chart closing bar never submits a next-session entry");
        foreach (bool shortSide in new[] {false,true})
        {
            var timed = Setup(false,shortSide,1,null,chartSessionExit:true);
            Step(timed,day,shortSide,0);
            Step(timed,day.AddMinutes(1),shortSide,shortSide ? -1 : 1);
            Step(timed,day.Date.AddHours(15).AddMinutes(55),shortSide,shortSide ? -1 : 1);
            Check(timed.OrderCreator.Sent.Last() == (shortSide ? "EOD.S" : "EOD.L") + " market 1",
                "15:55 remains an explicit next-bar exit for each side");
        }
        var disabled = Setup(false,false,1,null,chartSessionExit:true);
        disabled.UseEODFlat = false;
        disabled.Bars.LastBarInSession = true;
        Step(disabled,day,false,0);
        Check(disabled.SessionExitCalls == 0 && disabled.OrderCreator.Sent.Single(t => t.Contains(" market ")) == "Long market 1",
            "UseEODFlat=false disables chart-session exit rules");

        var follower = Setup(false,false,1,null,symbol:"MNQ",chartSessionExit:true);
        var broker = new PowerLanguage.TradeManager.TestBroker();
        broker.AddProfile("Paper","ChartPrimary","ChartFollower");
        follower.TradeManager = broker;
        follower.Profile = "Paper";
        follower.Account = "ChartPrimary";
        follower.MultiAccountFollowers = "Paper|ChartFollower";
        follower.Environment.IsAutoTradingMode = true;
        follower.Environment.IsRealTimeCalc = true;
        Step(follower,day,false,0);
        broker.Fill(broker.Placed[0],1,109,true);
        Step(follower,day.AddMinutes(1),false,1);
        follower.Bars.LastBarInSession = true;
        Step(follower,day.Date.AddHours(12),false,1);
        Check(broker.Placed.Skip(1).All(order=>order.CancellationRequested),
            "chart close cancels each follower's existing bracket before flattening");
        broker.AcknowledgeCancellations();
        follower.Environment.CalcReason = CalculationReason.Timer;
        follower.Calculate();
        var exit = broker.Placed.Last();
        Check(broker.Placed.Count == 4 && exit.Snapshot.Account == "ChartFollower" &&
            exit.Parameters.category == ATCenterProxy.interop.MTPA_OrdrCtgry.eMTPA_OC_Market &&
            exit.Parameters.action == ATCenterProxy.interop.MTPA_OrdrActn.eMTPA_OA_Sell && exit.Parameters.contracts == 1,
            "chart-session close routes the confirmed follower quantity through the existing router; count=" +
            broker.Placed.Count + "; last=" + exit.Snapshot.Account + " " + exit.Parameters.category + " " +
            exit.Parameters.action + " " + exit.Parameters.contracts);
    }
    static void PullbackSizingAndWindows()
    {
        var defaults=new Signal(null);
        Check(!defaults.ShowTradeValidation && defaults.ValidationHistoryBars==1,"visuals opt in, lightweight default");
        foreach(bool shortSide in new[]{false,true})
        {
            var s=Setup(true,shortSide,1,null);
            s.StopMode=2; s.BufferMode=1; s.BufferAmount=4; s.UseVolSizing=true; s.Max_Contracts=3;
            Set(s,"_riskDollars",1000.0);
            Step(s,Start,shortSide,0);
            // Pullback 98/102, four 0.25 ticks => SL 97/103, distance 11.
            // floor(1000 / ((11 + 0.5) * 20)) = 4, capped at 3.
            Check(s.OrderCreator.Sent.Single(t => t.Contains(" market "))==(shortSide?"Short":"Long")+" market 3","independent pullback risk-sized order");
            Check(s.DrwTrendLine.Created.Any(l=>l.Color==Color.Red && l.Begin.Price==(shortSide?103:97)),"buffered pullback stop plotted");
            Check(Inspect(s,1).Contains("distance=11.00 reward=12.00"),"pullback snapshot distance");
        }
        var decay=Setup(true,false,1,null);
        ((PowerLanguage.Function.ADX)Get(decay,"_adx")).Previous=24;
        Step(decay,Start,false,0);
        Check(decay.OrderCreator.Sent.Count==0 && Inspect(decay,1).Contains("decay enabled=True: False"),"ADX decay rejection visible");
        var gaps=Setup(true,false,1,null);
        Step(gaps,Start,false,0); Step(gaps,Start.AddMinutes(1),false,0);
        var consecutive=gaps.DrwTrendLine.Created.Last(l=>l.Color==Color.Goldenrod);
        Check(consecutive.Begin.Time==Start && consecutive.End.Time==Start.AddMinutes(1),"consecutive VWAP closes joined");
        Step(gaps,Start.AddMinutes(3),false,0);
        Check(gaps.DrwTrendLine.Created.Last(l=>l.Color==Color.Goldenrod).Begin.Time==Start.AddMinutes(3),"VWAP gap not bridged");
        int count=gaps.DrwTrendLine.Created.Count(l=>l.Color==Color.Goldenrod);
        Step(gaps,Start.Date.AddHours(17).AddMinutes(1),false,0);
        Check(count==gaps.DrwTrendLine.Created.Count(l=>l.Color==Color.Goldenrod),"VWAP hidden outside window");
        Step(gaps,Start.Date.AddHours(23).AddMinutes(1),false,0);
        Check(Inspect(gaps,5).Contains("ORB building=False ready=False"),"reset clears ORB readiness");
    }
    static void LightweightAndOff()
    {
        var on=Setup(true,false,1,null); on.ValidationHistoryBars=1;
        var off=Setup(false,false,1,null);
        for(int i=0; i<1000; i++)
        {
            Step(on,Start.AddMinutes(i),false,i==0?0:1);
            Step(off,Start.AddMinutes(i),false,i==0?0:1);
            Check(on.DrwTrendLine.Created.Count(l=>!l.Deleted && l.Color!=Color.Goldenrod)<=4,
                "live view retains at most four non-VWAP line segments");
            Check(on.DrwText.Created.Count(t=>!t.Deleted)<=2,"live view has at most two surviving text objects");
        }
        Check(((System.Collections.ICollection)Get(on,"_validationByBar")).Count==1,"live snapshot history stays at one after 1000 bars");
        Check(((System.Collections.ICollection)Get(off,"_validationByBar")).Count==0,"off retains zero snapshots");
        Check(off.DrwTrendLine.Created.Count==0 && off.DrwText.Created.Count==0 && off.ExpertCommentary.Written.Count==0,
            "off makes zero drawing/commentary calls across 1000 bars");
        Check(on.OrderCreator.Sent.SequenceEqual(off.OrderCreator.Sent),"live mode and off submit identical orders across 1000 bars");
        Check(Get(on,"_cumPV").Equals(Get(off,"_cumPV")) && Get(on,"_tradesToday").Equals(Get(off,"_tradesToday")),
            "live mode and off retain same numerical state");
    }

    static void Followers()
    {
        var signal = Setup(false,false,1,null);
        var broker = new PowerLanguage.TradeManager.TestBroker();
        broker.AddProfile("Paper","SIM-A","SIM-B","SIM-C");
        signal.TradeManager = broker;
        signal.Profile = "Paper";
        signal.Account = "SIM-A";
        signal.MultiAccountFollowers = "Paper|SIM-B;Paper|SIM-C";
        signal.Environment.IsAutoTradingMode = true;
        signal.Environment.IsRealTimeCalc = true;
        signal.Bars.Info.Name = "MNQ";
        Step(signal,Start,false,0);
        Check(signal.OrderCreator.Sent.SequenceEqual(new[] {"Long market 1", "Long SL 90.00 1", "Long TP 120.00 1"}),
            "The primary receives one managed entry with both parent-linked exits");
        Check(broker.Placed.Select(order => order.Snapshot.Account).SequenceEqual(new[] {"SIM-B","SIM-C"}),
            "The same VWAP decision routes to both followers");
        broker.Fill(broker.Placed[0],1,109,true);
        signal.Environment.CalcReason = CalculationReason.Timer;
        signal.Calculate();
        Check(broker.Placed.Count == 4, "The VWAP follower receives protection immediately on its confirmed fill");
        signal.Environment.CalcReason = CalculationReason.Default;
        Step(signal,Start.AddMinutes(1),false,1);
        Check(broker.Placed.Count == 4 && broker.Placed[2].Parameters.stop_price == 90 &&
            broker.Placed[3].Parameters.limit_price == 120 &&
            broker.Placed.Skip(2).All(order => order.Snapshot.Account == "SIM-B"),
            "The filled follower receives the frozen VWAP bracket, while a pending follower receives none");
    }

    static void Main(string[] args)
    {
        EntriesAndExits(args[0]); Rejections(args[0]); OptionalCalendar(args[0]); ChartIntervalAndMissingExit(args[0]);
        HistoryAndRestart(); FullVwapHistory(); PullbackSizingAndWindows(); LightweightAndOff();
        Followers(); ChartSessionExits();
        Console.WriteLine("PASS: "+assertions+" assertions; actual signal compiled with C# 5 against test doubles. MC host/SDK/rendering/fills NOT verified.");
    }
}
