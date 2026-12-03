# Avaliação com dados de referência

## Objetivo

O módulo `aurora_geointelligence.evaluation` compara um raster de grupos previsto com um raster de referência já alinhado pixel a pixel. Como os identificadores do MiniBatchKMeans são arbitrários, a avaliação calcula uma associação ótima um-para-um entre grupos e classes de referência usando o algoritmo Húngaro.

## Uso

```python
import numpy as np
from aurora_geointelligence.evaluation import evaluate_cluster_map

predicted = np.load("cluster_ids.npy")
reference = np.load("reference_labels.npy")
metrics = evaluate_cluster_map(predicted, reference, ignore_label=255)
print(metrics)
```

As matrizes devem ser 2D, ter exatamente a mesma forma, CRS, transformação afim, resolução e alinhamento espacial. O chamador é responsável por garantir esse alinhamento antes da comparação. Pixels não finitos e o rótulo informado em `ignore_label` são excluídos.

## Métricas

O relatório inclui acurácia após associação ótima, F1 macro, IoU macro, suporte e precisão/recall/F1/IoU por classe, além da matriz de contingência e do mapeamento de IDs de grupo para rótulos de referência. Grupos excedentes não recebem associação e seus pixels são contabilizados como não correspondentes.

## Limite metodológico importante

A associação ótima é calculada nos próprios pixels fornecidos à função. Portanto, os resultados são métricas descritivas de concordância após associação, não uma estimativa imparcial de desempenho em dados inéditos. Para uma avaliação científica, a associação deve ser ajustada em uma área de calibração e congelada antes de avaliar uma área espacialmente independente, ou deve ser adotado um protocolo de validação espacial/temporal previamente definido. Não misture pixels vizinhos aleatoriamente entre treino e teste.

A ferramenta atual continua sendo agrupamento visual não supervisionado. Este módulo não adiciona treinamento supervisionado, não atribui semântica automaticamente e não autoriza alegações de acurácia operacional.

## Checklist de dados

- Registrar sensor, produto, data, bandas, unidades radiométricas, CRS, resolução e licença.
- Usar referência anotada com legenda, protocolo e autoria documentados.
- Alinhar grade, CRS, transformação e resolução antes de avaliar.
- Definir classes e política de nodata antes da execução.
- Separar áreas ou períodos de calibração e teste para reduzir vazamento espacial/temporal.
- Relatar suporte por classe, métricas, incerteza e limitações.
