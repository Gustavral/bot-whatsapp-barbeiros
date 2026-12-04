# Bot de IA para WhatsApp Business — Pack Barbeiro Região dos Lagos

Bot do Gustavo para vender o **Pack Barbeiro Região dos Lagos** — 50 artes prontas para Instagram + planilha de agendamento e controle de clientes — por **R$29,90 no Pix**.

Meta de vendas: 21 vendas × R$29,90 = R$627,90.

> ⚠️ O bot **não** funciona no WhatsApp pessoal. Ele usa a API oficial da Meta (WhatsApp Business Platform / Cloud API), com um número separado, só para o negócio. Automação não oficial no WhatsApp pessoal viola os termos da Meta e pode banir o número.

## O que o bot faz

1. **Saudação** — responde "oi" apresentando o pack.
2. **Apresentar o pack** — o que vem, preço R$29,90, link da página de vendas.
3. **Fechar a compra** — quando o cliente diz QUERO / COMPRAR / PIX, o bot manda a chave Pix (variável `PIX_KEY`).
4. **Confirmar pagamento** — quando o cliente diz PAGUEI ou manda comprovante, o bot pede o comprovante, avisa o Gustavo no WhatsApp dele (se `OWNER_WHATSAPP` estiver configurado) e diz que libera o pack após a confirmação.
5. **Entregar o pack** — após a confirmação, o link de entrega é o `PACK_URL` (Drive ou página de vendas).
6. **Transferir para humano** — quando o cliente pede HUMANO / ATENDENTE / PESSOA, ou quando o bot não entende duas vezes seguidas, ele avisa que o Gustavo vai atender pessoalmente.

Regra da Meta: resposta livre só dentro de **24 horas** da última mensagem do cliente. Fora dessa janela, só dá para enviar mensagem de template aprovada.

## Arquivos

| Arquivo | O que é |
|---|---|
| `app.py` | Servidor Flask: `GET /webhook` (verificação), `POST /webhook` (mensagens recebidas), envio pela Graph API e fluxo de vendas |
| `requirements.txt` | Flask, requests, python-dotenv |
| `.env.example` | Modelo das variáveis — copie para `.env` e preencha |
| `test_webhook.py` | Testes sem gastar nada: verificação do webhook e fluxo de vendas |
| `.gitignore` | Garante que o `.env` (com o token) nunca vá para o Git |
| `render.yaml` / `Procfile` / `runtime.txt` | Arquivos prontos para subir o bot no Render (plano Free) |
| `DEPLOY.md` | **Passo a passo para colocar o bot no ar com URL pública** (Render ou PythonAnywhere) — a Meta só aceita webhook com URL pública HTTPS |

**Stack escolhida: Python + Flask.** Sem etapa de build, dependências mínimas, um único arquivo com o fluxo inteiro — mais fácil de rodar e de editar do que Node/Express para um primeiro bot.

## Passo a passo para ligar — conta na Meta

### 1. Criar a conta de negócio (business.facebook.com)
1. Acesse **business.facebook.com** e clique em **Criar conta**.
2. Informe nome do negócio, seu nome e e-mail. Confirme o e-mail.
3. Em **Configurações > Contas > Contas do WhatsApp**, clique em **Adicionar** e crie a conta do WhatsApp Business.

### 2. Criar o app de desenvolvedor (developers.facebook.com)
1. Acesse **developers.facebook.com/apps** e clique em **Criar app**.
2. Escolha o caso de uso **"Connect with customers through WhatsApp"** (em telas antigas: tipo **Business**).
3. Dê um nome ao app (ex.: `Bot Barbeiros Gustavo`), informe o e-mail de contato e selecione o portfólio de negócio do passo 1.
4. Adicione o produto **WhatsApp**, se pedido.

### 3. Registrar o número separado do Gustavo
> O número precisa **não estar** no WhatsApp pessoal nem no app WhatsApp Business. Se estiver, remova de lá primeiro e aguarde 5 minutos.

1. No app, abra **WhatsApp > API Setup**.
2. Clique em **Add phone number** (adicionar número).
3. Preencha nome de exibição (o nome que o cliente vai ver), categoria e descrição.
4. Digite o número separado e confirme com o código enviado por SMS ou ligação.
5. Se pedir PIN de verificação em duas etapas, escolha um PIN de 6 dígitos e guarde.
6. Na mesma tela **API Setup**, abaixo do campo **From**, copie o **Phone Number ID** — é um número longo, **não é o número de telefone**.
7. Copie também o **WhatsApp Business Account ID (WABA ID)** e guarde.

A Meta dá um **número de teste gratuito** que só fala com até 5 números verificados. Use-o para testar antes de registrar o número definitivo.

### 4. Obter o token de acesso permanente
O token que aparece na tela **API Setup** expira em ~24h. **Não use esse em produção.**

1. Acesse **business.facebook.com/settings > Usuários > Usuários do sistema**.
2. Clique em **Adicionar**, crie um usuário do sistema com função **Admin**.
3. Em **Atribuir ativos**, dê a ele o **app** e a **conta do WhatsApp** (controle total).
4. Clique em **Gerar novo token**, escolha o app, validade **Nunca** e marque as permissões `whatsapp_business_messaging` e `whatsapp_business_management`.
5. **Copie o token na hora** — a Meta só mostra uma vez. Guarde em lugar seguro.

### 5. Escolher o token de verificação
Invente uma frase secreta longa (ex.: 20+ letras e números). Ela **não** vem da Meta — você cria. Vai ser o `VERIFY_TOKEN` no `.env` e o mesmo valor digitado no painel da Meta.

O **App Secret** fica em **App settings > Basic**, no developers.facebook.com. Ele serve para conferir a assinatura `X-Hub-Signature-256` das mensagens que chegam. É opcional no teste, recomendado em produção.

## Rodar localmente

```bash
cd bot-whatsapp-barbeiros
python3 -m venv .venv
source .venv/bin/activate   # no Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
# edite o .env com WHATSAPP_TOKEN, PHONE_NUMBER_ID, VERIFY_TOKEN e PIX_KEY
python app.py
```

O servidor sobe em `http://localhost:3000`. Teste a saúde:

```bash
curl http://localhost:3000/
# {"status": "ok", "service": "bot-whatsapp-barbeiros"}
```

Teste a verificação do webhook localmente:

```bash
curl "http://localhost:3000/webhook?hub.mode=subscribe&hub.verify_token=SEU_VERIFY_TOKEN&hub.challenge=12345"
# deve devolver: 12345
```

Rode os testes (sem gastar nada e sem chamar a Meta):

```bash
python -m pytest test_webhook.py -v
# ou, sem pytest:
python test_webhook.py
```

## Expor o webhook (a Meta precisa de HTTPS público)

O computador local não recebe conexões da internet. Para testar, use um túnel:

```bash
ngrok http 3000
# copie a URL https que o ngrok mostrar, ex.: https://abc123.ngrok-free.app
```

A URL do webhook será `https://abc123.ngrok-free.app/webhook`.

> Para produção, hospede o `app.py` em um serviço com HTTPS fixo (Render, Railway, VPS etc.) e use a URL fixa no lugar da do ngrok, que muda a cada reinício.

## Configurar o webhook na Meta

1. No app, abra **WhatsApp > Configuration** (ou **Use cases > Customize > Configuration**).
2. Em **Webhook**, clique em **Edit**.
3. **Callback URL:** cole a URL pública + `/webhook`.
4. **Verify token:** cole exatamente o mesmo `VERIFY_TOKEN` do `.env`.
5. Clique em **Verify and save**. A Meta vai chamar o `GET /webhook` com `hub.mode`, `hub.verify_token` e `hub.challenge` — o servidor devolve o challenge se o token conferir.
6. Em **Webhook fields**, clique em **Manage** e inscreva-se no campo **`messages`**. Sem isso o webhook verifica, mas nenhuma mensagem chega.
7. Envie uma mensagem de teste do seu celular para o número do bot e veja a resposta chegar.

## Testar o envio pela Graph API (opcional)

```bash
curl -X POST "https://graph.facebook.com/v21.0/<PHONE_NUMBER_ID>/messages" \
  -H "Authorization: Bearer <WHATSAPP_TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{"messaging_product":"whatsapp","to":"<SEU_NUMERO_COM_DDI>","type":"text","text":{"body":"Teste do bot"}}'
```

Resposta com `messages[0].id` significa que a Meta **aceitou** o envio (não que o celular recebeu).

## Fluxo de vendas (resumo)

```
Cliente: oi
Bot: apresenta o pack (50 artes + planilha), R$29,90, link da página

Cliente: QUERO / PIX
Bot: manda a chave Pix (PIX_KEY) e pede o comprovante após pagar

Cliente: PAGUEI / manda comprovante
Bot: confirma recebimento, avisa o Gustavo, diz que libera após confirmação

Cliente: HUMANO / bot não entende 2x
Bot: transfere para atendimento humano (Gustavo)
```

## Variáveis de ambiente

| Variável | O que é | Obrigatória |
|---|---|---|
| `WHATSAPP_TOKEN` | Token permanente de System User | Sim |
| `PHONE_NUMBER_ID` | ID interno do número na Meta | Sim |
| `VERIFY_TOKEN` | Frase secreta inventada por você | Sim |
| `APP_SECRET` | Segredo do app (assinatura do webhook) | Recomendada |
| `PIX_KEY` | Chave Pix do Gustavo — **nunca inventar** | Para vender |
| `PACK_URL` | Link de entrega do pack | Para entregar |
| `SALES_PAGE_URL` | Link da página de vendas | Para apresentar |
| `OWNER_WHATSAPP` | WhatsApp do Gustavo (só números, com DDI) | Opcional |
| `GRAPH_API_VERSION` | Versão da Graph API (padrão `v21.0`) | Não |
| `PORT` | Porta local (padrão `3000`) | Não |

## Próximos passos para ligar o bot

1. [ ] Criar conta de negócio + app na Meta (passos 1–2 acima).
2. [ ] Registrar o número separado e copiar o Phone Number ID.
3. [ ] Gerar o token permanente de System User.
4. [ ] Preencher o `.env` (token, Phone Number ID, `VERIFY_TOKEN`, `PIX_KEY`).
5. [ ] Rodar localmente + expor com ngrok (teste) ou hospedar com HTTPS fixo (produção).
6. [ ] Configurar Callback URL + Verify token na Meta e assinar o campo `messages`.
7. [ ] Testar com o próprio celular: mandar "oi" para o número do bot e ver o fluxo até o Pix.
8. [ ] Preencher `PACK_URL` com o link real de entrega e `SALES_PAGE_URL` com a página de vendas do pack.
9. [ ] Só então divulgar o número do bot nas abordagens às barbearias.

## Fontes pesquisadas

- Documentação e guias da Meta WhatsApp Business Platform / Cloud API e Graph API — verificação do webhook (`GET` com `hub.mode`, `hub.verify_token`, `hub.challenge`), recebimento via `POST /webhook`, envio via `POST /<phone-number-id>/messages`, token permanente de System User, registro do número e inscrição no campo `messages`.
- Portais: developers.facebook.com (app e webhook) e business.facebook.com (conta de negócio, número e System User).
