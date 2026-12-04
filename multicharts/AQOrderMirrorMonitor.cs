using System;
using PowerLanguage;
using PowerLanguage.Function;

namespace PowerLanguage.Strategy
{
    [IOGMode(IOGMode.Disabled)]
    public class AQOrderMirrorMonitor : SignalObject
    {
        private AQMultiAccountRouting mirror;
        private string lastStatus;
        public AQOrderMirrorMonitor(object context) : base(context) { }
        protected override void Create() { mirror = new AQMultiAccountRouting(this); }
        protected override void StartCalc()
        { ExecControl.RecalcLastBarAfter(TimeSpan.FromMilliseconds(50)); }
        protected override void CalcBar()
        {
            mirror.ServiceMirrorMonitor(this);
            string status = mirror.MirrorDiagnosticStatus;
            if (status != lastStatus)
            {
                Output.WriteLine("Order mirror monitor. {0}", status);
                lastStatus = status;
            }
        }
    }
}
