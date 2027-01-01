var db = new FakeCatalog();
var cache = new FakeCache();
var stock = new Stock(db, cache, _ => {});
var read = new Request("EAN13", "0001234567895", "consultation");
var take = read with { Operation = "sortie", Quantite = 4 };
var add = take with { Operation = "entree", Quantite = 3 };
void Check(bool ok, string test)
{
    if (!ok) throw new Exception(test);
    Console.WriteLine("OK " + test);
}
Check(!(take with { Quantite = 0 }).Valid() && !(read with { Quantite = 1 }).Valid(), "Quantité et opération");
Check((await stock.Run(read)).Source == "catalogue" && cache.Ttl.TotalSeconds == 60, "Catalogue et TTL");
Check((await stock.Run(read)).Source == "cache", "Lecture cache");
Check((await stock.Run(take with { Quantite = 8 })).Status == 409 &&
    (await stock.Run(read)).Source == "cache", "Refus sans invalidation");
var both = await Task.WhenAll(stock.Run(take), stock.Run(take));
Check(both.Count(x => x.Status == 200) == 1 && both.Count(x => x.Status == 409) == 1
    && (await stock.Run(read)).Fiche?.Quantite == 1, "Deux retraits concurrents");
cache.Broken = true;
Check((await stock.Run(add)).Status == 200, "Écriture confirmée malgré panne Redis");
cache.Broken = false;
var recovered = await stock.Run(read);
Check(recovered.Source == "catalogue" && recovered.Fiche?.Quantite == 4, "Ancienne fiche ignorée après échec d'invalidation");
cache.Broken = true;
Check((await stock.Run(read)).Source == "catalogue", "Repli si cache indisponible");
cache.Broken = false;
Check((await stock.Run(read)).Source == "catalogue" && (await stock.Run(read)).Source == "cache", "Retour de Redis");
db.Uncertain = true;
Check((await stock.Run(add)).Status == 504 && (await stock.Run(read)).Source == "catalogue", "Écriture incertaine");
db.Uncertain = false;
cache.Values.Clear();
db.Down = true;
Check((await stock.Run(read)).Status == 503, "Indisponibilité SQL");
db.Down = false;
await Task.WhenAll(stock.Run(read), stock.Run(add));
Check((await stock.Run(read)).Fiche?.Quantite == 7, "Pas de réinsertion périmée");
Check((await stock.Run(read with { Code = "inconnu" })).Status == 404, "Produit absent");

class FakeCatalog : ICatalog
{
    int quantity = 5;
    public bool Uncertain, Down;
    public async Task<Answer> Execute(Request r)
    {
        await Task.Delay(10);
        if (Down || (Uncertain && r.Operation != "consultation")) throw new IOException();
        if (r.Code == "inconnu") return new("produit_absent");
        var delta = (r.Operation == "sortie" ? -1 : 1) * (r.Quantite ?? 0);
        if (quantity + delta < 0) return new("stock_insuffisant");
        quantity += delta;
        return new("succes", new(r.Format, r.Code, "Test", quantity), "catalogue");
    }
}
class FakeCache : ICache
{
    public readonly Dictionary<string, Product> Values = new();
    public bool Broken;
    public TimeSpan Ttl;
    public Task<Product?> Read(string key) => Broken ? throw new IOException() : Task.FromResult(Values.GetValueOrDefault(key));
    public Task Save(string key, Product p, TimeSpan ttl)
    {
        if (Broken) throw new IOException();
        Ttl = ttl;
        Values[key] = p;
        return Task.CompletedTask;
    }
    public Task Delete(string key)
    {
        if (Broken) throw new IOException();
        Values.Remove(key);
        return Task.CompletedTask;
    }
}
