// .NET 9 metadata reader: compare qualified runtime methods without loading the
// SDK, running module initializers, constructing studies or opening connections.
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection.Metadata;
using System.Reflection.PortableExecutable;
using System.Security.Cryptography;
using System.Text.Json;

static class RuntimeMethodComparison
{
    static string Digest(byte[] data)
    {
        using (var hash = SHA256.Create())
            return BitConverter.ToString(hash.ComputeHash(data)).Replace("-", "").ToLowerInvariant();
    }

    static string TypeName(MetadataReader reader, TypeDefinitionHandle handle)
    {
        var definition = reader.GetTypeDefinition(handle);
        string name = reader.GetString(definition.Name);
        var parent = definition.GetDeclaringType();
        return parent.IsNil ? reader.GetString(definition.Namespace) + "." + name : TypeName(reader, parent) + "+" + name;
    }

    static SortedDictionary<string, string> Methods(PEReader image)
    {
        var reader = image.GetMetadataReader();
        var output = new SortedDictionary<string, string>(StringComparer.Ordinal);
        foreach (var typeHandle in reader.TypeDefinitions)
        {
            var type = reader.GetTypeDefinition(typeHandle);
            foreach (var handle in type.GetMethods())
            {
                var method = reader.GetMethodDefinition(handle);
                string key = TypeName(reader, typeHandle) + "/" + reader.GetString(method.Name) + "/" +
                    Digest(reader.GetBlobBytes(method.Signature));
                if (method.RelativeVirtualAddress == 0)
                {
                    output.Add(key, "no-managed-body/" + method.Attributes + "/" + method.ImplAttributes);
                    continue;
                }
                var body = image.GetMethodBody(method.RelativeVirtualAddress);
                string locals = body.LocalSignature.IsNil ? "" :
                    Digest(reader.GetBlobBytes(reader.GetStandaloneSignature(body.LocalSignature).Signature));
                var regions = body.ExceptionRegions.Select(region => string.Join(":", region.Kind, region.TryOffset,
                    region.TryLength, region.HandlerOffset, region.HandlerLength,
                    region.Kind == ExceptionRegionKind.Filter ? region.FilterOffset : 0,
                    region.Kind != ExceptionRegionKind.Catch || region.CatchType.IsNil ? 0 :
                        System.Reflection.Metadata.Ecma335.MetadataTokens.GetToken(region.CatchType)));
                output.Add(key, string.Join("/", method.Attributes, method.ImplAttributes, body.MaxStack,
                    body.LocalVariablesInitialized, locals, Digest(body.GetILBytes()), string.Join(";", regions)));
            }
        }
        return output;
    }

    static int Main(string[] args)
    {
        if (args.Length != 2) throw new ArgumentException("Expected measured and proposed qualification runtime DLLs.");
        using (var before = File.OpenRead(args[0]))
        using (var after = File.OpenRead(args[1]))
        using (var first = new PEReader(before))
        using (var second = new PEReader(after))
        {
            var a = Methods(first); var b = Methods(second);
            var names = a.Keys.Union(b.Keys, StringComparer.Ordinal).OrderBy(name => name, StringComparer.Ordinal);
            var differences = names.Where(name => !a.ContainsKey(name) || !b.ContainsKey(name) || a[name] != b[name]).ToArray();
            Console.WriteLine(JsonSerializer.Serialize(new {
                scope = "Metadata-only comparison of all managed IL bodies, signatures, locals and exception regions; no assemblies loaded",
                before_sha256 = Digest(File.ReadAllBytes(args[0])), after_sha256 = Digest(File.ReadAllBytes(args[1])),
                before_methods = a.Count, after_methods = b.Count, identical = differences.Length == 0,
                differences = differences
            }));
            return differences.Length == 0 ? 0 : 1;
        }
    }
}
