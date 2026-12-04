using System;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Threading;
using AlphaQuest.Mirroring;

internal static partial class Program
{
    // The parent terminates only its own disposable child. The synthetic broker
    // records acceptance independently of the router journal. Neither process
    // references the trading SDK or opens a chart.
    private static void ProcessCrashMatrix()
    {
        string root = Path.Combine(Path.GetTempPath(), "aq-crash-" + Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(root);
        try
        {
            foreach (var action in new[] { MirrorAction.Place, MirrorAction.Modify, MirrorAction.Cancel })
            foreach (var boundary in new[] { "prepared", "taken", "broker-accepted", "returned", "acknowledged" })
            {
                string directory = Path.Combine(root, action + "-" + boundary);
                Directory.CreateDirectory(directory);
                string nonce = Guid.NewGuid().ToString("N");
                File.WriteAllText(Path.Combine(directory, "owner"), nonce);
                string assembly = Assembly.GetExecutingAssembly().Location;
                var info = new ProcessStartInfo { WorkingDirectory = directory, UseShellExecute = false, CreateNoWindow = true,
                    RedirectStandardOutput = true, RedirectStandardError = true,
                    FileName = Process.GetCurrentProcess().MainModule.FileName,
                    Arguments = (assembly.EndsWith(".dll", StringComparison.OrdinalIgnoreCase) ? "\"" + assembly + "\" " : "") +
                        "--process-crash-child " + action + " " + boundary + " " + nonce };
                using (var child = Process.Start(info))
                {
                    try
                    {
                        var ready = child.StandardOutput.ReadLineAsync();
                        if (!ready.Wait(15000) || ready.Result != nonce)
                            throw new IOException("Crash fixture did not reach " + action + " " + boundary +
                                (child.HasExited ? ": " + child.StandardError.ReadToEnd() : "."));
                    }
                    finally
                    {
                        if (!child.HasExited) child.Kill();
                        if (!child.WaitForExit(5000)) throw new IOException("Disposable child did not stop.");
                    }
                }
                VerifyCrashRecovery(directory, action, boundary);
                Console.WriteLine(action + " " + boundary + " passed");
            }
        }
        finally { Directory.Delete(root, true); }
    }

    private static void ProcessCrashChild(string actionText, string boundary, string nonce)
    {
        Guid id;
        if (!Guid.TryParseExact(nonce, "N", out id) || File.ReadAllText("owner") != nonce ||
            File.Exists("orders.journal") || File.Exists("broker-accepted"))
            throw new InvalidOperationException("Crash fixture requires its parent's fresh output directory.");
        var action = (MirrorAction)Enum.Parse(typeof(MirrorAction), actionText);
        using (var journal = new MirrorJournal(Path.GetFullPath("orders.journal")))
        {
            var engine = new MirrorEngine(journal);
            var route = engine.Register("Source", "Paper|A", new CorrectionPolicy());
            engine.Register("Peer", route.Destination, new CorrectionPolicy());
            engine.Register("Peer", "Paper|Healthy", new CorrectionPolicy());
            var order = Order("working", "Source", quantity: 1);
            order.Kind = MirrorKind.Limit; order.LimitTicks = 108080;
            var leader = Leader(order);
            leader.PhysicalFingerprint = "fixture-source"; engine.CommitFrame(order.Instance, new[] { order }, Now);
            engine.ObserveLeader(leader);
            string key = route.Destination + "|001";
            Action<MirrorState> acknowledge = state => engine.ObserveFollower(route.Key, order.Key, new MirrorObservation {
                BrokerKey = key, PhysicalFingerprint = "fixture-follower", Terms = order.Copy(),
                State = state, AtUtc = Now, Sequence = engine.NextObservationSequence() });
            if (action != MirrorAction.Place)
            {
                engine.Tick(Now); AwaitDurable(journal);
                var initial = engine.Ready(Now, 1).Single();
                engine.Sent(initial.Id, key); acknowledge(MirrorState.Working);
                ++order.Revision;
                if (action == MirrorAction.Modify) ++order.LimitTicks;
                else order.Withdrawn = true;
                engine.CommitFrame(order.Instance, new[] { order }, Now);
                leader = Leader(order, 0, engine.NextObservationSequence());
                leader.PhysicalFingerprint = "fixture-source";
                if (action == MirrorAction.Cancel) leader.State = MirrorState.Cancelled;
                engine.ObserveLeader(leader);
            }
            Action<string> checkpoint = current => {
                if (boundary != current) return;
                Console.WriteLine(nonce); Console.Out.Flush();
                Thread.Sleep(20000);
                throw new IOException("Parent did not terminate this disposable child.");
            };
            engine.Tick(Now); AwaitDurable(journal);
            Check(engine.Commands.Single().Action == action, "Wrong durable command");
            checkpoint("prepared");
            var command = engine.Ready(Now, 1).Single();
            Check(engine.Dispatchable(command.Id, Now), "Fixture command did not cross its durable dispatch barrier");
            checkpoint("taken");
            using (var accepted = new FileStream("broker-accepted", FileMode.CreateNew, FileAccess.Write))
            {
                var bytes = System.Text.Encoding.UTF8.GetBytes(actionText + "|" + key);
                accepted.Write(bytes, 0, bytes.Length); accepted.Flush(true);
            }
            checkpoint("broker-accepted");
            engine.Sent(command.Id, key); AwaitDurable(journal);
            checkpoint("returned");
            acknowledge(action == MirrorAction.Cancel ? MirrorState.Cancelled : MirrorState.Working);
            AwaitDurable(journal);
            checkpoint("acknowledged");
            throw new ArgumentException("Unknown crash boundary.");
        }
    }

    private static void VerifyCrashRecovery(string directory, MirrorAction action, string boundary)
    {
        bool accepted = boundary != "prepared" && boundary != "taken";
        string receipt = Path.Combine(directory, "broker-accepted");
        Check(File.Exists(receipt) == accepted && (!accepted || File.ReadAllText(receipt) == action + "|Paper|A|001"),
            "Independent broker outcome differs from the kill boundary");
        using (var journal = new MirrorJournal(Path.Combine(directory, "orders.journal")))
        {
            var engine = new MirrorEngine(journal);
            var route = engine.Routes.Single(r => r.Instance == "Source");
            var ticket = route.Tickets.Values.Single();
            bool pending = boundary != "acknowledged";
            Check(engine.Commands.Count() == (pending ? 1 : 0) && route.Paused == pending &&
                engine.GetRoute("Peer@Paper|A").Paused == pending && !engine.GetRoute("Peer@Paper|Healthy").Paused,
                "Recovered isolation differs from durable command state");
            if (pending) Check(engine.Commands.Single().Action == action && engine.Commands.Single().Taken &&
                engine.Commands.Single().Failure != null, "Unresolved command became eligible for a blind retry");
            else Check(ticket.FollowerSeen && ticket.FollowerState == (action == MirrorAction.Cancel ? MirrorState.Cancelled : MirrorState.Working) &&
                (action != MirrorAction.Modify || ticket.Accepted.LimitTicks == 108081), "Lost the committed broker acknowledgement");
            engine.Connection("Paper|A", true); engine.Connection("Paper|Healthy", true);
            var broker = new Broker { ModifySupported = true };
            var dispatcher = new MirrorDispatcher(engine, broker);
            for (int i = 0; i < 3; ++i) { dispatcher.Pump(Now.AddSeconds(i)); AwaitDurable(journal); }
            Check(broker.Calls.Count == 0, "Reconnect resubmitted an old command");
        }
    }
}
