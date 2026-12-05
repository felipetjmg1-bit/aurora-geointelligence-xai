# Protocolo de avaliação científica do Aurora GeoIntelligence

## Estado da evidência

O projeto possui testes automatizados de software, benchmarks sintéticos de CPU/memória e rotinas de comparação com mapas de referência. Isso **não comprova, por si só, acurácia científica, generalização geográfica ou adequação para decisões ambientais**. Nenhuma métrica do ESA WorldCover ou MapBiomas deve ser atribuída ao Aurora.

## Avaliação espacial de sinal binário

A função `evaluate_change_spatial_holdout` em `src/aurora_geointelligence/environmental_validation.py` oferece um protocolo reproduzível para avaliar uma máscara binária já congelada:

1. Produzir a máscara e congelar algoritmo, pesos, bandas, limiares e parâmetros antes de abrir a área de teste.
2. Preparar três GeoTIFFs de uma banda: máscara prevista, referência do ano inicial e referência do ano final.
3. Garantir mesma dimensão, CRS e transformação afim; a função recusa grades divergentes e não reprojeta dados.
4. Usar blocos espaciais como unidades de amostragem, com seleção determinística por `random_state`.
5. Excluir uma faixa de blocos vizinhos ao redor da área de teste, quando `buffer_blocks > 0`, para reduzir dependência espacial imediata.
6. Calcular matriz de confusão, precisão, revocação, F1, IoU e acurácia somente nos blocos retidos.
7. Estimar intervalos percentis de 95% por bootstrap de blocos, preservando os blocos como unidades de reamostragem.

Exemplo:

```python
from aurora_geointelligence.environmental_validation import evaluate_change_spatial_holdout

report = evaluate_change_spatial_holdout(
    "aurora_change_mask.tif",
    "mapbiomas_before_aligned.tif",
    "mapbiomas_after_aligned.tif",
    forest_class_codes=(3,),
    block_size=512,
    test_fraction=0.25,
    random_state=42,
    buffer_blocks=1,
    bootstrap_repeats=1000,
)
```

A classe `3` é apenas um exemplo. Consulte a legenda oficial da coleção e produto MapBiomas efetivamente utilizados. A transição floresta/não floresta é uma definição operacional de referência, não observação direta da data ou causa da mudança.

## Condições para uma avaliação independente defensável

- Referência independente, com proveniência, licença, data, escala e protocolo de interpretação documentados.
- Congelamento prévio do modelo e dos limiares, sem ajuste nos blocos de teste.
- Amostragem representativa por bioma, estação, sensor, classe e intensidade de mudança.
- Separação espacial e, quando aplicável, temporal; distância de buffer definida conforme a escala de autocorrelação.
- Intervalos de confiança por unidade espacial, além de métricas por classe, prevalência, cobertura válida e pixels ignorados.
- Comparação com baselines transparentes e produtos oficiais, com análise de erros de comissão e omissão.
- Revisão por especialistas independentes e, em aplicações críticas, verificação de campo.

O bootstrap implementado estima a variabilidade entre os blocos de teste observados. Ele não corrige erro sistemático da referência, viés de amostragem, dependência espacial de longo alcance ou mudança de domínio entre regiões e sensores.

## Requisitos de dados para publicação

Cada execução científica deve arquivar: hashes SHA-256 dos três rasters; identificador e versão do produto de referência; licença e citação; sensor e datas; bandas e escalas/offsets; CRS e resolução; legenda; máscaras NoData/nuvens; tamanho de bloco e buffer; parâmetros congelados; seed; versão do código e dependências; hardware; matriz de confusão; métricas e intervalos de confiança.

## Linguagem permitida

Até que exista um estudo com dados reais, independentes, representativos e revisados externamente, descreva o Aurora como **plataforma de análise geoespacial com validação experimental em desenvolvimento**. Não anuncie “acurácia comprovada cientificamente”, “detecção validada de desmatamento” ou aptidão para decisões ambientais automáticas.
