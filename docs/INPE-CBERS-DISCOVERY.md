# Descoberta de imagens independentes CBERS-4A/WPM para Brumadinho

O script `scripts/discover_brumadinho_cbers.py` consulta o catálogo STAC do INPE e o limite municipal do IBGE. Ele descobre coleções CBERS-4A/WPM L4-DN e fusionadas/PCA e pesquisa cenas sobre o polígono de Brumadinho em janelas sazonais de maio a outubro de 2024 e 2025.

## Execução

```bash
python scripts/discover_brumadinho_cbers.py artifacts/brumadinho-pilot
```

A saída contém `inpe_cbers_discovery.json` e `inpe_cbers_discovery.csv`. O fluxo usa a biblioteca padrão do Python, CPU e rede; não baixa imagens. Se o catálogo exigir credencial, forneça `INPE_BDC_TOKEN` como variável de ambiente/secret. Nunca grave tokens em arquivos, logs ou commits.

## Segurança e limites operacionais

- As URLs iniciais e os links de paginação passam pela política compartilhada `validate_public_https_url`, com HTTPS, allowlist específica de hosts e verificação DNS de endereços públicos.
- Redirecionamentos HTTP também são validados. Hosts externos, IPs literais, portas não padrão e destinos não públicos são rejeitados.
- Cada resposta JSON é limitada a 10 MiB, o timeout é de 30 segundos e a paginação é limitada a 20 páginas por consulta.
- Os testes substituem as chamadas de rede por mocks. A suíte pytest não depende de INPE, IBGE, DNS externo ou credenciais ativas.
- A validação DNS reduz risco de SSRF, mas não substitui controles de saída de rede/firewall no ambiente de implantação.

## Interpretação dos estados

- `SCENES_FOUND`: o catálogo retornou itens para a área e períodos consultados; isso não significa que todos os assets estejam acessíveis ou adequados.
- `NO_SCENES_CONFIRMED`: todas as consultas terminaram sem erro e nenhum item foi retornado.
- `PARTIAL_RESULTS`: há cenas, mas uma ou mais consultas falharam; examine `errors` antes de usar o inventário.
- `CATALOG_UNAVAILABLE`: a consulta não pôde ser concluída ou não há resultados confiáveis; não interprete como ausência de imagens.
- O CSV facilita triagem por data/coleção. O JSON preserva parâmetros, fontes, janelas temporais, identificador do limite, hash SHA-256 da geometria e hash SHA-256 do CSV.
- `report_payload_sha256` registra o hash do payload JSON canônico antes da inclusão do bloco `integrity`. É uma verificação de integridade, não uma assinatura digital nem prova de autoria.

As imagens CBERS L4-DN e fusionadas podem apoiar interpretação visual independente, mas não substituem vistoria de campo nem rótulos feitos por especialista. O fenômeno-alvo precisa ser definido antes da rotulagem. Nenhuma máscara binária, amostra rotulada ou métrica de acurácia é criada por este script.

A consulta usa o endpoint STAC do INPE e a geometria municipal oficial do IBGE. A etapa seguinte é selecionar cenas utilizáveis, congelar a definição operacional do alvo e criar um protocolo de interpretação independente, com registro de intérprete, data, fonte e incerteza. Descoberta de catálogo não constitui validação científica ambiental.
