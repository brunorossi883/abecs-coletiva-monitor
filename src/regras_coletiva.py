from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
import calendar
from typing import Any


DIAS_SEMANA_PT = {
    0: "Segunda-feira",
    1: "Terça-feira",
    2: "Quarta-feira",
    3: "Quinta-feira",
    4: "Sexta-feira",
    5: "Sábado",
    6: "Domingo",
}


@dataclass
class AvaliacaoData:
    data: str
    dia_semana: str
    elegivel: bool
    pontuacao: int
    conflitos_diretos: list[str] = field(default_factory=list)
    alertas_atencao: list[str] = field(default_factory=list)
    observacoes_internas: list[str] = field(default_factory=list)
    resumo_publico: str = ""
    categoria_visual: str = "dia_livre"  # recomendada | dia_livre | feriado | divulgacao | bloqueado


def _parse_date(date_str: str | None) -> date | None:
    if not date_str:
        return None
    return datetime.strptime(date_str, "%Y-%m-%d").date()


def _dia_util(d: date, feriados_set: set[date]) -> bool:
    return d.weekday() < 5 and d not in feriados_set


def _proximo_dia_util(d: date, feriados_set: set[date]) -> date:
    atual = d + timedelta(days=1)
    while not _dia_util(atual, feriados_set):
        atual += timedelta(days=1)
    return atual


def _dia_util_anterior(d: date, feriados_set: set[date]) -> date:
    atual = d - timedelta(days=1)
    while not _dia_util(atual, feriados_set):
        atual -= timedelta(days=1)
    return atual


def adicionar_dias_uteis(d: date, n_dias: int, feriados_set: set[date]) -> date:
    atual = d
    passo = 1 if n_dias >= 0 else -1
    restantes = abs(n_dias)
    while restantes > 0:
        atual += timedelta(days=passo)
        if _dia_util(atual, feriados_set):
            restantes -= 1
    return atual


def ultimo_dia_util_mes_anterior(d: date, feriados_set: set[date]) -> date:
    primeiro_dia_mes_atual = date(d.year, d.month, 1)
    return _dia_util_anterior(primeiro_dia_mes_atual, feriados_set)


def _semana_iso(d: date) -> tuple[int, int]:
    iso = d.isocalendar()
    return (iso.year, iso.week)


def calcular_datas_preparacao(
    data_coletiva_iso: str | None,
    feriados_set: set[date],
) -> list[dict[str, str]]:
    """
    Calcula as 3 datas importantes de preparação da coletiva:
    1. Data final de input das bandeiras: último dia útil do mês anterior ao da coletiva.
    2. Data final de validação das bandeiras: 2 dias úteis após o input das bandeiras.
    3. Data de entrega dos materiais (press release + apresentação): 3 dias úteis após o input das bandeiras.
    """
    if not data_coletiva_iso:
        return []

    dt_coletiva = _parse_date(data_coletiva_iso)
    if not dt_coletiva:
        return []

    dt_input = ultimo_dia_util_mes_anterior(dt_coletiva, feriados_set)
    dt_validacao = adicionar_dias_uteis(dt_input, 2, feriados_set)
    dt_materiais = adicionar_dias_uteis(dt_input, 3, feriados_set)

    return [
        {
            "data_iso": dt_input.isoformat(),
            "data_br": dt_input.strftime("%d/%m"),
            "dia_semana": DIAS_SEMANA_PT[dt_input.weekday()],
            "descricao": "Data final de input das bandeiras (último dia útil do mês anterior ao da coletiva).",
        },
        {
            "data_iso": dt_validacao.isoformat(),
            "data_br": dt_validacao.strftime("%d/%m"),
            "dia_semana": DIAS_SEMANA_PT[dt_validacao.weekday()],
            "descricao": "Data final de validação das bandeiras (2 dias úteis após o input das bandeiras).",
        },
        {
            "data_iso": dt_materiais.isoformat(),
            "data_br": dt_materiais.strftime("%d/%m"),
            "dia_semana": DIAS_SEMANA_PT[dt_materiais.weekday()],
            "descricao": "Data de entrega dos materiais (press release + apresentação) (3 dias úteis após o input das bandeiras).",
        },
    ]


def avaliar_calendario_coletiva(
    eventos: dict[str, Any],
    feriados_cfg: dict[str, Any],
) -> dict[str, Any]:
    ano_str, mes_str = eventos["mes_alvo"].split("-")
    ano, mes = int(ano_str), int(mes_str)
    dia_alvo_ideal = int(eventos.get("dia_alvo_ideal", 10))
    data_alvo = date(ano, mes, dia_alvo_ideal)

    regras_esp = feriados_cfg.get("regras_especiais", {})
    bloquear_semana_carnaval = bool(regras_esp.get("bloquear_semana_carnaval", True))
    evitar_vesperas = bool(regras_esp.get("evitar_vesperas", True))

    feriados_map: dict[date, dict[str, Any]] = {}
    semanas_carnaval: set[tuple[int, int]] = set()

    for item in feriados_cfg.get("feriados", []):
        dt = _parse_date(item["data"])
        if dt and item.get("nao_util", True):
            feriados_map[dt] = item
            nome_lower = (item.get("nome") or "").lower()
            if "carnaval" in nome_lower or "cinzas" in nome_lower:
                semanas_carnaval.add(_semana_iso(dt))

    feriados_set = set(feriados_map.keys())
    vesperas_set = {_dia_util_anterior(f, feriados_set) for f in feriados_set}

    conflitos_por_dia: dict[date, list[str]] = {}
    alertas_por_dia: dict[date, list[str]] = {}
    divulgacoes_por_dia: dict[date, list[str]] = {}

    def add_conflito(dt: date | None, msg: str) -> None:
        if dt:
            conflitos_por_dia.setdefault(dt, []).append(msg)

    def add_alerta(dt: date | None, msg: str) -> None:
        if dt:
            alertas_por_dia.setdefault(dt, []).append(msg)

    def add_divulgacao(dt: date | None, msg: str) -> None:
        if dt:
            divulgacoes_por_dia.setdefault(dt, []).append(msg)

    for emp in eventos.get("empresas_setor", []):
        if emp.get("status") != "confirmado":
            continue
        nome = emp["empresa"]
        dt_div = _parse_date(emp.get("data_divulgacao"))
        hor_div = (emp.get("horario_divulgacao") or "").lower()
        dt_call = _parse_date(emp.get("data_call"))
        hor_call = (emp.get("horario_call") or "").lower()

        if dt_div:
            add_divulgacao(dt_div, f"{nome} (divulgação)")
            if hor_div in {"manha", "pre_mercado", "pregao"}:
                add_conflito(dt_div, f"Divulgação de balanço ({hor_div}): {nome}")
            elif hor_div == "after_market":
                add_alerta(dt_div, f"Divulgação after market: {nome}")
                if not dt_call:
                    prox = _proximo_dia_util(dt_div, feriados_set)
                    add_alerta(prox, f"Possível call matinal pós-after market: {nome}")

        if dt_call:
            add_divulgacao(dt_call, f"{nome} (call/reunião)")
            if hor_call == "manha":
                add_conflito(dt_call, f"Call/videoconferência de resultados pela manhã: {nome}")

    for bc in eventos.get("banco_central", []):
        if bc.get("status") != "confirmado":
            continue
        dt_bc = _parse_date(bc.get("data"))
        add_divulgacao(dt_bc, f"BCB: {bc['tipo']}")
        add_conflito(dt_bc, f"Banco Central — {bc['tipo']} ({bc.get('horario', 'a confirmar')})")

    for out in eventos.get("outras_divulgacoes", []):
        if out.get("status") != "confirmado":
            continue
        dt_out = _parse_date(out.get("data"))
        add_divulgacao(dt_out, f"{out['orgao']}: {out['indicador']}")
        add_conflito(dt_out, f"{out['orgao']} — {out['indicador']} ({out.get('horario', '')})")

    _, ultimo_dia = calendar.monthrange(ano, mes)
    avaliacoes: list[AvaliacaoData] = []

    for dia in range(1, ultimo_dia + 1):
        d = date(ano, mes, dia)
        wd = d.weekday()
        dia_nome = DIAS_SEMANA_PT[wd]
        conflitos = list(conflitos_por_dia.get(d, []))
        alertas = list(alertas_por_dia.get(d, []))
        divs_dia = list(divulgacoes_por_dia.get(d, []))
        obs_internas: list[str] = []

        elegivel = True
        pontuacao = 100

        if wd >= 5:
            elegivel = False
            obs_internas.append("Fim de semana")

        if d in feriados_map:
            elegivel = False
            f_info = feriados_map[d]
            conflitos.insert(0, f"Feriado/Não útil ({f_info['esfera']}): {f_info['nome']}")

        if bloquear_semana_carnaval and _semana_iso(d) in semanas_carnaval:
            elegivel = False
            conflitos.insert(0, "Semana do Carnaval bloqueada para eventos")

        if evitar_vesperas and d in vesperas_set:
            elegivel = False
            conflitos.insert(0, "Véspera de feriado / dia não útil")

        if wd == 2:
            pontuacao += 30
            obs_internas.append("Dia ideal (Quarta-feira)")
        elif wd in {1, 3}:
            pontuacao += 15
            obs_internas.append("Segunda opção de dia da semana (Terça/Quinta)")
        elif wd in {0, 4}:
            pontuacao -= 25
            obs_internas.append("Fora da preferência (Segunda/Sexta)")

        # Análise interna de proximidade ao dia 10 (não exibida na página pública)
        dist_dia_10 = abs((d - data_alvo).days)
        pontuacao -= dist_dia_10 * 3
        obs_internas.append(f"[Interno] Distância do dia {dia_alvo_ideal}: {dist_dia_10} dia(s)")

        if conflitos:
            elegivel = False
            pontuacao -= len(conflitos) * 60

        if alertas:
            pontuacao -= len(alertas) * 5

        if d in feriados_map:
            categoria_visual = "feriado"
            resumo_pub = f"Feriado / Não útil: {feriados_map[d]['nome']}"
        elif divs_dia:
            categoria_visual = "divulgacao"
            resumo_pub = "Divulgação / Evento: " + "; ".join(divs_dia)
        elif not elegivel:
            categoria_visual = "bloqueado"
            resumo_pub = "; ".join(conflitos) if conflitos else "Indisponível"
        else:
            categoria_visual = "dia_livre"
            resumo_pub = "Dia livre para agenda"

        avaliacoes.append(
            AvaliacaoData(
                data=d.isoformat(),
                dia_semana=dia_nome,
                elegivel=elegivel,
                pontuacao=pontuacao,
                conflitos_diretos=conflitos,
                alertas_atencao=alertas,
                observacoes_internas=obs_internas,
                resumo_publico=resumo_pub,
                categoria_visual=categoria_visual,
            )
        )

    candidatas = [a for a in avaliacoes if a.elegivel]
    candidatas.sort(key=lambda x: x.pontuacao, reverse=True)

    pendentes = [
        e["empresa"]
        for e in eventos.get("empresas_setor", [])
        if e.get("status") != "confirmado"
    ] + [
        f"{o['orgao']} ({o['indicador']})"
        for o in eventos.get("outras_divulgacoes", [])
        if o.get("status") != "confirmado"
    ]

    melhor = candidatas[0] if candidatas else None
    if melhor:
        for av in avaliacoes:
            if av.data == melhor.data:
                av.categoria_visual = "recomendada"
                av.resumo_publico = f"Data recomendada para a coletiva ({eventos.get('horario_coletiva', '10:00')})"

    alternativas = candidatas[1:3] if len(candidatas) > 1 else []
    datas_preparacao = calcular_datas_preparacao(melhor.data if melhor else None, feriados_set)

    return {
        "trimestre_referencia": eventos["trimestre_referencia"],
        "mes_alvo": eventos["mes_alvo"],
        "horario_coletiva": eventos.get("horario_coletiva", "10:00"),
        "data_sugerida": melhor.__dict__ if melhor else None,
        "alternativas": [a.__dict__ for a in alternativas],
        "datas_preparacao": datas_preparacao,
        "calendario_avaliado": [a.__dict__ for a in avaliacoes],
        "fontes_pendentes_confirmacao": pendentes,
    }
