package dev.datadebug;

/** Messages never include configuration values or raw driver diagnostics. */
final class Failure extends Exception {
    final String code, transport, transaction;
    /** Rejected flag name (only when it looks like a plain flag) or its argv index; never an option value. */
    String argument;
    int argumentIndex = -1;
    Failure(String code) { this(code, "not-connected", "not-started"); }
    Failure(String code, String transport, String transaction) {
        super(code); this.code = code; this.transport = transport; this.transaction = transaction;
    }
    Failure at(String flag, int index) {
        if (argument == null && argumentIndex < 0) {
            if (flag != null && flag.matches("--[a-z][a-z0-9-]{0,39}")) argument = flag; else argumentIndex = index;
        }
        return this;
    }
    String json() {
        String hint = argument != null ? ",\"argument\":" + Json.quote(argument) : argumentIndex >= 0 ? ",\"argumentIndex\":" + argumentIndex : "";
        return "{\"error\":" + Json.quote(code) + hint + ",\"transport\":" + Json.quote(transport) + ",\"transaction\":" + Json.quote(transaction) + "}";
    }
}
