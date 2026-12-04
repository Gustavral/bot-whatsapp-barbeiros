"""Testes do bot — sem gastar nada e sem chamar a Meta.

Roda com:
    python test_webhook.py
ou:
    python -m pytest test_webhook.py -v

Os testes de fluxo chamam handle_message() diretamente, que só
devolve o texto da resposta (não envia nada). O teste do webhook
usa o cliente de teste do Flask e ignora a assinatura quando
APP_SECRET não está configurado.
"""

import os
import sys

# Garante valores de teste antes de importar o app.
os.environ.setdefault("VERIFY_TOKEN", "token-de-teste")
os.environ.setdefault("WHATSAPP_TOKEN", "")
os.environ.setdefault("PHONE_NUMBER_ID", "")

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import app as bot  # noqa: E402


def test_health():
    client = bot.app.test_client()
    resp = client.get("/")
    assert resp.status_code == 200
    assert resp.get_json()["status"] == "ok"
    print("OK - GET /")


def test_verify_webhook_ok():
    client = bot.app.test_client()
    resp = client.get(
        "/webhook?hub.mode=subscribe"
        "&hub.verify_token=token-de-teste&hub.challenge=12345"
    )
    assert resp.status_code == 200
    assert resp.get_data(as_text=True) == "12345"
    print("OK - GET /webhook com token certo devolve o challenge")


def test_verify_webhook_wrong_token():
    client = bot.app.test_client()
    resp = client.get(
        "/webhook?hub.mode=subscribe"
        "&hub.verify_token=token-errado&hub.challenge=12345"
    )
    assert resp.status_code == 403
    print("OK - GET /webhook com token errado devolve 403")


def test_flow_greeting():
    reply = bot.handle_message("5522999999999", "oi", "wamid.teste1")
    assert "Pack Barbeiro" in reply
    assert "29,90" in reply
    print("OK - saudacao apresenta o pack e o preco")


def test_flow_buy():
    reply = bot.handle_message("5522999999999", "quero comprar", "wamid.teste2")
    assert "29,90" in reply
    assert "Pix" in reply
    print("OK - QUERO leva ao pagamento via Pix")


def test_flow_human():
    reply = bot.handle_message(
        "5522999999999", "quero falar com um humano", "wamid.teste3"
    )
    assert "Gustavo" in reply
    print("OK - pedido de humano transfere para o Gustavo")


def test_flow_paid():
    reply = bot.handle_message("5522999999999", "paguei", "wamid.teste4")
    assert "comprovante" in reply.lower()
    print("OK - PAGUEI pede o comprovante e avisa o dono")


if __name__ == "__main__":
    test_health()
    test_verify_webhook_ok()
    test_verify_webhook_wrong_token()
    test_flow_greeting()
    test_flow_buy()
    test_flow_human()
    test_flow_paid()
    print("\nTodos os testes passaram.")
