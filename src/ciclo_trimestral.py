from __future__ import annotations

import calendar
from datetime import date, datetime, timezone, timedelta
from typing import Any


# Mapeamento do trimestre para o 2º mês seguinte ao encerramento:
# 1T (jan-mar) -> maio (05)
# 2T (abr-jun) -> agosto (08)
# 3T (jul-set) -> novembro (11)
# 4T (out-dez) -> fevereiro do ano seguinte (02)
TRIMESTRE_PARA_MES_ALVO = {
    1: (5, 0),
    2: (8, 0),
    3: (11, 0),
    4: (2, 1),
}


def hoje_brasilia() -> date:
    tz_br = timezone(timedelta(hours=-3))
    return datetime.now(tz_br).date()


def proximo_trimestre(trimestre_ref: str) -> tuple[str, str]:
    """
    Recebe ex: '4T26' e retorna ('1T27', '2027-02') ou ('1T27', '2027-05').
    """
    t_num = int(trimestre_ref[0])
    ano_curto = int(trimestre_ref[2:4])
    ano_cheio = 2000 + ano_curto

    if t_num < 4:
        prox_t = t_num + 1
        prox_ano = ano_cheio
    else:
        prox_t = 1
        prox_ano = ano_cheio + 1

    mes_alvo, offset_ano = TRIMESTRE_PARA_MES_ALVO[prox_t]
    ano_mes_alvo = prox_ano + offset_ano

    novo_trimestre_ref = f"{prox_t}T{str(prox_ano)[-2:]}"
    novo_mes_alvo = f"{ano_mes_alvo:04d}-{mes_alvo:02d}"
    return novo_trimestre_ref, novo_mes_alvo


def verificar_e_avancar_ciclo(
    eventos: dict[str, Any],
    data_recomendada_iso: str | None,
    referencia_hoje: date | None = None,
) -> tuple[dict[str, Any], bool]:
    """
    Verifica se a data recomendada da coletiva já passou (ou se o mês-alvo inteiro já passou).
    Caso tenha passado, avança automaticamente para o próximo trimestre e reseta
    os registros para aguardar as confirmações oficiais do novo ciclo.
    """
    hoje = referencia_hoje or hoje_brasilia()
    ano_str, mes_str = eventos["mes_alvo"].split("-")
    ano, mes = int(ano_str), int(mes_str)
    _, ultimo_dia_mes = calendar.monthrange(ano, mes)
    fim_mes_alvo = date(ano, mes, ultimo_dia_mes)

    data_corte = fim_mes_alvo
    if data_recomendada_iso:
        data_corte = datetime.strptime(data_recomendada_iso, "%Y-%m-%d").date()

    if hoje <= data_corte:
        return eventos, False

    novo_tri, novo_mes = proximo_trimestre(eventos["trimestre_referencia"])
    eventos_atualizados = dict(eventos)
    eventos_atualizados["trimestre_referencia"] = novo_tri
    eventos_atualizados["mes_alvo"] = novo_mes

    # Resetar datas das empresas para aguardar divulgação oficial do novo trimestre (sem inventar datas)
    novas_empresas = []
    for emp in eventos.get("empresas_setor", []):
        item = dict(emp)
        item["status"] = "pendente_divulgacao_oficial"
        item["data_divulgacao"] = None
        item["horario_divulgacao"] = None
        item["horario_divulgacao_detalhe"] = f"Aguardando calendário oficial de RI para {novo_tri}"
        item["data_call"] = None
        item["horario_call"] = None
        item["horario_call_detalhe"] = None
        novas_empresas.append(item)
    eventos_atualizados["empresas_setor"] = novas_empresas

    # Resetar divulgações periódicas (BCB/IBGE/CMN) para o novo ciclo
    eventos_atualizados["banco_central"] = []
    novas_outras = []
    for out in eventos.get("outras_divulgacoes", []):
        item = dict(out)
        item["status"] = "pendente_divulgacao_oficial"
        item["data"] = None
        item["detalhe"] = f"Aguardando calendário oficial para o ciclo {novo_tri} ({novo_mes})"
        novas_outras.append(item)
    eventos_atualizados["outras_divulgacoes"] = novas_outras

    return eventos_atualizados, True
