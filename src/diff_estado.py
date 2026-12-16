from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any


def _canonical_hash(payload: dict[str, Any]) -> str:
    copia = json.loads(json.dumps(payload))
    copia.pop("ultima_verificacao_utc", None)
    raw = json.dumps(copia, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def detectar_mudancas(
    estado_novo: dict[str, Any],
    caminho_snapshot: Path,
    logs_coleta: list[str] | None = None,
    houve_virada_trimestre: bool = False,
) -> dict[str, Any]:
    hash_novo = _canonical_hash(estado_novo)

    if not caminho_snapshot.exists():
        return {
            "houve_mudanca": True,
            "motivo": "Primeira execução / criação do snapshot inicial",
            "hash_anterior": None,
            "hash_atual": hash_novo,
            "resumo_alteracoes": ["Snapshot inicial criado."],
        }

    estado_anterior = json.loads(caminho_snapshot.read_text(encoding="utf-8"))
    hash_anterior = _canonical_hash(estado_anterior)

    if hash_novo == hash_anterior:
        return {
            "houve_mudanca": False,
            "motivo": "Nenhuma alteração detectada nas datas ou na sugestão",
            "hash_anterior": hash_anterior,
            "hash_atual": hash_novo,
            "resumo_alteracoes": [],
        }

    alteracoes: list[str] = []
    if houve_virada_trimestre:
        tri_novo = estado_novo.get("resultado_analise", {}).get("trimestre_referencia")
        alteracoes.append(f"Ciclo avançado automaticamente para a coletiva do {tri_novo}.")

    sug_ant = (estado_anterior.get("resultado_analise", {}).get("data_sugerida") or {}).get("data")
    sug_nov = (estado_novo.get("resultado_analise", {}).get("data_sugerida") or {}).get("data")
    if sug_ant != sug_nov:
        alteracoes.append(f"Sugestão da coletiva alterada: {sug_ant or 'sem data'} -> {sug_nov or 'sem data'}")

    if logs_coleta:
        alteracoes.extend(logs_coleta)

    if not alteracoes:
        alteracoes.append("Atualização em calendário de empresa, órgão público ou status de confirmação.")

    return {
        "houve_mudanca": True,
        "motivo": "Atualização detectada no monitoramento",
        "hash_anterior": hash_anterior,
        "hash_atual": hash_novo,
        "resumo_alteracoes": alteracoes,
    }


def salvar_snapshot(estado_novo: dict[str, Any], caminho_snapshot: Path) -> None:
    caminho_snapshot.parent.mkdir(parents=True, exist_ok=True)
    caminho_snapshot.write_text(
        json.dumps(estado_novo, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
