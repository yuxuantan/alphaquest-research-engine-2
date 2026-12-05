// Standalone installed-CLR authorization check. Never constructs a native study
// or TradeManager; the only invoked runtime member is the Boolean mode getter.
using System;
using System.IO;
using System.Reflection;
using System.Runtime.Serialization;
using System.Security.Cryptography;
using PowerLanguage;
using PowerLanguage.Strategy;

sealed class ActivationInput : SignalObject
{
    public ActivationInput(object context) : base(context)
    { throw new InvalidOperationException("This verifier must not construct SDK studies."); }
    [Input] public bool MultiAccountOrderMirroring { get; set; }
    [Input] public bool MultiAccountMirrorPreview { get; set; }
    [Input] public string MultiAccountInstanceId { get; set; }
    protected override void Create() { }
    protected override void StartCalc() { }
    protected override void CalcBar() { }
}

static class ActivationCheck
{
    private static int checks;
    private static void Require(bool condition, string message)
    { if (!condition) throw new InvalidOperationException(message); ++checks; }

    private static string Hash(string path)
    {
        using (var sha = SHA256.Create())
        using (var input = File.OpenRead(path))
            return BitConverter.ToString(sha.ComputeHash(input)).Replace("-", "").ToLowerInvariant();
    }

    static void Main(string[] args)
    {
        if (args.Length != 2 || args[1].Length != 64 || Hash(args[0]) != args[1])
            throw new ArgumentException("Expected the reviewed production DLL and its SHA-256.");
        var assembly = Assembly.LoadFrom(args[0]);
        var registration = assembly.GetType("PowerLanguage.Function.MirrorHostRegistration", true);
        var gate = registration.GetField("TransmissionQualified", BindingFlags.NonPublic | BindingFlags.Static);
        Require(gate != null && gate.IsLiteral && gate.FieldType == typeof(bool) && (bool)gate.GetRawConstantValue(),
            "The reviewed production qualification gate must be enabled.");
        var getter = registration.GetProperty("TransmissionEnabled", BindingFlags.NonPublic | BindingFlags.Instance);
        var ownerField = registration.GetField("owner", BindingFlags.NonPublic | BindingFlags.Instance);
        Require(getter != null && ownerField != null, "Cannot identify the exact authorization getter.");
        var holder = FormatterServices.GetUninitializedObject(registration);
        GC.SuppressFinalize(holder);
        Require(!(bool)getter.GetValue(holder, null), "An absent source cannot authorize production transmission.");
        var input = (ActivationInput)FormatterServices.GetUninitializedObject(typeof(ActivationInput));
        GC.SuppressFinalize(input);
        ownerField.SetValue(holder, input);
        Require(!(bool)getter.GetValue(holder, null), "Existing defaults must not opt into the new transmitter.");
        input.MultiAccountMirrorPreview = true;
        Require(!(bool)getter.GetValue(holder, null), "Preview alone must not transmit.");
        input.MultiAccountOrderMirroring = true;
        Require(!(bool)getter.GetValue(holder, null), "Explicit preview must override mirroring opt-in.");
        input.MultiAccountMirrorPreview = false;
        Require((bool)getter.GetValue(holder, null), "Explicit opt-in must activate the reviewed production getter.");
        input.MultiAccountOrderMirroring = false;
        Require(!(bool)getter.GetValue(holder, null), "Removing opt-in must remove transmission permission.");
        input.MultiAccountOrderMirroring = true;
        string expected = Guid.NewGuid().ToString("N");
        var register = registration.GetMethod("Register", BindingFlags.Public | BindingFlags.Static);
        foreach (string pin in new[] { (string)null, "invalid", Guid.Empty.ToString("N"), Guid.NewGuid().ToString("N") })
        {
            input.MultiAccountInstanceId = pin;
            bool rejected = false;
            try { register.Invoke(null, new object[] { input, expected, null, "Paper|Follower", null, null }); }
            catch (TargetInvocationException error)
            {
                rejected = error.InnerException is InvalidOperationException &&
                    error.InnerException.Message.StartsWith("Save this strategy ID in MultiAccountInstanceId");
            }
            Require(rejected, "A missing or mismatched durable identity must reject before native SDK access.");
        }
        Console.WriteLine("Production activation checks passed " + checks + ". No SDK constructors, connections or orders invoked.");
    }
}
