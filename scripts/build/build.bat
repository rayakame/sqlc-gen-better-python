@echo off
setlocal EnableDelayedExpansion

echo === Building the Go WASM plugin =================================
set GOOS=wasip1
set GOARCH=wasm
go build -o sqlc-gen-better-python.wasm plugin/main.go

REM Capture the digest line whole (delims=), then strip the spaces older
REM CertUtil versions print between the hex pairs - first-token capture
REM would truncate such a digest to its first byte.
for /f "delims=" %%i in ('certutil -hashfile sqlc-gen-better-python.wasm SHA256 ^| findstr /v "hash"') do set "SHA256_HASH=%%i"
set "SHA256_HASH=%SHA256_HASH: =%"
echo SHA-256: %SHA256_HASH%

powershell -Command "(Get-Content sqlc.yaml) -replace '(?<=sha256: )\S+', '%SHA256_HASH%' | Set-Content sqlc.yaml"

echo === Done - sqlc.yaml updated with SHA-256 %SHA256_HASH% ===========
endlocal
