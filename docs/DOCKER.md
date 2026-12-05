# Execução reproduzível com Docker

O container usa Python 3.11, execução CPU-first e as dependências declaradas em `requirements.txt`. O Rasterio é instalado por wheel quando disponível, reduzindo a necessidade de compilar GDAL no container.

## Construir

```bash
docker build -t aurora-geointelligence-xai .
```

## Executar

```bash
docker run --rm -p 7860:7860 -e AURORA_MAX_UPLOAD_MB=2048 aurora-geointelligence-xai
```

Abra `http://localhost:7860`.

## Dados persistentes

O container não copia cenas de satélite para a imagem. Monte um diretório de entrada/saída apenas quando uma rotina ou integração do projeto oferecer suporte explícito a esses caminhos:

```bash
docker run --rm -p 7860:7860 \
  -v "$PWD/data:/data:ro" \
  aurora-geointelligence-xai
```

## Reprodutibilidade e limites

- A imagem fixa a família do Python em 3.11, mas as dependências ainda usam faixas de versão em `requirements.txt`; isso não equivale a um lockfile binário totalmente reproduzível.
- Para reproduções científicas, registre a versão da imagem, o digest, o commit do código, as versões efetivamente instaladas e os metadados dos dados.
- O limite padrão de upload é de 100 MB e pode ser configurado com a variável `AURORA_MAX_UPLOAD_MB` (por exemplo, `2048` para 2 GB). O valor maior só deve ser usado quando o servidor, disco temporário, proxy e memória disponível suportarem o fluxo. O pipeline GeoTIFF trabalha por janelas e evita carregar a cena inteira na memória, mas isso não elimina o custo de upload, armazenamento temporário, I/O ou processamento.
- O container não inclui pesos de modelos fundamentais nem baixa modelos automaticamente.
- Use apenas dados com licença e autorização compatíveis com o uso pretendido.
