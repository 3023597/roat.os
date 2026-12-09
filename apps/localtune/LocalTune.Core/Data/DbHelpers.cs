using System.Globalization;
using Microsoft.Data.Sqlite;

namespace LocalTune.Core.Data;

internal static class DbDate
{
    private const string Format = "yyyy-MM-dd HH:mm:ss";

    public static string ToDb(DateTime dt) => dt.ToString(Format, CultureInfo.InvariantCulture);

    public static DateTime Parse(string? s)
    {
        if (string.IsNullOrEmpty(s)) return DateTime.MinValue;
        if (DateTime.TryParseExact(s, Format, CultureInfo.InvariantCulture, DateTimeStyles.None, out var dt)) return dt;
        return DateTime.TryParse(s, CultureInfo.InvariantCulture, DateTimeStyles.None, out dt) ? dt : DateTime.MinValue;
    }

    public static DateTime? ParseNullable(string? s) => string.IsNullOrEmpty(s) ? null : Parse(s);
}

internal static class ReaderExtensions
{
    public static string Str(this SqliteDataReader r, int i) => r.IsDBNull(i) ? "" : r.GetString(i);
    public static int Int(this SqliteDataReader r, int i) => r.IsDBNull(i) ? 0 : r.GetInt32(i);
    public static string? StrOrNull(this SqliteDataReader r, int i) => r.IsDBNull(i) ? null : r.GetString(i);
}

internal static class DbValue
{
    public static object Text(string? s) => string.IsNullOrEmpty(s) ? DBNull.Value : s;
    public static object Number(int n) => n == 0 ? DBNull.Value : n;
}
