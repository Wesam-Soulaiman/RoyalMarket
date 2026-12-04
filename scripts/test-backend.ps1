docker compose `
    -p royalmarket-tests `
    -f compose.yaml `
    -f compose.test.yaml `
    run --rm backend-tests

$backendTestExitCode = $LASTEXITCODE

docker compose `
    -p royalmarket-tests `
    -f compose.yaml `
    -f compose.test.yaml `
    down --volumes --remove-orphans

exit $backendTestExitCode
