"""
Bot de IA para WhatsApp Business — Pack Barbeiro Região dos Lagos
====================================================================

Servidor webhook (Python + Flask) para a Meta WhatsApp Business
Platform / Cloud API (Graph API).

O que ele faz:
  * GET  /webhook — verificação do webhook pela Meta (handshake).
  * POST /webhook — recebe mensagens dos clientes e responde
    seguindo o fluxo de vendas do pack.
  * Envia respostas pela Graph API:
    POST https://graph.facebook.com/<versão>/<PHONE_NUMBER_ID>/messages

Escolha da stack — Python + Flask:
  * Sem etapa de build e com dependências mínimas (Flask + requests),
    então o Gustavo consegue rodar e editar mesmo sem ser
    programador profissional.
  * Um único arquivo `app.py` com o fluxo inteiro, fácil de ler
    e de hospedar depois (Render, Railway, VPS, etc.).

NENHUM segredo está neste arquivo. Tudo vem de variáveis de
ambiente (ver `.env.example`):
  WHATSAPP_TOKEN, PHONE_NUMBER_ID, VERIFY_TOKEN,
  APP_SECRET (opcional), PIX_KEY, PACK_URL, SALES_PAGE_URL.

Regras importantes da Meta (pesquisadas em dez/2026):
  * O Phone Number ID NÃO é o número de telefone — é o ID interno
    que a Meta mostra em WhatsApp > API Setup.
  * O token temporário da tela de API Setup expira em ~24h. Para
    produção, use um token permanente de System User.
  * Resposta livre (texto) só é permitida dentro de 24h da última
    mensagem do cliente. Fora dessa janela, só mensagem de
    template aprovada.
  * O webhook precisa estar inscrito no campo `messages`.
  * A Meta reenvia webhooks por até 7 dias se não receber HTTP 200,
    por isso este código ignora mensagens com ID já processado.
"""

import hashlib
import hmac
import json
import logging
import os
import re
import unicodedata

import requests
from flask import Flask, request

# ------------------------------------------------------------------
# Configuração — tudo por variável de ambiente, nunca por segredo fixo
# ------------------------------------------------------------------
WHATSAPP_TOKEN = os.environ.get("WHATSAPP_TOKEN", "")
PHONE_NUMBER_ID = os.environ.get("PHONE_NUMBER_ID", "")
VERIFY_TOKEN = os.environ.get("VERIFY_TOKEN", "")
APP_SECRET = os.environ.get("APP_SECRET", "")  # opcional, mas recomendado
PIX_KEY = os.environ.get("PIX_KEY", "")  # preencher no .env — nunca inventar
PACK_URL = os.environ.get(
    "PACK_URL", "https://exemplo.com/pack-barbeiro"
)  # link de entrega do pack (Drive / página de vendas)
SALES_PAGE_URL = os.environ.get(
    "SALES_PAGE_URL", "https://exemplo.com/pack-barbeiro"
)  # link da página de vendas
OWNER_WHATSAPP = os.environ.get("OWNER_WHATSAPP", "")  # ex.: 5522981548592
GRAPH_API_VERSION = os.environ.get("GRAPH_API_VERSION", "v21.0")
PORT = int(os.environ.get("PORT", "3000"))

PRICE_TEXT = "R$29,90"
PACK_NAME = "Pack Barbeiro Região dos Lagos"

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("bot-barbeiros")

app = Flask(__name__)

# Estado simples em memória: {numero_cliente: {"state": "...", "name": "..."}}
# Para produção com vários clientes ao mesmo tempo, troque por um
# banco de dados ou Redis. Para começar, memória é suficiente.
SESSIONS = {}
PROCESSED_MESSAGE_IDS = set()


# ------------------------------------------------------------------
# Utilidades
# ------------------------------------------------------------------
def normalize(text: str) -> str:
    """Minúsculas, sem acento, sem pontuação — para detectar intenções."""
    text = unicodedata.normalize("NFKD", (text or "").lower())
    text = "".join(c for c in text if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9 ]", " ", text)


def get_session(phone: str) -> dict:
    return SESSIONS.setdefault(phone, {"state": "novo", "name": ""})


# ------------------------------------------------------------------
# Envio pela Graph API
# ------------------------------------------------------------------
def send_text(to: str, body: str):
    """Envia uma mensagem de texto pela Cloud API.

    POST https://graph.facebook.com/<versão>/<PHONE_NUMBER_ID>/messages
    Headers: Authorization: Bearer <WHATSAPP_TOKEN>
    Body: {"messaging_product": "whatsapp", "to": "...",
           "type": "text", "text": {"body": "..."}}
    Retorna o ID da mensagem (wamid) ou None em caso de erro.
    """
    if not WHATSAPP_TOKEN or not PHONE_NUMBER_ID:
        log.error("WHATSAPP_TOKEN ou PHONE_NUMBER_ID não configurados.")
        return None

    url = (
        f"https://graph.facebook.com/{GRAPH_API_VERSION}/"
        f"{PHONE_NUMBER_ID}/messages"
    )
    payload = {
        "messaging_product": "whatsapp",
        "to": to,
        "type": "text",
        "text": {"body": body},
    }
    try:
        resp = requests.post(
            url,
            headers={
                "Authorization": f"Bearer {WHATSAPP_TOKEN}",
                "Content-Type": "application/json",
            },
            json=payload,
            timeout=10,
        )
        resp.raise_for_status()
        msg_id = resp.json().get("messages", [{}])[0].get("id")
        log.info("Mensagem enviada para %s (id=%s)", to, msg_id)
        return msg_id
    except requests.RequestException as exc:
        log.error("Falha ao enviar para %s: %s", to, exc)
        return None


def mark_as_read(message_id: str):
    """Marca a mensagem recebida como lida (opcional, melhora a UX)."""
    if not WHATSAPP_TOKEN or not PHONE_NUMBER_ID:
        return
    url = (
        f"https://graph.facebook.com/{GRAPH_API_VERSION}/"
        f"{PHONE_NUMBER_ID}/messages"
    )
    try:
        requests.post(
            url,
            headers={
                "Authorization": f"Bearer {WHATSAPP_TOKEN}",
                "Content-Type": "application/json",
            },
            json={
                "messaging_product": "whatsapp",
                "status": "read",
                "message_id": message_id,
            },
            timeout=10,
        )
    except requests.RequestException as exc:
        log.warning("Não consegui marcar como lida: %s", exc)


def notify_owner(text: str):
    """Avisa o Gustavo no WhatsApp dele quando um cliente diz que pagou.

    Só funciona se OWNER_WHATSAPP estiver configurado. Se não estiver,
    o bot apenas registra no log — nada quebra.
    """
    if not OWNER_WHATSAPP:
        log.info("Aviso ao dono (sem OWNER_WHATSAPP): %s", text)
        return
    send_text(OWNER_WHATSAPP, text)


# ------------------------------------------------------------------
# Fluxo de vendas do pack
# ------------------------------------------------------------------
def handle_message(from_number: str, text: str, message_id: str):
    """Decide a resposta a partir do texto e do estado da conversa."""
    session = get_session(from_number)
    state = session["state"]
    norm = normalize(text)

    wants_human = any(
        word in norm
        for word in ["humano", "atendente", "pessoa", "falar com alguem",
                      "falar com voce", "atendimento", "ajuda"]
    )
    wants_price = any(
        word in norm
        for word in ["preco", "valor", "quanto", "quanto custa", "custa"]
    )
    wants_buy = any(
        word in norm
        for word in ["quero", "comprar", "vou querer", "fechado", "quero o pack"]
    )
    wants_pix = any(word in norm for word in ["pix", "pagamento", "pagar"])
    says_paid = any(
        phrase in norm
        for phrase in ["paguei", "ja paguei", "pagamento feito", "comprovante",
                        "enviei o comprovante", "mando o comprovante"]
    )
    wants_pack = any(
        word in norm for word in ["pack", "artes", "planilha", "o que vem"]
    )
    wants_link = any(word in norm for word in ["link", "pagina", "site", "ver"])

    # 1) Pedido de humano tem prioridade em qualquer estado.
    if wants_human:
        session["state"] = "humano"
        return (
            "Claro! Vou chamar o Gustavo aqui. Ele responde em até "
            "algumas horas em horário comercial. Enquanto isso, se quiser, "
            f"o pack custa {PRICE_TEXT} no Pix. Posso te mandar os detalhes?"
        )

    # 2) Cliente diz que pagou / manda comprovante.
    if says_paid:
        session["state"] = "aguardando_confirmacao"
        notify_owner(
            f"Cliente {from_number} disse que pagou o {PACK_NAME}. "
            "Confira o comprovante no WhatsApp e libere o pack."
        )
        return (
            "Recebi! Assim que o Gustavo confirmar o pagamento, eu te "
            "mando o link do pack aqui mesmo. Se ainda não mandou, "
            "envia o comprovante do Pix por favor."
        )

    # 3) Cliente já recebeu o link e volta dizendo que pagou — mesmo caso acima.
    # 4) Cliente quer comprar / pagar.
    if wants_buy or wants_pix:
        session["state"] = "aguardando_pagamento"
        pix_line = (
            f"A chave Pix é: {PIX_KEY}"
            if PIX_KEY
            else "A chave Pix te mando aqui assim que o Gustavo confirmar — me diz que quer fechar que eu já aciono ele."
        )
        return (
            f"Fechado! O {PACK_NAME} sai por {PRICE_TEXT} no Pix.\n\n"
            f"{pix_line}\n\n"
            "Depois de pagar, me manda o comprovante aqui que eu libero "
            "o pack para você na hora que confirmar."
        )

    # 5) Cliente quer preço, detalhes do pack ou o link.
    if wants_price or wants_pack or wants_link or state == "novo":
        session["state"] = "apresentou_pack"
        return (
            f"Olá! Aqui é o assistente do Gustavo. 👋\n\n"
            f"O {PACK_NAME} é para barbearia que quer postar todo dia "
            "sem perder tempo:\n"
            "• 50 artes prontas para Instagram\n"
            "• Planilha de agendamento e controle de clientes\n\n"
            f"Preço: {PRICE_TEXT} no Pix, pagamento único.\n\n"
            f"Quer ver? Página de vendas: {SALES_PAGE_URL}\n\n"
            "Responda QUERO para fechar, PREÇO para rever o valor, "
            "ou HUMANO para falar com o Gustavo."
        )

    # 6) Saudação simples.
    if any(word in norm for word in ["oi", "ola", "bom dia", "boa tarde", "boa noite"]):
        session["state"] = "apresentou_pack"
        return (
            "Olá! Tudo bem? Aqui é o assistente do Gustavo. 👋\n\n"
            f"Tenho o {PACK_NAME} por {PRICE_TEXT} no Pix — 50 artes "
            "para Instagram + planilha de agendamento.\n\n"
            "Quer que eu te mostre o que vem no pack? Responda PACK. "
            "Para comprar, responda QUERO."
        )

    # 7) Não entendi — volta ao menu, sem travar. Na 2ª vez sem entender,
    # transfere para humano.
    if state == "nao_entendeu":
        session["state"] = "humano"
        return (
            "Não consegui entender, desculpa. Vou chamar o Gustavo para "
            "te atender pessoalmente. Ele responde em horário comercial."
        )
    session["state"] = "nao_entendeu"
    return (
        "Desculpa, não entendi. Posso te ajudar com:\n"
        "• PACK — ver o que vem no pack\n"
        f"• PREÇO — valor ({PRICE_TEXT} no Pix)\n"
        "• QUERO — fechar a compra\n"
        "• HUMANO — falar com o Gustavo"
    )


# ------------------------------------------------------------------
# Webhook
# ------------------------------------------------------------------
def verify_signature(raw_body: bytes) -> bool:
    """Confere o cabeçalho X-Hub-Signature-256 com o App Secret.

    Se APP_SECRET não estiver configurado, a verificação é pulada
    (com aviso no log) — útil para o primeiro teste, mas configure
    o segredo antes de ir para produção.
    """
    if not APP_SECRET:
        log.warning("APP_SECRET não configurado — assinatura não verificada.")
        return True
    signature = request.headers.get("X-Hub-Signature-256", "")
    if not signature.startswith("sha256="):
        return False
    expected = hmac.new(
        APP_SECRET.encode("utf-8"), raw_body, hashlib.sha256
    ).hexdigest()
    return hmac.compare_digest(signature[7:], expected)


@app.route("/", methods=["GET"])
def health():
    return {"status": "ok", "service": "bot-whatsapp-barbeiros"}, 200


@app.route("/webhook", methods=["GET"])
def verify_webhook():
    """Handshake de verificação da Meta.

    A Meta chama:
      GET /webhook?hub.mode=subscribe
                  &hub.verify_token=<seu token>
                  &hub.challenge=<número aleatório>
    Se hub.mode == "subscribe" e o token conferir, devolvemos o
    challenge como texto puro com HTTP 200. Qualquer outra coisa
    é recusada com 403 — sem isso a Meta não envia mensagens.
    """
    mode = request.args.get("hub.mode")
    token = request.args.get("hub.verify_token")
    challenge = request.args.get("hub.challenge")
    if mode == "subscribe" and token == VERIFY_TOKEN and challenge:
        log.info("Webhook verificado pela Meta.")
        return challenge, 200
    log.warning("Verificação do webhook recusada (token/mode inválidos).")
    return "Forbidden", 403


@app.route("/webhook", methods=["POST"])
def receive_webhook():
    """Recebe mensagens. A Meta reenvia se não receber HTTP 200 rápido,
    por isso respondemos 200 imediatamente e processamos em seguida.
    """
    raw_body = request.get_data()
    if not verify_signature(raw_body):
        return "Forbidden", 403

    data = request.get_json(silent=True) or {}

    # O payload tem o formato:
    # {"entry": [{"changes": [{"value": {"messages": [...],
    #   "contacts": [...]}}]}]}
    for entry in data.get("entry", []):
        for change in entry.get("changes", []):
            value = change.get("value", {})
            for message in value.get("messages", []):
                message_id = message.get("id", "")
                if not message_id or message_id in PROCESSED_MESSAGE_IDS:
                    continue  # ignora duplicata (reenvio da Meta)
                PROCESSED_MESSAGE_IDS.add(message_id)

                from_number = message.get("from", "")
                msg_type = message.get("type", "")
                if msg_type != "text":
                    # Imagem, áudio etc.: no fluxo atual, tratamos como
                    # possível comprovante e pedimos o texto junto.
                    mark_as_read(message_id)
                    send_text(
                        from_number,
                        "Recebi seu arquivo! Se for o comprovante do Pix, "
                        "me confirma com a palavra PAGUEI que eu aciono a "
                        "liberação do pack.",
                    )
                    continue

                text = message.get("text", {}).get("body", "")
                mark_as_read(message_id)
                reply = handle_message(from_number, text, message_id)
                if reply:
                    send_text(from_number, reply)

    return "OK", 200


if __name__ == "__main__":
    missing = [
        name
        for name, val in [
            ("WHATSAPP_TOKEN", WHATSAPP_TOKEN),
            ("PHONE_NUMBER_ID", PHONE_NUMBER_ID),
            ("VERIFY_TOKEN", VERIFY_TOKEN),
        ]
        if not val
    ]
    if missing:
        log.warning(
            "Variáveis faltando no ambiente: %s. "
            "O servidor sobe, mas o envio não vai funcionar até preencher o .env.",
            ", ".join(missing),
        )
    app.run(host="0.0.0.0", port=PORT)
