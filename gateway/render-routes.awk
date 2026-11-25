BEGIN {
    public_url = ENVIRON["KEYCLOAK_PUBLIC_URL"]
    if (public_url != "" && public_url !~ /^https:\/\/[A-Za-z0-9.-]+$/) {
        print "KEYCLOAK_PUBLIC_URL must be an HTTPS origin with no port, path, or trailing slash" > "/dev/stderr"
        exit 1
    }
    # Only validated configuration, never a request header, enters the Lua code.
    public_host = substr(public_url, 9)
}

{
    sub(/\$\{KEYCLOAK_PUBLIC_HOST\}/, public_host)
    if ($0 ~ /^[[:space:]]*url:/ && match($0, /\$\{[A-Z_]+_SERVICE_URL\}/)) {
        name = substr($0, RSTART + 2, RLENGTH - 3)
        url = ENVIRON[name]
        if (url !~ /^https?:\/\/[A-Za-z0-9.-]+:[0-9]+$/) {
            print name " must be an HTTP(S) base URL with a hostname and port" > "/dev/stderr"
            exit 1
        }
        $0 = substr($0, 1, RSTART - 1) url substr($0, RSTART + RLENGTH)
    }
    print
}
