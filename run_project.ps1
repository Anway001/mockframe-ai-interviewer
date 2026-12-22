if (-not (Test-Path .venv)) {
    py -3.10 -m venv .venv
}

& .\.venv\Scripts\python.exe -m pip install -r requirements.txt

Start-Process ".\.venv\Scripts\python.exe" -ArgumentList "-m streamlit run app.py --server.port 8501 --server.headless true"
Start-Sleep -Milliseconds 1500
Start-Process "http://localhost:8501"
