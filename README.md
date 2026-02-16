# Indicadores Assistenciais (Flask)

Sistema com:
- Login (Admin / Registrador)
- Formulário dinâmico (indicadores cadastráveis, sem editar código)
- Dashboard (totais + top + evolução por data)
- Configurações (Setores, Indicadores, Usuários)

## 1) Instalar e rodar (Windows PowerShell)
```powershell
cd indicadores_webapp
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python app.py
```

Acesse: http://127.0.0.1:5000

## 2) Primeiro acesso
Usuário: admin  
Senha: admin123

Depois troque criando novo admin e redefinindo senhas em Configurações.

## Banco de dados
SQLite em: instance/app.db  
As tabelas são criadas automaticamente na primeira execução.
