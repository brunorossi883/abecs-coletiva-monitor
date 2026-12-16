from __future__ import annotations

import base64
import calendar
from datetime import datetime
from html import escape
from pathlib import Path
from typing import Any


COR_PRIMARIA = "#047c46"
COR_VERDE_ESCURO = "#225334"
COR_DESTAQUE_AMARELO = "#ffde0c"
COR_OLIVA = "#9c9b52"
COR_CINZA_TEXTO = "#575756"
COR_FUNDO_HTML = "#f4f7f5"
COR_FUNDO_PDF = "#f7f9f8"
COR_BRANCO = "#ffffff"
COR_BORDA = "#dfe6e2"

MESES_PT = {
    1: "Janeiro",
    2: "Fevereiro",
    3: "Março",
    4: "Abril",
    5: "Maio",
    6: "Junho",
    7: "Julho",
    8: "Agosto",
    9: "Setembro",
    10: "Outubro",
    11: "Novembro",
    12: "Dezembro",
}


def _fmt_data_br(iso_str: str | None) -> str:
    if not iso_str:
        return "A confirmar (fonte oficial pendente)"
    dt = datetime.strptime(iso_str, "%Y-%m-%d")
    return dt.strftime("%d/%m/%Y")


def _logo_base64(logo_path: Path | None) -> str:
    if not logo_path or not logo_path.exists():
        return ""
    encoded = base64.b64encode(logo_path.read_bytes()).decode("ascii")
    return f"data:image/png;base64,{encoded}"


def _render_calendario_mensal_html(mes_alvo: str, calendario_avaliado: list[dict[str, Any]]) -> str:
    ano_str, mes_str = mes_alvo.split("-")
    ano, mes = int(ano_str), int(mes_str)
    nome_mes = f"{MESES_PT.get(mes, mes_str)} de {ano}"

    mapa_dias = {item["data"]: item for item in calendario_avaliado}
    cal = calendar.Calendar(firstweekday=0)
    semanas = cal.monthdatescalendar(ano, mes)

    linhas_semanas = []
    for semana in semanas:
        celulas = []
        for d in semana:
            iso = d.isoformat()
            no_mes = (d.month == mes)
            info = mapa_dias.get(iso)
            cat = info["categoria_visual"] if info else "dia_livre"
            titulo = info["resumo_publico"] if info else ""

            if not no_mes:
                cls = "cal-dia fora-mes"
                detalhe_curto = ""
            elif cat == "recomendada":
                cls = "cal-dia cat-recomendada"
                detalhe_curto = "Recomendada"
            elif cat == "feriado":
                cls = "cal-dia cat-feriado"
                detalhe_curto = "Feriado"
            elif cat == "divulgacao":
                cls = "cal-dia cat-divulgacao"
                detalhe_curto = "Divulgação"
            elif cat == "bloqueado":
                cls = "cal-dia cat-bloqueado"
                detalhe_curto = "Indisp."
            else:
                cls = "cal-dia cat-livre"
                detalhe_curto = "Dia livre"

            celulas.append(
                f"""<td class="{cls}" title="{escape(titulo)}">
                  <div class="cal-num">{d.day}</div>
                  <div class="cal-tag">{escape(detalhe_curto)}</div>
                </td>"""
            )
        linhas_semanas.append(f"<tr>{''.join(celulas)}</tr>")

    return f"""
    <div class="cal-box">
      <div class="cal-header">
        <strong>Calendário do Mês — {escape(nome_mes)}</strong>
      </div>
      <div class="cal-legenda">
        <span class="leg-item"><i class="cor-dot dot-rec"></i>Data recomendada</span>
        <span class="leg-item"><i class="cor-dot dot-livre"></i>Dias livres</span>
        <span class="leg-item"><i class="cor-dot dot-fer"></i>Feriados / não úteis</span>
        <span class="leg-item"><i class="cor-dot dot-div"></i>Outras divulgações</span>
        <span class="leg-item"><i class="cor-dot dot-bloq"></i>Semana Carnaval / indisponível</span>
      </div>
      <table class="cal-grid">
        <thead>
          <tr>
            <th>Seg</th><th>Ter</th><th>Qua</th><th>Qui</th><th>Sex</th><th>Sáb</th><th>Dom</th>
          </tr>
        </thead>
        <tbody>
          {''.join(linhas_semanas)}
        </tbody>
      </table>
    </div>
    """


def _render_datas_preparacao_html(datas_preparacao: list[dict[str, str]]) -> str:
    if not datas_preparacao:
        return ""
    itens = "".join(
        f"<li><strong>{escape(item['data_br'])}</strong> ({escape(item['dia_semana'])}) - {escape(item['descricao'])}</li>"
        for item in datas_preparacao
    )
    return f"""
    <div class="prep-box">
      <div class="prep-header"><strong>Cronograma de Preparação da Coletiva</strong></div>
      <ul class="prep-lista">
        {itens}
      </ul>
    </div>
    """


def gerar_html_relatorio(
    eventos: dict[str, Any],
    feriados_cfg: dict[str, Any],
    resultado: dict[str, Any],
    saida_html: Path,
    logo_path: Path | None = None,
) -> None:
    sug = resultado.get("data_sugerida")
    pendentes = resultado.get("fontes_pendentes_confirmacao", [])
    logo_src = _logo_base64(logo_path)

    logo_html = (
        f'<img src="{logo_src}" alt="Logo Abecs" class="logo-abecs" />'
        if logo_src
        else '<span class="logo-fallback">ABECS</span>'
    )

    if sug:
        bloco_sugestao = f"""
        <div class="card destaque">
          <div class="badge ok">Data Recomendada</div>
          <h2>{_fmt_data_br(sug['data'])} ({escape(sug['dia_semana'])}) — {escape(resultado['horario_coletiva'])}</h2>
          <p><strong>Referência:</strong> {escape(resultado['trimestre_referencia'])}</p>
        </div>
        """
    else:
        bloco_sugestao = """
        <div class="card alerta">
          <div class="badge warn">Sem Data Recomendada no Momento</div>
          <h2>Nenhuma data elegível disponível fora das restrições atuais</h2>
          <p>Verifique o calendário do mês, as divulgações previstas e as fontes ainda pendentes de confirmação oficial.</p>
        </div>
        """

    calendario_html = _render_calendario_mensal_html(
        resultado["mes_alvo"],
        resultado.get("calendario_avaliado", []),
    )

    preparacao_html = _render_datas_preparacao_html(
        resultado.get("datas_preparacao", []),
    )

    if pendentes:
        itens_pend = "".join(f"<li>{escape(p)}</li>" for p in pendentes)
        bloco_pendentes_pos_empresas = f"""
        <div class="aviso-pendente">
          <strong>Fontes ainda sem data oficial divulgada (não inferidas):</strong>
          <ul>{itens_pend}</ul>
        </div>
        """
    else:
        bloco_pendentes_pos_empresas = ""

    linhas_empresas = []
    for emp in eventos.get("empresas_setor", []):
        linhas_empresas.append(
            f"""<tr>
              <td><strong>{escape(emp['empresa'])}</strong><br><small>{escape(emp['segmento'])}</small></td>
              <td>{_fmt_data_br(emp.get('data_divulgacao'))}<br><small>{escape(emp.get('horario_divulgacao_detalhe') or '-')}</small></td>
              <td>{_fmt_data_br(emp.get('data_call'))}<br><small>{escape(emp.get('horario_call_detalhe') or '-')}</small></td>
              <td>{escape(emp.get('status', ''))}</td>
              <td><a href="{escape(emp['fonte_oficial'])}" target="_blank" rel="noopener">RI Oficial</a></td>
            </tr>"""
        )

    linhas_bc = []
    for bc in eventos.get("banco_central", []):
        linhas_bc.append(
            f"""<tr>
              <td><strong>{escape(bc['tipo'])}</strong></td>
              <td>{_fmt_data_br(bc.get('data'))}</td>
              <td>{escape(bc.get('detalhe', ''))}</td>
              <td><a href="{escape(bc['fonte_oficial'])}" target="_blank" rel="noopener">BCB</a></td>
            </tr>"""
        )

    linhas_outras = []
    for out in eventos.get("outras_divulgacoes", []):
        linhas_outras.append(
            f"""<tr>
              <td><strong>{escape(out['orgao'])}</strong> — {escape(out['indicador'])}</td>
              <td>{_fmt_data_br(out.get('data'))}</td>
              <td>{escape(out.get('detalhe', ''))}</td>
              <td><a href="{escape(out['fonte_oficial'])}" target="_blank" rel="noopener">Fonte</a></td>
            </tr>"""
        )

    linhas_feriados = []
    for fer in feriados_cfg.get("feriados", []):
        linhas_feriados.append(
            f"""<tr>
              <td>{_fmt_data_br(fer['data'])}</td>
              <td>{escape(fer['nome'])}</td>
              <td>{escape(fer['esfera'])}</td>
              <td>{'Não útil' if fer.get('nao_util') else 'Útil'}</td>
            </tr>"""
        )

    html = f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Monitor Coletiva Abecs — {escape(resultado['trimestre_referencia'])}</title>
  <style>
    :root {{
      --cor-primaria: {COR_PRIMARIA};
      --cor-verde-escuro: {COR_VERDE_ESCURO};
      --cor-destaque-amarelo: {COR_DESTAQUE_AMARELO};
      --cor-oliva: {COR_OLIVA};
      --cor-cinza-texto: {COR_CINZA_TEXTO};
      --cor-fundo-html: {COR_FUNDO_HTML};
      --cor-fundo-pdf: {COR_FUNDO_PDF};
      --cor-branco: {COR_BRANCO};
      --cor-borda: {COR_BORDA};
    }}
    body {{
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      margin: 24px auto;
      max-width: 1060px;
      padding: 0 16px;
      color: var(--cor-cinza-texto);
      background-color: var(--cor-fundo-html);
    }}
    .topo-abecs {{
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 16px;
      background-color: var(--cor-branco);
      border: 1px solid var(--cor-borda);
      border-top: 4px solid var(--cor-primaria);
      border-radius: 10px;
      padding: 14px 20px;
      margin-bottom: 18px;
    }}
    .logo-abecs {{
      height: 38px;
      width: auto;
      display: block;
    }}
    .logo-fallback {{
      font-weight: 700;
      color: var(--cor-primaria);
      font-size: 1.1rem;
    }}
    h1 {{
      color: var(--cor-verde-escuro);
      font-size: 1.3rem;
      margin: 0 0 4px 0;
    }}
    h2 {{
      color: var(--cor-verde-escuro);
      margin-top: 28px;
      border-bottom: 2px solid var(--cor-borda);
      padding-bottom: 6px;
      font-size: 1.15rem;
    }}
    .meta {{
      color: var(--cor-cinza-texto);
      font-size: 0.85rem;
    }}
    .card {{
      background-color: var(--cor-branco);
      border: 1px solid var(--cor-borda);
      border-radius: 10px;
      padding: 18px 20px;
      margin-bottom: 16px;
    }}
    .card.destaque {{
      border-left: 6px solid var(--cor-primaria);
    }}
    .card.alerta {{
      border-left: 6px solid var(--cor-oliva);
    }}
    .card h2 {{
      border: none;
      margin: 6px 0 8px 0;
      padding: 0;
      font-size: 1.25rem;
      color: var(--cor-verde-escuro);
    }}
    .card p {{
      margin: 0;
    }}
    .badge {{
      display: inline-block;
      padding: 4px 10px;
      border-radius: 999px;
      font-size: 0.78rem;
      font-weight: 700;
    }}
    .badge.ok {{
      background-color: var(--cor-primaria);
      color: var(--cor-branco);
    }}
    .badge.warn {{
      background-color: var(--cor-destaque-amarelo);
      color: var(--cor-verde-escuro);
    }}
    .cal-box, .prep-box {{
      background-color: var(--cor-branco);
      border: 1px solid var(--cor-borda);
      border-radius: 10px;
      padding: 16px 20px;
      margin-bottom: 18px;
    }}
    .prep-box {{
      border-left: 5px solid var(--cor-verde-escuro);
    }}
    .cal-header, .prep-header {{
      color: var(--cor-verde-escuro);
      font-size: 1.05rem;
      margin-bottom: 10px;
    }}
    .prep-lista {{
      margin: 0;
      padding-left: 20px;
      line-height: 1.65;
    }}
    .prep-lista strong {{
      color: var(--cor-primaria);
    }}
    .cal-legenda {{
      display: flex;
      flex-wrap: wrap;
      gap: 14px;
      font-size: 0.84rem;
      margin-bottom: 12px;
    }}
    .leg-item {{
      display: inline-flex;
      align-items: center;
      gap: 6px;
    }}
    .cor-dot {{
      width: 12px;
      height: 12px;
      border-radius: 3px;
      display: inline-block;
      border: 1px solid var(--cor-borda);
    }}
    .dot-rec {{ background-color: var(--cor-primaria); }}
    .dot-livre {{ background-color: #e6f4ec; }}
    .dot-fer {{ background-color: var(--cor-destaque-amarelo); }}
    .dot-div {{ background-color: #eef1dc; border-color: var(--cor-oliva); }}
    .dot-bloq {{ background-color: #ecefee; }}
    .cal-grid {{
      width: 100%;
      border-collapse: collapse;
      margin-top: 0;
      table-layout: fixed;
    }}
    .cal-grid th {{
      background-color: var(--cor-verde-escuro);
      color: var(--cor-branco);
      text-align: center;
      padding: 8px;
      font-size: 0.85rem;
      border: 1px solid var(--cor-borda);
    }}
    .cal-dia {{
      height: 58px;
      vertical-align: top;
      padding: 6px;
      border: 1px solid var(--cor-borda);
      background-color: var(--cor-branco);
    }}
    .cal-num {{
      font-weight: 700;
      font-size: 0.92rem;
      color: var(--cor-verde-escuro);
    }}
    .cal-tag {{
      font-size: 0.72rem;
      margin-top: 4px;
      font-weight: 600;
    }}
    .cat-recomendada {{
      background-color: var(--cor-primaria);
      color: var(--cor-branco);
    }}
    .cat-recomendada .cal-num, .cat-recomendada .cal-tag {{
      color: var(--cor-branco);
    }}
    .cat-livre {{
      background-color: #e6f4ec;
    }}
    .cat-feriado {{
      background-color: var(--cor-destaque-amarelo);
      color: var(--cor-verde-escuro);
    }}
    .cat-divulgacao {{
      background-color: #f3f4e6;
      border-color: var(--cor-oliva);
    }}
    .cat-bloqueado {{
      background-color: #ecefee;
      color: var(--cor-cinza-texto);
    }}
    .fora-mes {{
      background-color: var(--cor-fundo-html);
      opacity: 0.45;
    }}
    .aviso-pendente {{
      background-color: var(--cor-fundo-pdf);
      border: 1px solid var(--cor-oliva);
      border-left: 5px solid var(--cor-oliva);
      border-radius: 8px;
      padding: 12px 16px;
      margin-top: 12px;
      margin-bottom: 18px;
    }}
    .aviso-pendente ul {{
      margin: 6px 0 0 0;
      padding-left: 20px;
    }}
    table.dados {{
      width: 100%;
      border-collapse: collapse;
      background-color: var(--cor-branco);
      margin-top: 10px;
      font-size: 0.9rem;
    }}
    table.dados th, table.dados td {{
      border: 1px solid var(--cor-borda);
      padding: 10px;
      text-align: left;
      vertical-align: top;
    }}
    table.dados th {{
      background-color: var(--cor-fundo-html);
      color: var(--cor-verde-escuro);
      font-weight: 700;
    }}
    a {{
      color: var(--cor-primaria);
      font-weight: 600;
      text-decoration: none;
    }}
    a:hover {{
      text-decoration: underline;
    }}
    @media print {{
      body {{ background-color: var(--cor-fundo-pdf); }}
    }}
  </style>
</head>
<body>
  <header class="topo-abecs">
    <div>
      <h1>Monitor de Data — Coletiva Trimestral da Abecs ({escape(resultado['trimestre_referencia'])})</h1>
      <div class="meta">Atualizado em: {escape(eventos.get('ultima_verificacao_utc', ''))} | Horário padrão: {escape(resultado['horario_coletiva'])}</div>
    </div>
    <div>{logo_html}</div>
  </header>

  {bloco_sugestao}
  {calendario_html}
  {preparacao_html}

  <h2>1. Divulgações de Empresas do Setor (Release vs. Call Matinal)</h2>
  <table class="dados">
    <thead>
      <tr><th>Empresa</th><th>Divulgação (Release)</th><th>Call / Reunião Mercado</th><th>Status</th><th>Fonte</th></tr>
    </thead>
    <tbody>{''.join(linhas_empresas)}</tbody>
  </table>

  {bloco_pendentes_pos_empresas}

  <h2>2. Banco Central do Brasil (bcb.gov.br)</h2>
  <table class="dados">
    <thead>
      <tr><th>Evento / Publicação</th><th>Data</th><th>Detalhe</th><th>Fonte</th></tr>
    </thead>
    <tbody>{''.join(linhas_bc)}</tbody>
  </table>

  <h2>3. Outras Divulgações (IBGE, CMN e Eventos do Setor)</h2>
  <table class="dados">
    <thead>
      <tr><th>Órgão / Indicador</th><th>Data</th><th>Detalhe</th><th>Fonte</th></tr>
    </thead>
    <tbody>{''.join(linhas_outras)}</tbody>
  </table>

  <h2>4. Feriados Considerados ({feriados_cfg.get('ano', '')} — Nacional, SP e São Paulo)</h2>
  <table class="dados">
    <thead>
      <tr><th>Data</th><th>Feriado / Ponto Facultativo</th><th>Esfera</th><th>Classificação</th></tr>
    </thead>
    <tbody>{''.join(linhas_feriados)}</tbody>
  </table>
</body>
</html>
"""

    saida_html.parent.mkdir(parents=True, exist_ok=True)
    saida_html.write_text(html, encoding="utf-8")
