public record Request(string Format, string Code, string Operation, int? Quantite = null)
{
    public bool Valid() => Format is "QR" or "EAN13" && !string.IsNullOrEmpty(Code)
        && !Code.Contains('\0') && (Operation switch
        {
            "consultation" => Quantite is null,
            "entree" or "sortie" => Quantite > 0,
            _ => false
        });
}

public record Product(string Format, string Code, string Designation, int Quantite);
public record Answer(string Etat, Product? Fiche = null, string? Source = null)
{
    public int Status => Etat switch
    {
        "succes" => 200, "produit_absent" => 404, "stock_insuffisant" => 409,
        "demande_invalide" => 400, "mouvement_non_confirme" => 504, _ => 503
    };
}

public interface ICatalog
{
    Task<Answer> Execute(Request request);
}

public interface ICache
{
    Task<Product?> Read(string key);
    Task Save(string key, Product product, TimeSpan lifetime);
    Task Delete(string key);
}

// Une instance Data Access. Des verrous en nombre borné sérialisent les accès
// à une même fiche, y compris le remplissage du cache après une lecture SQL.
public sealed class Stock(ICatalog catalog, ICache cache, Action<string> warn)
{
    private sealed class Slot
    {
        public readonly SemaphoreSlim Gate = new(1, 1);
        public Guid Generation = Guid.NewGuid();
    }

    private readonly Slot[] slots = Enumerable.Range(0, 128).Select(_ => new Slot()).ToArray();

    public async Task<Answer> Run(Request request)
    {
        if (!request.Valid()) return new("demande_invalide");
        var identity = request.Format + ":" + request.Code;
        var slot = slots[(int)((uint)identity.GetHashCode() % (uint)slots.Length)];
        await slot.Gate.WaitAsync();
        try
        {
            string Key() => $"{slot.Generation:N}:{identity}";
            void Bypass()
            {
                slot.Generation = Guid.NewGuid();
                warn("Redis indisponible ou incertain, ancienne génération écartée.");
            }

            var read = request.Operation == "consultation";
            if (read)
            {
                try
                {
                    var hit = await cache.Read(Key());
                    if (hit != null && hit.Format == request.Format && hit.Code == request.Code
                        && hit.Quantite >= 0 && !string.IsNullOrEmpty(hit.Designation))
                        return new("succes", hit, "cache");
                }
                catch (Exception) { Bypass(); }
            }

            Answer result;
            try { result = await catalog.Execute(request); }
            catch (Exception ex)
            {
                warn($"Catalogue : {ex.GetType().Name}");
                result = new(read ? "service_indisponible" : "mouvement_non_confirme");
            }

            if (result.Etat == "mouvement_non_confirme")
                slot.Generation = Guid.NewGuid();
            if (result.Etat != "succes") return result;
            try
            {
                if (read) await cache.Save(Key(), result.Fiche!, TimeSpan.FromSeconds(60));
                else await cache.Delete(Key());
            }
            catch (Exception) { Bypass(); }
            return result;
        }
        finally { slot.Gate.Release(); }
    }
}
