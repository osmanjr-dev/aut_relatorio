# Guia de Configuração — Relatório Estoque Rubber Fit
## Railway + Make → Email automático a cada 4 dias

---

## PARTE 1 — Subir o servidor no Railway

### 1. Criar conta no Railway
Acesse https://railway.app e crie uma conta gratuita (pode logar com GitHub).

### 2. Criar repositório no GitHub
Crie um repositório novo (pode ser privado) e suba os 3 arquivos:
- `app.py`
- `requirements.txt`
- `Procfile`

### 3. Criar projeto no Railway
1. No Railway, clique em **"New Project"**
2. Escolha **"Deploy from GitHub repo"**
3. Selecione o repositório que acabou de criar
4. O Railway vai detectar o `Procfile` e iniciar o deploy automaticamente

### 4. Configurar variáveis de ambiente
No Railway, vá em **Settings → Variables** e adicione:

| Variável         | Valor                                      |
|------------------|--------------------------------------------|
| `WINDSOR_API_KEY`| Sua chave de API do Windsor.ai             |
| `SECRET_TOKEN`   | Uma senha qualquer (ex: `rubberfit2026`)   |

> Para pegar sua chave do Windsor: acesse windsor.ai → Settings → API Keys

### 5. Pegar a URL do servidor
Após o deploy, o Railway vai gerar uma URL tipo:
`https://rubber-fit-relatorio-production.up.railway.app`

Teste abrindo no navegador:
`https://SUA-URL.railway.app/relatorio?token=rubberfit2026`

Se aparecer o relatório HTML, está funcionando. ✅

---

## PARTE 2 — Configurar o Make

### Cenário completo:
```
[Schedule] → [HTTP GET] → [Email]
```

### Passo a passo:

**1. Criar novo cenário no Make**
Acesse https://make.com → "Create a new scenario"

**2. Módulo 1 — Schedule (agendamento)**
- Clique no círculo inicial → escolha **"Schedule"**
- Configure: **Every X days → 4**
- Horário: escolha um horário fixo (ex: 08:00)

**3. Módulo 2 — HTTP (buscar o relatório)**
- Adicione módulo → busque **"HTTP"** → escolha **"Make a request"**
- Configure:
  - **URL**: `https://SUA-URL.railway.app/relatorio?token=rubberfit2026`
  - **Method**: GET
  - **Parse response**: YES

**4. Módulo 3 — Email (enviar)**
- Adicione módulo → busque **"Email"** (ou Gmail, se preferir)
- Configure:
  - **To**: email do destinatário
  - **Subject**: `📦 Estoque FBA Rubber Fit — {{formatDate(now; "DD/MM/YYYY")}}`
  - **Content type**: HTML
  - **Content**: clique no campo e selecione o `data` retornado pelo módulo HTTP
  - **Attachments** (opcional): você pode também anexar como arquivo `.html`

> **Dica**: Se quiser enviar como anexo em vez de corpo do email:
> - Em Attachments → Add item
> - File name: `estoque-{{formatDate(now; "DD-MM-YYYY")}}.html`
> - Data: selecione o `data` do módulo HTTP

**5. Ativar o cenário**
Clique em **"ON"** no canto inferior esquerdo para ativar.

---

## Resumo do fluxo

```
A cada 4 dias às 08h
        ↓
Make chama: GET https://sua-url.railway.app/relatorio?token=rubberfit2026
        ↓
Railway conecta no Windsor.ai → busca estoque + vendas em tempo real
        ↓
Gera o HTML atualizado e devolve para o Make
        ↓
Make envia por email com o relatório como corpo ou anexo
```

---

## Custos estimados

| Serviço  | Plano      | Custo         |
|----------|------------|---------------|
| Railway  | Hobby      | ~US$ 5/mês    |
| Make     | Free       | Gratuito (até 1.000 operações/mês — sobra muito para 4 em 4 dias) |

> O Railway tem US$ 5 de crédito gratuito por mês no plano Hobby,
> então pode ser gratuito dependendo do uso.
