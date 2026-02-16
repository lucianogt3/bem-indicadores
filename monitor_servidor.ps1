$python = "C:\Users\meu computador\Projetos\indicadores_webapp\.venv\Scripts\python.exe"
$workDir = "C:\Users\meu computador\Projetos\indicadores_webapp"
$port = 5010

while ($true) {
    # Testa se a porta está respondendo (Quiet retorna True/False)
    $online = Test-NetConnection -ComputerName 127.0.0.1 -Port $port -InformationLevel Quiet

    if (-not $online) {
        # Se não estiver online, inicia o servidor escondido (Hidden)
        Start-Process -FilePath $python -ArgumentList "-m waitress --listen=127.0.0.1:$port wsgi:application" -WorkingDirectory $workDir -WindowStyle Hidden
        Start-Sleep -Seconds 5 # Espera um pouco para o servidor subir
    }

    # Verifica novamente a cada 10 segundos
    Start-Sleep -Seconds 10
}
