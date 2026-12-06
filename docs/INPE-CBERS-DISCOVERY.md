# Descoberta de imagens independentes CBERS-4A/WPM para Brumadinho

O script `scripts/discover_brumadinho_cbers.py` consulta o catálogo STAC do INPE e o limite municipal do IBGE. Ele descobre coleções CBERS-4A/WPM L4-DN e fusionadas/PCA e pesquisa cenas sobre o polígono de Brumadinho em janelas sazonais de maio a outubro de 2024 e 2025.

## Execução

```bash
python scripts/discover_brumadinho_cbers.py artifacts/brumadinho-pilot
```

A saída contém `inpe_cbers_discovery.json` e `inpe_cbers_discovery.csv`. O fluxo usa apenas a biblioteca padrão do Python, CPU e rede; não baixa imagens. Se o acesso aos assets exigir credencial, forneça `INPE_BDC_TOKEN` como secret de ambiente. Nunca grave tokens em arquivos, logs ou commits.

## Interpretação

- `SCENES_FOUND`: o catálogo retornou itens para a área e períodos consultados; não significa que todos os assets estão acessíveis ou adequados.
- `NO_SCENES_CONFIRMED`: a consulta completou sem retornar itens.
- `CATALOG_UNAVAILABLE`: a consulta não pôde ser concluída; não interprete como ausência de imagens.
- O CSV facilita triagem por data/coleção. O JSON preserva metadados e referências dos assets.
- As produtos CBERS L4-DN e imagens fusionadas podem apoiar interpretação visual independente, mas não substituem vistoria de campo nem rótulos feitos por especialista.
- O fenômeno-alvo precisa ser definido antes da rotulagem. Nenhuma máscara binária, amostra rotulada ou métrica de acurácia é criada por este script.

A consulta usa o endpoint STAC documentado pelo INPE e a geometria municipal oficial do IBGE. A etapa seguinte, após confirmar as cenas, é selecionar imagens utilizáveis, congelar a definição operacional do alvo e criar um protocolo de interpretação independente, com registro de intérprete, data, fonte e incerteza.
