/* GENERATED at build time from the canonical schema JSON - do not edit.
 * Source: /home/luiz/Documentos/GitHub/needle2-esp32s3-energy-analysis/firmware/esp32/colmeia_needle/main/../../../tools/colmeia.json
 *
 * The schema lives in exactly one file so the firmware and the host-side
 * rehearsal (tools/needle_tui.py --local) always compile the same grammar.
 * A drifting copy would give two subtly different behaviours that both look
 * correct in isolation. */
#ifndef ND_TOOLS_SCHEMA_H
#define ND_TOOLS_SCHEMA_H

#define ND_TOOLS_JSON "[{\"name\":\"consultar_status_colmeia\",\"description\":\"Consulta peso, temperatura e umidade da colmeia.\",\"parameters\":{\"type\":\"object\",\"properties\":{\"colmeia_id\":{\"type\":\"integer\",\"minimum\":1,\"maximum\":50}},\"required\":[\"colmeia_id\"]}},{\"name\":\"listar_colmeias_alerta\",\"description\":\"Lista colmeias em alerta.\",\"parameters\":{\"type\":\"object\",\"properties\":{}}},{\"name\":\"ativar_modo_inspecao\",\"description\":\"Ativa inspecao temporaria da colmeia por minutos.\",\"parameters\":{\"type\":\"object\",\"properties\":{\"colmeia_id\":{\"type\":\"integer\",\"minimum\":1,\"maximum\":50},\"duracao_min\":{\"type\":\"integer\",\"minimum\":5,\"maximum\":60}},\"required\":[\"colmeia_id\",\"duracao_min\"]}}]"

#endif
