# Roteiro de IA supervisionada e explicabilidade

## Estado atual

A versão atual usa MiniBatchKMeans para agrupamento não supervisionado de valores de bandas/cores. Não há classificação semântica, conjunto de rótulos de referência, estimativa de acurácia ou explicabilidade de modelo supervisionado. A sobreposição visual não deve ser descrita como XAI.

## Portas de entrada para modelos supervisionados

1. Definir tarefa e unidade de análise (pixel, objeto, polígono ou cena).
2. Selecionar dados com licença, proveniência, sensor, bandas e resolução documentados.
3. Definir classes e protocolo de anotação com especialistas.
4. Separar treino, validação e teste espacialmente, evitando pixels vizinhos em partições diferentes.
5. Definir métricas por classe: precision, recall, F1, matriz de confusão e, quando adequado, IoU.
6. Registrar desequilíbrio de classes, incerteza e limitações de transferência entre sensores/regiões.
7. Criar baseline simples e comparar com o agrupamento atual.

## Candidatos iniciais

RandomForest e ExtraTrees podem ser avaliados como baselines CPU-friendly para atributos tabulares por pixel/objeto. A escolha depende de volume, dimensionalidade, rótulos e orçamento de memória. Não selecionar modelo por popularidade: comparar em validação espacial independente.

## Explicabilidade

- Importância por permutação em conjunto de validação, não apenas importância interna do modelo.
- SHAP somente após avaliar custo computacional, dependência entre bandas e definição correta do background.
- Explicações locais devem indicar atributos, unidade, referência e limitações.
- Medir fidelidade/estabilidade das explicações e não apresentá-las como causalidade.
- Preservar versão do modelo, dados, código, parâmetros e métricas no relatório.

## Critério para chamar a plataforma de XAI

Só anunciar módulo XAI implementado quando houver modelo definido, explicador integrado, testes, protocolo de fidelidade, exemplos reproduzíveis e documentação das limitações. Até lá, usar a formulação "roteiro de evolução para XAI".
