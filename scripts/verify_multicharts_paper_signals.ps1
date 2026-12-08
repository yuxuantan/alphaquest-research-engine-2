param(
    [Parameter(Mandatory = $true)][string]$Manifest,
    [string]$CompiledAssembly,
    [string]$RuntimeDirectory,
    [string]$SdkDirectory,
    [string]$BuildResults,
    [switch]$RequireMirroringInput,
    [string]$StudySourceDirectory = (Join-Path $env:ProgramData 'TS Support\MultiCharts .NET64\StudyServer\Techniques\CS')
)
$ErrorActionPreference = 'Stop'
$package = Get-Content -LiteralPath $Manifest -Raw | ConvertFrom-Json
$expected = @('Noise', 'OvernightBiasORB', 'RelStrength', 'TwinContinuation', 'VwapPullbackADX') |
    ForEach-Object { 'AQQual_' + $_ + '_Signal.cs' }
$members = @($package.signal_copies.PSObject.Properties.Name)
if ($package.kind -cne 'qualification-router' -or $package.qualification_constraints.profile -cne 'AQ Mirror Qualification' -or
    $package.qualification_constraints.plugin -cne 'Paper Trader' -or @(Compare-Object $expected $members -CaseSensitive).Count -ne 0) {
    throw 'Expected the five separately named signals in a reviewed Paper Trader qualification manifest.'
}
function Test-CompiledBindings {
    if (!$CompiledAssembly -or !$RuntimeDirectory -or !$SdkDirectory -or !$BuildResults) {
        throw 'Compiled binding verification requires a compiled study DLL, runtime directory, SDK directory and build results.'
    }
    $name = [string]$package.shared_runtime.dll
    if ($name -cnotmatch '^AQMirrorQualificationRuntime_[0-9a-f]{12}\.dll$') { throw 'Unexpected qualification runtime name.' }
    $runtime = Join-Path $RuntimeDirectory $name
    $results = Get-Content -LiteralPath $BuildResults -Raw | ConvertFrom-Json
    $expectedHash = $results.artifact_sha256.('routing-qualification/' + $name)
    if (!$expectedHash -or (Get-FileHash -LiteralPath $runtime -Algorithm SHA256).Hash -ine $expectedHash) {
        throw 'Installed runtime bytes differ from the reviewed build.'
    }
    $directories = @($SdkDirectory, $RuntimeDirectory)
    $handler = [ResolveEventHandler]{
        param($sender, $eventArgs)
        $ref = [Reflection.AssemblyName]::new($eventArgs.Name)
        foreach ($directory in $directories) {
            $path = Join-Path $directory ($ref.Name + '.dll')
            if ([IO.File]::Exists($path) -and [Reflection.AssemblyName]::GetAssemblyName($path).FullName -ceq $ref.FullName) {
                return [Reflection.Assembly]::ReflectionOnlyLoadFrom($path)
            }
        }
        return [Reflection.Assembly]::ReflectionOnlyLoad($ref.FullName)
    }
    [AppDomain]::CurrentDomain.add_ReflectionOnlyAssemblyResolve($handler)
    try {
        $studies = [Reflection.Assembly]::ReflectionOnlyLoadFrom($CompiledAssembly)
        $wrapper = $studies.GetType('PowerLanguage.Function.AQMirrorQualificationRouting', $true)
        $review = [Reflection.Assembly]::ReflectionOnlyLoadFrom($runtime)
        if ($wrapper.BaseType.FullName -cne 'AlphaQuest.RoutingQualification.AQMultiAccountRouting' -or
            $wrapper.BaseType.Assembly.ManifestModule.ModuleVersionId -ne $review.ManifestModule.ModuleVersionId) {
            throw 'Compiled Function uses a different routing runtime.'
        }
        $bindings = foreach ($signal in @('AQMirrorQualificationRoutingSource.cs') + $expected) {
            $type = $studies.GetType(('PowerLanguage.Strategy.' + [IO.Path]::GetFileNameWithoutExtension($signal)), $true)
            $fields = @($type.GetFields([Reflection.BindingFlags]'Instance,NonPublic,DeclaredOnly') | Where-Object { $_.FieldType -eq $wrapper })
            if ($fields.Count -ne 1) { throw "Unexpected compiled router field in $signal" }
            if ($RequireMirroringInput -and $signal -cne 'AQMirrorQualificationRoutingSource.cs') {
                $input = $type.GetProperty('MultiAccountOrderMirroring')
                if (!$input -or $input.PropertyType.FullName -cne 'System.Boolean' -or !$input.CanRead -or !$input.CanWrite) {
                    throw "The compiled signal is missing its explicit Boolean mirroring input: $signal"
                }
            }
            [pscustomobject]@{ Signal = $type.FullName; Field = $fields[0].Name }
        }
        [pscustomobject]@{ Path = $CompiledAssembly; Sha256 = (Get-FileHash -LiteralPath $CompiledAssembly -Algorithm SHA256).Hash
            Module = $studies.ManifestModule.ModuleVersionId.ToString(); RuntimeModule = $review.ManifestModule.ModuleVersionId.ToString()
            RuntimeSha256 = $expectedHash; Bindings = @($bindings) }
    } finally { [AppDomain]::CurrentDomain.remove_ReflectionOnlyAssemblyResolve($handler) }
}

$utf8 = New-Object Text.UTF8Encoding($false, $true)
$sha = [Security.Cryptography.SHA256]::Create()
try {
    $signals = foreach ($name in $expected) {
        $path = Join-Path $StudySourceDirectory ([IO.Path]::GetFileNameWithoutExtension($name) + '.Strategy.CS')
        $text = [IO.File]::ReadAllText($path, $utf8).Replace("`r`n", "`n")
        # The editor may insert a BOM or an additional final newline on save.
        $bytes = $utf8.GetBytes($text.TrimEnd([char]10) + "`n")
        $digest = [BitConverter]::ToString($sha.ComputeHash($bytes)).Replace('-', '').ToLowerInvariant()
        if ($digest -cne $package.signal_copies.$name.copy_sha256) { throw "Installed paper signal differs from the reviewed source: $name" }
        [pscustomobject]@{ Signal = $name; InstalledPath = $path; ReviewedSourceSha256 = $digest
            InstalledBytesSha256 = (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash.ToLowerInvariant() }
    }
    $compiled = if ($CompiledAssembly -or $RuntimeDirectory -or $SdkDirectory -or $BuildResults) { Test-CompiledBindings }
    [pscustomobject]@{ Compiled = $compiled; Utc = [DateTime]::UtcNow.ToString('o'); Scope = 'Installed paper study source identity'
        ManifestSha256 = (Get-FileHash -LiteralPath $Manifest -Algorithm SHA256).Hash.ToLowerInvariant(); Signals = @($signals) } | ConvertTo-Json -Depth 6
} finally { $sha.Dispose() }
