using Npgsql;
using StackExchange.Redis;
using System.Text.Json;

public sealed class Catalog(NpgsqlDataSource db, ILogger<Catalog> logger) : ICatalog
{
    private const string Lookup = """
        SELECT designation, quantite FROM articles WHERE format = $1 AND code = $2
        """;
    private const string Change = """
        UPDATE articles SET quantite = quantite + $3
        WHERE format = $1 AND code = $2 AND quantite::bigint + $3 BETWEEN 0 AND 2147483647
        RETURNING designation, quantite
        """;

    public async Task<Answer> Execute(Request request)
    {
        bool sent = false;
        try
        {
            await using var connection = await db.OpenConnectionAsync();
            async Task<Product?> Query(int? delta)
            {
                await using var command = new NpgsqlCommand(delta.HasValue ? Change : Lookup, connection);
                command.Parameters.AddWithValue(request.Format);
                command.Parameters.AddWithValue(request.Code);
                if (delta.HasValue) command.Parameters.AddWithValue(delta.Value);
                sent = delta.HasValue;
                await using var reader = await command.ExecuteReaderAsync();
                if (!await reader.ReadAsync()) return null;
                return new(request.Format, request.Code, reader.GetString(0), reader.GetInt32(1));
            }

            if (request.Operation != "consultation")
            {
                var product = await Query(request.Operation == "entree" ? request.Quantite : -request.Quantite);
                if (product != null) return new("succes", product, "catalogue");
                // Un UPDATE sans ligne n'a rien modifié. Distinguer absence et refus.
                sent = false;
                if (await Query(null) == null) return new("produit_absent");
                return new(request.Operation == "sortie" ? "stock_insuffisant" : "demande_invalide");
            }
            var found = await Query(null);
            return found == null ? new("produit_absent") : new("succes", found, "catalogue");
        }
        catch (NpgsqlException error)
        {
            logger.LogWarning("Échec SQL {Kind}, état {State}", error.GetType().Name, error.SqlState);
            return new(sent && error is not PostgresException ? "mouvement_non_confirme" : "service_indisponible");
        }
    }
}

public sealed class RedisCache(IConnectionMultiplexer redis) : ICache
{
    public async Task<Product?> Read(string key)
    {
        var value = await redis.GetDatabase().StringGetAsync(key);
        return value.IsNull ? null : JsonSerializer.Deserialize<Product>(value.ToString());
    }
    public async Task Save(string key, Product product, TimeSpan lifetime)
    {
        if (!await redis.GetDatabase().StringSetAsync(key, JsonSerializer.Serialize(product), lifetime))
            throw new InvalidOperationException("Cache non écrit");
    }
    public async Task Delete(string key) => await redis.GetDatabase().KeyDeleteAsync(key);
}
