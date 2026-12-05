# Execução reproduzível com Docker

O container usa Python 3.11, execução CPU-first e as dependências declaradas em `requirements.txt`. O Rasterio é instalado por wheel quando disponível, reduzindo a necessidade de compilar GDAL no container.

## Construir

```bash
docker build -t aurora-geointelligence-xai .
```

## Executar

```bash
docker run --rm -p 7860:7860 aurora-geointelligence-xai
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
- O limite atual de upload da aplicação é de 100 MB. O pipeline GeoTIFF trabalha por janelas e evita carregar a cena inteira na memória, mas o limite de entrada precisa ser ampliado e validado separadamente antes de anunciar ingestão de arquivos de gigabytes.
- O container não inclui pesos de modelos fundamentais nem baixa modelos automaticamente.
- Use apenas dados com licença e autorização compatíveis com o uso pretendido.
