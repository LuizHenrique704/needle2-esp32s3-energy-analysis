# Análise energética do Needle 2 na ESP32-S3

Projeto derivado de Colmeia Embarcada, snapshot publicacao-pt16. Objetivo: medir energia, potência e latência de 180 frases homologadas, em cinco categorias, três repetições por categoria (540 inferências, 15 rodadas).

## Estado
Estrutura inicial. Nenhuma medição realizada. Scripts de aquisição e análise ainda não implementados; firmware histórico não compilado nem validado nesta etapa. O coletor em scripts/reference é histórico e destinado aos 36 casos, não executar como coletor dos 180 sem adaptação.

## Organização
- dataset: base congelada e manifesto original.
- firmware: duas variantes originais preservadas até identificar a imagem efetivamente usada; monitor a desenvolver.
- hardware: bancada e instrumentação.
- config: parâmetros de referência e campos pendentes.
- experiments: matriz de casos planejados; ordem final a definir.
- results: dados brutos, derivados e figuras.
- analysis, docs, tests, paper: análise, documentação, validação e artigo.

## Próximos passos
Identificar sensor e circuito, confirmar firmware, modelo e versões, calibrar instrumentação, implementar sincronização e executar piloto antes das rodadas. Manter repositório privado até verificar autorização e licenças.
