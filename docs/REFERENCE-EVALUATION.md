# Avaliação de referência com GeoTIFF real

## Dataset recomendado: ESA WorldCover 2021 v200

O ESA WorldCover 2021 fornece mapas globais de cobertura da terra em 10 m, em Cloud-Optimized GeoTIFF, CRS EPSG:4326 e 11 classes. O produto é distribuído sob CC BY 4.0. A página oficial informa acurácia global de 76,7% na validação independente conduzida para o próprio produto. Esse número pertence ao WorldCover, nunca ao Aurora.

- Acesso e instruções oficiais: https://esa-worldcover.org/en/data-access
- Identificador/citação: Zanaga et al. (2022), ESA WorldCover 10 m 2021 v200, https://doi.org/10.5281/zenodo.7254221
- Atribuição exigida: © ESA WorldCover project 2021 / Contains modified Copernicus Sentinel data (2021) processed by ESA WorldCover consortium.
- Licença: CC BY 4.0.

O mapa de referência não é uma imagem multibanda de entrada. Para executar o Aurora, obtenha também um raster de observação (por exemplo, composição Sentinel-2 compatível em período, bandas e cobertura). A referência e o raster de clusters devem corresponder à mesma área e grade.

## Pipeline de avaliação

1. Obtenha uma imagem multibanda Sentinel-2/GeoTIFF para uma área pequena, com metadados e licença registrados.
2. Execute a análise GeoTIFF do Aurora e extraia `cluster_mask.tif` do pacote ZIP gerado.
3. Recorte/reprojete o WorldCover para a grade exata da máscara de clusters, usando nearest-neighbour para preservar os códigos categóricos.
4. Verifique a compatibilidade de CRS, transformação afim, largura e altura. O avaliador recusa grades diferentes.
5. Execute o avaliador por janelas:

```bash
python scripts/evaluate_reference_geotiff.py \
  --predicted cluster_mask.tif \
  --reference worldcover_aligned.tif \
  --ignore-label 0 \
  --output reference_evaluation.json
```

O processo acumula a matriz de contingência por janelas, sem carregar os dois rasters inteiros na memória. O valor 0 é ignorado por padrão por ser o nodata comum do produto; confirme o nodata efetivo no arquivo utilizado e ajuste `--ignore-label` quando necessário.

## Interpretação científica

O Aurora produz grupos não supervisionados, não classes semânticas. O avaliador calcula uma associação ótima um-para-um entre IDs de grupos e classes de referência, ajustada nos pixels fornecidos. Isso gera métricas descritivas de concordância, não uma estimativa independente e imparcial da generalização.

Para uma avaliação independente, separe espacialmente uma área de calibração e outra de teste. Estime o mapeamento grupo-classe apenas na calibração, congele-o e avalie no teste sem reajustar. Não distribua pixels vizinhos aleatoriamente entre conjuntos. Relate resolução, datas, sensor, bandas, CRS, protocolo de alinhamento, nodata, suporte por classe, métricas e limitações.

A acurácia publicada de 76,7% é uma estatística de validação do ESA WorldCover 2021, não um benchmark do Aurora. Não compare diretamente métricas calculadas em amostras diferentes.
