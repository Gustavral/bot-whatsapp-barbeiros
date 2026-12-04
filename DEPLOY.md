# Como colocar o bot do WhatsApp no ar (URL pública para a Meta)

> Situação em 04/12/2026: o código do bot está pronto e testado localmente,
> mas ele ainda não tem endereço público na internet. A Meta só aceita
> webhook com URL pública HTTPS. Não foi possível gerar essa URL a partir
> desta máquina: ela não tem IP público e os túneis gratuitos sem conta
> (Cloudflare Tunnel, ngrok, localtunnel, localhost.run, expose.sh)
> são bloqueados pela rede. Por isso o passo abaixo precisa ser feito
> uma única vez, na conta do Gustavo — leva uns 10 a 15 minutos e é grátis,
> sem cartão de crédito.

## O que já está pronto (não precisa refazer)

- Código do bot: `app.py` (Flask), testado localmente — `GET /` retorna ok e
  `GET /webhook?hub.mode=subscribe&hub.verify_token=bot-barbeiro-gustavo-2026&hub.challenge=12345`
  retorna `12345`.
- `requirements.txt` (Flask + gunicorn), `render.yaml`, `Procfile`,
  `runtime.txt` — tudo pronto para subir no Render.
- Token de verificação do webhook (tem que ser igual na Meta e no servidor):
  `bot-barbeiro-gustavo-2026`
- Número já registrado na Meta: **+55 (22) 99287-8924** (teste de envio
  já chegou no celular do Gustavo).

## Opção A (recomendada): Render — grátis, sem cartão

### 1. Criar conta no GitHub (grátis)
1. Abra https://github.com/signup e crie a conta com o e-mail do Gustavo.
2. Confirme o e-mail.

### 2. Criar o repositório com o código do bot
1. No GitHub, clique em **+ > New repository**, nome: `bot-whatsapp-barbeiros`,
   marque **Public**, clique em **Create repository**.
2. Clique em **uploading an existing file** (ou **Add file > Upload files**)
   e envie TODOS os arquivos da pasta `bot-whatsapp-barbeiros`
   (`app.py`, `requirements.txt`, `render.yaml`, `Procfile`, `runtime.txt`,
   `README.md`, `.env.example`).
   **Não envie o arquivo `.env`** (ele tem segredos e o GitHub bloqueia
   mesmo — o `.gitignore` já o exclui).
3. Clique em **Commit changes**.

### 3. Criar conta no Render (grátis, sem cartão)
1. Abra https://render.com e clique em **Get Started**.
2. Entre com **GitHub** (use a conta criada no passo 1) e autorize o Render.

### 4. Criar o serviço a partir do Blueprint
1. No painel do Render, clique em **New + > Blueprint**.
2. Selecione o repositório `bot-whatsapp-barbeiros` e clique em **Connect**.
3. O Render lê o `render.yaml` e mostra o serviço `bot-whatsapp-barbeiros`
   (plano **Free**). Clique em **Apply**.
4. Aguarde o deploy terminar (alguns minutos). No topo da página do
   serviço aparece a URL pública, parecida com:
   `https://bot-whatsapp-barbeiros.onrender.com`
   Guarde essa URL.

### 5. Configurar as variáveis de ambiente no Render
Na página do serviço, **Environment > Add Environment Variable**,
adicione (o `VERIFY_TOKEN` já vem do `render.yaml`, confira se está lá):

| Chave | Valor |
|---|---|
| `VERIFY_TOKEN` | `bot-barbeiro-gustavo-2026` |
| `GRAPH_API_VERSION` | `v21.0` |
| `OWNER_WHATSAPP` | `5522981548592` |
| `PACK_URL` | link de entrega do pack (por enquanto pode deixar o da página de vendas) |
| `SALES_PAGE_URL` | link da página de vendas do pack |
| `WHATSAPP_TOKEN` | **falta** — token permanente de System User da Meta (ver abaixo) |
| `PHONE_NUMBER_ID` | **falta** — ID do número +55 22 99287-8924 (WhatsApp > API Setup, embaixo do campo "From") |
| `PIX_KEY` | **falta** — chave Pix do Gustavo |

Depois de adicionar/editar variáveis, clique em **Save Changes** — o Render
redeploya sozinho.

> Atenção: no plano Free o Render "dorme" o serviço após ~15 min sem
> acesso e ele acorda sozinho na próxima chamada (a primeira mensagem
> depois de um tempo parado pode demorar uns 30–60 s). Para o começo
> está ótimo; se o volume crescer, vale o plano pago mais barato depois.

## Opção B (sem GitHub): PythonAnywhere — grátis, sem cartão

1. Crie a conta em https://www.pythonanywhere.com (plano **Beginner**, grátis).
2. Em **Files**, crie a pasta `bot-whatsapp-barbeiros` e envie os arquivos
   (`app.py`, `requirements.txt`).
3. Em **Consoles > Bash**, rode: `pip install --user -r bot-whatsapp-barbeiros/requirements.txt`
4. Em **Web > Add a new web app > Flask > Python 3.12**, aponte o arquivo
   WSGI para o `app.py` (o painel mostra o caminho exato para editar).
5. Em **Web > Environment variables**, cadastre as mesmas variáveis da
   tabela acima. Clique em **Reload**.
6. A URL será `https://<seu-usuario>.pythonanywhere.com`.

## Depois que a URL pública existir — ligar o webhook na Meta

1. Teste a URL no navegador (ou com `curl`):
   `https://<sua-url>/webhook?hub.mode=subscribe&hub.verify_token=bot-barbeiro-gustavo-2026&hub.challenge=teste123`
   Tem que aparecer `teste123`.
2. No Meta for Developers, no app do bot, vá em **WhatsApp > API Setup >
   Etapa 2. Configuração da produção > Configurar webhooks**:
   - **URL de callback:** `https://<sua-url>/webhook`
   - **Verificar token:** `bot-barbeiro-gustavo-2026`
   - Clique em **Verificar e salvar**.
3. Na mesma tela, em **Inscrever-se para webhooks**, marque o campo
   **`messages`** e salve.
4. Teste: do celular pessoal, mande "oi" para o número +55 (22) 99287-8924.
   O bot deve responder apresentando o pack (R$ 29,90).

## O que ainda falta para o bot vender de verdade

1. **Token permanente da Meta (System User)** — o token temporário da tela
   de API Setup expira em ~24 h. Criar em Meta Business Suite >
   Configurações do negócio > Usuários do sistema > criar usuário de
   sistema com permissão `whatsapp_business_messaging` e gerar o token
   (validade "Nunca"). **Nunca cole token em chat nem em print.**
2. **PHONE_NUMBER_ID** do número +55 22 99287-8924.
3. **Chave Pix** do Gustavo para receber os R$ 29,90.
4. Links reais do pack (`PACK_URL` e `SALES_PAGE_URL`) no lugar dos
   `https://exemplo.com/pack-barbeiro`.
