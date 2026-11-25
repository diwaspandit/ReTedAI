param(
    [ValidateSet("analyst", "approver", "admin")]
    [string]$Role = "analyst",
    [System.Management.Automation.PSCredential]$Credential
)

$previousErrorActionPreference = $ErrorActionPreference
$ErrorActionPreference = "Stop"

$securePassword = $null
$bstr = [IntPtr]::Zero

try {
    $Role = $Role.ToLowerInvariant()
    $keycloakBaseUrl = if ($env:KEYCLOAK_BASE_URL) {
        $env:KEYCLOAK_BASE_URL.TrimEnd("/")
    }
    else {
        "http://localhost:8180"
    }
    $gatewayBaseUrl = if ($env:GATEWAY_BASE_URL) {
        $env:GATEWAY_BASE_URL.TrimEnd("/")
    }
    else {
        "http://localhost:8080"
    }

    if ($null -ne $Credential) {
        $username = $Credential.UserName
        $securePassword = $Credential.Password.Copy()
    }
    else {
        $username = Read-Host "$Role username"
        $securePassword = Read-Host "$Role password" -AsSecureString
    }
    if ($username -cne $Role) {
        throw "Username did not match the selected test account."
    }
    $bstr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($securePassword)
    $password = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($bstr)
    [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr)
    $bstr = [IntPtr]::Zero

    $formBody = "grant_type=password&client_id=retedai-web&username=$([uri]::EscapeDataString($username))&password=$([uri]::EscapeDataString($password))"
    try {
        $tokenResponse = Invoke-RestMethod `
            -Method Post `
            -Uri "$keycloakBaseUrl/realms/retedai/protocol/openid-connect/token" `
            -ContentType "application/x-www-form-urlencoded" `
            -Body $formBody `
            -MaximumRedirection 0 -TimeoutSec 30 `
            -ErrorAction Stop
    }
    catch {
        throw "Keycloak token request failed; response details suppressed."
    }

    $accessToken = [string]$tokenResponse.access_token
    if ([string]::IsNullOrWhiteSpace($accessToken)) {
        throw "Keycloak returned no access token."
    }

    try {
        $me = Invoke-RestMethod `
            -Method Get `
            -Uri "$gatewayBaseUrl/api/auth/me" `
            -Headers @{ Authorization = "Bearer $accessToken" } `
            -MaximumRedirection 0 -TimeoutSec 30 `
            -ErrorAction Stop
    }
    catch {
        throw "Authenticated /auth/me request failed; response details suppressed."
    }

    $expectedNames = @{ analyst = "Test Analyst"; approver = "Test Approver"; admin = "Test Admin" }
    if ([string]::IsNullOrWhiteSpace([string]$me.id) -or
        $me.email -cne "$Role@retedai.local" -or
        $me.name -cne $expectedNames[$Role] -or
        @($me.roles).Count -ne 1 -or @($me.roles)[0] -cne $Role) {
        throw "Authenticated identity did not match the selected account and role."
    }

    Write-Output "PASS: Keycloak $Role token authenticated through Kong."

    $anonymousSucceeded = $false
    $anonymousStatus = $null
    try {
        $null = Invoke-RestMethod `
            -Method Get `
            -Uri "$gatewayBaseUrl/api/auth/me" `
            -MaximumRedirection 0 -TimeoutSec 30 `
            -ErrorAction Stop
        $anonymousSucceeded = $true
    }
    catch {
        $response = $_.Exception.Response
        if ($null -eq $response) {
            throw "Unauthenticated request failed without an HTTP response; details suppressed."
        }

        try {
            $anonymousStatus = [int]$response.StatusCode
        }
        catch {
            throw "Could not determine the unauthenticated request status; details suppressed."
        }
    }

    if ($anonymousSucceeded) {
        throw "Unauthenticated /auth/me request unexpectedly succeeded."
    }
    if ($anonymousStatus -ne 401) {
        throw "Unauthenticated /auth/me request returned HTTP $anonymousStatus; expected 401."
    }

    Write-Output "PASS: Missing bearer token returned HTTP 401."
}
finally {
    if ($bstr -ne [IntPtr]::Zero) {
        [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr)
    }
    if ($null -ne $securePassword) {
        $securePassword.Dispose()
    }

    Remove-Variable username, password, formBody, tokenResponse, accessToken, me,
        anonymousSucceeded, anonymousStatus, response, expectedNames, Credential -ErrorAction SilentlyContinue
    $ErrorActionPreference = $previousErrorActionPreference
    Remove-Variable previousErrorActionPreference -ErrorAction SilentlyContinue
}
