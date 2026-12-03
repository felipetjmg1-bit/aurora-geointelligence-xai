# Checklist de release

## Engenharia

- [ ] CI obrigatório aprovado em pull request.
- [ ] Testes unitários, integração e casos extremos aprovados.
- [ ] Dependências resolvidas em ambiente limpo de Python 3.11.
- [ ] Revisão de vulnerabilidades e licenças das dependências.
- [ ] Sem segredos, credenciais ou dados pessoais nos commits.

## Dados e geoespacial

- [ ] GeoTIFFs com CRS, transform, NoData e máscaras testados.
- [ ] Raster de saída abre corretamente e preserva CRS/transform/dimensões.
- [ ] Bandas e fórmula de cada índice estão explicitamente documentadas.
- [ ] Arquivos corrompidos, inválidos e grandes falham de forma controlada.

## Desempenho

- [ ] Benchmark executado no hardware declarado.
- [ ] Tempo e pico RSS registrados por cenário.
- [ ] Espaço temporário e arquivos de saída verificados.
- [ ] Sem alegações de capacidade universal ou memória constante.

## Ciência e produto

- [ ] Agrupamento identificado como não supervisionado e não semântico.
- [ ] Não há alegação de acurácia sem dataset de referência.
- [ ] Dados de demonstração têm licença e atribuição.
- [ ] README, interface, roadmap e relatório descrevem o mesmo estado.
- [ ] Limitações, privacidade e ausência de autenticação estão visíveis.

## Publicação

- [ ] CHANGELOG atualizado.
- [ ] Tag e notas de release correspondem ao commit testado.
- [ ] Evidências e relatórios de benchmark anexados.
- [ ] Revisão externa concluída quando houver alegações científicas.
