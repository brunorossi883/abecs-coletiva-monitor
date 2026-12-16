from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path

from src.ciclo_trimestral import verificar_e_avancar_ciclo
from src.coletores import atualizar_fontes_oficiais
from src.regras_coletiva import avaliar_calendario_coletiva
from src.diff_estado import detectar_mudancas, salvar_snapshot
from src.render_pagina import gerar_html_relatorio
from src.notificacoes import montar_mensagem_resumo, enviar_email, enviar_whatsapp_webhook


BASE_DIR = Path(__file__).resolve().parent
DATA_EVENTOS = BASE_DIR / "data" / "eventos_oficiais.json"
CFG_FERIADOS = BASE_DIR / "config" / "feriados_2027.json"
SNAPSHOT_PATH = BASE_DIR / "data" / "snapshot_atual.json"
HTML_OUT = BASE_DIR / "dist" / "index.html"
LOGO_PATH = BASE_DIR / "assets" / "logo-abecs.png"


def _carregar_feriados(ano: int) -> dict:
    caminho_ano = BASE_DIR / "config" / f"feriados_{ano}.json"
    if caminho_ano.exists():
        return json.loads(caminho_ano.read_text(encoding="utf-8"))
    return json.loads(CFG_FERIADOS.read_text(encoding="utf-8"))


def main() -> None:
    eventos = json.loads(DATA_EVENTOS.read_text(encoding="utf-8"))
    ano_inicial = int(eventos["mes_alvo"].split("-")[0])
    feriados_cfg = _carregar_feriados(ano_inicial)

    # 1. Avaliação preliminar para saber se a data da coletiva atual já passou
    resultado_preliminar = avaliar_calendario_coletiva(eventos, feriados_cfg)
    data_rec_atual = (resultado_preliminar.get("data_sugerida") or {}).get("data")

    # 2. Se a data da coletiva já passou, avança automaticamente para o próximo trimestre
    eventos, houve_virada = verificar_e_avancar_ciclo(eventos, data_rec_atual)
    if houve_virada:
        print(f"[main] Data da coletiva anterior já passou. Avançando ciclo para {eventos['trimestre_referencia']} ({eventos['mes_alvo']}).")
        ano_novo = int(eventos["mes_alvo"].split("-")[0])
        feriados_cfg = _carregar_feriados(ano_novo)

    # 3. Coleta diária nas fontes oficiais (BCB e RI do setor)
    eventos, logs_coleta = atualizar_fontes_oficiais(eventos)
    eventos["ultima_verificacao_utc"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    # Persistir eventos atualizados em data/eventos_oficiais.json
    DATA_EVENTOS.write_text(
        json.dumps(eventos, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    # 4. Recalcular sugestão e datas de preparação com os dados atualizados
    resultado = avaliar_calendario_coletiva(eventos, feriados_cfg)

    estado_atual = {
        "ultima_verificacao_utc": eventos["ultima_verificacao_utc"],
        "eventos": eventos,
        "feriados_ano": feriados_cfg.get("ano"),
        "resultado_analise": resultado,
    }

    diff_info = detectar_mudancas(
        estado_atual,
        SNAPSHOT_PATH,
        logs_coleta=logs_coleta,
        houve_virada_trimestre=houve_virada,
    )

    # 5. Gerar página HTML atualizada
    gerar_html_relatorio(eventos, feriados_cfg, resultado, HTML_OUT, logo_path=LOGO_PATH)
    print(f"[main] HTML gerado em: {HTML_OUT}")

    # 6. Salvar snapshot e disparar notificações somente quando houver alteração
    if diff_info["houve_mudanca"]:
        print(f"[main] Mudança detectada: {diff_info['motivo']}")
        salvar_snapshot(estado_atual, SNAPSHOT_PATH)

        url_publica = os.getenv("URL_PUBLICA_ABECS", "https://sua-url-abecs-ou-github-pages")
        mensagem = montar_mensagem_resumo(resultado, diff_info, url_publica)
        enviar_email(
            assunto=f"Atualização Coletiva Abecs ({resultado['trimestre_referencia']})",
            corpo=mensagem,
        )
        enviar_whatsapp_webhook(mensagem)
    else:
        print("[main] Sem mudanças desde o último snapshot. Nenhuma notificação enviada.")


if __name__ == "__main__":
    main()
