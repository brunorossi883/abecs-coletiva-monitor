from __future__ import annotations

import os
import smtplib
from email.message import EmailMessage
from typing import Any
import requests


def montar_mensagem_resumo(
    resultado: dict[str, Any],
    diff_info: dict[str, Any],
    url_publica: str,
) -> str:
    sug = resultado.get("data_sugerida")
    if sug:
        linha_sug = f"Data recomendada ({resultado['trimestre_referencia']}): {sug['data']} ({sug['dia_semana']}) às {resultado['horario_coletiva']}"
    else:
        linha_sug = f"Data recomendada ({resultado['trimestre_referencia']}): Sem data recomendada no momento."

    prep_linhas = ""
    if resultado.get("datas_preparacao"):
        itens_p = "\n".join(
            f"- {p['data_br']} ({p['dia_semana']}): {p['descricao']}"
            for p in resultado["datas_preparacao"]
        )
        prep_linhas = f"\n\nCronograma de preparação:\n{itens_p}"

    alteracoes = "\n".join(f"- {a}" for a in diff_info.get("resumo_alteracoes", []))
    return (
        f"[Abecs — Coletiva {resultado['trimestre_referencia']}]\n"
        f"{linha_sug}"
        f"{prep_linhas}\n\n"
        f"Atualizações:\n{alteracoes}\n\n"
        f"Página completa: {url_publica}"
    )


def enviar_email(assunto: str, corpo: str) -> None:
    host = os.getenv("SMTP_HOST")
    port = int(os.getenv("SMTP_PORT") or "587")
    user = os.getenv("SMTP_USER")
    password = os.getenv("SMTP_PASSWORD")
    destinatario = os.getenv("ALERTA_EMAIL_PARA")

    if not all([host, user, password, destinatario]):
        print("[notificacoes] SMTP não configurado; envio de e-mail ignorado.")
        return

    msg = EmailMessage()
    msg["Subject"] = assunto
    msg["From"] = user
    msg["To"] = destinatario
    msg.set_content(corpo)

    with smtplib.SMTP(host, port, timeout=20) as server:
        server.starttls()
        server.login(user, password)
        server.send_message(msg)
    print("[notificacoes] E-mail enviado com sucesso.")


def enviar_whatsapp_webhook(corpo: str) -> None:
    webhook_url = os.getenv("WHATSAPP_WEBHOOK_URL")
    token = os.getenv("WHATSAPP_WEBHOOK_TOKEN")
    telefone = os.getenv("ALERTA_WHATSAPP_PARA")

    if not webhook_url:
        print("[notificacoes] WHATSAPP_WEBHOOK_URL não configurado; envio ignorado.")
        return

    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"

    payload = {"to": telefone, "message": corpo}
    resp = requests.post(webhook_url, json=payload, headers=headers, timeout=20)
    resp.raise_for_status()
    print("[notificacoes] Mensagem WhatsApp disparada com sucesso.")
