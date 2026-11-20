# Mocked script checks. No AWS, Keycloak, or other network requests are made.
$ErrorActionPreference = "Stop"
$null = Get-Command Invoke-RestMethod  # Load the HTTP exception type before mocking.
$target = Join-Path $PSScriptRoot "../test_keycloak_auth.ps1"
$oldKeycloak = $env:KEYCLOAK_BASE_URL
$oldGateway = $env:GATEWAY_BASE_URL
$env:KEYCLOAK_BASE_URL = "https://keycloak.test"
$env:GATEWAY_BASE_URL = "https://gateway.test"
$global:scrum85AuthTestScenario = ""
$global:scrum85AuthTestAccount = "analyst"
$global:scrum85AuthTestRequests = 0

function Invoke-RestMethod {
    param($Method, $Uri, $ContentType, $Body, $Headers, $MaximumRedirection, $TimeoutSec, $ErrorAction)
    $global:scrum85AuthTestRequests++
    if ($MaximumRedirection -ne 0 -or $TimeoutSec -ne 30) {
        throw "Requests must refuse redirects and have bounded timeouts."
    }
    if ($Uri -eq "https://keycloak.test/realms/retedai/protocol/openid-connect/token") {
        if ($Method -ne "Post" -or $Body -notlike "*username=$global:scrum85AuthTestAccount*" -or
            $Body -notlike "*password=credential-canary*") {
            throw "Token request did not use the supplied credential."
        }
        if ($global:scrum85AuthTestScenario -eq "token-failure") { throw "credential-canary token-canary" }
        return [pscustomobject]@{ access_token = "token-canary" }
    }
    if ($Uri -ne "https://gateway.test/api/auth/me") { throw "Unexpected network request." }
    if ($null -ne $Headers) {
        if ($Headers.Authorization -cne "Bearer token-canary") { throw "Bearer header missing." }
        if ($global:scrum85AuthTestScenario -eq "authenticated-failure") { throw "token-canary" }
        $names = @{ analyst = "Test Analyst"; approver = "Test Approver"; admin = "Test Admin" }
        $me = [pscustomobject]@{
            id = "user-id"; email = "$global:scrum85AuthTestAccount@retedai.local"
            name = $names[$global:scrum85AuthTestAccount]; roles = @($global:scrum85AuthTestAccount)
        }
        switch ($global:scrum85AuthTestScenario) {
            "wrong-email" { $me.email = "someone@retedai.local" }
            "wrong-name" { $me.name = "Someone Else" }
            "missing-id" { $me.id = "" }
            "missing-role" { $me.roles = @() }
            "extra-role" { $me.roles = @("analyst", "admin") }
        }
        return $me
    }
    if ($global:scrum85AuthTestScenario -eq "anonymous-success") { return @{} }
    if ($global:scrum85AuthTestScenario -eq "anonymous-network-failure") { throw "No HTTP response." }
    $status = if ($global:scrum85AuthTestScenario -eq "anonymous-forbidden") { 403 } else { 401 }
    $response = [System.Net.Http.HttpResponseMessage]::new([System.Net.HttpStatusCode]$status)
    throw [Microsoft.PowerShell.Commands.HttpResponseException]::new("token-canary", $response)
}

try {
    $passed = 0
    foreach ($role in @("analyst", "approver", "admin")) {
        $global:scrum85AuthTestScenario = "success"
        $global:scrum85AuthTestAccount = $role
        $global:scrum85AuthTestRequests = 0
        $secure = ConvertTo-SecureString "credential-canary" -AsPlainText -Force
        try {
            $credential = [pscredential]::new($role, $secure)
            $output = @(& $target -Role $role -Credential $credential)
            if ($output.Count -ne 2 -or $global:scrum85AuthTestRequests -ne 3 -or
                ($output -join " ") -match "canary") { throw "Role success check failed." }
            if ([string]::IsNullOrEmpty($credential.GetNetworkCredential().Password)) {
                throw "The caller's credential was disposed."
            }
            $passed++
        }
        finally { $secure.Dispose() }
    }
    foreach ($failure in @("wrong-email", "wrong-name", "missing-id", "missing-role", "extra-role",
            "token-failure", "authenticated-failure", "anonymous-success", "anonymous-forbidden",
            "anonymous-network-failure")) {
        $global:scrum85AuthTestScenario = $failure
        $global:scrum85AuthTestAccount = "analyst"
        $secure = ConvertTo-SecureString "credential-canary" -AsPlainText -Force
        $failed = $false
        try {
            try { $null = & $target -Role analyst -Credential ([pscredential]::new("analyst", $secure)) }
            catch {
                $failed = $true
                if ($_.Exception.Message -match "canary") { throw "Sensitive error details escaped." }
            }
            if (-not $failed) { throw "Failure case unexpectedly passed: $failure" }
            $passed++
        }
        finally { $secure.Dispose() }
    }
    Write-Output "PASS: $passed mocked authentication checks; all roles, identity validation, anonymous rejection, redirect protection, and error redaction."
}
finally {
    Remove-Variable scrum85AuthTestScenario, scrum85AuthTestAccount, scrum85AuthTestRequests -Scope Global -ErrorAction SilentlyContinue
    $env:KEYCLOAK_BASE_URL = $oldKeycloak
    $env:GATEWAY_BASE_URL = $oldGateway
}
