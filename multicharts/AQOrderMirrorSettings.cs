#if !AQ_ROUTING_TEST
namespace PowerLanguage.Function
{
    using System;
    using System.Drawing;
    using System.Linq;
    using System.Windows.Forms;
    using AlphaQuest.Mirroring;

    internal sealed class MirrorSettingsDialog : Form
    {
        private sealed class TradeRow
        {
            public MirrorTrade Trade;
            public string Correction;
            public override string ToString() { return Trade.Key + " leader " + Trade.LeaderNet + " expected follower " + Trade.ExpectedFollowerNet + " actual follower " + Trade.FollowerNet +
                (Trade.Detached ? " detached; followers retained" : Trade.External ? " external intervention" : Trade.AwaitingJoin ? " awaiting choice" : "") + (Correction == null ? "" : " | " + Correction); }
        }
        private sealed class CommandRow
        {
            public MirrorCommand Command;
            public override string ToString() { return Command.Action + " " + Command.Order.Name + " | " + Command.Id +
                " | " + (Command.Failure ?? "awaiting broker acknowledgement") +
                (Command.CandidateKeys == null || Command.CandidateKeys.Length == 0 ? "" : " | unresolved IDs: " + string.Join(", ", Command.CandidateKeys)); }
        }
        private readonly Action<MirrorUiRequest> send;
        private readonly ComboBox routes = new ComboBox { Dock = DockStyle.Fill, DropDownStyle = ComboBoxStyle.DropDownList };
        private readonly ComboBox quantityMode = new ComboBox { Dock = DockStyle.Fill, DropDownStyle = ComboBoxStyle.DropDownList };
        private readonly NumericUpDown initialQuantity = Number(1, 100000);
        private readonly NumericUpDown multiplier = new NumericUpDown { Minimum = 0.001m, Maximum = 1000m,
            DecimalPlaces = 3, Increment = 0.001m, Value = 1m, Dock = DockStyle.Fill };
        private readonly Label quantityPreview = new Label { AutoSize = true, Dock = DockStyle.Fill };
        private readonly ListBox trades = new ListBox { Dock = DockStyle.Fill, HorizontalScrollbar = true };
        private readonly ListBox commands = new ListBox { Dock = DockStyle.Fill, HorizontalScrollbar = true };
        private readonly TextBox brokerIdentity = new TextBox { Dock = DockStyle.Fill };
        private readonly Label mode = new Label { AutoSize = true };
        private readonly CheckBox entries = new CheckBox { Text = "Allow entry market corrections", AutoSize = true };
        private readonly CheckBox exits = new CheckBox { Text = "Allow exit market corrections", AutoSize = true };
        private readonly NumericUpDown entryDelay = Number(0, 3600000), exitDelay = Number(0, 3600000);
        private readonly NumericUpDown age = Number(1, 86400000), deviation = Number(0, 1000000);
        private readonly NumericUpDown quoteAge = Number(1, 60000), timeout = Number(1, 3600000);
        private readonly Label status = new Label { Dock = DockStyle.Fill, AutoSize = true };
        private readonly FlowLayoutPanel actions = new FlowLayoutPanel { Dock = DockStyle.Fill, AutoSize = true };
        private readonly Button newCopyIdentity = new Button { Text = "Assign new identity to this chart copy", AutoSize = true, Visible = false };
        private MirrorUiState state;

        private static NumericUpDown Number(int minimum, int maximum)
        { return new NumericUpDown { Minimum = minimum, Maximum = maximum, Dock = DockStyle.Fill, ThousandsSeparator = true }; }

        public MirrorSettingsDialog(Action<MirrorUiRequest> send)
        {
            this.send = send;
            Text = "Order mirroring settings";
            AutoScaleMode = AutoScaleMode.Dpi;
            ClientSize = new Size(800, 800);
            MinimumSize = new Size(720, 720);
            var panel = new TableLayoutPanel { Dock = DockStyle.Fill, ColumnCount = 2, RowCount = 19, AutoScroll = true, Padding = new Padding(12) };
            panel.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 48));
            panel.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 52));
            Add(panel, 0, "Follower route", routes);
            quantityMode.Items.AddRange(new object[] { "Copy leader", "Fixed initial quantity", "Multiplier" });
            Add(panel, 1, "Quantity mode (future trades)", quantityMode);
            Add(panel, 2, "Initial contracts", initialQuantity);
            Add(panel, 3, "Quantity multiplier", multiplier);
            Add(panel, 4, "Sizing preview", quantityPreview);
            quantityMode.SelectedIndexChanged += delegate { QuantityPreview(); };
            initialQuantity.ValueChanged += delegate { QuantityPreview(); };
            multiplier.ValueChanged += delegate { QuantityPreview(); };
            panel.Controls.Add(entries, 0, 5); panel.SetColumnSpan(entries, 2);
            panel.Controls.Add(exits, 0, 6); panel.SetColumnSpan(exits, 2);
            Add(panel, 7, "Entry correction grace period (ms)", entryDelay);
            Add(panel, 8, "Exit correction grace period (ms)", exitDelay);
            Add(panel, 9, "Maximum correction age (ms)", age);
            Add(panel, 10, "Maximum adverse deviation (ticks)", deviation);
            Add(panel, 11, "Maximum quote age (ms)", quoteAge);
            Add(panel, 12, "Acknowledgement deadline (ms)", timeout);
            panel.Controls.Add(trades, 0, 13); panel.SetColumnSpan(trades, 2);
            panel.Controls.Add(commands, 0, 14); panel.SetColumnSpan(commands, 2);
            Add(panel, 15, "Recovered order: Profile|Account|OrderID", brokerIdentity);
            panel.RowStyles.Clear();
            for (int row = 0; row < 13; ++row) panel.RowStyles.Add(new RowStyle(SizeType.AutoSize));
            panel.RowStyles.Add(new RowStyle(SizeType.Percent, 55));
            panel.RowStyles.Add(new RowStyle(SizeType.Percent, 45));
            panel.RowStyles.Add(new RowStyle(SizeType.AutoSize));
            panel.RowStyles.Add(new RowStyle(SizeType.AutoSize));
            panel.RowStyles.Add(new RowStyle(SizeType.AutoSize));
            panel.RowStyles.Add(new RowStyle(SizeType.AutoSize));
            panel.Controls.Add(status, 0, 16); panel.SetColumnSpan(status, 2);
            panel.Controls.Add(actions, 0, 17); panel.SetColumnSpan(actions, 2);
            Button("Refresh", delegate { Request(new MirrorUiRequest()); });
            Button("Copy strategy ID", delegate {
                MirrorRoute route = Selected();
                if (route == null) return;
                try { Clipboard.SetText(route.Instance); }
                catch (System.Runtime.InteropServices.ExternalException error) { status.Text = error.Message; }
            });
            newCopyIdentity.Click += delegate {
                if (state != null && state.DuplicateInstance != null)
                    Request(new MirrorUiRequest { Action = MirrorUiAction.NewCopyIdentity,
                        DuplicateInstance = state.DuplicateInstance, OperatorConfirmed = true });
            };
            actions.Controls.Add(newCopyIdentity);
            Button("Export route audit", ExportAudit);
            Button("Save for future trades", Save);
            Button("Join selected trade", delegate { Recover(RecoveryChoice.Join); });
            Button("Skip selected trade", delegate { Recover(RecoveryChoice.Skip); });
            Button("Resume selected follower", delegate {
                MirrorRoute route = Selected(); if (route != null) Request(new MirrorUiRequest { Action = MirrorUiAction.Resume, Route = route.Key });
            });
            Button("Reconcile cancelled entries", delegate {
                var route = Selected(); var row = trades.SelectedItem as TradeRow;
                string review;
                if (route == null || row == null || !state.CancellationReviews.TryGetValue(row.Trade, out review))
                { status.Text = "Stop Auto Trading and select an isolated trade with unfilled mapped entries."; return; }
                var message = row.Trade.Key + Environment.NewLine + review + Environment.NewLine +
                    "Verify and record these cancellations? The follower will stay paused and this action sends no orders.";
                if (MessageBox.Show(this, message, "Reconcile cancelled entries", MessageBoxButtons.YesNo,
                    MessageBoxIcon.Question, MessageBoxDefaultButton.Button2) == DialogResult.Yes)
                    Request(new MirrorUiRequest { Action = MirrorUiAction.ReconcileCancelledEntries, Route = route.Key,
                        Trade = row.Trade.Key, RevisionChoice = review, OperatorConfirmed = true });
            });
            Button("Bind recovered order", delegate { Resolve(false); });
            Button("Prove submission unaccepted", delegate { Resolve(true); });
            Button("Attribute filled follower close", delegate {
                MirrorRoute route = Selected(); TradeRow trade = trades.SelectedItem as TradeRow;
                if (route == null || trade == null || string.IsNullOrWhiteSpace(brokerIdentity.Text))
                { status.Text = "Select the retained trade and enter its actual fully filled follower close ID. This allocates an existing execution only."; return; }
                Request(new MirrorUiRequest { Action = MirrorUiAction.AttributeFollowerClose, Route = route.Key,
                    Trade = trade.Trade.Key, BrokerKey = brokerIdentity.Text.Trim(), OperatorConfirmed = true });
            });
            Button("Detach trade; retain followers", delegate {
                MirrorRoute route = Selected(); TradeRow trade = trades.SelectedItem as TradeRow;
                if (route != null && trade != null) Request(new MirrorUiRequest { Action = MirrorUiAction.Detach, Route = route.Key, Trade = trade.Trade.Key });
            });
            Button("Review strategy revision", delegate {
                var route = Selected(); var row = trades.SelectedItem as TradeRow;
                string choice;
                if (route == null || row == null || !state.AdoptableRevisions.TryGetValue(row.Trade, out choice))
                { status.Text = "Select a retained trade with fresh strategy revisions confirmed on its mapped working orders."; return; }
                var review = row.Trade.Key + Environment.NewLine + route.Destination + Environment.NewLine + choice +
                    Environment.NewLine + "Adopt these revisions? This follower stays isolated until you resume it.";
                if (MessageBox.Show(this, review, "Adopt strategy revision", MessageBoxButtons.YesNo,
                    MessageBoxIcon.Question, MessageBoxDefaultButton.Button2) == DialogResult.Yes)
                    Request(new MirrorUiRequest { Action = MirrorUiAction.AdoptRevision, Route = route.Key,
                        Trade = row.Trade.Key, RevisionChoice = choice, OperatorConfirmed = true });
            });
            var close = new Button { Text = "Close", AutoSize = true, DialogResult = DialogResult.Cancel };
            actions.Controls.Add(close); CancelButton = close;
            mode.Text = "Observation mode sends no follower orders. Existing trade policies remain captured with their trades.";
            panel.Controls.Add(mode, 0, 18); panel.SetColumnSpan(mode, 2);
            Controls.Add(panel);
            Action wrap = delegate {
                int width = Math.Max(200, ClientSize.Width - 32);
                mode.MaximumSize = new Size(width, 0); status.MaximumSize = new Size(width, 0);
                quantityPreview.MaximumSize = new Size(Math.Max(200, width / 2), 0);
            };
            Resize += delegate { wrap(); }; wrap();
            routes.SelectedIndexChanged += delegate { Populate(); };
            Shown += delegate { Request(new MirrorUiRequest()); };
        }

        private static void Add(TableLayoutPanel panel, int row, string label, Control control)
        { panel.Controls.Add(new Label { Text = label, AutoSize = true, Anchor = AnchorStyles.Left }, 0, row); panel.Controls.Add(control, 1, row); }
        private void Button(string text, Action callback)
        { var button = new Button { Text = text, AutoSize = true }; button.Click += delegate { callback(); }; actions.Controls.Add(button); }

        private MirrorRoute Selected()
        { return state == null || routes.SelectedIndex < 0 ? null : state.Routes[routes.SelectedIndex]; }

        private void Populate()
        {
            MirrorRoute route = Selected();
            if (route == null) return;
            CorrectionPolicy policy = route.Policy;
            initialQuantity.Value = Math.Max(1, policy.FixedQuantity);
            multiplier.Value = Math.Max(0.001m, policy.MultiplierThousandths / 1000m);
            quantityMode.SelectedIndex = (int)policy.QuantityMode;
            QuantityPreview();
            entries.Checked = policy.Entries; exits.Checked = policy.Exits;
            entryDelay.Value = policy.EntryDelayMs; exitDelay.Value = policy.ExitDelayMs;
            age.Value = policy.MaximumAgeMs; deviation.Value = policy.MaximumDeviationTicks;
            quoteAge.Value = policy.QuoteAgeMs; timeout.Value = policy.CommandTimeoutMs;
            trades.Items.Clear();
            foreach (MirrorTrade trade in route.Trades.Values)
            {
                string correction; state.CorrectionStatuses.TryGetValue(trade, out correction);
                trades.Items.Add(new TradeRow { Trade = trade, Correction = correction });
            }
            commands.Items.Clear();
            foreach (MirrorCommand command in state.Commands.Where(command => command.Route == route.Key))
                commands.Items.Add(new CommandRow { Command = command });
            bool unbound = route.SourceContext == null && route.Trades.Count == 0 && route.Tickets.Count == 0;
            status.Text = (route.Disabled ? "Not selected; retained history and observations only\n" : "") +
                (route.Paused ? "Follower isolated\n" : "") + (unbound ? "Awaiting strategy primary and contract. No attributed trades." :
                "Orders: " + state.OrderStatuses[route.Key] + "\nExposure: " + route.ExposureStatus) + (route.Reason == null ? "" : "\n" + route.Reason) +
                "\nStrategy instance ID: " + route.Instance;
        }

        private async void ExportAudit()
        {
            var route = Selected();
            if (route == null || state.ExportAudit == null) return;
            var export = state.ExportAudit;
            using (var dialog = new SaveFileDialog { Filter = "JSON Lines audit (*.jsonl)|*.jsonl",
                AddExtension = true, DefaultExt = "jsonl", OverwritePrompt = false,
                FileName = "mirror-route-" + DateTime.UtcNow.ToString("yyyyMMdd-HHmmss") + ".jsonl" })
            {
                if (dialog.ShowDialog(this) != DialogResult.OK) return;
                string path = dialog.FileName;
                actions.Enabled = false;
                try
                {
                    long through = await System.Threading.Tasks.Task.Run(() => export(route.Key, path));
                    if (!IsDisposed) status.Text = route.Destination + " audit saved through journal sequence " + through + "\n" + path;
                }
                catch (Exception error) { if (!IsDisposed) status.Text = error.Message; }
                finally { if (!IsDisposed) actions.Enabled = true; }
            }
        }

        private void QuantityPreview()
        {
            int selected = quantityMode.SelectedIndex;
            initialQuantity.Enabled = selected == (int)MirrorQuantityMode.FixedInitial;
            multiplier.Enabled = selected == (int)MirrorQuantityMode.Multiplier;
            decimal result = selected == (int)MirrorQuantityMode.FixedInitial ? initialQuantity.Value :
                selected == (int)MirrorQuantityMode.Multiplier ? Math.Floor(4m * multiplier.Value) : 4m;
            quantityPreview.Text = "Example: leader 4 → follower " + result +
                ". Whole contracts round down cumulatively; zero gets no order. Existing trades keep saved sizing.";
        }

        private void Save()
        {
            MirrorRoute route = Selected(); if (route == null) return;
            var policy = new CorrectionPolicy { QuantityMode = (MirrorQuantityMode)quantityMode.SelectedIndex,
                FixedQuantity = (int)initialQuantity.Value, MultiplierThousandths = (int)(multiplier.Value * 1000m), Entries = entries.Checked, Exits = exits.Checked,
                EntryDelayMs = (int)entryDelay.Value, ExitDelayMs = (int)exitDelay.Value,
                MaximumAgeMs = (int)age.Value, MaximumDeviationTicks = (int)deviation.Value,
                QuoteAgeMs = (int)quoteAge.Value, CommandTimeoutMs = (int)timeout.Value };
            try { policy.Validate(); Request(new MirrorUiRequest { Action = MirrorUiAction.Configure, Route = route.Key, Policy = policy }); }
            catch (ArgumentException ex) { status.Text = ex.Message; }
        }
        private void Recover(RecoveryChoice choice)
        {
            MirrorRoute route = Selected(); TradeRow selected = trades.SelectedItem as TradeRow;
            if (route == null || selected == null) return;
            if (!selected.Trade.AwaitingJoin)
            { status.Text = "Refresh and select a trade awaiting a missed-entry decision."; return; }
            Request(new MirrorUiRequest { Action = MirrorUiAction.Recover, Route = route.Key, Trade = selected.Trade.Key,
                ObservedJoinAtUtc = selected.Trade.JoinAtUtc, Choice = choice });
        }
        private void Resolve(bool notAccepted)
        {
            MirrorRoute route = Selected(); CommandRow command = commands.SelectedItem as CommandRow;
            if (route == null || command == null) return;
            if (!notAccepted && string.IsNullOrWhiteSpace(brokerIdentity.Text))
            { status.Text = "Enter the broker order identity from this follower's order history."; return; }
            Request(new MirrorUiRequest { Action = MirrorUiAction.Resolve, Route = route.Key, Command = command.Command.Id,
                BrokerKey = brokerIdentity.Text.Trim(), ProvenNotSent = notAccepted });
        }
        private void Request(MirrorUiRequest request)
        {
            actions.Enabled = false;
            request.Reply = reply => {
                if (IsDisposed || !IsHandleCreated) return;
                try { BeginInvoke((Action)(() => Receive(reply))); }
                catch (InvalidOperationException) { }
            };
            try { send(request); }
            catch (Exception ex) { actions.Enabled = true; status.Text = ex.Message; }
        }
        private void Receive(MirrorUiState reply)
        {
            if (IsDisposed) return;
            string selected = Selected() == null ? null : Selected().Key;
            state = reply;
            newCopyIdentity.Visible = state.DuplicateInstance != null;
            trades.Items.Clear(); commands.Items.Clear();
            mode.Text = state.ObservationOnly ? "Observation mode sends no follower orders. Existing trade policies remain captured with their trades." :
                "Policies apply to future trades. Recovery requires broker evidence. Detaching retains existing follower orders and exposure.";
            routes.Items.Clear();
            foreach (MirrorRoute route in state.Routes) routes.Items.Add(route.Destination + (route.Disabled ? " [not selected]" : ""));
            if (state.Routes.Length > 0) routes.SelectedIndex = Math.Max(0, Array.FindIndex(state.Routes, route => route.Key == selected));
            actions.Enabled = true;
            if (state.Message != null) status.Text = state.Message;
        }
    }
}
#endif
