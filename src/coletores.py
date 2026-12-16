from __future__ import annotations

import re
from datetime import datetime
from typing import Any
import requests
from bs4 import BeautifulSoup


HEADERS_HTTP = {
    "User-Agent": "Mozilla/5.0 (compatible; AbecsMonitorColetiva/1.0; +https://www.abecs.org.br)"
}

MESES_NOME_NUM = {
    "janeiro": 1,
    "fevereiro": 2,
    "março": 3,
    "marco": 3,
    "abril": 4,
    "maio": 5,
    "junho": 6,
    "julho": 7,
    "agosto": 8,
    "setembro": 9,
    "outubro": 10,
    "novembro": 11,
    "dezembro": 12,
}


def _extrair_datas_no_texto(texto: str, ano_alvo: int, mes_alvo: int) -> list[str]:
    """
    Extrai apenas datas explicitamente escritas no texto oficial (DD/MM/AAAA ou DD de <mês> de AAAA)
    pertencentes ao mês/ano alvo ou ao mês imediatamente anterior (ex: Copom no fim de janeiro).
    Nunca infere ou cria datas.
    """
    encontradas: set[str] = set()

    # Padrão DD/MM/AAAA
    for m in re.finditer(r"\b(\d{2})/(\d{2})/(\d{4})\b", texto):
        dia, mes, ano = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if ano == ano_alvo and mes in {mes_alvo, max(1, mes_alvo - 1)}:
            try:
                dt = datetime(ano, mes, dia).date()
                encontradas.add(dt.isoformat())
            except ValueError:
                pass

    # Padrão DD de <mês> de AAAA
    for m in re.finditer(
        r"\b(\d{1,2})\s+de\s+([a-zç]+)\s+de\s+(\d{4})\b",
        texto.lower(),
    ):
        dia = int(m.group(1))
        mes_nome = m.group(2)
        ano = int(m.group(3))
        mes = MESES_NOME_NUM.get(mes_nome)
        if mes and ano == ano_alvo and mes in {mes_alvo, max(1, mes_alvo - 1)}:
            try:
                dt = datetime(ano, mes, dia).date()
                encontradas.add(dt.isoformat())
            except ValueError:
                pass

    return sorted(encontradas)


def _baixar_texto_pagina(url: str) -> str | None:
    try:
        resp = requests.get(url, headers=HEADERS_HTTP, timeout=20)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")
        return soup.get_text(" ", strip=True)
    except Exception as exc:
        print(f"[coletores] Aviso ao acessar {url}: {exc}")
        return None


def atualizar_fontes_oficiais(eventos: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    """
    Consulta diariamente as páginas oficiais de RI e órgãos públicos.
    Regra estrita: nunca inventa ou supõe datas; só atualiza quando encontra
    referência explícita ao trimestre de referência e data válida publicada na fonte oficial.
    """
    trimestre = eventos["trimestre_referencia"]
    ano_str, mes_str = eventos["mes_alvo"].split("-")
    ano, mes = int(ano_str), int(mes_str)
    logs_novidades: list[str] = []

    # 1. Monitorar páginas oficiais de RI das empresas ainda pendentes
    for emp in eventos.get("empresas_setor", []):
        if emp.get("status") == "confirmado":
            continue
        url_ri = emp.get("fonte_oficial")
        if not url_ri:
            continue

        texto = _baixar_texto_pagina(url_ri)
        if not texto:
            continue

        # Exige menção explícita ao trimestre (ex: 4T26 ou 4Q26) na página de RI
        tri_en = trimestre.replace("T", "Q")
        if trimestre.lower() not in texto.lower() and tri_en.lower() not in texto.lower():
            continue

        datas_candidatas = _extrair_datas_no_texto(texto, ano, mes)
        # Só atualiza automaticamente se houver uma data inequívoca no mês-alvo associada ao trimestre
        datas_mes_alvo = [d for d in datas_candidatas if d.startswith(f"{ano:04d}-{mes:02d}")]
        if len(datas_mes_alvo) == 1:
            data_div = datas_mes_alvo[0]
            emp["status"] = "confirmado"
            emp["data_divulgacao"] = data_div
            emp["horario_divulgacao"] = "after_market"
            emp["horario_divulgacao_detalhe"] = f"Data detectada no calendário oficial de RI ({data_div}) — conferir horário exato de release/call"
            logs_novidades.append(f"Nova data oficial detectada para {emp['empresa']}: {data_div}")

    # 2. Monitorar calendário oficial do Copom no bcb.gov.br
    texto_copom = _baixar_texto_pagina("https://www.bcb.gov.br/controleinflacao/calendariocopom")
    if texto_copom:
        datas_copom = _extrair_datas_no_texto(texto_copom, ano, mes)
        datas_existentes_bc = {b.get("data") for b in eventos.get("banco_central", [])}
        for dt_c in datas_copom:
            if dt_c not in datas_existentes_bc and dt_c.startswith(f"{ano:04d}-{mes:02d}"):
                eventos.setdefault("banco_central", []).append(
                    {
                        "tipo": "Reunião / Ata do Copom (BCB)",
                        "data": dt_c,
                        "horario": "after_market",
                        "detalhe": "Data identificada no calendário oficial do Banco Central",
                        "status": "confirmado",
                        "fonte_oficial": "https://www.bcb.gov.br/controleinflacao/calendariocopom",
                    }
                )
                logs_novidades.append(f"Nova data do Copom/BCB detectada: {dt_c}")

    return eventos, logs_novidades
