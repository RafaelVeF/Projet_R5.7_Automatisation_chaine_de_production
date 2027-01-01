using Npgsql;
using StackExchange.Redis;

if (args.Contains("--probe"))
{
    using var client = new HttpClient { Timeout = TimeSpan.FromSeconds(3) };
    await client.GetStringAsync("http://127.0.0.1:8080/health");
    return;
}

var builder = WebApplication.CreateBuilder(args);
var config = builder.Configuration;
var connection = new NpgsqlConnectionStringBuilder
{
    Host = "postgres", Username = "stock_api", Database = config["DB_NAME"] ?? "stockdb",
    Password = File.ReadAllText(config["DB_PASSWORD_FILE"] ?? "/credentials/app").Trim(),
    Timeout = 3, CommandTimeout = 5
};
builder.Services.AddSingleton(_ => NpgsqlDataSource.Create(connection.ConnectionString));
builder.Services.AddSingleton<IConnectionMultiplexer>(_ =>
{
    var options = ConfigurationOptions.Parse(config["REDIS_HOST"] ?? "redis:6379");
    options.AbortOnConnectFail = false;
    options.ConnectTimeout = 800;
    options.ConnectRetry = 1;
    options.AsyncTimeout = 800;
    options.BacklogPolicy = BacklogPolicy.FailFast;
    return ConnectionMultiplexer.Connect(options);
});
builder.Services.AddSingleton<ICatalog, Catalog>();
builder.Services.AddSingleton<ICache, RedisCache>();
builder.Services.AddSingleton(sp => new Stock(sp.GetRequiredService<ICatalog>(),
    sp.GetRequiredService<ICache>(), message => sp.GetRequiredService<ILogger<Stock>>()
        .LogWarning("{Message}", message)));
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen();
var app = builder.Build();
app.UseSwagger();
app.UseSwaggerUI();
app.MapGet("/health", () => Results.Ok(new { status = "ok" }));
app.MapPost("/api/stocks", async (Request request, Stock stock) =>
{
    var result = await stock.Run(request);
    return Results.Json(result, statusCode: result.Status);
}).Produces<Answer>().Produces<Answer>(400).Produces<Answer>(404).Produces<Answer>(409)
  .Produces<Answer>(503).Produces<Answer>(504);
app.Run();
